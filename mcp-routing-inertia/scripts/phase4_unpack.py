"""Safe immutable import of own remote PhaseIV archives; never writes old phases."""
import argparse,hashlib,tarfile,os
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--archive',required=True);p.add_argument('--destination');a=p.parse_args();root=Path(__file__).resolve().parents[1];archive=(root/a.archive).resolve();assert archive.is_relative_to(root)
with tarfile.open(archive) as source:
 for member in source.getmembers():
  assert member.isfile() or member.isdir();parts=Path(member.name).parts;assert '..' not in parts and not Path(member.name).is_absolute()
  if a.destination:
   dest=(root/a.destination).resolve();assert any(dest.is_relative_to(root/d/'phase4') for d in ['results','reports','data/processed']);target=dest/member.name
  else:
   assert parts[0] in ['results','reports'];dest=root/parts[0]/'phase4';target=dest/Path(*parts[1:])
  target=target.resolve();assert target.is_relative_to(dest.resolve())
  # Windows long-path prefix is applied only AFTER canonical containment checks.
  if os.name=='nt' and len(str(target))>230:target=Path('\\\\?\\'+str(target))
  if member.isdir():target.mkdir(parents=True,exist_ok=True);continue
  data=source.extractfile(member).read()
  if target.exists():assert hashlib.sha256(target.read_bytes()).digest()==hashlib.sha256(data).digest(),'Immutable file mismatch'
  else:target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
print('PhaseIV archive safely imported without writing old phases')
