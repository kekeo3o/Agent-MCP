"""Restore the upstream MCPMark gitlink and the public ThreeStudio fixture."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from zipfile import ZipFile

LAB = Path(__file__).resolve().parents[1]
CACHE = LAB / "cache"
REV = "a684e7a3069f824bf5230a7cffe0a4de2add7f0d"
ARTIFACTS = [
    ("mcpmark.zip", f"https://codeload.github.com/eval-sys/mcpmark/zip/{REV}",
     "e343272a3b10e5056d8064b4dea6707c02fce5b15088fc41d25f00806536406d",
     f"mcpmark-{REV}", LAB / "upstream/third_party/mcpmark"),
    ("threestudio.zip", "https://storage.mcpmark.ai/filesystem/threestudio.zip",
     "87a664c1eca18b8052081943d70e0547561aff35ef60af18aafb9a39db4e5063",
     "threestudio", CACHE / "fixtures/threestudio"),
]


def prepare(filename, url, digest, prefix, destination):
    archive = CACHE / filename
    if not archive.exists():
        with urlopen(url, timeout=120) as response:
            payload = response.read()
        if sha256(payload).hexdigest() != digest:
            raise ValueError(f"Unexpected downloaded artifact: {filename}")
        with NamedTemporaryFile(dir=CACHE, delete=False) as handle:
            handle.write(payload)
        Path(handle.name).replace(archive)
    if sha256(archive.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected cached artifact: {filename}")
    destination.mkdir(parents=True, exist_ok=True)
    count = 0
    with ZipFile(archive) as source:
        for entry in source.infolist():
            parts = PurePosixPath(entry.filename).parts
            if not parts or parts[0] != prefix or entry.is_dir():
                continue
            path = destination.joinpath(*parts[1:])
            if not path.resolve().is_relative_to(destination.resolve()) or path.is_symlink():
                raise ValueError(f"Archive escaped destination: {entry.filename}")
            content = source.read(entry)
            if path.is_file():
                if path.read_bytes() != content:
                    raise ValueError(f"Existing file differs from pinned archive: {path}")
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            count += 1
    if not count:
        raise ValueError(f"Archive prefix missing: {prefix}")
    print(filename, digest, count, "verified files")


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    for artifact in ARTIFACTS:
        prepare(*artifact)
