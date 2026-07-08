import csv
import re
from pathlib import Path
from urllib.parse import urlparse, parse_qs

FOLDER_PATH = Path(r"V:\gemilize\SCRAPABLE")
INPUT_CSV = FOLDER_PATH / "image_urls_small.csv"
MEDIUM_CSV = FOLDER_PATH / "image_urls_medium.csv"
TINY_CSV = FOLDER_PATH / "image_urls_299_or_less.csv"

MAX_SMALL = 299

SAFE_PATH_PATTERNS = [
    re.compile(r'(?i)(?:^|[/_-])w[=_-]?(\d{2,5})(?:[/_.-]|$)'),
    re.compile(r'(?i)(?:^|[/_-])width[=_-](\d{2,5})(?:[/_.-]|$)'),
    re.compile(r'(?i)(?:^|[/_-])(\d{2,5})w(?:[/_.-]|$)'),
    re.compile(r'(?i)(?:^|[/_-])(\d{2,5})x(\d{2,5})(?:[/_.-]|$)'),
]

def get_width_from_url(url: str):
    parsed = urlparse(url)
    query = parse_qs(parsed.query)

    for key in ("w", "width"):
        values = query.get(key)
        if values:
            try:
                return int(values[0])
            except (ValueError, TypeError):
                pass

    path = parsed.path.lower()

    for pattern in SAFE_PATH_PATTERNS:
        match = pattern.search(path)
        if match:
            groups = match.groups()
            try:
                return int(groups[0])
            except (ValueError, TypeError):
                pass

    return None

def main():
    medium_rows = []
    tiny_rows = []

    with open(INPUT_CSV, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            url = (row.get("image url") or "").strip()
            if not url:
                continue

            width = get_width_from_url(url)

            if width is not None and width <= MAX_SMALL:
                tiny_rows.append({"image url": url})
            else:
                medium_rows.append({"image url": url})

    with open(MEDIUM_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image url"])
        writer.writeheader()
        writer.writerows(medium_rows)

    with open(TINY_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image url"])
        writer.writeheader()
        writer.writerows(tiny_rows)

    print(f"Medium kept: {len(medium_rows)}")
    print(f"299 or less moved: {len(tiny_rows)}")
    print(f"Saved: {MEDIUM_CSV}")
    print(f"Saved: {TINY_CSV}")

if __name__ == "__main__":
    main()