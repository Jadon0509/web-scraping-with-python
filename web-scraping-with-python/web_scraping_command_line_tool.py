"""Interactive single-page extractor. Use only pages you have permission to read."""
from datetime import datetime
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from beautifultable import BeautifulTable
import requests


def load_json(database_json_file="scraped_data.json"):
    try:
        data = json.loads(Path(database_json_file).read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    if not isinstance(data, dict) or not isinstance(data.setdefault("scraped_data", {}), dict):
        raise ValueError("Unexpected history format")
    if not all(isinstance(item, dict) for item in data["scraped_data"].values()):
        raise ValueError("Invalid history record")
    return data


def save_scraped_data_in_json(data, database_json_file="scraped_data.json"):
    target = Path(database_json_file)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as temp:
        path = Path(temp.name)
        try:
            json.dump(data, temp, indent=2, ensure_ascii=False)
            temp.close()
            path.replace(target)
        finally:
            temp.close()
            path.unlink(missing_ok=True)


def process_url_request(website_url):
    parsed = urlparse(website_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Enter a complete HTTP or HTTPS URL")
    with requests.get(website_url, timeout=(5, 15)) as response:
        response.raise_for_status()
        return BeautifulSoup(response.content, "html.parser")


def proccess_beautiful_soup_data(soup):
    data = {
        "title": soup.title.get_text(strip=True) if soup.title else "Untitled",
        "all_anchor_href": [a["href"] for a in soup.find_all("a", href=True)],
        "all_anchors": [str(a) for a in soup.find_all("a")],
        "all_images_data": [str(img) for img in soup.find_all("img")],
        "all_images_source_data": [img["src"] for img in soup.find_all("img", src=True)],
    }
    for tag in ("h1", "h2", "h3", "p"):
        data[f"all_{tag}_data"] = [item.get_text(" ", strip=True) for item in soup.find_all(tag)]
    return data


def main():
    while True:
        choice = input("1 History | 2 Extract a page | 3 Exit > ").strip()
        if choice in {"3", "4"}:
            return
        try:
            data = load_json()
            records = data["scraped_data"]
            if choice == "1":
                if not records:
                    print("No saved pages yet.")
                    continue
                table = BeautifulTable()
                fields = ("alias", "domain", "title", "scraped_at", "status")
                table.columns.header = list(fields)
                for record in records.values():
                    table.rows.append([record.get(field, "") for field in fields])
                print(table)
            elif choice == "2":
                url = input("Page URL > ").strip()
                record = proccess_beautiful_soup_data(process_url_request(url))
                alias = input("Save as > ").strip() or urlparse(url).hostname
                key = alias
                suffix = 2
                while key in records:
                    key = f"{alias}-{suffix}"
                    suffix += 1
                record.update(url=url, name=alias, alias=key, domain=urlparse(url).netloc,
                              scraped_at=datetime.now().astimezone().isoformat(), status=True)
                records[key] = record
                save_scraped_data_in_json(data)
                print("Saved", key, record["title"])
            else:
                print("Choose 1, 2 or 3.")
        except (ValueError, OSError, requests.RequestException) as error:
            print("Could not complete operation. History preserved.", error)


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("Goodbye.")
