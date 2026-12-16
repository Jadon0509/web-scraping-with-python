# 🕸️ Web Scraping with Python

A complete collection of Python web scraping tools — from a beginner-friendly BeautifulSoup tutorial to a full-featured desktop GUI and a Flask + Selenium/Playwright powered scraping web app.

![web scraping with python](web-scraping-with-python/WEB_SCRAPING.jpg)

![Python](https://img.shields.io/badge/Python-3.x-blue.svg)
![BeautifulSoup](https://img.shields.io/badge/BeautifulSoup-4-green.svg)
![Flask](https://img.shields.io/badge/Flask-WebApp-black.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## 📖 Introduction

**Web scraping** (also called web harvesting or web data extraction) is the process of extracting data from websites using their HTML structure. This repository walks through web scraping in Python step by step — starting with the fundamentals and building up to a full scraping web application.

## 📂 What's Inside

| File | Description |
|------|-------------|
| `Web_Scraping_with_BeautifulSoup.ipynb` | Beginner tutorial notebook — `find`, `find_all`, extracting links/images/tables from a live Wikipedia page |
| `Web_Scraping_with_BeautifulSoup.py` | Same tutorial as a plain `.py` script |
| `web_scraping_command_line_tool.py` | CLI tool that scrapes a website and saves results to `scraped_data.json`, with a history table |
| `web_scraping_gui.py` | Tkinter desktop GUI to scrape text, images, links, tables, and metadata from any URL |
| `advanced_web_scraper.py` | Extended Tkinter GUI with more content types and Selenium-based JS rendering |
| `app.py` | Flask + Flask-SocketIO web app — scrapes text/images/videos/metadata in parallel with live progress, then lets you export the results |
| `templates/index.html` | The web app's front end (a terminal/cyberpunk-styled dashboard) — **must live in `templates/`**, that's where Flask's `render_template()` looks for it |
| `scraped_data.json` | Sample output showing the structure of scraped data |

## 🔄 How the web app (`app.py`) flows

![Web scraper app flow](workflow-diagram.svg)

1. You open `templates/index.html` in the browser and enter a target URL.
2. The page sends `POST /scrape` with the URL and your selected options (text/images/videos/metadata).
3. Flask starts a background task that calls `WebScraper.scrape_website()`.
4. That method fetches the page once, then runs `process_text`, `process_images_parallel`, `process_videos_parallel`, and `process_metadata` **in parallel** via a thread pool.
5. As each image/video finishes downloading, the server emits a `progress_update` SocketIO event so the UI's progress bar updates live.
6. When everything finishes, a `scraping_complete` event fires and the UI renders the results.
7. `POST /download` copies everything scraped into a folder you choose (and writes `scraped_data.json`). `POST /download/video` downloads a single YouTube video via `pytube`.

## ✨ Features

- 📝 Extract text, headings, and paragraphs
- 🖼️ Download and preview images
- 🎥 Detect embedded videos (including YouTube) + optional YouTube download
- 🔗 Extract all links with their text
- ℹ️ Extract page metadata (title, description, keywords, author)
- ⚡ JavaScript-rendered page support via Selenium & Playwright
- 🌐 Web-based version with real-time progress via WebSockets
- 💾 Save all scraped content to a local folder / JSON

## 🛠️ Tech Stack

- **Python 3**
- **BeautifulSoup4** & **requests** — core scraping
- **Selenium** & **Playwright** — JavaScript-rendered pages
- **Flask** + **Flask-SocketIO** — web app interface
- **Tkinter** — desktop GUI
- **Pillow / pandas** — image handling & data tables

## 📦 Installation

1. Clone the repository
   ```bash
   git clone https://github.com/Jadon0509/web-scraping-with-python.git
   cd web-scraping-with-python/web-scraping-with-python
   ```

2. Create a virtual environment (recommended)
   ```bash
   python -m venv venv
   venv\Scripts\activate      # Windows
   source venv/bin/activate   # macOS/Linux
   ```

3. Install the dependencies
   ```bash
   pip install -r requirements.txt
   ```
   For just the beginner tutorial, `pip install -r requirements-basic.txt` is enough.

4. For the web app, set a real secret key instead of the default dev one:
   ```bash
   export FLASK_SECRET_KEY="something-random-and-long"   # macOS/Linux
   set FLASK_SECRET_KEY=something-random-and-long         # Windows
   ```

5. If you plan to use Selenium/Playwright for JS-heavy pages:
   ```bash
   playwright install
   ```

## ▶️ Usage

### 1. Beginner tutorial
```bash
python "Web_Scraping_with_BeautifulSoup.py"
```
or open the `.ipynb` in Jupyter (`pip install jupyter && jupyter notebook`).

### 2. Command-line tool
```bash
python web_scraping_command_line_tool.py
```

### 3. Desktop GUI
```bash
python web_scraping_gui.py
```

### 4. Advanced desktop GUI
```bash
python advanced_web_scraper.py
```

### 5. Web app (Flask)
```bash
python app.py
```
Open `http://localhost:5000`, enter a URL, choose what to extract, and hit **Initiate Scraping**. Watch progress live, then use **Save All** to export everything to a folder on disk.

## 📁 Project Structure

```
web-scraping-with-python/
├── app.py                                   # Flask web app (routes + WebScraper class)
├── templates/
│   └── index.html                           # Web app front end — must stay in templates/
├── docs/
│   └── workflow-diagram.svg                 # App flow diagram (shown above in README)
├── advanced_web_scraper.py                  # Advanced Tkinter GUI
├── web_scraping_gui.py                      # Basic Tkinter GUI
├── web_scraping_command_line_tool.py        # CLI tool
├── Web_Scraping_with_BeautifulSoup.py        # Beginner tutorial (script)
├── Web_Scraping_with_BeautifulSoup.ipynb     # Beginner tutorial (notebook)
├── scraped_data.json                        # Sample scraped output
├── requirements.txt                          # Full dependencies
├── requirements-basic.txt                    # Minimal deps for the tutorial only
├── README.md
├── LICENSE
└── .gitignore
```

## 🔧 Fixes applied in this version of `app.py`

- **`templates/index.html` placement** — Flask's `render_template()` only looks inside a `templates/` folder; the file needed to move there or `/` would 500.
- **Missing `download_video()` method** — the `/download/video` route called `scraper.download_video(url)`, but `WebScraper` never defined it, so that route would crash. Added a working implementation using `pytube`.
- **Images/videos merge bug** — the original result-collection loop pushed *every* parallel result (images, videos, or dicts) into both `scraped_data['images']` and `scraped_data['videos']`, corrupting the output. Futures are now tagged with the key they belong to, so results land in the right place.
- **Hardcoded `SECRET_KEY`** — moved to an environment variable (`FLASK_SECRET_KEY`) with a dev-only fallback, so you're not shipping a real secret in source control.
- **`socketio.emit` from a plain thread** — switched to `socketio.start_background_task()`, which is the supported way to run background work that emits SocketIO events (plain `threading.Thread` can silently drop messages depending on the async mode in use).

## ⚠️ Notes

- `templates/index.html` is styled as a "hacker terminal" dashboard (green-on-black, "attack" animations, a **Bypass Security** toggle). That toggle — along with **Follow Links**, **Download Files**, and **JavaScript** — is currently just UI state; the backend doesn't read or act on it yet. If you're putting this in a public/portfolio repo, consider either wiring those options up or toning down language like "unauthorized access" / "bypass security", since it can read as more than it actually does — worth being aware of, especially if a recruiter or automated scanner ever looks at it.
- `pytube` frequently breaks when YouTube changes its internal API. If `download_video()` starts failing, try [`pytubefix`](https://pypi.org/project/pytubefix/) as a drop-in replacement.
- Always respect a website's `robots.txt` and Terms of Service before scraping.
- Heavier AI/NLP libraries referenced in `advanced_web_scraper.py` (`transformers`, `spacy`, `langchain`, etc.) are commented out in `requirements.txt` — uncomment only if you use those specific features.

## 🤝 Contributing

Contributions, issues, and feature requests are welcome! Feel free to check the [issues page](https://github.com/Jadon0509/web-scraping-with-python/issues).

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

## ⚖️ Disclaimer

This tool is for **educational purposes only**. Always ensure you have permission to scrape a website and comply with its terms of service and applicable laws.

---
<h3 align="center">HAPPY CODING 🚀</h3>
