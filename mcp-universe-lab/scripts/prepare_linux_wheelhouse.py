"""Download the locked DGX runtime and build inputs without a remote login."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tarfile
from urllib.request import urlopen

from packaging.tags import compatible_tags, cpython_tags
from packaging.utils import parse_wheel_filename

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "cache"
OUTPUT = CACHE / "dgx-wheelhouse"
# Ubuntu 20.04 on DGX; cap platform tags at glibc 2.31 for portability.
PLATFORMS = [f"manylinux_2_{minor}_x86_64" for minor in range(31, 4, -1)]
PLATFORMS += ["manylinux2014_x86_64", "manylinux2010_x86_64", "manylinux1_x86_64"]
TAGS = [*cpython_tags((3, 11), ["cp311"], PLATFORMS),
        *compatible_tags((3, 11), "cp311", PLATFORMS)]
RANK = {tag: i for i, tag in reversed(list(enumerate(TAGS)))}
# Build isolation for the source-only releases plus upstream's editable package.
BUILD_INPUTS = ["setuptools==80.9.0", "wheel==0.45.1"]


def fetch(requirement):
    name, version = requirement.split("==")
    with urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=25) as res:
        files = json.load(res)["urls"]
    candidates = []
    for item in files:
        if item["packagetype"] == "sdist":
            candidates.append((len(TAGS) + 1, item))
        elif item["packagetype"] == "bdist_wheel":
            tags = parse_wheel_filename(item["filename"])[3]
            ranks = [RANK[t] for t in tags if t in RANK]
            if ranks:
                candidates.append((min(ranks), item))
    if not candidates:
        raise ValueError(f"No compatible release artifact for {requirement}")
    _, selected = min(candidates, key=lambda pair: (pair[0], pair[1]["filename"]))
    target = OUTPUT / selected["filename"]
    digest = selected["digests"]["sha256"]
    if not target.exists():
        partial = target.with_suffix(target.suffix + ".part")
        with urlopen(selected["url"], timeout=90) as res, partial.open("wb") as out:
            for block in iter(lambda: res.read(1024 * 1024), b""):
                out.write(block)
        with partial.open("rb") as raw:
            if hashlib.file_digest(raw, "sha256").hexdigest() != digest:
                raise ValueError(f"Failed download integrity check: {target.name}")
        partial.replace(target)
    with target.open("rb") as raw:
        if hashlib.file_digest(raw, "sha256").hexdigest() != digest:
            raise ValueError(f"Failed package verification: {target.name}")
    return {"requirement": requirement, "file": target.name, "url": selected["url"],
            "sha256": digest, "kind": selected["packagetype"], "size": target.stat().st_size}


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    req = (ROOT / "configs/requirements-dgx-py311.lock").read_text().splitlines()
    with ThreadPoolExecutor(max_workers=8) as pool:
        manifest = list(pool.map(fetch, req + BUILD_INPUTS))
    manifest_path = ROOT / "logs/linux-offline-artifacts.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    archive = CACHE / "dgx-offline-deps.tar"
    with tarfile.open(archive, "w") as bundle:
        for item in manifest:
            bundle.add(OUTPUT / item["file"], f"cache/dgx-wheelhouse/{item['file']}")
        bundle.add(manifest_path, "logs/linux-offline-artifacts.json")
        # The npm cache contains integrity-protected tarballs for the locked FS server.
        bundle.add(CACHE / "npm/_cacache", "cache/npm/_cacache")
    with archive.open("rb") as raw:
        sha = hashlib.file_digest(raw, "sha256").hexdigest()
    print(json.dumps({"archive": archive.name, "sha256": sha, "bytes": archive.stat().st_size,
                      "artifacts": len(manifest), "sdists": [i["file"] for i in manifest if i["kind"] == "sdist"]}))


if __name__ == "__main__":
    main()
