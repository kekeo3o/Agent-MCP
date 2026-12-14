"""Pairwise gains include deteriorations; intervals resample whole scenarios."""
from analyze import HERE, LAB, j, grade, boot, write, np, defaultdict


def main():
    data={r['task']:r for r in j(LAB/'substitutes/alignment013.json')['records']}
    rows=[]
    for model in ('bm25','bge'):
        names=list(np.load(HERE/(model+'.npz'),allow_pickle=False)['names'])
        scores=np.load(HERE/(model+'_headers.npz'),allow_pickle=False)
        for group in ('test','dev_train','dev_train_reference'):
            for condition in ('body_only','keys_value','values_only','neutral_domain','same_length_the'):
                diff=defaultdict(list)
                coverage=[]
                for task,raw,alt in zip(scores['tasks'],scores['original'],scores[condition],strict=True):
                    r=data[str(task)]
                    if r['split'].startswith('test')!=(group=='test'):continue
                    gold=set(r['retrieval_set'])
                    if group.endswith('reference'):
                        gold=(gold-set(r['labels_only']))|set(r['reference_only'])
                    values=[grade([names[i] for i in order[:16]],gold,16) for order in [raw,alt]]
                    a,b=values
                    diff[r['family']].append(float(b[1]-a[1]))
                    coverage.append(int(b[0]-a[0]))
                z=np.array(list(diff.values()))
                assert z.shape[1]==3
                lo,hi=boot(z.mean(axis=1))
                rows.append(dict(model=model,group=group,condition=condition,n=z.size,
                             improved=int((z>0).sum()),worsened=int((z<0).sum()),tied=int((z==0).sum()),
                             recall_diff=round(float(z.mean()),6),lo=lo,hi=hi,
                             gained_complete=coverage.count(1),lost_complete=coverage.count(-1)))
    write('header_paired.csv',rows)


if __name__=='__main__':
    main()
