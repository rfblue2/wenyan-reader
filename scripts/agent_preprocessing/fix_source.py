"""Correct misprints in one chapter of a source before it is annotated.

uv run python scripts/agent_preprocessing/fix_source.py [--dry-run] SLUG CHAPTER OLD=NEW[*COUNT] ...

Each OLD must occur exactly COUNT times (default 1) in the chapter; include neighbors to make it unique.
Edits source.txt, re-ingests it, and shifts the offsets and hashes of the chapter and paragraph proposals.
Refuses if an affected paragraph already has a draft: see "Correcting the source after annotation" in the
orchestrating-agent-preprocessing skill. Afterwards log each fix in the document's corrections.md.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def digest(text):
    return "sha256:" + hashlib.sha256(text.encode()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def parse(pairs, text):
    """Return [(old, new)], checking each count against the text as already corrected."""
    fixes = []
    for pair in pairs:
        pair, _, count = pair.partition("*")
        old, new = pair.split("=")
        found = apply(text, fixes).count(old)
        if "\n" in old + new or found != int(count or 1):
            sys.exit(f"{pair}: found {found} times")
        fixes.append((old, new))
    return fixes


def apply(text, fixes):
    for old, new in fixes:
        text = text.replace(old, new)
    return text


def main(slug, number, *pairs, dry_run=False):
    registry = yaml.safe_load((ROOT / "sources/registry.yaml").read_text())["documents"]
    document = ROOT / "preprocess/documents" / next(d["documentId"] for d in registry if d["slug"] == slug)
    source = ROOT / "sources/documents" / slug / "source.txt"
    text = source.read_text()
    assert text == (document / "normalized-text.txt").read_text(), "ingest the source first"

    chapters_path = document / "structure/chapter-proposal.json"
    chapters = load(chapters_path)
    meta = load(document / "normalized-document.json")
    assert chapters["inputHash"] == digest(meta["normalizedHash"]), "stale chapter proposal"
    chapter = chapters["chapters"][int(number) - 1]
    before = text[chapter["start"] : chapter["end"]]
    fixes = parse(pairs, before)
    after = apply(before, fixes)

    paragraphs_path = document / "structure/chapters" / chapter["id"] / "paragraph-proposal.json"
    paragraphs = load(paragraphs_path)
    assert paragraphs["inputHash"] == paragraphs["chapterTextHash"] == digest(before)
    for i, p in enumerate(paragraphs["paragraphs"], 1):
        old = before[p["start"] : p["end"]]
        start, end = (len(apply(before[: p[k]], fixes)) for k in ("start", "end"))
        assert after[start:end] == apply(old, fixes), f"a fix crosses the edge of paragraph {i}"
        if (start, end, apply(old, fixes)) != (p["start"], p["end"], old):
            if (document / "jobs/paragraphs" / p["id"] / "draft.json").exists():
                sys.exit(f"paragraph {i} is already annotated")
            if apply(old, fixes) != old:
                print("changes paragraph", i)
        p["start"], p["end"] = start, end

    shift = len(after) - len(before)
    new = text[: chapter["start"]] + after + text[chapter["end"] :]
    chapter["end"] += shift
    for later in chapters["chapters"][int(number) :]:
        later["start"] += shift
        later["end"] += shift
    assert chapters["chapters"][-1]["end"] == len(new)
    if dry_run:
        return
    source.write_text(new)
    ingest = ["uv", "run", "wenyan", "preprocess", "ingest-document", str(source.parent), "--force"]
    subprocess.run(ingest, cwd=ROOT, check=True)
    meta = load(document / "normalized-document.json")
    chapters["sourceHash"] = meta["sourceHash"]
    chapters["inputHash"] = digest(meta["normalizedHash"])
    save(chapters_path, chapters)
    paragraphs["inputHash"] = paragraphs["chapterTextHash"] = digest(after)
    save(paragraphs_path, paragraphs)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    if len(args) < 3:
        sys.exit(__doc__)
    main(*args, dry_run="--dry-run" in sys.argv)
