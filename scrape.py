import os
import json
import csv

input_dir = r"V:\gemilize\SCRAPABLE"
output_dir = r"V:\gemilize\IMAGE_URLS_SCRAP"
output_file = os.path.join(output_dir, "extracted_urls.csv")

with open(output_file, 'w', newline='', encoding='utf-8') as out_f:
    writer = csv.writer(out_f)
    writer.writerow(["image_url"])

    for filename in os.listdir(input_dir):
        if filename.endswith(".json"):
            with open(os.path.join(input_dir, filename), 'r', encoding='utf-8') as in_f:
                data = json.load(in_f)
                
                for item in data:
                    # Grabs either 'image_url' or 'url' depending on how the JSON is keyed
                    target_url = item.get("image_url") or item.get("url")
                    
                    if target_url:
                        writer.writerow([target_url])

print("DONE. URLs extracted and dumped to: " + output_file)