"""Fetch the small pinned vocabulary without requiring HTTP range support."""
import hashlib
import json
from pathlib import Path
import urllib.request

root = Path(__file__).resolve().parents[1]
out = root / '.cache/phase3/qwen3-8b'
files = json.loads((out.parent / 'modelscope_repo_files.json').read_text(encoding='utf8'))['Data']['Files']
entry = next(x for x in files if x['Path'] == 'vocab.json')
url = f"https://modelscope.cn/models/Qwen/Qwen3-8B/resolve/{entry['Revision']}/vocab.json"
with urllib.request.urlopen(url, timeout=60) as response:
    content = response.read()
assert hashlib.sha256(content).hexdigest() == entry['Sha256'], 'Source SHA mismatch'
hf = next(x for x in json.loads((out/'tree.json').read_text(encoding='utf8')) if x['path'] == 'vocab.json')
assert hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest() == hf['oid'], 'Official HF blob mismatch'
(out/'vocab.json').write_bytes(content)
print('VERIFIED vocab.json', len(content))
