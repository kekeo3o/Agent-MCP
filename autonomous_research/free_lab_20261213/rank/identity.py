"""Post hoc nuisance comparison. Counterfactual text is never submitted for execution."""
from retrieve import bm25,bge,ARCHIVE,HERE,LAB,DATA,np,json,zipfile,re
from analyze import simulator,grade,write
from collections import defaultdict


def main():
    with zipfile.ZipFile(ARCHIVE) as z:
        qa=json.loads(z.read(DATA+'tool_retrieval/retrieval_test_data.json'))
        docs=json.loads(z.read(DATA+'api_documentation/apis.json'))
    records=json.loads((LAB/'substitutes/alignment013.json').read_bytes())['records']
    rows={r['task']:r for r in records}
    document={d['name']:d['name']+' '+d['description'] for d in docs if not d['name'].startswith('supervisor.')}
    names=sorted(document)
    corpus=[document[a] for a in names]
    groups=defaultdict(list)
    texts={}
    for a,r in zip(qa,records,strict=True):
        t=r['task']
        prefix=re.match(r'^My name is: .*?\. My personal email is \S+ and phone number is [^ ]+\. ',a['query']).group()
        texts[t]=(prefix,a['query'][len(prefix):])
        groups[r['family']].append(t)
    tasks=list(rows)
    nxt={t:u for ts in groups.values() for t,u in zip(sorted(ts),sorted(ts)[1:]+sorted(ts)[:1])}
    test=[t for t in tasks if rows[t]['split'].startswith('test')]
    across={}
    for split in ['test_normal','test_challenge']:
        fs=sorted(g for g,ts in groups.items() if rows[ts[0]]['split']==split)
        for g,h in zip(fs,fs[1:]+fs[:1]):
            for t,u in zip(sorted(groups[g]),sorted(groups[h])):
                across[t]=u
    matrix=simulator()
    out=[]
    checks=[]
    metadata={}
    for method in [bge,bm25]:
        d=np.load(HERE/(method.__name__+'.npz'),allow_pickle=False)
        assert names==list(d['names']) and tasks==list(d['tasks'])
        n=len(tasks)
        qs=[texts[t][1] for t in tasks]+[texts[nxt[t]][0]+texts[t][1] for t in tasks]+[texts[t][0]+texts[nxt[t]][1] for t in tasks]
        alt=method(qs,corpus,metadata) if method is bge else method(qs,corpus)
        calc={'original':d['ranks'],'body_only':np.argsort(-alt[:n],axis=1,kind='stable'),
              'identity_changed':np.argsort(-alt[n:2*n],axis=1,kind='stable'),
              'body_changed':np.argsort(-alt[2*n:],axis=1,kind='stable')}
        np.savez_compressed(HERE/(method.__name__+'_controls.npz'),tasks=tasks,**calc)
        tables={k:{t:[names[j] for j in order] for t,order in zip(tasks,v)} for k,v in calc.items()}
        base=tables['original']
        tables['cycle_all']={t:base[nxt[t]] for t in tasks}
        tables['cycle_no_id']={t:tables['body_only'][nxt[t]] for t in tasks}
        tables['across_groups']={t:base[across[t]] for t in test}
        for cond,ranks in tables.items():
            anchor=tables['body_only'] if cond=='cycle_no_id' else base
            cnt=[16-len(set(ranks[t][:16])&set(anchor[t][:16])) for t in test]
            g=np.mean([grade(ranks[t],set(rows[t]['retrieval_set']),16) for t in test],axis=0)
            out.append(dict(method=method.__name__,condition=cond,n=len(test),changed=sum(x>0 for x in cnt),
                            replaced=round(float(np.mean(cnt)),4),c16=round(g[0],6),r16=round(g[1],6),ndcg16=round(g[2],6)))
            if cond=='across_groups':continue
            for t,choices in matrix.items():
                option=min(choices,key=ranks[t].index)
                checks.append(dict(method=method.__name__,condition=cond,task=t,kind='read' if len(choices)==3 else 'write',
                                   same_as_anchor=int(option==min(choices,key=anchor[t].index)),option=option,
                                   matches_origin=choices[option][2],matches_sibling=matrix[nxt[t]][option][2]))
    write('control_scores.csv',out)
    write('control_choices.csv',checks)
    print(metadata,len(out),len(checks))


if __name__=='__main__':
    main()
