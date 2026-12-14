"""Third transport attempt: official pinned Hub/Xet, identical model bytes."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];DEST=ROOT/'.cache/phase3/qwen3-8b'
for var,rel in [('HF_HOME','.cache/phase3/hub'),('HF_XET_CACHE','.cache/p3x'),('TMP','.cache/tmp'),('TEMP','.cache/tmp')]:os.environ[var]=str(ROOT/rel)
os.environ.update(HF_HUB_DISABLE_TELEMETRY='1',HF_HUB_DISABLE_IMPLICIT_TOKEN='1',HF_HUB_DOWNLOAD_TIMEOUT='90',HTTP_PROXY='http://127.0.0.1:7897',HTTPS_PROXY='http://127.0.0.1:7897')
from huggingface_hub import hf_hub_download
info=json.loads((DEST/'info.json').read_text(encoding='utf8'));tree=json.loads((DEST/'tree.json').read_text(encoding='utf8'));rev=info['sha'];manifest=[]
(DEST/'hub_transport_dependencies.json').write_text(json.dumps({d.metadata['Name']:d.version for d in importlib.metadata.distributions()},indent=2))
for x in tree:
    if x['type']!='file' or not (x['path'].endswith(('.safetensors','.json','.txt','.model','.jinja','.md')) or x['path']=='LICENSE'):continue
    p=DEST/x['path'];expected=x.get('lfs',{}).get('oid')
    if not p.exists():
        print('Hub download',x['path'],flush=True)
        hf_hub_download('Qwen/Qwen3-8B',filename=x['path'],revision=rev,local_dir=DEST,token=False)
    with p.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    assert p.stat().st_size==x['size']
    if expected and sha!=expected:raise ValueError('Official LFS mismatch')
    manifest.append(dict(repo='Qwen/Qwen3-8B',revision=rev,path=x['path'],bytes=x['size'],sha256=sha,official_lfs_sha256=expected,url=f'https://huggingface.co/Qwen/Qwen3-8B/resolve/{rev}/{x["path"]}'))
    print('Verified',x['path'],flush=True)
(DEST/'download_manifest.json').write_text(json.dumps(manifest,indent=2));print('All files verified',flush=True)
