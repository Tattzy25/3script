import os
import json
import time
from pathlib import Path

from dotenv import load_dotenv
import replicate

load_dotenv()


# --- SCRIPT CONFIGURATION ---
INPUT_JSON = Path(r"V:\gemilize\SCRAPABLE\image_generation.json")
OUTPUT_JSON = Path(r"V:\gemilize\SCRAPABLE\shopify_products.json")

MAX_RETRIES_PER_IMAGE = 3
MAX_CONSECUTIVE_HARD_FAILS = 3

SEO_TITLE_SUFFIX = " | Tattoo Design | TaTTTy"

SYSTEM_PROMPT = (
    "You analyze a finished tattoo artwork image and generate Shopify product listing content for it, "
    "sold as a digital tattoo design download. This copy needs to be high-converting: energetic, enthusiastic, "
    "visually exciting, written to make someone want this design the instant they read it. Never use the word "
    "\"sell\" or \"selling\" anywhere. You may and should use the words tattoo, ink, and placement freely where natural. "
    "Reply with a single JSON object only, no markdown, no code fences, no explanation, containing exactly these keys: "
    "\"title\" (a short brandable 2 to 4 word product name, not a literal description), "
    "\"description\" (exactly 3 short punchy sentences designed for instant attraction, energetic and exciting, "
    "describing the design concept and why it works as a tattoo, ending with a short one-line call to action, "
    "no lists, no bolded sub-headers, plain text no HTML tags), "
    "\"tags\" (a comma-separated string of at least 10 descriptive keywords), "
    "\"visible_tag_1\", \"visible_tag_2\", \"visible_tag_3\" (three short, distinct, punchy one-to-two-word tags "
    "meant to display prominently near the title, must not repeat each other or be generic filler), "
    "\"image_alt_text\" (a short literal one-sentence description of the image), "
    "\"seo_title_base\" (under 35 characters, a punchy attention-grabbing subject phrase, not generic, do not include "
    "any brand name or category suffix), "
    "\"seo_description\" (a rich, keyword-dense SEO description under 160 characters that clearly mentions this is a "
    "tattoo design, references its style and color, and is written to read well to both humans and search/AI agents, "
    "not a vague generic sentence), "
    "\"placement\" (a comma-separated string of up to 3 body placements this design would suit best, e.g. forearm, calf, upper arm), "
    "\"pain_level\" (an integer from 1 to 10 rating your best-estimate tattoo pain level for this design and its typical "
    "placement, 10 being the most painful), "
    "\"suitable_for\" (exactly one of: \"Him\", \"Her\", \"Him & Her\"), "
    "\"nsfw\" (boolean true or false — true only if the image shows genuinely visible human anatomy such as breasts, "
    "buttocks, or genitals, or graphic content such as beheadings; false for skulls, occult, horror, or edgy themes "
    "with nothing actually exposed)."
)

PROMPT_TEXT = "Analyze this finished tattoo artwork image and generate the Shopify product listing JSON."


# --- API SETUP ---
REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN")
if not REPLICATE_API_TOKEN:
    raise ValueError("REPLICATE_API_TOKEN environment variable is not set. Please check your .env file.")

os.environ["REPLICATE_API_TOKEN"] = REPLICATE_API_TOKEN


# --- HELPER FUNCTIONS ---

def slugify(value: str) -> str:
    return "-".join((value or "").strip().lower().split())


def load_completed_records() -> list:
    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("script2 output must be a top-level JSON array.")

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


def analyze_generated_image(image_url: str) -> dict:
    output = replicate.run(
        "anthropic/claude-opus-4.7",
        input={
            "image": image_url,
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

    content = content.strip()
    if content.startswith("```"):
        content = content.strip("`")
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()

    data = json.loads(content)

    required_keys = [
        "title", "description", "tags", "visible_tag_1", "visible_tag_2",
        "visible_tag_3", "image_alt_text", "seo_title_base", "seo_description",
        "placement", "pain_level", "suitable_for", "nsfw"
    ]
    missing = [k for k in required_keys if k not in data]
    if missing:
        raise ValueError(f"Model response missing keys: {missing}")

    return data


def normalize_color(color: str) -> str:
    return "Black & White" if "black" in (color or "").lower() else "Color"


def build_row(record: dict, content: dict) -> dict:
    image_url = record["image_url"]
    style = record.get("style", "")
    color = record.get("color", "")
    prompt = record.get("prompt", "")
    title = content["title"]
    seo_title = content["seo_title_base"].strip() + SEO_TITLE_SUFFIX

    tags = content["tags"]
    if content.get("nsfw"):
        tags = tags + ", 21"

    return {
        "Handle": slugify(title),
        "Title": title,
        "Description": content["description"],
        "Tags": tags,
        "Visible Tag 1": content["visible_tag_1"],
        "Visible Tag 2": content["visible_tag_2"],
        "Visible Tag 3": content["visible_tag_3"],
        "Image Src": image_url,
        "Image Alt Text": content["image_alt_text"],
        "SEO Title": seo_title,
        "SEO Description": content["seo_description"],
        "Type": f"Members Only, {style}",
        "Artwork Type": style,
        "Color": normalize_color(color),
        "Members Only Download Images": image_url,
        "Prompt": prompt,
        "Placement": content["placement"],
        "Pain Level": content["pain_level"],
        "Suitable For": content["suitable_for"],
        "Tattoo Styles": style,
        "pipeline_status": "COMPLETED",
    }


# --- MAIN EXECUTION ---

def main():
    records = load_completed_records()
    rows = load_existing_rows()
    already_done_urls = {r["Image Src"] for r in rows if isinstance(r, dict) and "Image Src" in r}
    consecutive_hard_fails = 0

    print(f"Starting job. {len(records)} completed generations from script 2. {len(already_done_urls)} already listed. Resuming...")

    for idx, record in enumerate(records):
        image_url = record.get("image_url", "")

        if image_url in already_done_urls:
            continue

        success = False

        for attempt in range(1, MAX_RETRIES_PER_IMAGE + 1):
            try:
                content = analyze_generated_image(image_url)
                row = build_row(record, content)
                rows.append(row)
                save_rows(rows)

                success = True
                consecutive_hard_fails = 0
                print(f"[OK] row={idx + 1} title={row['Title']!r}")
                break
            except Exception as e:
                print(f"[Retry {attempt}/{MAX_RETRIES_PER_IMAGE}] row={idx + 1} -> {e}")
                time.sleep(2 * attempt)

        if not success:
            rows.append({
                "Handle": "",
                "Title": "",
                "Description": "",
                "Image Src": image_url,
                "pipeline_status": "ERROR_3X",
            })
            save_rows(rows)

            consecutive_hard_fails += 1
            print(f"[FAIL] row={idx + 1} exhausted {MAX_RETRIES_PER_IMAGE} retries")

            if consecutive_hard_fails >= MAX_CONSECUTIVE_HARD_FAILS:
                print(f"Hard stop triggered: {MAX_CONSECUTIVE_HARD_FAILS} consecutive images failed all retries.")
                break


if __name__ == "__main__":
    main()
