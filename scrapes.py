import os
import json
import csv

input_dir = r"V:\gemilize\SCRAPABLE"
output_dir = r"V:\gemilize\IMAGE_URLS_SCRAP"
output_file = os.path.join(output_dir, "extracted_urls.csv")

# Ensure output directory exists
os.makedirs(output_dir, exist_ok=True)

with open(output_file, 'w', newline='', encoding='utf-8') as out_f:
    writer = csv.writer(out_f)
    writer.writerow(["image_url"])
    
    count = 0
    for filename in os.listdir(input_dir):
        if filename.endswith(".json"):
            filepath = os.path.join(input_dir, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as in_f:
                    data = json.load(in_f)
            except Exception as e:
                print(f"Skipping {filename} - Error reading JSON: {e}")
                continue
                
            # Deep search function to find hidden image URLs anywhere in the JSON
            def extract_urls(node):
                found = []
                if isinstance(node, dict):
                    for key, val in node.items():
                        if isinstance(val, str) and val.startswith("http"):
                            key_lower = key.lower()
                            val_lower = val.lower()
                            # Grab it if the key says it's an image, or the URL has image indicators
                            if any(k in key_lower for k in ['image', 'img', 'src', 'pic', 'thumb']):
                                found.append(val)
                            elif any(ext in val_lower for ext in ['.jpg', '.jpeg', '.png', '.webp', 'cdn', 'media']):
                                found.append(val)
                            # Fallback if the key is literally just "url" but isn't a basic webpage link
                            elif key == "url" and not val.endswith(".com") and not val.endswith(".com/"):
                                found.append(val)
                        else:
                            found.extend(extract_urls(val))
                elif isinstance(node, list):
                    for item in node:
                        found.extend(extract_urls(item))
                return found
            
            # Extract and remove duplicates from this file
            urls = set(extract_urls(data))
            for u in urls:
                writer.writerow([u])
                count += 1

print(f"\nDONE. Successfully extracted {count} image URLs.")
print(f"File saved to: {output_file}")