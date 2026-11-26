import json

def write_json_report(page_data, filename="report.json"):
#    page_list = page_data.values()
    sorted_page_list = sorted(page_data.values(), key=lambda p: p["url"])
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(sorted_page_list, f, indent=2)
    return
