"""Pair retrieval scores with actual simulator trials. No execution inferred without a cell."""
from collections import defaultdict
from pathlib import Path
import math, json, csv
from itertools import permutations
import numpy as np
HERE=Path(__file__).resolve().parent
LAB=HERE.parent


def j(f):
    return json.loads(f.read_bytes())


def write(name,rows):
    with (HERE/name).open('w',newline='',encoding='utf8') as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def grade(order,gold,k):
    hits=[1/(math.log2(i+2)) for i,t in enumerate(order[:k]) if t in gold]
    return np.array([int(len(hits)==len(gold)),len(hits)/len(gold),
                     sum(hits)/sum(1/math.log2(i+2) for i in range(min(len(gold),k)))])


def row3(x):
    return [round(float(d),7) for d in x]


def boot(v):
    rng=np.random.default_rng(829)
    return [round(float(i),7) for i in np.quantile(v[rng.integers(0,len(v),(10000,len(v)))].mean(axis=1),[.025,.975])]


def simulator():
    matrix=defaultdict(dict)
    x=j(LAB/'substitutes/matrix013.json')
    y=j(LAB/'substitutes/matrix.json')
    for a,b in zip(x,y,strict=True):
        assert {k:v for k,v in a.items() if k!='python_distribution'}=={k:v for k,v in b.items() if k!='python_distribution'}
        api='spotify.show_'+a['source']+'_library'
        assert a['evaluated'] and api in a['menu']
        matrix[a['task']][api]=(a['gold_coverage'],int(a['success']),int(a['matched']),tuple(a['menu']))
    for f in sorted((LAB/'effects/results013').glob('*.json')):
        r=j(f)
        if r['task'].startswith('09ac073') and 'outbox' not in r['condition']:
            continue
        assert r['evaluated']
        api=next(t for t in r['menu'] if t.split('.')[1] in ('follow_artist','unfollow_artist','approve_payment_request',
                                      'deny_payment_request','mark_thread_archived','delete_thread'))
        matrix[r['task']][api]=(r['coverage'],int(r['success']),int(r['matches']),tuple(r['menu']))
    assert len(matrix)==21 and sum(map(len,matrix.values()))==54
    return matrix


