"""Stage the public reader and generate compressed offline copies for GitHub Pages."""

import gzip
import hashlib
import json
import shutil
from collections import defaultdict
from pathlib import Path

WEB = Path(__file__).resolve().parent
CONTENT = WEB.parent / "content"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(site: Path) -> None:
    # Require a fresh directory so removed books cannot leak into a later release.
    site.mkdir()
    shutil.copytree(CONTENT, site / "content")
    assets = {}
    for name in ("index.html", "manifest.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png"):
        shutil.copyfile(WEB / name, site / name)
        assets[name] = digest((site / name).read_bytes())

    # One bundle per chapter, with a separate bundle for catalogs and gloss indexes.
    groups = defaultdict(dict)
    for path in sorted((site / "content").rglob("*.json")):
        key = path.relative_to(site)
        group = "/".join(key.parts[:5]) if "chapters" in key.parts else "indexes"
        groups[group][key.as_posix()] = json.loads(path.read_bytes())

    (site / "offline").mkdir()
    bundles = {}
    for group, files in groups.items():
        data = json.dumps(files, ensure_ascii=False, separators=(",", ":")).encode()
        packed = gzip.compress(data, mtime=0)
        name = f"offline/{digest(packed)}.bin"
        (site / name).write_bytes(packed)
        bundles[group] = name
        assets[name] = digest(packed)

    worker = (WEB / "sw.js").read_text()
    header = f"const assets = {json.dumps(assets)}, bundles = {json.dumps(bundles)};\n"
    (site / "sw.js").write_text(header + worker)


if __name__ == "__main__":
    build(Path("_site"))
