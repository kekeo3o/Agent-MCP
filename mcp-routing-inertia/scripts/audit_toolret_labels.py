"""ID/document alignment without changing any native relevance label."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from routing_inertia.common import PROCESSED,dump
tools=pd.read_parquet(PROCESSED/'toolret_tools.parquet'); queries=pd.read_parquet(PROCESSED/'toolret_queries.parquet')
docs={}; invalid=[]
for r in tools.itertuples():
    try: docs[r.id]=json.loads(r.documentation)
    except (ValueError,TypeError): invalid.append(r.id); docs[r.id]=r.documentation
mismatch=[]; n=0; name_differences=[]; missing_name=[]; source_counts={}
for r in queries.itertuples():
    for label in json.loads(r.labels):
        n+=1
        actual=docs.get(label['id']); labelled=label['doc']
        if actual!=labelled:
            mismatch.append(dict(query_id=r.id,tool_id=label['id'])); source_counts[r.source_config]=source_counts.get(r.source_config,0)+1
        if isinstance(actual,dict) and isinstance(labelled,dict) and actual.get('name') is not None and labelled.get('name') is not None:
            if actual['name']!=labelled['name']: name_differences.append(dict(query_id=r.id,tool_id=label['id'],label_name=labelled['name'],corpus_name=actual['name']))
        else: missing_name.append(dict(query_id=r.id,tool_id=label['id']))
result=dict(label_records=n,label_doc_id_content_mismatches=len(mismatch),mismatches=mismatch,mismatch_by_source=source_counts,name_difference_count=len(name_differences),name_differences=name_differences,labels_without_comparable_name=len(missing_name),non_json_tool_documentation=invalid,duplicate_documentation_strings=int(tools.documentation.duplicated().sum()),duplicate_id_count=int(tools.id.duplicated().sum()),label_policy='Preserve native label IDs and relevance even for mismatches; no reannotation or automatic exclusion.')
dump(PROCESSED/'toolret_label_audit.json',result)
print(json.dumps({k:v for k,v in result.items() if k not in ['mismatches','name_differences']},ensure_ascii=True))