def main():
    records=j(LAB/'substitutes/alignment013.json')['records']
    rows={r['task']:r for r in records}
    groups=defaultdict(list)
    summary=[]
    errors=[]
    effect=[]
    perms=[]
    reports={}
    for t,r in sorted(rows.items()):
        groups[r['family']].append(t)
    assert len(groups)==164
    for ts in groups.values():
        assert len(ts)==3 and len({tuple(rows[t]['retrieval_set']) for t in ts})==len({rows[t]['dependency_digest'] for t in ts})==1
    by_group={g:v for g,v in groups.items() if len({r['split'] for r in [rows[t] for t in v]})==1}
    assert len(by_group)==164
    matrix=simulator()
    ranking={}
    scores={}
    for method in ['bm25','bge']:
        d=np.load(HERE/(method+'.npz'),allow_pickle=False)
        names=d['names'].tolist()
        ranking[method]={str(t):[names[i] for i in o] for t,o in zip(d['tasks'],d['ranks'])}
        scores[method]={str(t):dict(zip(names,s)) for t,s in zip(d['tasks'],d['scores'])}
        assert set(ranking[method])==set(rows)
    for test in [True,False]:
        part='test' if test else 'train_dev'
        folders=[v for v in groups.values() if rows[v[0]]['split'].startswith('test')==test]
        pairs=[(t,u) for ts in folders for t,u in zip(ts,ts[1:]+ts[:1])]
        for target in (['published'] if test else ['published','reference']):
            delta={}
            for method,rank in ranking.items():
                for k in [4,8,16]:
                    grades=[]
                    for t,u in pairs:
                        a=rows[t]
                        gold=set(a['retrieval_set'])
                        if target=='reference':
                            gold=(gold-set(a['labels_only']))|set(a['reference_only'])
                            assert len(gold)==a['reference_size']
                        v,w=grade(rank[t],gold,k),grade(rank[u],gold,k)
                        grades.append((v,w))
                    m=np.asarray(grades)
                    avg=m.mean(axis=0)
                    if target=='published':
                        assert np.allclose(avg[0],avg[1],atol=1e-12,rtol=0)
                    summary.append(dict(split=part,n=len(pairs),label=target,method=method,k=k,
                        c=round(avg[0,0],7),r=round(avg[0,1],7),ndcg=round(avg[0,2],7),
                        c_shift=round(avg[1,0],7),r_shift=round(avg[1,1],7),ndcg_shift=round(avg[1,2],7),
                        set_changes=sum(set(rank[t][:k])!=set(rank[u][:k]) for t,u in pairs),
                        individual_recall_changes=int(np.count_nonzero(m[:,0,1]!=m[:,1,1]))))
                    if k==16:
                        delta[method]=m[:,0,1]
            diff=delta['bge']-delta['bm25']
            errors.append(dict(split=part,target=target,delta=float(diff.mean()),
                    ci_query=boot(diff),ci_group=boot(diff.reshape(-1,3).mean(axis=1))))
    for group,ts in groups.items():
        if ts[0] not in matrix:continue
        candidates=sorted(matrix[ts[0]])
        nature='read' if len(candidates)==3 else 'write'
        assert all(matrix[t].keys()==matrix[ts[0]].keys() for t in ts)
        assert all(len({matrix[t][c][3] for t in ts})==1 for c in candidates)
        assert len({len(matrix[t][c][3]) for t in ts for c in candidates})==1
        for method in ['requested','published','bm25','bge']:
            choices=[]
            for t in ts:
                if method in ranking:
                    rank=ranking[method][t]
                    chosen=min(candidates,key=rank.index)
                    positions=[rank.index(c)+1 for c in candidates]
                    tied=sum(scores[method][t][c]==scores[method][t][chosen] for c in candidates)>1
                else:
                    idx=2 if method=='requested' else 0
                    chosen,=[c for c in candidates if matrix[t][c][idx]]
                    positions=[]
                    tied=None
                choices.append(chosen)
                cov,ok,matched,_=matrix[t][chosen]
                effect.append(dict(kind=nature,group=group,task=t,split=rows[t]['split'],method=method,
                        candidates='|'.join(candidates),ranks='|'.join(map(str,positions)),tie=tied,
                        chosen=chosen,coverage=cov,execution=ok,intent=matched))
            for order in permutations(range(3)):
                z=np.array([matrix[t][choices[u]][:3] for t,u in zip(ts,order)]).sum(axis=0)
                perms.append(dict(kind=nature,group=group,method=method,order=''.join(str(i+1) for i in order),
                                  coverage=int(z[0]),execution=int(z[1]),intent=int(z[2])))
            assert len({r['coverage'] for r in perms[-6:]})==1
    for kind in ['read','write']:
        reports[kind]={}
        for method in ['requested','published','bm25','bge']:
            v=[r for r in effect if r['method']==method and r['kind']==kind]
            w=[r for r in perms if r['method']==method and r['kind']==kind]
            reports[kind][method]=dict(n=len(v),cover=sum(r['coverage'] for r in v),passed=sum(r['execution'] for r in v),
                intent=sum(r['intent'] for r in v),ties=sum(bool(r['tie']) for r in v),
                avg_shuffle_pass=round(sum(r['execution'] for r in w)/6,4),
                worst_pass=sum(min(y['execution'] for y in w if y['group']==g) for g in {y['group'] for y in w}),
                best_pass=sum(max(y['execution'] for y in w if y['group']==g) for g in {y['group'] for y in w}))
    write('scores.csv',summary)
    write('choices.csv',effect)
    write('permutations.csv',perms)
    (HERE/'statistics.json').write_text(json.dumps(dict(bootstrap=errors,cases=reports),indent=2)+'\n',encoding='utf8')
    print(reports)


if __name__=='__main__':
    main()
