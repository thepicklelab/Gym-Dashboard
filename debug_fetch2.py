"""
Second diagnostic. The gym page loads its numbers with JavaScript, so this script
looks inside the page's code for the address the numbers come from, then tries
those addresses and prints what each one returns. Touches none of your other files.
"""
import re
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup as bs

KEY = "355de24d-d0e4-4262-ae97-bc0c78b92839"
PAGE = f"https://www.connect2mycloud.com/Widgets/Data/locationCount?type=circle&key={KEY}"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}
HINT = re.compile(r"(ajax|getJSON|\$\.get|\$\.post|fetch\(|url\s*:|/Widgets/|Data/|/api/|Count)", re.I)

r = requests.get(PAGE, headers=HEADERS, timeout=15)
print("Page status:", r.status_code, "| length:", len(r.text))
soup = bs(r.text, "html.parser")

srcs = [s["src"] for s in soup.find_all("script") if s.get("src")]
print("\nScript files on the page:")
for s in srcs:
    print("  ", s)

inline = [s.get_text() for s in soup.find_all("script") if not s.get("src") and s.get_text().strip()]
dump = "\n\n----- next inline script -----\n".join(inline)
with open("debug_inline_scripts.txt", "w", encoding="utf-8") as f:
    f.write(dump)
print(f"\n{len(inline)} inline script(s). First 5000 characters:\n")
print(dump[:5000])

all_text = dump
host = urlparse(PAGE).netloc
for s in srcs:
    full = urljoin(PAGE, s)
    if urlparse(full).netloc != host:
        continue
    try:
        js = requests.get(full, headers=HEADERS, timeout=15).text
    except requests.RequestException as e:
        print("\nCould not fetch", full, e)
        continue
    all_text += "\n" + js
    lines = [ln.strip()[:220] for ln in js.splitlines() if HINT.search(ln)]
    print(f"\n--- {full}: {len(js)} chars, {len(lines)} interesting lines (showing up to 30)")
    for ln in lines[:30]:
        print("  ", ln)

pat = re.compile(r"""["'](/[A-Za-z0-9_./-]*(?:Widgets|Data|api|Count)[A-Za-z0-9_./-]*(?:\?[^"'\s]*)?)["']""", re.I)
cands = []
for m in pat.findall(all_text):
    if m.lower().endswith((".css", ".js", ".png", ".jpg", ".gif")) or m in cands:
        continue
    cands.append(m)
print("\nCandidate addresses found in the code:", cands[:12])

for i, path in enumerate(cands[:12]):
    url = urljoin(PAGE, path)
    if "?" not in path:
        url += f"?type=circle&key={KEY}"
    print("\n" + "=" * 70)
    print("TRY:", url)
    try:
        x = requests.get(url, headers=HEADERS, timeout=15)
    except requests.RequestException as e:
        print("FAILED:", e)
        continue
    print("Status:", x.status_code, "| Content-Type:", x.headers.get("Content-Type"), "| length:", len(x.text))
    print(x.text[:500])
    with open(f"debug2_candidate{i}.txt", "w", encoding="utf-8") as f:
        f.write(x.text)
