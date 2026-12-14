"""Wrap the unmodified CPython payload from the pinned conda package for uv."""
import base64
import csv
import hashlib
import io
from pathlib import Path
import sys
import zipfile


def pack(site_packages, output):
    record = site_packages / "mathutils-3.3.0.dist-info/RECORD"
    with record.open(encoding="utf-8", newline="") as manifest, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as wheel:
        rows = []
        for relative, checksum, size in csv.reader(manifest):
            source = (site_packages / relative).resolve()
            if not source.is_relative_to(site_packages):
                raise ValueError("Unexpected path in package manifest")
            if source.name in {"INSTALLER", "direct_url.json", "REQUESTED", "RECORD"}:
                continue  # Installation-specific metadata is created by uv.
            content = source.read_bytes()
            digest = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).decode().rstrip("=")
            if checksum != f"sha256={digest}" or len(content) != int(size):
                raise ValueError(f"Package record mismatch for {relative}")
            wheel.writestr(relative, content)
            rows.append([relative, checksum, size])
        record_name = record.relative_to(site_packages).as_posix()
        rows.append([record_name, "", ""])
        buffer = io.StringIO(newline="")
        csv.writer(buffer).writerows(rows)
        wheel.writestr(record_name, buffer.getvalue())


if __name__ == "__main__":
    pack(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
