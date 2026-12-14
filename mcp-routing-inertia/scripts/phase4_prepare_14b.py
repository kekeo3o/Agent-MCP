"""Pin the preselected fallback executor to official cross-publisher checksums."""
import json,urllib.request,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1];O=R/'.cache/phase4/qwen14b';O.mkdir(parents=True,exist_ok=True)
def get(url,name):
 p=O/name
 if not p.exists():
  with urllib.request.urlopen(url,timeout=45) as response:p.write_bytes(response.read())
 return json.loads(p.read_text(encoding='utf8'))
info=get('https://huggingface.co/api/models/Qwen/Qwen3-14B','hf_info.json');tree=get('https://huggingface.co/api/models/Qwen/Qwen3-14B/tree/'+info['sha']+'?recursive=true','hf_tree.json');ms=get('https://modelscope.cn/api/v1/models/Qwen/Qwen3-14B/repo/files?Revision=master&Recursive=true','modelscope_files.json');mirror={x['Path']:x for x in ms['Data']['Files']};files=[]
for x in tree:
 name=x['path']
 if x['type']!='file' or not(name.endswith(('.safetensors','.json','.txt','.model','.jinja','.md')) or name=='LICENSE'):continue
 other=mirror[name];assert x['size']==other['Size'];expected=x.get('lfs',{}).get('oid') or other['Sha256'];assert expected==other['Sha256']
 files.append(dict(path=name,bytes=x['size'],sha256=expected,git_oid=None if x.get('lfs') else x['oid'],url=f'https://modelscope.cn/models/Qwen/Qwen3-14B/resolve/{other["Revision"]}/{name}',transport_revision=other['Revision']))
spec=dict(repo='Qwen/Qwen3-14B',revision=info['sha'],license=info.get('cardData',{}).get('license'),destination='/home/pcl/txk/models/qwen/qwen3-14b-phase4',files=files)
assert spec['license']=='apache-2.0';(R/'configs/phase4_qwen14b_download.json').write_text(json.dumps(spec,indent=2),encoding='utf8');print(json.dumps(dict(revision=info['sha'],files=len(files),bytes=sum(f['bytes'] for f in files))))
