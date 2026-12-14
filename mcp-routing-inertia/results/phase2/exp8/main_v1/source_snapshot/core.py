import hashlib
import importlib.metadata
import json
import logging
import pathlib
import platform
import shutil
import time
import numpy as np
import pandas as pd
from ..common import ROOT,PROCESSED,load,dump

P2=ROOT/'results/phase2'; REPORT=ROOT/'reports/phase2'
def digest(p):
    with pathlib.Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def key(*parts): return hashlib.sha256(json.dumps(parts,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def source_hashes(): return {p.name:digest(p) for p in pathlib.Path(__file__).parent.glob('*.py') if p.name in ['history.py','engine.py','llm.py','core.py']}
def start_run(exp,name,cfg,resume=False):
    out=P2/exp/name
    if not out.resolve().is_relative_to(P2.resolve()): raise ValueError('Run path must stay inside phase2 results')
    out.mkdir(parents=True,exist_ok=True); manifest=out/'run_config.json'
    if manifest.exists():
        if not resume: raise FileExistsError('Existing run; explicitly use --resume or choose new name')
        old=load(manifest)
        if old['config']!=cfg: raise ValueError('Resume configuration mismatch')
        if old['engine_sources']!=source_hashes(): raise ValueError('Resume engine changed; preserve run and choose a new explicit condition/run')
    else:
        dump(manifest,dict(config=cfg,engine_sources=source_hashes(),created_unix=time.time(),platform=platform.platform(),dependencies={d.metadata['Name']:d.version for d in importlib.metadata.distributions()},data_sha256={p.name:digest(p) for p in PROCESSED.glob('atlas_*.json')},project_git_commit=None))
        for p in pathlib.Path(__file__).parent.glob('*.py'):
            dst=out/'source_snapshot'/p.name; dst.parent.mkdir(exist_ok=True); shutil.copyfile(p,dst)
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',handlers=[logging.FileHandler(out/'execution.log',encoding='utf-8'),logging.StreamHandler()],force=True)
    return out

def dataset(cfg):
    tasks=load(PROCESSED/'atlas_tasks.json'); schemas=load(PROCESSED/'atlas_schemas.json'); samples=load(PROCESSED/'atlas_samples.json')
    ids=sorted(t for t,v in tasks.items() if set(v['enabled_tools'])<=schemas.keys())
    if cfg.get('task_limit'): ids=ids[:cfg['task_limit']]
    allowed=set(ids); samples=[s for s in samples if s['task_id'] in allowed and s['step_id']>0]
    return {t:tasks[t] for t in ids},schemas,samples

def append_rows(path,rows):
    with pathlib.Path(path).open('a',encoding='utf-8') as f:
        for r in rows: f.write(json.dumps(r,ensure_ascii=False,default=lambda x:x.item() if isinstance(x,np.generic) else x.tolist() if isinstance(x,np.ndarray) else str(x))+'\n')

def checkpoint_keys(out):
    p=out/'completed_tasks.json'; return set(load(p)) if p.exists() else set()

def bootstrap(values,task_ids,repeats=2000,seed=0):
    f=pd.DataFrame({'task_id':np.asarray(task_ids),'v':np.asarray(values,dtype=float)}).dropna(); grouped=f.groupby('task_id').v.agg(['sum','count'])
    if not len(grouped): return dict(effect=None,ci_low=None,ci_high=None,p_value=None,n=0,n_tasks=0)
    a=grouped['sum'].to_numpy(); n=grouped['count'].to_numpy(); estimate=a.sum()/n.sum(); rng=np.random.default_rng(seed)
    idx=rng.integers(0,len(a),(repeats,len(a))); bs=a[idx].sum(axis=1)/n[idx].sum(axis=1)
    # Centered cluster-bootstrap null approximation, explicitly exploratory, no IID step test.
    p=(1+np.sum(np.abs(bs-estimate)>=abs(estimate)))/(repeats+1)
    return dict(effect=float(estimate),ci_low=float(np.quantile(bs,.025)),ci_high=float(np.quantile(bs,.975)),p_value=float(p),n=len(f),n_tasks=len(grouped))

def holm(frame,family='family'):
    frame=frame.copy(); frame['p_holm']=np.nan
    for _,g in frame.groupby(family):
        ix=g.dropna(subset=['p_value']).sort_values('p_value').index; m=len(ix); previous=0
        for j,i in enumerate(ix): previous=max(previous,min(1,float(frame.loc[i,'p_value'])*(m-j))); frame.loc[i,'p_holm']=previous
    return frame

def groups(f):
    yield 'overall',f
    for group in ['repeat','switch']: yield group,f[f['group']==group]
    for label in ['switch_same_server','switch_across_servers']: yield label,f[f.switch_subgroup==label]
    yield 'revisit',f[f.revisit.astype(bool)]
    yield 'unseen',f[f.unseen_target.astype(bool)]

def finish_rows(out,exp):
    f=pd.read_json(out/'rows.jsonl',lines=True)
    columns=[c for c in ['task_id','step_id','router','representation','condition','mapping_seed','repetition'] if c in f]
    duplicates=f.duplicated(columns,keep=False)
    if duplicates.any():
        for _,g in f[duplicates].groupby(columns,dropna=False):
            assert len(set(json.dumps(x,sort_keys=True) for x in g.ranking))==1,'Nonidentical checkpoint duplicate; do not silently deduplicate'
        dump(out/'checkpoint_duplicates.json',dict(identical_replayed_rows=int(f.duplicated(columns).sum()),policy='Only identical deterministic checkpoint replays collapsed'))
        f=f.drop_duplicates(columns,keep='first')
    f.to_parquet(out/'per_sample_results.parquet',index=False)
    link=out/({'exp7':'factorial_per_sample_results.parquet','exp8':'repetition_per_sample.parquet'}.get(exp,'raw_per_sample.parquet'))
    if not link.exists():
        try: link.hardlink_to(out/'per_sample_results.parquet')
        except OSError: shutil.copyfile(out/'per_sample_results.parquet',link)
    return f
