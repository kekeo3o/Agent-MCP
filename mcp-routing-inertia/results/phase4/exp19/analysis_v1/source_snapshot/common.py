"""Immutable Phase IV IO; old-phase helpers may be imported read-only."""
import hashlib,json,time,logging,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];REPORT=ROOT/'reports/phase4';RESULT=ROOT/'results/phase4';DATA=ROOT/'data/processed/phase4'
def load(p):return json.loads(Path(p).read_text(encoding='utf8'))
def dump(p,value):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def h(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def start(exp,name,cfg):
 out=RESULT/exp/name
 if out.exists():raise FileExistsError('Immutable run; choose new name')
 out.mkdir(parents=True);dump(out/'run_config.json',dict(config=cfg,time=time.time(),git_commit=None,source_sha256={str(p.relative_to(ROOT)):sha(p) for p in Path(__file__).parent.glob('*.py')}))
 (out/'source_snapshot').mkdir()
 for p in Path(__file__).parent.glob('*.py'):shutil.copyfile(p,out/'source_snapshot'/p.name)
 logging.basicConfig(level=logging.INFO,handlers=[logging.FileHandler(out/'execution.log',encoding='utf8'),logging.StreamHandler()],format='%(asctime)s %(message)s',force=True)
 return out
