import os
import csv
import time
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables
load_dotenv()

# --- SCRIPT CONFIGURATION ---
INPUT_CSV = Path(r"V:\gemilize\SCRAPABLE\image_urls_filtered.csv")
OUTPUT_CSV = Path(r"V:\gemilize\SCRAPABLE\image_analysis.csv")

# Script logic settings (not API settings)
MAX_RETRIES_PER_IMAGE = 3
MAX_CONSECUTIVE_HARD_FAILS = 3

FORBIDDEN_WORDS = {"tattoo", "ink", "placement"}

PROMPT_TEXT = (
    "Analyze only the visual artwork shown in this image. "
    "Write the result as a descriptive image-generation prompt that can be reused to recreate the same artwork. "
    "Be literal, visually specific, and prompt-ready. "
    "Describe the subject, overall composition, line detail, shading, contrast, texture, depth, color, and visual precision. "
    "If multiple visible parts clearly belong to one complete design, combine them into one full description. "
    "If the design is too unclear, too cropped, too blurry, too obstructed, too incomplete to identify confidently, or if there is more than one separate design, reply exactly: SKIP |  |  | SKIP "
    "Do not mention background or surrounding context. "
    "Do not use these words anywhere: tattoo, ink, placement. "
    "Return exactly one line in this format: prompt | color | style | status "
    "Use color as either Black and White or Color. "
    "Use style as 1 or 2 words only. "
    "Use status as COMPLETED or SKIP."
)

# --- API SETUP ---
HF_TOKEN = os.environ.get("HF_TOKEN")
if not HF_TOKEN:
    raise ValueError("HF_TOKEN environment variable is not set. Please check your .env file.")

client = OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=HF_TOKEN,
)

# --- HELPER FUNCTIONS ---

def get_input_url(row: dict) -> str:
    return (row.get("image_url") or row.get("image url") or "").strip()

def normalize_spaces(text: str) -> str:
    return " ".join((text or "").strip().split())

def has_forbidden_words(text: str) -> bool:
    t = (text or "").lower()
    return any(word in t for word in FORBIDDEN_WORDS)

def parse_response(content: str) -> dict:
    line = normalize_spaces(content)
    skip_payload = {"prompt": "SKIP", "color": "", "style": "", "status": "SKIP"}

    if line.upper() == "SKIP":
        return skip_payload

    parts = [p.strip() for p in line.split("|")]
    if len(parts) != 4:
        return skip_payload

    prompt, color, style, status = parts

    prompt = normalize_spaces(prompt)
    color = normalize_spaces(color)
    style = normalize_spaces(style)
    status = normalize_spaces(status).upper()

    if status != "COMPLETED" or not prompt or not style:
        return skip_payload

    if has_forbidden_words(prompt) or has_forbidden_words(style):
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

def analyze_image(image_url: str) -> dict:
    completion = client.chat.completions.create(
        model="Qwen/Qwen3.6-27B:fastest", # <--- Moved the model here to the API call
        stream=False,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT_TEXT},
                    {"type": "image_url", "image_url": {"url": image_url}}
                ]
            }
        ],
    )
    content = completion.choices[0].message.content
    return parse_response(content)

def ensure_output():
    if not OUTPUT_CSV.exists():
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["prompt", "color", "style", "status"])
            writer.writeheader()

def count_existing_rows() -> int:
    if not OUTPUT_CSV.exists():
        return 0
    with open(OUTPUT_CSV, "r", newline="", encoding="utf-8") as f:
        return sum(1 for _ in csv.DictReader(f))

# --- MAIN EXECUTION ---

def main():
    ensure_output()
    already_processed = count_existing_rows()
    consecutive_hard_fails = 0

    print(f"Starting job. Found {already_processed} existing records. Resuming...")

    with open(INPUT_CSV, "r", newline="", encoding="utf-8") as f_in, \
         open(OUTPUT_CSV, "a", newline="", encoding="utf-8") as f_out:
        
        reader = csv.DictReader(f_in)
        writer = csv.DictWriter(f_out, fieldnames=["prompt", "color", "style", "status"])

        for idx, row in enumerate(reader):
            if idx < already_processed:
                continue

            image_url = get_input_url(row)

            if not image_url:
                writer.writerow({"prompt": "SKIP", "color": "", "style": "", "status": "SKIP"})
                f_out.flush() 
                continue

            success = False

            for attempt in range(1, MAX_RETRIES_PER_IMAGE + 1):
                try:
                    result = analyze_image(image_url)
                    writer.writerow(result)
                    f_out.flush() 
                    
                    success = True
                    consecutive_hard_fails = 0
                    print(f"[OK] row={idx + 1} status={result['status']}")
                    break
                except Exception as e:
                    print(f"[Retry {attempt}/{MAX_RETRIES_PER_IMAGE}] row={idx + 1} -> {e}")
                    time.sleep(2 * attempt)

            if not success:
                writer.writerow({"prompt": "SKIP", "color": "", "style": "", "status": "ERROR_3X"})
                f_out.flush()
                consecutive_hard_fails += 1
                print(f"[FAIL] row={idx + 1} exhausted {MAX_RETRIES_PER_IMAGE} retries")

                if consecutive_hard_fails >= MAX_CONSECUTIVE_HARD_FAILS:
                    print(f"Hard stop triggered: {MAX_CONSECUTIVE_HARD_FAILS} consecutive images failed all retries.")
                    break

if __name__ == "__main__":
    main()