import gzip
import json
from pathlib import Path

from web.build import CONTENT, build, digest


def test_offline_release(tmp_path: Path) -> None:
    site = tmp_path / "site"
    build(site)
    header = (site / "sw.js").read_text().splitlines()[0]
    assets, groups = header.removeprefix("const assets = ").removesuffix(";").split(", bundles = ")
    for name, checksum in json.loads(assets).items():
        assert digest((site / name).read_bytes()) == checksum

    recovered = {}
    for group, name in json.loads(groups).items():
        files = json.loads(gzip.decompress((site / name).read_bytes()))
        for path in files:
            expected = "/".join(path.split("/")[:5]) if "/chapters/" in path else "indexes"
            assert group == expected
            assert path not in recovered
        recovered.update(files)
    assert recovered == {
        path.relative_to(CONTENT.parent).as_posix(): json.loads(path.read_bytes())
        for path in CONTENT.rglob("*.json")
    }
    manifest = json.loads((site / "manifest.webmanifest").read_text())
    assert manifest["scope"] == manifest["start_url"] == "./"
    assert all((site / icon["src"]).exists() for icon in manifest["icons"])
