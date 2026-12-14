"""Read-only token and catalog checks. No generation or secrets in artifacts."""
import json, sys, datetime, hashlib, argparse, platform
from pathlib import Path
import httpx, openai

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CFG = json.loads((HERE/'config.json').read_bytes())
sys.path.insert(0, str(ROOT/'mcp-universe-lab/scripts'))
from private_config import pcl_key

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def check(key):
    if CFG['base_url'] != 'https://llmapi.pcl.ac.cn/v1':
        raise ValueError('PCL endpoint only')
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=15) as c:
        def get(path):
            r = c.get('https://llmapi.pcl.ac.cn'+path,headers={'Authorization':'Bearer '+key})
            r.raise_for_status()
            return r.json()['data']
        q = get('/api/usage/token/')
        catalog = {m['id'] for m in get('/v1/models')}
    probe = ROOT/CFG['probe']
    cases = {}
    for x in json.loads(probe.read_bytes()):
        if x['passed'] and x['model'] in catalog:
            cases.setdefault(x['model'],set()).add(x['case'])
    candidates = [k for k,v in cases.items() if v=={'chat','single','sequential','parallel'}]
    if not q.get('unlimited_quota') or len(candidates)!=2:
        raise ValueError('Review quota or model availability before starting')
    return dict(time_utc=now(), catalog_count=len(catalog), models=candidates,
        probe_sha256=digest(probe), token_unlimited=True, account_balance='unknown',
        python=platform.python_version(),openai=openai.__version__,httpx=httpx.__version__,
        retry=0, trust_env=False, redirects=False, tls_verify=True, self_sha256=digest(Path(__file__)),
        hashes={str(p.relative_to(ROOT).as_posix()):digest(p) for p in [
          ROOT/'requirements.lock.txt',ROOT/'mcp-universe-lab/scripts/private_config.py',
          HERE/'config.json',HERE/'EXPERIMENT_PLAN.md',HERE/'phase1/SELECTION.md',HERE/'banking/SELECTION.md']})

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--allow-real',action='store_true',required=True)
    ap.parse_args()
    with (HERE/'phase0/preflight.json').open('x',encoding='utf8') as f:
        print(json.dumps(check(pcl_key()),indent=2),file=f)
