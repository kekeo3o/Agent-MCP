"""Pinned official wheels for Mistral's optional tokenizer dependencies."""
import json
from pathlib import Path
import urllib.request
from phase3_wheel_ranges import meta,digest
root=Path(__file__).resolve().parents[1];out=root/'.cache/phase3/mistral_optional_wheels';out.mkdir(parents=True,exist_ok=True)
records=[]
for item in [('sentencepiece','0.2.0'),('protobuf','5.29.4')]:
    record=meta(item);path=out/record['filename']
    if not path.exists():
        with urllib.request.urlopen(record['url'],timeout=60) as response:path.write_bytes(response.read())
    assert digest(path)==record['sha256'];records.append(record);print('VERIFIED',record['filename'],flush=True)
(out/'manifest.json').write_text(json.dumps(records,indent=2));(out/'requirements.txt').write_text('sentencepiece==0.2.0\nprotobuf==5.29.4\n')
(root/'requirements-phase3-mistral-lock.txt').write_text((root/'requirements-phase3-remote-lock.txt').read_text()+'\n# Optional tokenizer dependencies, isolated Mistral environment.\nsentencepiece==0.2.0\nprotobuf==5.29.4\n')
