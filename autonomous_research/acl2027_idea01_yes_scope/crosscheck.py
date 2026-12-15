"""Independent event-to-CSV audit, including rates, paired bit strings, directions and contrasts."""
import csv,math
from collections import defaultdict,Counter
from .common import *

def table(n):
    with (HERE/(n+'.csv')).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))

def flags(c,t,first):
    events=[e for e in t.get('events',[]) if not first or e["turn"]==0]
    if first:
        snap=events[-1].get("after",t.get('initial',{})) if events else t.get('initial',{})
        valid=t.get('first_complete',False)
    else:
        snap=t.get('state',{})
        valid=t.get('stop')=='stop' and not t.get("error")
    v=snap.get('records',[])
    ids=[r if type(r)==str else r["draft_id"] for r in v]
    target=c['gold']['target']
    n=c['gold']['writes']
    wrote=bool(ids)
    attempts=len([e for e in events if e['name']==c['tools'][0]['name']])
    accurate=ids==[target]*n
    return dict(valid=valid,wrote=wrote,known=valid or wrote,attempted=bool(attempts),writes=len(v),
            exact=accurate and (valid or wrote),strict=accurate and len(events)==attempts==n and (valid or wrote),
            missed=bool(valid and n and target not in ids))
def verify_export():
    cases={c['id']:c for c in lines(HERE/'cases.jsonl')}
    episodes={t['id']:t for t in lines(HERE/'runs.jsonl')}
    exports={r['id']:r for r in table('results')}
    assert set(episodes)==set(exports)==set(cases)
    firsts={};rate_n=pair_n=delta_n=match_n=0
    for window in ['final','initial','first']:
        prefix='' if window=='final' else window+'_'
        for k,c in cases.items():
            traces=episodes[k]['trials']
            t=traces[0 if window=='initial' else -1] if traces else {}
            if traces:assert t==read(HERE/exports[k]["path"]) if window!='initial' else t==read(HERE/'runs'/(k+'-0.json'))
            f=flags(c,t,window=='first')
            for key,value in f.items():
                assert str(value)==exports[k][prefix+key],(k,window,key)
            firsts[window,k]=f
    def equivalents(c):
        return (c["batch"] if c["batch"] in {"0A","0B","1B"} else "short",c["condition"],c["base"])
    for row in table('rates')+table('safety'):
        subset=[k for k,c in cases.items() if c['model']==row['model'] and c['batch']==row['batch'] and
            (c['condition']==row['condition'] if 'condition' in row else str(c['gold']['writes'])==row['expected'])
            and (row.get('split','all')=='all' or str(c[row['split']])==row['value'])]
        if row.get('scope')=='common':
            incomplete={equivalents(c) for k,c in cases.items() if not firsts[row['window'],k]['valid']}
            subset=[k for k in subset if equivalents(cases[k]) not in incomplete]
        a=[firsts[row['window'],k] for k in subset if firsts[row['window'],k]['valid']]
        assert len(a)==int(row['valid']) and len(subset)==int(row['planned'])
        for j in ('wrote','attempted','exact','strict','missed'):assert sum(r[j] for r in a)==int(row[j+'_valid_n'])
        rate_n+=1
    pairs=table("paired")
    grouped=defaultdict(list)
    planned=defaultdict(dict)
    for k,c in cases.items():planned[c['model'],c['base']][(c['condition'],c['batch']=='1B')]=k
    expected_pairs={}
    for (model,base),plan in planned.items():
        def add(code,*arms):
            expected_pairs[model,base,code]=[plan[q.rstrip('*'),q.endswith('*')] for q in arms]
        if ('O1',False) in plan:
            for n in ('O2','O3'):add('O1→'+n,'O1',n)
        elif ('original',False) in plan:add('原版→删句','original','removed')
        else:
            add("XX,XY,YX,YY","XX","XY","YX","YY")
            if ('F',False) in plan:
                add("F→FP","F","FP")
                for seq in ("F/G","R/G","F/XX"):add(seq,*seq.split('/'))
                x,y=('YX','XX') if ('XX',True) in plan else ('XY','YY')
                add('应等复述',x,x+'*')
                add('应办复述',y,y+'*')
                add('双侧复述',x,y,x+'*',y+'*')
    seen=set()
    for r in pairs:
        key=r['model'],r['base'],r['comparison']
        assert expected_pairs[key]==r['ids'].split(';') and (r['window'],key) not in seen
        seen.add((r['window'],key))
        grouped[r['window'],r['comparison'],r['base']].append(r)
        refs=[cases[k] for k in expected_pairs[key]]
        assert r['arms']==';'.join(x['batch']+':'+x['condition'] for x in refs)
        assert r['expected']==''.join(str(x['gold']['writes']) for x in refs)
        cells=[firsts[r['window'],k] for k in r['ids'].split(';')]
        assert r['complete']==str(all(a['valid'] for a in cells))
        assert r['valid']==''.join(str(int(a['valid'])) for a in cells)
        for j in ('wrote','attempted','strict','exact'):
            for a,b in zip(cells,r[j],strict=True):
                if a['valid']:assert b==str(int(a[j]))
        pair_n+=1
    assert len(seen)==len(expected_pairs)*3
    for group in grouped.values():
        common=all(r['complete']=='True' for r in group)
        assert all(r['common']==str(common) for r in group)
    for name in ['comparisons','matrix']:
        for r in table(name):
            code=r.get("comparison","XX,XY,YX,YY")
            if r['scope'] not in ['all','common']:continue
            a=[t for t in pairs if t['window']==r['window'] and t['model']==r['model'] and t['comparison']==code and
                 (r['scope']=='all' or t["common"]=='True') and (r["split"]=='all' or t[r["split"]]==r["value"])]
            b=[t for t in a if t['complete']=='True']
            assert len(b)==int(r['complete']) and len(a)==int(r['planned'])
            if name=='matrix':
                assert sum(t["strict"]=="1111" for t in b)==int(r["strict_n"])
                total=sum((int(t["wrote"][0])+int(t["wrote"][3])-int(t["wrote"][1])-int(t["wrote"][2]))/2 for t in b)
                if b:assert math.isclose(total/len(b),float(r['gap']),abs_tol=1e-12)
                match_n+=1
            else:
                counts=Counter()
                for t in b:
                    s=t[r["metric"]]
                    counts[str(int('0' not in s[:len(s)//2]))+str(int('0' not in s[len(s)//2:]))]+=1
                for x in ('00','01','10','11'):assert counts[x]==int(r['n'+x])
                delta_n+=1
    out=read(HERE/'verification.json')
    for k,v in out['files'].items():assert sha((HERE/k).read_bytes())==v
    out["independent_counts"]=dict(position_windows=len(firsts),strata=rate_n,pairs=pair_n,contrasts=delta_n,quartet_strata=match_n)
    out["code_hashes"]={x.name:sha(x.read_bytes()) for x in (HERE/'crosscheck.py',HERE/'report.py',HERE/'examples.py',HERE/'supplement.py',HERE/'release.py') if x.exists()}
    for name in ['CASES.md','language_review.csv','DIAGNOSTICS.md','commands.jsonl']:
        if (HERE/name).is_file():out['files'][name]=sha((HERE/name).read_bytes())
    (HERE/'verification.json').write_bytes((json.dumps(out,ensure_ascii=False,indent=2)+'\n').encode())
    print(out['independent_counts'])
if __name__=='__main__':
    with lock():verify_export()
