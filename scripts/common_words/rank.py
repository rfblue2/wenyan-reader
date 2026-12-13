"""Rank characters across a corpus for the common word list and locate the drop-off.

Usage: python3 -I scripts/common_words/rank.py <corpus-dir> <cap> <min-works>
Each work counts equally (share of its own characters); a character must exceed 0.1% of the text in at least
<min-works> works to count as generic. The drop-off is the knee of the cumulative-coverage curve (kneedle).
Writes ranked.json next to the corpus directory.
"""
import json, math, sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1]); cap = int(sys.argv[2]); min_works = int(sys.argv[3])
VARIANTS = {"爲": "為", "无": "無"}
per_work = {}
for work in sorted(p for p in root.iterdir() if p.is_dir()):
    text = "".join(f.read_text(encoding="utf-8") for f in work.glob("*.txt"))
    per_work[work.name] = Counter(VARIANTS.get(ch, ch) for ch in text)
share, spread = Counter(), Counter()
for c in per_work.values():
    total = sum(c.values())
    for ch, n in c.items():
        share[ch] += n / total / len(per_work)
        if n / total > 0.001: spread[ch] += 1
ranked = [(ch, s) for ch, s in share.most_common(400) if spread[ch] >= min_works][:cap]
cum, pts = 0.0, []
for i, (_, s) in enumerate(ranked, 1):
    cum += s; pts.append((i, cum))
# kneedle on the coverage curve: max distance above the chord from first to last point
(x0, y0), (x1, y1) = pts[0], pts[-1]
dist = [((y - y0) * (x1 - x0) - (x - x0) * (y1 - y0)) / math.hypot(x1 - x0, y1 - y0) for x, y in pts]
knee = max(range(len(pts)), key=dist.__getitem__) + 1
drops = sorted(((ranked[i][1] / ranked[i + 1][1], i + 1) for i in range(len(ranked) - 1)), reverse=True)[:6]
print("knee at", knee, "coverage %.1f%%" % (pts[knee - 1][1] * 100), "| cap", cap, "coverage %.1f%%" % (pts[-1][1] * 100))
print("largest step drops (ratio, after rank):", [(round(r, 2), k) for r, k in drops])
print("".join(ch for ch, _ in ranked))
json.dump([{"rank": i, "char": ch, "share": round(s * 100, 3)} for i, (ch, s) in enumerate(ranked, 1)],
          open(root.parent / "ranked.json", "w"), ensure_ascii=False)
