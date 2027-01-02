"""Helpers for preprocessing one paragraph with the `agent` provider (no API calls).

Run from anywhere with `uv run python scripts/agent_preprocessing/paragraph.py <command> ...`:

  next   SLUG CH P                      run the paragraph, print rc and the requests it waits on
  words  SLUG CH P                      tokens per segment; [new] words and the segments they wait on
  show   SLUG CH P                      drafted new glosses, grammar and context notes, parked glosses
  answer SLUG CH P SEG TEMPLATE         print the stored answer (edit a copy, then `redo`)
  redo   SLUG CH P SEG TEMPLATE FILE    replace an answer after a rejection and list the new review
  unpark SLUG CH P [SEG ...]            use parked glosses (all, or the given segments), then `next`
  find   SLUG TEXT                      earlier splits, glosses and notes containing TEXT, in book order
                                        ("" prints every note)
  ship   SLUG MESSAGE                   package, validate, commit this document's artifacts, push

SEG is the segment's ordinal. TEMPLATE is segment-tokenization, segment-gloss or segment-grammar.
Procedure: .opencode/skills/orchestrating-agent-preprocessing/paragraph-loop.md
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
REQUESTS = ROOT / ".wenyan/agent-requests"
PARKED = ROOT / ".wenyan/parked"
COMMANDS = {
    "segment-tokenization": "tokenize-segment",
    "segment-gloss": "gloss-segment",
    "segment-grammar": "annotate-segment-grammar",
}


def load(path):
    return json.loads(Path(path).read_text())


def wenyan(*args):
    env = os.environ | {"WENYAN_MODEL_PROVIDER": "agent"}  # never call a model API
    cmd = ["uv", "run", "wenyan", "preprocess", *args]
    done = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


class Paragraph:
    def __init__(self, slug, ch, p):
        self.at = (slug, "--chapter", ch, "--paragraph", p)
        self.slug = slug
        self.parked = f"{slug}_c{ch}p{p}s"
        rc, out = wenyan("status", *self.at, "--json")
        if rc:
            sys.exit(out)
        status = json.loads(out[out.index("{") :])
        self.document = ROOT / "preprocess/documents" / status["documentId"]
        self.segments = {s["ordinal"]: s["segmentId"] for s in status.get("segments") or []}

    def folder(self, n):
        return self.document / "jobs/segments" / self.segments[n]

    def waiting(self):
        """Run the paragraph; return (rc, [(template, segment id, request path)], other messages)."""
        rc, out = wenyan("run", *self.at)
        requests, other = [], []
        for line in out.splitlines():
            path = Path(line.rpartition(": ")[2].strip())
            if path.name.endswith(".request.json") and path.exists():
                request = load(path)
                requests.append((request["template"], request["segmentId"], path))
            elif re.match(r"[0-9a-f]{8}-", line) or (rc not in (0, 3) and line.strip()):
                other.append(line)
        return rc, requests, other

    def next(self):
        rc, requests, other = self.waiting()
        ordinal = {s: n for n, s in self.segments.items()}
        print(f"rc={rc}")
        for template, segment, path in requests:
            print(ordinal.get(segment, "-"), template, str(segment)[:8], path.relative_to(ROOT))
        print("\n".join(other))

    def words(self):
        known = {g["surface"] for g in load(self.document / "indexes/glossary-draft.json")["glosses"]}
        known |= {w["surface"] for w in load(ROOT / "content/common-words.json")["words"]}
        seen = {}
        for n in self.segments:
            tokens = [t["surface"] for t in load(self.folder(n) / "tokenization.json")["tokens"]]
            review = self.folder(n) / "gloss-review.json"
            done = review.exists() and load(review)["status"] == "approved"
            shown = "/".join(t if t in known else f"[{t}]" for t in tokens)
            waits = {t: seen[t] for t in tokens if t in seen and t not in known}
            print(n, self.segments[n][:8], "done" if done else "TODO", shown, waits or "")
            if not done:
                for t in tokens:
                    seen.setdefault(t, n)

    def show(self):
        for n, segment in self.segments.items():
            text = load(self.folder(n) / "input.json")["segmentText"].strip()
            print(f"== {n} {segment[:8]} {text}")
            tokens = load(self.folder(n) / "tokenization.json")["tokens"]
            surface = {t["id"]: t["surface"] for t in tokens}
            parked = PARKED / f"{self.parked}{n}.json"
            glosses = self.folder(n) / "glosses.json"
            if glosses.exists():
                for g in load(glosses)["newGlosses"]:
                    print("  GLOSS", g["surface"], g["pinyin"], "|", g["gloss"])
            elif parked.exists():
                for d in load(parked)["decisions"]:
                    if d.get("newGloss"):
                        print("  PARKED", *d["newGloss"].values())
            for name, key in (("grammar", "grammarNotes"), ("context", "contextNotes")):
                path = self.folder(n) / f"{name}-notes.json"
                for note in load(path)[key] if path.exists() else []:
                    anchors = "/".join(surface[a] for a in note["anchorTokenIds"])
                    print(f"  {name.upper()} {note.get('constructions') or ''} {anchors}:", note["body"])
                    for s in note.get("sources", []):
                        print("    -", s["label"], "|", s["excerpt"], "|", s["url"])

    def answer(self, n, template):
        """Newest stored answer for one segment and template."""
        found = []
        for path in REQUESTS.glob("*.request.json"):
            response = path.with_name(path.name.replace(".request.", ".response."))
            request = load(path) if response.exists() else {}
            if (request.get("segmentId"), request.get("template")) == (self.segments[n], template):
                found.append((response.stat().st_mtime, response))
        if not found:
            sys.exit("no stored answer")
        return max(found)[1]

    def redo(self, n, template, file):
        text = Path(file).read_text()
        json.loads(text)
        draft = (COMMANDS[template], self.slug, "--segment", self.segments[n], "--force")
        wenyan("agent-requests", "--forget", self.segments[n], "--template", template)
        found = re.search(r"/\S+\.request\.json", wenyan(*draft)[1])
        if not found:
            sys.exit("no request issued")
        response = Path(found[0].replace(".request.", ".response."))
        response.write_text(text)
        # `run` skips a forced redraft, so the draft command itself has to promote the answer.
        rc, out = wenyan(*draft)
        if rc:
            sys.exit(f"answer refused; see previousError in the new request\n{out}")
        self.next()

    def unpark(self, only):
        _, requests, _ = self.waiting()
        wanted = {s: path for template, s, path in requests if template == "segment-gloss"}
        for n in only or self.segments:
            parked = PARKED / f"{self.parked}{n}.json"
            if parked.exists() and self.segments[n] in wanted:
                request = wanted[self.segments[n]]
                response = request.with_name(request.name.replace(".request.", ".response."))
                response.write_text(parked.read_text())
                parked.unlink()
                print("unparked", n)
        self.next()


def document_folder(slug):
    registry = yaml.safe_load((ROOT / "sources/registry.yaml").read_text())["documents"]
    document = next(d["documentId"] for d in registry if d["slug"] == slug)
    return ROOT / "preprocess/documents" / document


def find(slug, text):
    folder = document_folder(slug)
    glosses = {g["id"]: g for g in load(folder / "indexes/glossary-draft.json")["glosses"]}
    for word in load(ROOT / "content/common-words.json")["words"]:
        glosses |= {g["id"]: g for g in word["senses"]}
    for c, chapter in enumerate(load(folder / "structure/chapter-proposal.json")["chapters"], 1):
        proposal = folder / "structure/chapters" / chapter["id"] / "paragraph-proposal.json"
        if not proposal.exists():
            continue
        for p, paragraph in enumerate(load(proposal)["paragraphs"], 1):
            draft = folder / "jobs/paragraphs" / paragraph["id"] / "draft.json"
            for n, segment in enumerate(load(draft)["segments"] if draft.exists() else [], 1):
                job = folder / "jobs/segments" / segment["id"]
                where = f"{c}.{p}.{n}"
                path = job / "tokenization.json"
                tokens = {t["id"]: t["surface"] for t in load(path)["tokens"]} if path.exists() else {}
                if text and text in "".join(tokens.values()):
                    print(where, "/".join(tokens.values()))
                    path = job / "glosses.json"
                    for d in load(path)["glossDecisions"] if path.exists() else []:
                        gloss = glosses.get(d["glossId"])
                        if gloss and (text in tokens[d["tokenId"]] or tokens[d["tokenId"]] in text):
                            print("   ", gloss["surface"], gloss["pinyin"], "|", gloss["gloss"])
                for name, key in (("grammar", "grammarNotes"), ("context", "contextNotes")):
                    path = job / f"{name}-notes.json"
                    for note in load(path)[key] if path.exists() else []:
                        if text in note["body"] + " ".join(note.get("constructions", [])):
                            print(where, name.upper(), note.get("constructions") or "", note["body"])


def ship(slug, message):
    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout.strip()

    for command in ("package-document", "validate-artifacts"):
        rc, out = wenyan(command, slug)
        print(command, out.strip().splitlines()[-1:])
        if rc:
            sys.exit(out)
    document = document_folder(slug).name
    paths = [f"preprocess/documents/{document}", f"content/documents/{document}"]
    git("add", "--", *paths)
    git("commit", "-m", message, "--", *paths)
    git("fetch")
    if "behind" in git("status", "-sb").splitlines()[0]:
        sys.exit("committed, but origin moved on: rebase, then push")
    git("push")
    print(git("log", "--oneline", "-1"))
    rest = [x for x in git("status", "--short").splitlines() if " content/" in x]
    if rest:
        print("shared files changed, not committed:", *rest)


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    command, slug, *rest = argv
    if command == "ship":
        return ship(slug, *rest)
    if command == "find":
        return find(slug, *rest)
    if command not in ("next", "words", "show", "answer", "redo", "unpark"):
        sys.exit(__doc__)
    ch, p, *rest = rest
    paragraph = Paragraph(slug, ch, p)
    if command == "answer":
        print(paragraph.answer(int(rest[0]), rest[1]).read_text())
    elif command == "redo":
        paragraph.redo(int(rest[0]), rest[1], rest[2])
    elif command == "unpark":
        paragraph.unpark([int(n) for n in rest])
    else:
        getattr(paragraph, command)()


if __name__ == "__main__":
    main(sys.argv[1:])
