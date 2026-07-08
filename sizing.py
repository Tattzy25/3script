import csv
import re
from pathlib import Path

FOLDER_PATH = Path(r"V:\gemilize\SCRAPABLE")
INPUT_CSV = FOLDER_PATH / "image_urls.csv"
KEEP_CSV = FOLDER_PATH / "image_urls_filtered.csv"
SMALL_CSV = FOLDER_PATH / "image_urls_small.csv"

MAX_WIDTH = 460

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
    if not INPUT_CSV.exists():
        print(f"Input CSV not found: {INPUT_CSV}")
        return

    kept_rows = []
    small_rows = []

    with open(INPUT_CSV, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            url = (row.get("image url") or "").strip()
            if not url:
                continue

            width = get_width_from_url(url)

            if width is not None and width <= MAX_WIDTH:
                small_rows.append({"image url": url})
            else:
                kept_rows.append({"image url": url})

    with open(KEEP_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image url"])
        writer.writeheader()
        writer.writerows(kept_rows)

    with open(SMALL_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image url"])
        writer.writeheader()
        writer.writerows(small_rows)

    print(f"Kept: {len(kept_rows)}")
    print(f"Moved to small file: {len(small_rows)}")
    print(f"Saved: {KEEP_CSV}")
    print(f"Saved: {SMALL_CSV}")


if __name__ == "__main__":
    main()