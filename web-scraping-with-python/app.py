import os
import re
import time
import json
import shutil
import logging
import tempfile
import hashlib
from pathlib import Path
from datetime import datetime
from functools import lru_cache
from urllib.parse import urlparse, urljoin
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO
from bs4 import BeautifulSoup
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter
from pytube import YouTube

app = Flask(__name__)
# Load the secret key from the environment instead of hardcoding it.
# Set FLASK_SECRET_KEY in your environment (or a .env file) before running.
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', 'dev-only-change-me')
socketio = SocketIO(app)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WebScraper:
    def __init__(self):
        self.session = self.create_session()
        self.download_dir = Path(tempfile.mkdtemp())
        self.current_url = ""
        self.scraped_data = {}
        self.cache = {}
        self.executor = ThreadPoolExecutor(max_workers=10)

        # Create subdirectories
        self.images_dir = self.download_dir / "images"
        self.videos_dir = self.download_dir / "videos"
        self.text_dir = self.download_dir / "text"
        self.metadata_dir = self.download_dir / "metadata"

        for d in (self.images_dir, self.videos_dir, self.text_dir, self.metadata_dir):
            d.mkdir(exist_ok=True)

    def create_session(self):
        session = requests.Session()
        retries = Retry(
            total=3,
            backoff_factor=0.1,
            status_forcelist=[500, 502, 503, 504]
        )
        session.mount('http://', HTTPAdapter(max_retries=retries, pool_connections=100, pool_maxsize=100))
        session.mount('https://', HTTPAdapter(max_retries=retries, pool_connections=100, pool_maxsize=100))
        return session

    @lru_cache(maxsize=1000)
    def get_page_content(self, url):
        try:
            response = self.session.get(url, timeout=10)
            return response.text
        except Exception as e:
            logger.error(f"Error fetching page: {str(e)}")
            return None

    def process_images_parallel(self, soup):
        images = soup.find_all('img')
        image_data = []
        futures = []

        def download_image(img):
            try:
                img_url = img.get('src', '')
                if not img_url:
                    return None

                if not img_url.startswith(('http://', 'https://')):
                    img_url = urljoin(self.current_url, img_url)

                cache_key = hashlib.md5(img_url.encode()).hexdigest()
                if cache_key in self.cache:
                    return self.cache[cache_key]

                response = self.session.get(img_url, timeout=10)
                if response.status_code == 200:
                    filename = f"{hashlib.md5(img_url.encode()).hexdigest()[:8]}_{os.path.basename(img_url)}"
                    filepath = self.images_dir / filename

                    with open(filepath, 'wb') as f:
                        f.write(response.content)

                    result = {
                        'url': img_url,
                        'filename': filename,
                        'path': str(filepath)
                    }
                    self.cache[cache_key] = result
                    return result
            except Exception as e:
                logger.error(f"Error processing image: {str(e)}")
                return None

        for img in images:
            futures.append(self.executor.submit(download_image, img))

        for future in as_completed(futures):
            result = future.result()
            if result:
                image_data.append(result)
                socketio.emit('progress_update', {'type': 'image', 'count': len(image_data)})

        return image_data

    def process_videos_parallel(self, soup):
        videos = soup.find_all(['video', 'iframe'])
        video_data = []
        futures = []

        def process_video(video):
            try:
                if video.name == 'video':
                    src = video.get('src', '')
                    if not src:
                        return None
                else:  # iframe
                    src = video.get('src', '')
                    if not src or 'youtube' not in src.lower():
                        return None

                if not src.startswith(('http://', 'https://')):
                    src = urljoin(self.current_url, src)

                filename = f"{hashlib.md5(src.encode()).hexdigest()[:8]}_{os.path.basename(src)}"
                filepath = self.videos_dir / filename

                return {
                    'url': src,
                    'type': 'youtube' if 'youtube' in src.lower() else 'video',
                    'filename': filename,
                    'path': str(filepath)
                }
            except Exception as e:
                logger.error(f"Error processing video: {str(e)}")
                return None

        for video in videos:
            futures.append(self.executor.submit(process_video, video))

        for future in as_completed(futures):
            result = future.result()
            if result:
                video_data.append(result)
                socketio.emit('progress_update', {'type': 'video', 'count': len(video_data)})

        return video_data

    def process_text(self, soup):
        text_data = {
            'title': soup.find('title').text if soup.find('title') else '',
            'paragraphs': [p.text.strip() for p in soup.find_all('p')],
            'headings': {
                'h1': [h.text.strip() for h in soup.find_all('h1')],
                'h2': [h.text.strip() for h in soup.find_all('h2')],
                'h3': [h.text.strip() for h in soup.find_all('h3')]
            },
            'links': [{'text': a.text.strip(), 'url': a.get('href', '')}
                      for a in soup.find_all('a', href=True)]
        }

        text_file = self.text_dir / "content.json"
        with open(text_file, 'w', encoding='utf-8') as f:
            json.dump(text_data, f, indent=2, ensure_ascii=False)

        return text_data

    def process_metadata(self, soup):
        def meta_content(name):
            tag = soup.find('meta', attrs={'name': name})
            return tag.get('content', '') if tag else ''

        metadata = {
            'description': meta_content('description'),
            'keywords': meta_content('keywords'),
            'author': meta_content('author'),
            'viewport': meta_content('viewport'),
        }

        metadata_file = self.metadata_dir / "metadata.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        return metadata

    def scrape_website(self, url, options):
        """
        Scrapes the page and returns a dict like:
        {
          'title': ..., 'paragraphs': [...], 'headings': {...}, 'links': [...],
          'images': [...], 'videos': [...],
          'description': ..., 'keywords': ..., 'author': ..., 'viewport': ...
        }
        Each content type is tagged by name (not inferred from its Python type),
        which is what the old code got wrong -> images/videos were mixed up.
        """
        try:
            self.current_url = url
            self.scraped_data = {}

            content = self.get_page_content(url)
            if not content:
                return False

            soup = BeautifulSoup(content, 'html.parser')

            # Map each future to the data key it's responsible for.
            future_to_key = {}

            if options.get('text', True):
                future_to_key[self.executor.submit(self.process_text, soup)] = None  # dict, merged directly

            if options.get('images', True):
                future_to_key[self.executor.submit(self.process_images_parallel, soup)] = 'images'

            if options.get('videos', True):
                future_to_key[self.executor.submit(self.process_videos_parallel, soup)] = 'videos'

            if options.get('metadata', True):
                future_to_key[self.executor.submit(self.process_metadata, soup)] = None  # dict, merged directly

            for future in as_completed(future_to_key):
                key = future_to_key[future]
                result = future.result()
                if key is None and isinstance(result, dict):
                    self.scraped_data.update(result)
                elif key is not None and isinstance(result, list):
                    self.scraped_data[key] = result

            return True

        except Exception as e:
            logger.error(f"Error scraping website: {str(e)}")
            return False

    def save_all_content(self, save_dir):
        try:
            save_path = Path(save_dir)
            save_path.mkdir(parents=True, exist_ok=True)

            for item in self.download_dir.glob('**/*'):
                if item.is_file():
                    rel_path = item.relative_to(self.download_dir)
                    target_path = save_path / rel_path
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, target_path)

            with open(save_path / 'scraped_data.json', 'w') as f:
                json.dump(self.scraped_data, f, indent=2)

            return True

        except Exception as e:
            logger.error(f"Error saving content: {str(e)}")
            return False

    def download_video(self, url):
        """
        Downloads a YouTube video to the scraper's videos directory
        and returns the saved filename, or None on failure.
        (This method was referenced by the /download/video route but
        was missing from the original code.)
        """
        try:
            yt = YouTube(url)
            stream = yt.streams.get_highest_resolution()
            safe_title = re.sub(r'[\\/*?:"<>|]', "_", yt.title)
            filename = f"{safe_title}.mp4"
            stream.download(output_path=str(self.videos_dir), filename=filename)
            return filename
        except Exception as e:
            logger.error(f"Error downloading video: {str(e)}")
            return None

    def __del__(self):
        self.executor.shutdown(wait=False)
        if self.download_dir.exists():
            shutil.rmtree(self.download_dir, ignore_errors=True)


