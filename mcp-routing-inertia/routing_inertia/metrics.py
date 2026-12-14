import numpy as np
import pandas as pd

def retrieval_metrics(ranked,targets,ks=(1,3,5,10),relevances=None):
    target=set(targets); positions={x:i+1 for i,x in enumerate(ranked)}
    rs=[positions.get(t,len(ranked)+1) for t in target]
    result={'reference_rank':min(rs),'mrr':1/min(rs) if min(rs)<=len(ranked) else 0}
    weights=relevances or {t:1 for t in target}
    for k in ks:
        found=target&set(ranked[:k]); result[f'recall@{k}']=len(found)/len(target); result[f'hit@{k}']=int(bool(found))
        dcg=sum((2**weights.get(t,0)-1)/np.log2(i+2) for i,t in enumerate(ranked[:k]))
        ideal=sum((2**w-1)/np.log2(i+2) for i,w in enumerate(sorted(weights.values(),reverse=True)[:k]))
        result[f'ndcg@{k}']=dcg/ideal if ideal else 0
    return result

def bootstrap_paired(frame,value,repeats=2000,seed=0):
    """Resample tasks; aggregate all rows of sampled tasks (step-weighted estimand)."""
    grouped=frame.groupby('task_id')[value].agg(['sum','count'])
    if not len(grouped): return dict(n_tasks=0,n_samples=0,mean=None,ci95=[None,None])
    sums=grouped['sum'].to_numpy(); counts=grouped['count'].to_numpy(); rng=np.random.default_rng(seed)
    estimates=[]
    for _ in range(repeats):
        ix=rng.integers(0,len(grouped),len(grouped)); estimates.append(sums[ix].sum()/counts[ix].sum())
    return dict(n_tasks=len(grouped),n_samples=int(counts.sum()),mean=float(sums.sum()/counts.sum()),ci95=np.quantile(estimates,[.025,.975]).tolist())

def inertia_metrics(ranked,base_ranked,targets,previous,old,group,ks=(1,3,5,10)):
    pos={t:i+1 for i,t in enumerate(ranked)}; bp={t:i+1 for i,t in enumerate(base_ranked)}
    pr=min([pos[t] for t in previous],default=0); bpr=min([bp[t] for t in previous],default=0)
    tr=min(pos[t] for t in targets); btr=min(bp[t] for t in targets)
    promotion=bpr-pr if previous else 0; demotion=tr-btr
    event=group=='switch' and promotion>0 and demotion>0
    d=dict(previous_rank=pr,base_previous_rank=bpr,previous_promotion=promotion,reference_demotion=demotion,inertia_rank=int(event),previous_overtakes=int(event and pr<tr and bpr>=btr))
    for k in ks:
        bh=bool(set(base_ranked[:k])&set(targets)); hh=bool(set(ranked[:k])&set(targets))
        d.update({f'gain@{k}':int(not bh and hh),f'harm@{k}':int(bh and not hh),f'base_hit@{k}':int(bh),f'previous_exposure@{k}':int(bool(set(previous)&set(ranked[:k]))),f'old_count@{k}':len(set(old)&set(ranked[:k])),f'old_fraction@{k}':len(set(old)&set(ranked[:k]))/min(k,len(ranked)),f'inertia_exit@{k}':int(event and bh and not hh)})
    return d
