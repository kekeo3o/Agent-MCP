"""Lock the preselected second family to official HF bytes, using a public mirror."""
import hashlib
import json
from pathlib import Path
from phase3_external_sources import fetch

root = Path(__file__).resolve().parents[1]
folder = root/'.cache/phase3/mistral7b'
info = json.loads((folder/'hf_info.json').read_text())
tree = json.loads((folder/'hf_tree.json').read_text())
mirror = {x['Path']: x for x in json.loads((folder/'modelscope_files.json').read_text())['Data']['Files']}
names = {'config.json','generation_config.json','model.safetensors.index.json','special_tokens_map.json',
         'tokenizer.json','tokenizer.model','tokenizer_config.json'}
files = []
for entry in tree:
    name = entry['path']
    if name not in names and not name.startswith('model-'): continue
    other = mirror[name]
    if name.startswith('model-'):
        assert entry['size'] == other['Size'] and entry['lfs']['oid'] == other['Sha256']
        checksum=entry['lfs']['oid']
        url=f"https://modelscope.cn/models/LLM-Research/Mistral-7B-Instruct-v0.3/resolve/{other['Revision']}/{name}"
    else:
        # Mirror configs differ. Use original HF files, never silently substitute.
        url=f"https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3/resolve/{info['sha']}/{name}"
        path=folder/name
        if not path.exists():path.write_bytes(fetch(url))
        content=path.read_bytes()
        assert len(content)==entry['size']
        if entry.get('lfs'):assert hashlib.sha256(content).hexdigest()==entry['lfs']['oid']
        else:assert hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()==entry['oid']
        checksum=hashlib.sha256(content).hexdigest()
    files.append(dict(path=name, bytes=entry['size'], sha256=checksum, git_oid=None if entry.get('lfs') else entry['oid'], url=url))
spec = dict(repo='mistralai/Mistral-7B-Instruct-v0.3',revision=info['sha'],license=info.get('cardData',{}).get('license'),
    destination='/home/pcl/txk/models/other-models/mistral7b-v03',files=files)
(root/'configs/phase3_mistral_download.json').write_text(json.dumps(spec,indent=2))
print('Locked',len(files),'files',sum(x['bytes'] for x in files),'bytes',spec['revision'])
