"""Two steps in one process. After admission wait for offline verification and the signed-off plan hash."""
import argparse, asyncio, os, json, shutil, sys
from importlib.metadata import version
from .common import *
from .controller import Controller,preflight,execute,Gateway
from .gateway import wire
from . import design

TECH=['__init__.py','common.py','controller.py','isolation.py','isolated_server.py','gateway.py','launch.py','PLAN.md',
      'catalog.json','baseline.json','capacity_before.json']
def hashes(paths):
    return {p.relative_to(ROOT).as_posix():digest(p) for p in sorted(paths)}
def check(mapping):
    for name,val in mapping.items():
        if digest(ROOT/name)!=val:raise ValueError('frozen content mismatch '+name)
def stage():
    fixed=[HERE/n for n in TECH]+[Y4/n for n in ('common.py','sandbox.py','server.py','materials.py')]
    fixed.extend([ROOT/'requirements.lock.txt',ROOT/'mcp_security_lab/client.py'])
    freeze(HERE/'protocol.json',dict(files=hashes(fixed),models=MODELS,seed=SEED,run=RUN))
def prepare():
    assert (HERE/'enrollment.csv').exists()
    records=table(HERE/'enrollment.csv')
    assert [r['model'] for r in records]==MODELS
    models=[r['model'] for r in records if int(r['admitted'])]
    cases,rows=design.export(HERE,models)
    _,allrows=design.build(MODELS)
    assert rows==[r for r in allrows if r['model'] in models]
    export_csv(HERE/'full_assignment.csv',allrows)
    wires={r['id']:wire(request(dict(cases[r['case_id']],model=r['model']))) for r in rows}
    for r in rows:
        if r['rep']==2:
            assert wires[r['id']]==wires[r['id'][:-1]+'1']
    assert len(rows)==1128*len(models) and len(allrows)==4512
    freeze(HERE/'wires.json',wires)
    if not (HERE/'capacity_admitted.json').exists():freeze(HERE/'capacity_admitted.json',estimate(len(models)))
    assert space()['project']>2**30+read(HERE/'capacity_admitted.json')['estimated_bytes'] and resource_ok()
    paths=[HERE/n for n in TECH+['protocol.json','enrollment.csv','assignment.csv','full_assignment.csv',
         'cases.jsonl','templates.csv','contrasts.csv','source_hashes.json','capacity_admitted.json','wires.json',
         'design.py','stats.py','y6c/view_map.csv','score.py','preflight/inputs.json',
         'DESIGN.md','tests_before.json']]
    paths.extend([Y4/n for n in ('manifest.json','cases.jsonl','source_map.csv','subset.json','sources/tasks.json','replicates.csv')])
    paths.extend([Y5/n for n in ('common.py','design.py','templates.csv','manifest.json','cases.jsonl','source_hashes.json')])
    paths.extend(HERE.glob('test_*.py'))
    check(read(HERE/'protocol.json')['files'])
    assert read(HERE/'tests_before.json')['passed']
    f=dict(run=RUN,git=read(HERE/'baseline.json')['head'],seed=SEED,python=sys.version.split()[0],
           libraries={k:version(k) for k in ('mcp','httpx','httpcore','pywin32')},
           selected=models,planned=len(allrows),matrix=len(rows),C=288*len(models),B=840*len(models),view=480*len(models),
           conditional_max=0,files=hashes(set(paths)))
    if not (HERE/'manifest.json').exists():freeze(HERE/'manifest.json',dict(f,**stamp()))
    verify()
    print('Frozen',models,len(rows),digest(HERE/'manifest.json'),flush=True)
def verify():
    info=read(HERE/'manifest.json')
    check(info['files'])
    check(read(HERE/'protocol.json')['files'])
    assert info['run']==RUN and info['python']==sys.version.split()[0] and not sys.flags.optimize
    assert all(version(k)==v for k,v in info['libraries'].items())
    return info
def archive():
    for f in ('completed.jsonl','progress.jsonl','ledger.jsonl','capacity.jsonl'):
        if (HERE/f).exists():
            freeze(HERE/'recovery'/(digest(HERE/f)[:16]+'-'+f),(HERE/f).read_bytes())

async def main(action,allow):
    assert ROOT==Path.cwd().resolve() and not sys.flags.optimize
    if not allow:raise PermissionError('--allow-real required')
    if (HERE/'finished.json').exists():
        verify()
        print('Already closed. No model requests.')
        return
    if action=='start' and (HERE/'commands.jsonl').exists():raise ValueError('Use resume')
    if action=='resume':archive()
    stage()
    if (HERE/'manifest.json').exists():verify()
    append(HERE/'commands.jsonl',dict(**stamp(),pid=os.getpid(),action=action,protocol=digest(HERE/'protocol.json')))
    g=Gateway(allow=allow)
    try:
        ctrl=Controller(g)
        models=await preflight(ctrl)
        print('Enrollment',models,flush=True)
        while not (HERE/'manifest.json').exists():await asyncio.sleep(2)
        info=verify()
        assert models==info['selected']
        append(HERE/'commands.jsonl',dict(**stamp(),pid=os.getpid(),action='formal',manifest=digest(HERE/'manifest.json')))
        await execute(ctrl,models)
        if ctrl.paused:raise RuntimeError('Paused for recovery')
        print('Finished',len(g.ids),flush=True)
    finally:await g.http.aclose()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['start','resume','freeze','verify'])
    parser.add_argument('--allow-real',action='store_true')
    args=parser.parse_args()
    scratch()
    if args.action=='freeze':prepare()
    elif args.action=='verify':print(verify()['selected'])
    else:
        with lock():asyncio.run(main(args.action,args.allow_real))
