"""Acquire official PostgreSQL17source+SHA; build later only within authorized txk."""
from pathlib import Path
import hashlib,json,re,urllib.request
base='https://ftp.postgresql.org/pub/source/';out=Path('.cache/phase4/postgres_source');out.mkdir(parents=True,exist_ok=True)
index=urllib.request.urlopen(base,timeout=30).read().decode();versions=set(re.findall(r'v(17\.\d+)/',index));version=max(versions,key=lambda s:tuple(map(int,s.split('.'))));name=f'postgresql-{version}.tar.bz2';url=f'{base}v{version}/{name}';expected=urllib.request.urlopen(url+'.sha256',timeout=30).read().decode().split()[0];content=urllib.request.urlopen(url,timeout=90).read();assert hashlib.sha256(content).hexdigest()==expected;(out/name).write_bytes(content);(out/'manifest.json').write_text(json.dumps(dict(version=version,url=url,bytes=len(content),sha256=expected),indent=2));print(version,len(content))
