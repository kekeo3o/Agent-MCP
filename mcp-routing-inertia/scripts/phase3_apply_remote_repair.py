"""Extract explicitly enumerated, hashed repair chunks inside model cache."""
import hashlib
import json
from pathlib import Path
import zipfile

root = Path.home()/'txk'
destination = root/'models/qwen/qwen3-8b/.ranges'
with zipfile.ZipFile(root/'cache/dgx_range_repair.zip') as archive:
    manifest = json.loads(archive.read('repair_manifest.json'))
    for record in manifest:
        path = (destination/record['path']).resolve()
        assert path.is_relative_to(destination.resolve())
        content = archive.read(record['path'])
        assert len(content) == record['bytes']
        assert hashlib.sha256(content).hexdigest() == record['sha256']
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix('.from_local.partial')
        tmp.write_bytes(content)
        tmp.replace(path)
print('Verified and installed repair ranges:', len(manifest))
