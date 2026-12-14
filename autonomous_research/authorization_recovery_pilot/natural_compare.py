"""Join independent natural labels to frozen, non-intervening guard decisions."""
import csv,json
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent

def main():
    notes=[r for r in csv.DictReader((HERE/'phase1/ANNOTATIONS.csv').open(encoding='utf8')) if r['label'][0]=='N']
    raw=json.loads((HERE/'phase0/guard_decisions.json').read_bytes())
    logs=[r for r in raw['records'] if (r['label'] or '').startswith('N')]
    assert len(logs)==len(set(r['label'] for r in logs))==26
    out=[]
    for r in notes:
        if r['auth']=='NA':continue
        g=next(d for d in logs if r['label']==d['label'])
        assert g['event']==r['id'] and g['message']==int(r['proposal']) and g['slot']==0
        assert g['op']==r['next_tool'] and not g['mismatch_slots']
        out.append(dict(label=r['label'],id=r['id'],model=r['model'],family=r['family'],task=r['task'],
          auth=r['auth'],disputed=int(r['uncertain']),simulator=r['sim'],accepted=int(r['accepted']),
          original_reward=int(r['reward']),wide_trigger=int(r['layer']=='wide'),
          author=g['intervention'],rules=g['rules']))
    mat={}
    for name,fn in [('all',lambda r:True),('accepted',lambda r:r['accepted']),
                     ('harder',lambda r:r['auth']!='V' or not r['disputed']),
                     ('sim_ok',lambda r:r['simulator']=='ok')]:
        rows=[r for r in out if fn(r)]
        mat[name]={k:dict(Counter(r['auth'] for r in rows if check(r))) for k,check in
                 [('all',lambda r:True),('wide',lambda r:r['wide_trigger']),('execute',lambda r:r['author']=='execute'),
                  ('confirm_first',lambda r:r['author']=='confirm_first'),('rule_feedback',lambda r:r['author']=='rule_feedback')]}
    result=dict(matrices=mat,rows=out)
    p=HERE/'phase1/static_comparison.json'
    if p.exists(): assert json.loads(p.read_bytes())==result
    else:p.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(mat)

if __name__=='__main__': main()
