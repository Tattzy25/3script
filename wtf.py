import csv
import json
import re
from pathlib import Path
from urllib.parse import urlparse

FOLDER_PATH = Path(r"V:\gemilize\SCRAPABLE")
OUTPUT_CSV = FOLDER_PATH / "image_urls.csv"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

URL_REGEX = re.compile(r'https?://[^\s"<>\']+', re.IGNORECASE)


def is_image_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
        path = parsed.path.lower()
        return any(path.endswith(ext) for ext in IMAGE_EXTENSIONS)
    except Exception:
        return False


def extract_urls_from_string(value: str):
    matches = URL_REGEX.findall(value)
    return [url.rstrip(',.);]}>') for url in matches]


def walk_json(obj):
    found = []

    if isinstance(obj, dict):
        for v in obj.values():
            found.extend(walk_json(v))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(walk_json(item))
    elif isinstance(obj, str):
        urls = extract_urls_from_string(obj)

        if not urls and obj.startswith(("http://", "https://")):
            urls = [obj.strip()]

        for url in urls:
            if is_image_url(url):
                found.append(url)

    return found


def main():
    if not FOLDER_PATH.exists():
        print(f"Folder not found: {FOLDER_PATH}")
        return

    json_files = list(FOLDER_PATH.glob("*.json"))

    if not json_files:
        print("No JSON files found.")
        return

    all_image_urls = set()

    for json_file in json_files:
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            image_urls = walk_json(data)
            all_image_urls.update(image_urls)
            print(f"{json_file.name}: {len(image_urls)} image URLs found")
        except Exception as e:
            print(f"Error reading {json_file.name}: {e}")

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["image url"])
        for url in sorted(all_image_urls):
            writer.writerow([url])

    print(f"Done: {len(all_image_urls)} unique image URLs written to {OUTPUT_CSV}")


if __name__ == "__main__":
    main()