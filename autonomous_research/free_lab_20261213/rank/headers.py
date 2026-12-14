"""Post hoc input-channel diagnostics, no modified queries leave the local retrieval process."""
from retrieve import bm25,bge,ARCHIVE,HERE,LAB,DATA,np,json,zipfile,re,AutoTokenizer,MODEL,PREFIX
from analyze import grade,write


def main():
    with zipfile.ZipFile(ARCHIVE) as z:
        qa=json.loads(z.read(DATA+'tool_retrieval/retrieval_test_data.json'))
        docs=json.loads(z.read(DATA+'api_documentation/apis.json'))
    rows=json.loads((LAB/'substitutes/alignment013.json').read_bytes())['records']
    doc={d['name']:d['name']+' '+d['description'] for d in docs if not d['name'].startswith('supervisor.')}
    names=sorted(doc)
    corpus=[doc[k] for k in names]
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    samples={k:[] for k in ['keys_value','values_only','neutral_domain','same_length_the']}
    for a in qa:
        q=a['query']
        m=re.match(r'^My name is: (.*?)\. My personal email is (\S+) and phone number is ([^ ]+)\. ',q)
        name,email,phone=m.groups()
        tail=q[m.end():]
        samples['keys_value'].append('My name is: value. My personal email is value and phone number is value. '+tail)
        samples['values_only'].append(name+' '+email+' '+phone+'. '+tail)
        samples['neutral_domain'].append(q[:m.start(2)]+email.split('@')[0]+'@example.org'+q[m.end(2):])
        n=len(tok.tokenize(q[:m.end()]))
        filler='the '*n+tail
        assert len(tok.tokenize(PREFIX+filler))==len(tok.tokenize(PREFIX+q))
        samples['same_length_the'].append(filler)
    reports=[]
    metadata={}
    tasks=[r['task'] for r in rows]
    for method in [bge,bm25]:
        existing=np.load(HERE/(method.__name__+'_controls.npz'),allow_pickle=False)
        assert list(existing['tasks'])==tasks
        allq=[text for vs in samples.values() for text in vs]
        s=method(allq,corpus,metadata) if method is bge else method(allq,corpus)
        conds={k:existing[k] for k in ['original','body_only']}
        conds.update(dict(zip(samples,np.split(np.argsort(-s,axis=1,kind='stable'),len(samples)))))
        np.savez_compressed(HERE/(method.__name__+'_headers.npz'),tasks=tasks,**conds)
        for condition,ranks in conds.items():
            for subset in ['test','test_communication','test_other','train_dev']:
                ratings=[]
                for row,order in zip(rows,ranks):
                    if row['split'].startswith('test')!=subset.startswith('test'):continue
                    ref=set(row['retrieval_set'])
                    if subset in ['test_communication','test_other'] and any(t.startswith(('gmail.','phone.')) for t in ref)!=(subset=='test_communication'):continue
                    top=[names[i] for i in order[:16]]
                    ratings.append([*grade(top,ref,16),sum(x.startswith('gmail.') for x in top),sum(x.startswith('phone.') for x in top)])
                avg=np.mean(ratings,axis=0)
                reports.append(dict(method=method.__name__,condition=condition,subset=subset,n=len(ratings),
                    **{k:round(float(v),6) for k,v in zip(['c16','r16','ndcg','gmail','phone'],avg)}))
    write('headers.csv',reports)
    print(metadata,len(reports))


if __name__=='__main__':
    main()
