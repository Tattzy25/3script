import os
import io
import json
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv
import requests
import replicate

load_dotenv()

INPUT_JSON = Path(r"V:\gemilize\SCRAPABLE\image_analysis.json")
OUTPUT_JSON = Path(r"V:\gemilize\SCRAPABLE\image_generation.json")

FLOW_ENDPOINT = "https://flow.tattty.com"
REPLICATE_MODEL = "tattzy25/tattty_4_all:4e8f6c1dc77db77dabaf98318cde3679375a399b434ae2db0e698804ac84919c"
TRIGGER_PREFIX = "A TA-TTT-OO-ME style "

MAX_RETRIES_PER_IMAGE = 3
MAX_CONSECUTIVE_HARD_FAILS = 3

REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN")
if not REPLICATE_API_TOKEN:
    raise ValueError("REPLICATE_API_TOKEN environment variable is not set. Please check your .env file.")

os.environ["REPLICATE_API_TOKEN"] = REPLICATE_API_TOKEN


def slugify(value: str) -> str:
    return "-".join((value or "").strip().lower().split())


def load_completed_records() -> list:
    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("script1 output must be a top-level JSON array.")

    return [r for r in data if isinstance(r, dict) and r.get("status") == "COMPLETED"]


def load_existing_rows() -> list:
    if not OUTPUT_JSON.exists():
        return []

    with open(OUTPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("Existing JSON file must contain a top-level array.")

    return data


def save_rows(rows: list):
    tmp_path = OUTPUT_JSON.with_suffix(".json.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, OUTPUT_JSON)


def generate_images(prompt: str) -> list:
    output = replicate.run(
        REPLICATE_MODEL,
        input={
            "model": "dev",
            "prompt": TRIGGER_PREFIX + prompt,
            "go_fast": False,
            "lora_scale": 1,
            "megapixels": "1",
            "num_outputs": 4,
            "aspect_ratio": "1:1",
            "output_format": "png",
            "guidance_scale": 3,
            "output_quality": 80,
            "prompt_strength": 0.8,
            "disable_safety_checker": True,
            "extra_lora_scale": 1,
            "num_inference_steps": 28,
        },
    )
    return list(output)


def uniquify(item) -> str:
    data = item.read()
    filename = f"{uuid.uuid4().hex}.png"
    uploaded = replicate.files.create(io.BytesIO(data), filename=filename, content_type="image/png")
    return uploaded.urls["get"]


def make_permanent(temp_url: str, style: str, color: str) -> str:
    resp = requests.post(
        FLOW_ENDPOINT,
        json={
            "url": temp_url,
            "style": slugify(style),
            "color": slugify(color),
            "return_image": False,
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.text.strip()


def main():
    records = load_completed_records()
    rows = load_existing_rows()
    already_done_prompts = {r.get("prompt") for r in rows if isinstance(r, dict)}
    consecutive_hard_fails = 0

    print(f"Starting job. {len(records)} completed prompts from script 1. {len(already_done_prompts)} already generated. Resuming...")

    for idx, record in enumerate(records):
        prompt = record.get("prompt", "")
        style = record.get("style", "")
        color = record.get("color", "")

        if prompt in already_done_prompts:
            continue

        success = False

        for attempt in range(1, MAX_RETRIES_PER_IMAGE + 1):
            try:
                items = generate_images(prompt)
                unique_urls = [uniquify(item) for item in items]
                permanent_urls = [make_permanent(u, style, color) for u in unique_urls]

                for permanent_url in permanent_urls:
                    rows.append({
                        "image_url": permanent_url,
                        "prompt": prompt,
                        "style": style,
                        "color": color,
                        "status": "COMPLETED",
                    })
                save_rows(rows)

                success = True
                consecutive_hard_fails = 0
                print(f"[OK] row={idx + 1} generated={len(permanent_urls)} status=COMPLETED")
                break
            except Exception as e:
                print(f"[Retry {attempt}/{MAX_RETRIES_PER_IMAGE}] row={idx + 1} -> {e}")
                time.sleep(2 * attempt)

        if not success:
            rows.append({
                "image_url": "",
                "prompt": prompt,
                "style": style,
                "color": color,
                "status": "ERROR_3X",
            })
            save_rows(rows)

            consecutive_hard_fails += 1
            print(f"[FAIL] row={idx + 1} exhausted {MAX_RETRIES_PER_IMAGE} retries")

            if consecutive_hard_fails >= MAX_CONSECUTIVE_HARD_FAILS:
                print(f"Hard stop triggered: {MAX_CONSECUTIVE_HARD_FAILS} consecutive images failed all retries.")
                break


if __name__ == "__main__":
    main()
