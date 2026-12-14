"""Post-audit sensitivity: JSON identity records keep complete real names atomically."""
import json,copy
from ..common import ROOT,load,dump
from .core import P2,key,digest
from .history import components,raw_records,render,FACTORS
from . import engine,statistics

def atomic_value(history,budget,tok):
    kept=[]; rounds=[]
    for r in reversed(raw_records(history)):
        line=json.dumps(dict(step=r['round'],call=r['call'],value=r['I']),ensure_ascii=False,separators=(',',':')); candidate='\n'.join([line]+kept)
        if tok.n(candidate)<=budget: kept.insert(0,line); rounds.append(r['round'])
    return '\n'.join(kept),sorted(set(rounds))

def plans(exp,s,t,schemas,lib,tok,cfg,mapping=None,menu_variant='native'):
    history=t['batches'][:s['step_id']]; values,audit=components(history,cfg['budgets'],tok,structured=True); values['I'],rounds=atomic_value(history,cfg['budgets']['I'],tok)
    for a in audit:
        if a['field']=='I': a.update(retained_tokens=tok.n(values['I']),content_hash=key(values['I']),retained_rounds=rounds,truncated=len(rounds)<len(history))
    return [dict(condition=c,representation='R3_atomic',parts=[render(t['user_query'],values,c)],weights=[1],field_hashes={f:key(values[f]) for bit,f in zip(c[1:],'IAO') if bit=='1'},field_audit=audit) for c in FACTORS]

def run(cfg,name='atomic_identity_v1',resume=False):
    out=P2/'exp7'/name; out.mkdir(parents=True,exist_ok=True); dump(out/'audit_amendment.json',dict(source_sha256=digest(__file__),reason='Original R3 included clipped identity-name fragments due JSON overhead; preserve it and run a separately named complete-name sensitivity',selection='All411 tasks/1616 steps, no outcome-based filtering',A_O_unchanged_from_R3=True))
    engine.plans=plans; engine.run('exp7',cfg,name,resume)
    # Analysis is identical, but canonical R1-specific plots do not apply to this run.
    statistics.plots=lambda *args:None
    statistics.analyze('exp7',name,cfg)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--config',default='configs/phase2_atomic.json'); p.add_argument('--name',default='atomic_identity_v1'); p.add_argument('--resume',action='store_true'); a=p.parse_args(); run(load(ROOT/a.config),a.name,a.resume)
