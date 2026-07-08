import os
import io
import json
import time
from pathlib import Path
from dotenv import load_dotenv
from PIL import Image
import replicate


# Load environment variables
load_dotenv()


# --- SCRIPT CONFIGURATION ---
INPUT_DIR = Path(r"V:\gemilize\INK ONLY")
OUTPUT_JSON = Path(r"V:\gemilize\SCRAPABLE\image_analysis.json")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".webp", ".png"}


# Script logic settings (not API settings)
MAX_RETRIES_PER_IMAGE = 3
MAX_CONSECUTIVE_HARD_FAILS = 3


SYSTEM_PROMPT = "You analyze only the visual artwork shown in the image and convert it into a reusable image-generation prompt. Be literal, visually specific, and prompt-ready. Describe the subject, overall composition, line detail, shading, contrast, texture, depth, color, and visual precision. If multiple visible parts clearly belong to one complete design, combine them into one full description. Do not mention the background or surrounding context. Do not use these words anywhere: tattoo, ink, placement. You must reply with exactly one line in this exact pipe-delimited format and nothing else: <prompt> | <color> | <style> | <status> where <prompt> is the descriptive image-generation prompt, <color> is exactly \"Black and White\" or \"Color\", <style> is one or two words describing the art style, and <status> is exactly \"COMPLETED\". If the design is too unclear, too cropped, too blurry, too obstructed, or too incomplete to identify confidently, or if there is more than one separate design, reply exactly: SKIP | | | SKIP"

PROMPT_TEXT = "Analyze this image and return a descriptive image-generation prompt that recreates the same artwork."


# --- API SETUP ---
REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN")
if not REPLICATE_API_TOKEN:
    raise ValueError("REPLICATE_API_TOKEN environment variable is not set. Please check your .env file.")

os.environ["REPLICATE_API_TOKEN"] = REPLICATE_API_TOKEN


# --- HELPER FUNCTIONS ---

def normalize_spaces(text: str) -> str:
    return " ".join((text or "").strip().split())


def clean_text(text: str) -> str:
    text = str(text or "")
    text = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return normalize_spaces(text)


def parse_response(content: str) -> dict:
    line = clean_text(content)
    skip_payload = {
        "prompt": "SKIP",
        "color": "",
        "style": "",
        "status": "SKIP"
    }

    if line.upper() == "SKIP":
        return skip_payload

    parts = [p.strip() for p in line.split("|")]
    if len(parts) != 4:
        return skip_payload

    prompt, color, style, status = parts

    prompt = clean_text(prompt)
    color = clean_text(color)
    style = clean_text(style)
    status = clean_text(status).upper()

    if status != "COMPLETED" or not prompt or not style:
        return skip_payload

    if color not in {"Black and White", "Color"}:
        color = "Black and White"

    style_words = style.split()
    if len(style_words) > 2:
        style = " ".join(style_words[:2])

    return {
        "prompt": prompt,
        "color": color,
        "style": style,
        "status": "COMPLETED"
    }


def load_image_as_real_jpeg(path: Path) -> io.BytesIO:
    """
    Re-decode the image with Pillow and re-encode it as an actual JPEG.
    This guarantees the bytes sent to the API always match the declared
    media type, regardless of the source file's real format or extension.
    """
    with Image.open(path) as img:
        img.load()
        rgb_img = img.convert("RGB")

    buf = io.BytesIO()
    rgb_img.save(buf, format="JPEG", quality=95)
    buf.seek(0)
    buf.name = "image.jpg"
    return buf


def analyze_image(image_path: Path) -> dict:
    image_file = load_image_as_real_jpeg(image_path)

    output = replicate.run(
        "anthropic/claude-opus-4.7",
        input={
            "image": image_file,
            "prompt": PROMPT_TEXT,
            "system_prompt": SYSTEM_PROMPT,
            "max_tokens": 120000,
            "max_image_resolution": 2,
        },
    )

    if isinstance(output, list):
        content = "".join(output)
    else:
        content = str(output or "")

    result = parse_response(content)
    result["file"] = image_path.name
    return result


def load_existing_results() -> list:
    if not OUTPUT_JSON.exists():
        return []

    with open(OUTPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("Existing JSON file must contain a top-level array.")

    return data


def save_results(results: list):
    tmp_path = OUTPUT_JSON.with_suffix(".json.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, OUTPUT_JSON)


# --- MAIN EXECUTION ---

def main():
    results = load_existing_results()
    already_done_files = {r["file"] for r in results if isinstance(r, dict) and "file" in r}
    consecutive_hard_fails = 0

    print(f"Starting job. Found {len(results)} existing records ({len(already_done_files)} with known filenames). Resuming...")

    image_files = sorted(
        p for p in INPUT_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    )
    print(f"Found {len(image_files)} image files in {INPUT_DIR}")

    for idx, image_path in enumerate(image_files):
        if image_path.name in already_done_files:
            continue

        success = False

        for attempt in range(1, MAX_RETRIES_PER_IMAGE + 1):
            try:
                result = analyze_image(image_path)
                results.append(result)
                save_results(results)

                success = True
                consecutive_hard_fails = 0
                print(f"[OK] row={idx + 1} file={image_path.name} status={result['status']}")
                break
            except Exception as e:
                print(f"[Retry {attempt}/{MAX_RETRIES_PER_IMAGE}] row={idx + 1} file={image_path.name} -> {e}")
                time.sleep(2 * attempt)

        if not success:
            results.append({
                "prompt": "SKIP",
                "color": "",
                "style": "",
                "status": "ERROR_3X",
                "file": image_path.name
            })
            save_results(results)

            consecutive_hard_fails += 1
            print(f"[FAIL] row={idx + 1} file={image_path.name} exhausted {MAX_RETRIES_PER_IMAGE} retries")

            if consecutive_hard_fails >= MAX_CONSECUTIVE_HARD_FAILS:
                print(f"Hard stop triggered: {MAX_CONSECUTIVE_HARD_FAILS} consecutive images failed all retries.")
                break


if __name__ == "__main__":
    main()
