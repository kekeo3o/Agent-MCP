"""Transfer only dependencies absent from the DGX's own verified cache."""
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[1]
wheel_dir = root/'.cache/phase3/remote_wheels'
missing = set(json.loads((root/'reports/phase3/missing_cached_dependencies.json').read_text()))
manifest = json.loads((wheel_dir/'manifest.json').read_text())
selected = [x for x in manifest if f"{x['name']}=={x['version']}" in missing]
assert len(selected) == len(missing)
with zipfile.ZipFile(wheel_dir.parent/'missing_remote_wheels.zip', 'w', compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
    for record in selected:
        archive.write(wheel_dir/record['filename'], record['filename'])
    archive.writestr('manifest.json', json.dumps(selected, indent=2))
    archive.write(wheel_dir/'requirements.txt', 'requirements.txt')
print('Selected', len(selected), 'wheels;', sum(x['bytes'] for x in selected), 'bytes')
