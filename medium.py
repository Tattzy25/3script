import csv
import re
from pathlib import Path

FOLDER_PATH = Path(r"V:\gemilize\SCRAPABLE")
INPUT_CSV = FOLDER_PATH / "image_urls_small.csv"
MEDIUM_CSV = FOLDER_PATH / "image_urls_medium.csv"
TINY_CSV = FOLDER_PATH / "image_urls_299_or_less.csv"

MAX_SMALL = 299

PATTERNS = [
    re.compile(r'(?i)(?:^|[^\d])w(?:idth)?[=_-]?(\d{1,5})(?:[^\d]|$)'),
    re.compile(r'(?i)(?:^|[^\d])(\d{1,5})w(?:[^\d]|$)'),
    re.compile(r'(?i)(?:^|[^\d])width[=/:_-](\d{1,5})(?:[^\d]|$)'),
    re.compile(r'(?i)(?:^|[^\d])(\d{1,5})x(\d{1,5})(?:[^\d]|$)'),
    re.compile(r'(?i)(?:^|[^\d])(\d{1,5})w(\d{1,5})(?:[^\d]|$)')
]


def get_width_from_url(url: str):
    for pattern in PATTERNS:
        match = pattern.search(url)
        if match:
            groups = match.groups()
            if len(groups) == 1:
                return int(groups[0])
            if len(groups) == 2:
                return int(groups[0])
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