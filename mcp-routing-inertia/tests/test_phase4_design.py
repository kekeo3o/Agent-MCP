"""Validate actual frozen public panel and leakage-relevant invariants."""
import json
from pathlib import Path
from collections import defaultdict
from routing_inertia.phase4.exp20_visibility import category
ROOT=Path(__file__).resolve().parents[1]

def load(p):return json.loads((ROOT/p).read_text(encoding='utf8'))

def test_actual_task_split_and_group_quotas():
 meta=load('data/processed/phase4/exp19/formal700_metadata.json');dev=load('data/processed/phase4/exp19/dev20_metadata.json');old=load('data/processed/phase3/dynamic_llm/local_evaluation_metadata.json')
 formal={r['task_id'] for r in meta};assert not formal&{r['task_id'] for r in dev};assert not formal&{r['task_id'] for r in old}
 groups=defaultdict(set)
 for r in meta:groups[r['group']].add((r['task_id'],r['step_id']))
 assert {k:len(v) for k,v in groups.items()}==dict(cross=400,same=200,repeat=100)
 assert {t for t,s in groups['same']}<={t for t,s in groups['cross']}

def test_actual_remote_envelopes_have_no_labels_or_future_fields():
 jobs=ROOT/'data/processed/phase4/exp19/formal700_jobs.jsonl'
 for line in jobs.open(encoding='utf8'):
  j=json.loads(line);assert set(j)=={'messages','allowed_ids','output_k','grammar','max_new_tokens','job_id'};assert j['output_k']==min(10,len(j['allowed_ids']));assert len(j['allowed_ids'])==len(set(j['allowed_ids']))

def test_actual_ao_and_menu_equality_in_matched_conditions():
 audit=load('data/processed/phase4/exp19/input_audit.json');g=defaultdict(list)
 for r in audit:g[(r['panel'],r['task_id'],r['step_id'],r['menu_seed'])].append(r)
 for rows in g.values():
  assert len(rows)==4;assert len({r['AO_sha256'] for r in rows})==1;assert len({r['menu_sha256'] for r in rows})==1;assert len({r['query_sha256'] for r in rows})==1

def test_visibility_categories_are_transitions_not_execution_outcomes():
 assert category(True,False)=='exit';assert category(False,True)=='gain';assert category(True,True)=='stable_hit';assert category(False,False)=='stable_miss'

def test_new_executor_tasks_disjoint_and_verifier_unique():
 j=load('data/processed/phase4/executor/manifest.json');dev=j['development'];hold=j['holdout'];assert len(dev)==10 and len(hold)==20;assert not {r['task_id'] for r in dev}&{r['task_id'] for r in hold};assert len({r['verifier_sha256'] for r in dev+hold})==30
