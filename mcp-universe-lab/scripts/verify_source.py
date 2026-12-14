"""Compare the extracted upstream source with every file in the pinned archive."""
import hashlib
import sys
import zipfile
from pathlib import Path, PurePosixPath


def verify(archive, root):
    checked = 0
    with zipfile.ZipFile(archive) as contents:
        for entry in contents.infolist():
            if entry.is_dir():
                continue
            relative = Path(*PurePosixPath(entry.filename).parts[1:])
            target = root / relative
            with contents.open(entry) as expected, target.open("rb") as actual:
                if hashlib.file_digest(expected, "sha256").digest() != hashlib.file_digest(actual, "sha256").digest():
                    raise ValueError(f"Upstream source differs from the archive: {relative}")
            checked += 1
    print(f"{checked} upstream files matched the pinned archive")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
