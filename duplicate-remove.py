import csv
from pathlib import Path

FOLDER_PATH = Path(r"V:\gemilize\SCRAPABLE")
INPUT_CSV = FOLDER_PATH / "image_urls_filtered.csv"
OUTPUT_CSV = FOLDER_PATH / "image_urls_filtered_deduped.csv"
DUPLICATES_CSV = FOLDER_PATH / "image_urls_filtered_duplicates.csv"

def main():
    seen = set()
    kept_rows = []
    duplicate_rows = []

    with open(INPUT_CSV, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            url = (row.get("image url") or "").strip()
            if not url:
                continue

            if url in seen:
                duplicate_rows.append({"image url": url})
            else:
                seen.add(url)
                kept_rows.append({"image url": url})

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image url"])
        writer.writeheader()
        writer.writerows(kept_rows)

    with open(DUPLICATES_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image url"])
        writer.writeheader()
        writer.writerows(duplicate_rows)

    print(f"Unique kept: {len(kept_rows)}")
    print(f"Duplicates removed: {len(duplicate_rows)}")
    print(f"Saved deduped file: {OUTPUT_CSV}")
    print(f"Saved duplicates file: {DUPLICATES_CSV}")

if __name__ == "__main__":
    main()