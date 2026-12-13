"""Fetch rendered text of classical works from zh.wikisource into <out>/<work>/<page>.txt (Han text only).

Usage: python3 -I scripts/common_words/fetch_corpus.py <out-dir>
Resumable: pages already on disk are skipped. Paced and backs off on HTTP 429/503.
"""
import json, re, sys, time, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser
from pathlib import Path

API = "https://zh.wikisource.org/w/api.php"
UA = {"User-Agent": "wenyan-reader-research/0.1"}
OUT = Path(sys.argv[1])
WORKS = {
    "論語": None, "孟子": None, "莊子": None, "韓非子": None,
    "春秋左氏傳": None,
    "史記": [f"史記/卷{n:03d}" for n in list(range(1, 13)) + list(range(61, 81))],
}

def get(params):
    url = API + "?" + urllib.parse.urlencode(params | {"format": "json", "maxlag": 5})
    for attempt in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                time.sleep(1.5)
                return json.load(r)
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 503): raise
            time.sleep(int(exc.headers.get("Retry-After") or 0) or 10 * (attempt + 1))
    raise RuntimeError("rate limited: " + url)

class Text(HTMLParser):
    SKIP = {"sup", "style", "script"}
    def __init__(self):
        super().__init__(); self.depth = 0; self.out = []
    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class") or ""
        if tag in self.SKIP or "mw-editsection" in cls or "reference" in cls or "noprint" in cls or self.depth:
            self.depth += 1
    def handle_endtag(self, tag):
        if self.depth: self.depth -= 1
    def handle_data(self, data):
        if not self.depth: self.out.append(data)

def pages(work):
    titles, cont = [], {}
    while True:
        d = get({"action": "query", "list": "allpages", "apprefix": work + "/", "aplimit": 500} | cont)
        titles += [p["title"] for p in d["query"]["allpages"]]
        if "continue" not in d: return [t for t in titles if "全覽" not in t]
        cont = d["continue"]

for work, explicit in WORKS.items():
    for title in explicit or pages(work):
        path = OUT / work / (title.replace("/", "_") + ".txt")
        if path.exists(): continue
        try:
            html = get({"action": "parse", "page": title, "prop": "text", "redirects": 1})["parse"]["text"]["*"]
        except Exception as exc:
            print("skip", title, exc); continue
        p = Text(); p.feed(html)
        han = "".join(re.findall(r"[㐀-鿿]", "".join(p.out)))
        path.parent.mkdir(parents=True, exist_ok=True); tmp = path.with_suffix(".tmp"); tmp.write_text(han, encoding="utf-8"); tmp.rename(path)
    print(work, len(list((OUT / work).glob("*.txt"))), "pages", flush=True)
