"""Compare one chapter of a source with other editions: Han characters only, all folded to simplified.

uv run --with opencc-python-reimplemented python scripts/agent_preprocessing/diff_editions.py \\
    SLUG CHAPTER EDITION [EDITION ...]

An EDITION is a text file (UTF-8 or GB18030; wiki markup is stripped) holding either that one chapter or
the whole book with 第…回 headings on their own lines. Each line: paragraph, context [ours|theirs] context.
"""

import difflib
import re
import sys
from pathlib import Path

from opencc import OpenCC

ROOT = Path(__file__).resolve().parents[2]
HEADING = re.compile(r"(?m)^\s*第[一二三四五六七八九十百零○〇]+回")
simplify = OpenCC("t2s").convert
# Glyph pairs that opencc leaves apart and that are never misprints.
VARIANTS = str.maketrans("於裏併姪拏衆歎", "于里并侄拿众叹")


def han(text):
    return "".join(c for c in simplify(text).translate(VARIANTS) if "\u3400" <= c <= "\u9fff")


def read(path):
    data = Path(path).read_bytes()
    try:
        return data.decode()
    except UnicodeDecodeError:
        return data.decode("gb18030", errors="ignore")


def strip_markup(text):
    text = re.sub(r"\{\{Novel.*?\}\}|<!--.*?-->|<ref.*?</ref>|<[^>]+>", "", text, flags=re.S)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]|-\{(.*?)\}-", lambda m: m[1] or m[2] or "", text)
    for _ in range(3):
        text = re.sub(r"\{\{(?:[^{}|]*\|)?([^{}]*)\}\}", r"\1", text)
    return text


def chapter(text, number):
    starts = [m.start() for m in HEADING.finditer(text)]
    if len(starts) < 2:
        return text
    return text[starts[number - 1] : [*starts, len(text)][number]]


def main(slug, number, *editions):
    ours, owner = "", []
    source = chapter(read(ROOT / "sources/documents" / slug / "source.txt"), int(number))
    for i, line in enumerate(filter(None, source.split("\n")), 1):
        ours += han(line)
        owner += [i] * (len(ours) - len(owner))
    for edition in editions:
        print("##", edition)
        theirs = han(chapter(strip_markup(read(edition)), int(number)))
        match = difflib.SequenceMatcher(None, ours, theirs, autojunk=False)
        for op, i, j, k, m in match.get_opcodes():
            if op != "equal":
                where = owner[min(i, len(owner) - 1)]
                print(f"p{where}", f"{ours[max(0, i - 5) : i]}[{ours[i:j]}|{theirs[k:m]}]{ours[j : j + 5]}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
