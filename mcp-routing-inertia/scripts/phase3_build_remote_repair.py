"""Package only DGX's recorded missing ranges from verified local weights."""
import hashlib
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[1]
out = root/'.cache/phase3/qwen3-8b'
errors = json.loads((root/'reports/phase3/remote_model_range_errors_before_repair.json').read_text())
manifest = []
with zipfile.ZipFile(out/'dgx_range_repair.zip', 'w', compression=zipfile.ZIP_STORED) as archive:
    for raw in errors:
        error = json.loads(raw)
        name, index = error['file'], error['part']
        if not name.endswith('.safetensors'):
            continue  # Small vocabulary transferred directly.
        assert Path(name).name == name and index >= 0
        with (out/name).open('rb') as source:
            source.seek(index*8*1024*1024)
            content = source.read(8*1024*1024)
        member = f'{name}/{index:05d}.part'
        archive.writestr(member, content)
        manifest.append(dict(path=member, bytes=len(content), sha256=hashlib.sha256(content).hexdigest()))
    archive.writestr('repair_manifest.json', json.dumps(manifest, indent=2))
print(json.dumps(dict(parts=len(manifest), bytes=sum(x['bytes'] for x in manifest))))
