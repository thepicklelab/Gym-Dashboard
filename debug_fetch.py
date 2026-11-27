"""
Standalone diagnostic. Does not touch your other files or main_data.csv.
Fetches the gym page a few ways, prints what came back, and saves each raw page
as debug_<label>.html so you can open it in the repo.
"""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup as bs

KEY = "355de24d-d0e4-4262-ae97-bc0c78b92839"
NEW = f"https://www.connect2mycloud.com/Widgets/Data/locationCount?type=circle&key={KEY}"
OLD = f"https://connect2concepts.com/connect2/?type=circle&key={KEY}&loc_status=false"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
    "Connection": "keep-alive",
}

TESTS = [
    ("new_with_headers", NEW, HEADERS),
    ("new_plain", NEW, None),
    ("old_with_headers", OLD, HEADERS),
]

print("Today in Eastern time:", datetime.now(ZoneInfo("America/New_York")).strftime("%m/%d/%Y %I:%M %p"))

for label, url, headers in TESTS:
    print("\n" + "=" * 70)
    print("TEST:", label)
    print("URL:", url)
    try:
        r = requests.get(url, headers=headers, timeout=15)
    except requests.RequestException as e:
        print("REQUEST FAILED:", e)
        continue

    print("Status:", r.status_code)
    print("Final URL:", r.url)
    print("Content-Type:", r.headers.get("Content-Type"))
    print("Length:", len(r.text))

    with open(f"debug_{label}.html", "w", encoding="utf-8") as f:
        f.write(r.text)

    soup = bs(r.text, "html.parser")
    blocks = soup.find_all("div", {"style": "text-align:center;"})
    print("Gym blocks found (div style=text-align:center;):", len(blocks))
    for b in blocks[:8]:
        print("  ", str(b)[:220])

    print("Updated times found:", re.findall(r"Updated:\s*([0-9/]+\s+[0-9:]+\s*[AP]M)", r.text)[:8])

    if not blocks:
        print("No blocks. Visible text from the page:")
        print(soup.get_text(" ", strip=True)[:800])
        print("First 600 characters of raw HTML:")
        print(r.text[:600])
