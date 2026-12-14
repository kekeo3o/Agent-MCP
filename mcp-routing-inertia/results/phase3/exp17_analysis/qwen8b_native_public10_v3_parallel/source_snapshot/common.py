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
from ..common import ROOT, PROCESSED, RAW, load, dump
from ..phase2.core import bootstrap, holm, digest
from ..data import server_map

REPORT=ROOT/'reports/phase3'
RESULT=ROOT/'results/phase3'
CFG=ROOT/'configs/phase3.json'

def start(exp,name,cfg):
    out=RESULT/exp/name
    if not out.resolve().is_relative_to(RESULT.resolve()): raise ValueError('Invalid run directory')
    if (out/'run_config.json').exists(): raise FileExistsError('Immutable run: choose new name')
    out.mkdir(parents=True,exist_ok=True)
    sources=list(pathlib.Path(__file__).parent.glob('*.py'))
    dump(out/'run_config.json',dict(config=cfg,created_unix=time.time(),platform=platform.platform(),git_commit=None,
        source_sha256={str(p.relative_to(ROOT)):digest(p) for p in sources},
        data_sha256={p.name:digest(p) for p in PROCESSED.glob('atlas_*.json')},
        dependencies={d.metadata['Name']:d.version for d in importlib.metadata.distributions()}))
    for p in sources:
        target=out/'source_snapshot'/p.name; target.parent.mkdir(exist_ok=True); shutil.copyfile(p,target)
    logging.basicConfig(level=logging.INFO,handlers=[logging.FileHandler(out/'execution.log',encoding='utf8'),logging.StreamHandler()],format='%(asctime)s %(message)s',force=True)
    return out

def catalog():
    schemas=load(PROCESSED/'atlas_schemas.json'); mapping=server_map()
    rows=[]
    counts=pd.Series(list(mapping.values())).value_counts().to_dict()
    for name,schema in schemas.items():
        server=mapping.get(name)
        prefix=(server+'_') if server else None
        function=name[len(prefix):] if prefix and name.startswith(prefix) else None
        rows.append(dict(tool_id=name,tool_name=name,server_id=server,server_name=server,function_name=function,
            tool_description=schema.get('description'),parameter_schema=json.dumps(schema.get('inputSchema',{}),ensure_ascii=False),
            server_tool_count=counts.get(server),mapping_source='official gist grouped list 259f677da2a46a3c8abbb50bed6fc28c96340ec4',
            reliable=server is not None,function_prefix_verified=function is not None,server_semantics='logical catalog group; runtime instance/provider unverified'))
    return schemas,mapping,pd.DataFrame(rows)

def inputs():
    from ..phase2.core import dataset
    tasks,schemas,samples=dataset({})
    return tasks,schemas,{(s['task_id'],s['step_id']):s for s in samples}

def context(sample,task,mapping):
    old=set(sample['previous_tools']); seen=set(sample['unique_previous_tools']); refs=set(sample['reference_next_tool_set'])
    oldservers={mapping[x] for x in old}; targetservers={mapping[x] for x in refs}; seenservers={mapping[x] for x in seen}
    return dict(old=old,seen=seen,refs=refs,oldservers=oldservers,targetservers=targetservers,
        menu_size=len(task['enabled_tools']),group=sample['switch_subgroup'],
        revisit_server=bool(targetservers&seenservers),unseen_server=bool(targetservers-seenservers),
        revisit_tool=bool(refs&seen),unseen_tool=bool(refs-seen),step_id=sample['step_id'])

def estimate(g,values,cfg):
    return bootstrap(np.asarray(values,dtype=float),g.task_id.to_numpy(),cfg['bootstrap_repeats'],cfg['seed'])

def finish(out,frame,summary,ci,metrics):
    frame.to_parquet(out/'per_sample_results.parquet',index=False)
    summary.to_csv(out/'summary.csv',index=False); ci.to_csv(out/'bootstrap_ci.csv',index=False)
    dump(out/'metrics.json',metrics)
    logging.info('Completed rows=%d',len(frame))

def audit_prior():
    REPORT.mkdir(parents=True,exist_ok=True); p=REPORT/'prior_artifact_hashes.json'
    if p.exists(): return load(p)
    rows={}; reviewed=[]
    roots=[ROOT/'reports',ROOT/'results']
    for root in roots:
        for f in sorted(root.rglob('*')):
            if not f.is_file() or 'phase3' in f.parts: continue
            rows[str(f.relative_to(ROOT))]=dict(sha256=digest(f),bytes=f.stat().st_size)
            if f.suffix=='.md':
                text=f.read_text(encoding='utf8'); reviewed.append(dict(path=str(f.relative_to(ROOT)),chars=len(text),first_paragraphs=text[:1200]))
    dump(p,rows); dump(REPORT/'prior_report_review.json',reviewed)
    dump(REPORT/'phase3_start.json',dict(time=time.time(),reviewed_reports=len(reviewed),preserved_files=len(rows)))
    return rows

def verify_prior():
    manifest=load(REPORT/'prior_artifact_hashes.json')
    mismatches=[p for p,v in manifest.items() if not (ROOT/p).exists() or digest(ROOT/p)!=v['sha256']]
    result=dict(files=len(manifest),mismatches=mismatches)
    dump(REPORT/'prior_preservation.json',result); return result
