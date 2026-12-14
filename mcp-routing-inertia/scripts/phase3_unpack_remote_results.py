"""Extract project result data with path checks and immutable existing files."""
import argparse
import hashlib
from pathlib import Path
import tarfile
parser=argparse.ArgumentParser();parser.add_argument('--archive',required=True);parser.add_argument('--destination',required=True);args=parser.parse_args()
root=Path(__file__).resolve().parents[1];destination=(root/args.destination).resolve();archive=(root/args.archive).resolve()
assert destination.is_relative_to(root/'results/phase3') and archive.is_relative_to(root)
with tarfile.open(archive) as source:
    for member in source.getmembers():
        path=(destination/member.name).resolve();assert path.is_relative_to(destination)
        assert member.isfile() or member.isdir(),'Refuse links or devices'
        if member.isdir():path.mkdir(parents=True,exist_ok=True);continue
        content=source.extractfile(member).read()
        if path.exists():assert hashlib.sha256(path.read_bytes()).digest()==hashlib.sha256(content).digest()
        else:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(content)
print('Safely imported result data')
