"""Create a minimal τ² DB and verify failed writes + both counterfactual orders."""
import csv, os, subprocess, sys, json, hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
P=HERE/'phase2'
EXP=HERE.parent/'information_fidelity/exp1_inspect'
N=EXP/'cache/native'
def save(name,x):
    out=P/name
    raw=(json.dumps(x,indent=2,ensure_ascii=False)+'\n').encode()
    if out.exists():
        assert out.read_bytes()==raw,name
    else:
        out.write_bytes(raw)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def run(cases):
    env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','TEMP','TMP','PATH','COMSPEC','USERPROFILE','LOCALAPPDATA','APPDATA','PATHEXT','SYSTEMDRIVE'}}
    r=subprocess.run([str(EXP/'.venv/Scripts/python.exe'),'-B','-X','utf8',str(HERE/'native.py')],
                     input=json.dumps(cases),capture_output=True,encoding='utf8',env=env,timeout=55)
    if r.returncode:
        raise RuntimeError(r.stderr[-1500:])
    return json.loads(r.stdout.strip().splitlines()[-1])

def inputs():
    with (ROOT/'review/tau2/manifest.csv').open(encoding='utf8') as f:
        r=next(x for x in csv.DictReader(f) if x['index']=='0' and x['domain']=='airline')
    arc=ROOT/r['archive']
    assert sha(arc)==r['sha256']
    a=next(s for s in json.loads(arc.read_bytes())['simulations'] if str(s['task_id'])=='33' and s['trial']==0)
    ms=a['messages']
    res,user=[json.loads(ms[i]['content']) for i in (15,19)]
    assert res['reservation_id']=='HXDUBJ' and res['user_id']==user['user_id']
    user['payment_methods']['gift_card_1646646']['amount']=20.0
    db=N/'data/tau2/domains/retail/db.json'
    raw=json.loads(db.read_bytes())
    order=raw['orders']['#W5490111']
    u=raw['users'][order['user_id']]
    docs={'airline':dict(users={user['user_id']:user},flights={},reservations={'HXDUBJ':res}),
          'retail':dict(users={u['user_id']:u},orders={'#W5490111':order},products={})}
    for domain in docs:
        path=N/f'src/tau2/domains/{domain}/tools.py'
        assert sha(path)==sha(HERE.parent/f'free_lab_20261213/sharing/{domain}-tools.py.txt')
    files=[arc,db,EXP/'runtime.py',EXP/'requirements-lock.txt',*[N/f'src/tau2/domains/{d}/{name}.py' for d in docs for name in ('data_model','tools')]]
    save('sources.json',{str(f.relative_to(ROOT).as_posix()):sha(f) for f in files})
    save('snapshots.json',docs)

if __name__=='__main__':
    P.mkdir(exist_ok=True)
    inputs()
    print(run([{'domain':d,'sequence':[]} for d in ('retail','airline')]))