scraper = WebScraper()


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/scrape', methods=['POST'])
def scrape():
    data = request.json
    url = data.get('url')
    options = data.get('options', {})

    if not url:
        return jsonify({'error': 'URL is required'}), 400

    def scraping_thread():
        success = scraper.scrape_website(url, options)
        socketio.emit('scraping_complete', {
            'success': success,
            'data': scraper.scraped_data if success else None
        })

    socketio.start_background_task(scraping_thread)
    return jsonify({'message': 'Scraping started'})


@app.route('/download', methods=['POST'])
def download():
    data = request.json
    save_dir = data.get('save_dir')

    if not save_dir:
        return jsonify({'error': 'Save directory is required'}), 400

    success = scraper.save_all_content(save_dir)
    if success:
        return jsonify({'message': 'Content saved successfully'})
    else:
        return jsonify({'error': 'Failed to save content'}), 500


@app.route('/download/video', methods=['POST'])
def download_video():
    data = request.json
    url = data.get('url')

    if not url:
        return jsonify({'error': 'Video URL is required'}), 400

    filename = scraper.download_video(url)
    if filename:
        return jsonify({'message': 'Video downloaded successfully', 'filename': filename})
    else:
        return jsonify({'error': 'Failed to download video'}), 500


if __name__ == '__main__':
    socketio.run(app, debug=True)
