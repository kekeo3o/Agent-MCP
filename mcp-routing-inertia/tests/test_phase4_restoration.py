"""Check actual diagnostic menu/prefix equivalence rather than imagined success."""
import json
from pathlib import Path
from collections import defaultdict
R=Path(__file__).resolve().parents[1]
def load(p):return json.loads((R/p).read_text(encoding='utf8'))
def test_actual_same_slot_and_true_candidate_menus():
 panel=load('results/phase4/exp20/natural_visibility_v1/rescue_panel_manifest.json')['states']
 assert len(panel)==180
 for s in panel:
  m=s['menus'];b=m['B'];assert len(b)==len(set(b))==5
  for group in ['B','C','D','E']:
   if m[group] is not None:assert len(m[group])==5 and len(set(m[group]))==5 and set(m[group])<=set(m['A'])
  if s['tool_category']=='exit':
   assert not set(b)&set(s['reference_tools']);assert set(m['C'])&set(s['reference_tools']);assert [i for i,(x,y) in enumerate(zip(b,m['C'])) if x!=y]==[4]
   if m['D'] is not None:assert [i for i,(x,y) in enumerate(zip(b,m['D'])) if x!=y]==[4]
  else:assert b==m['C']==m['D']
def test_actual_l1_common_messages_and_no_target_payload_fields():
 metadata=load('data/processed/phase4/exp20_l1/metadata.json');jobs=[json.loads(s) for s in (R/'data/processed/phase4/exp20_l1/jobs.jsonl').read_text(encoding='utf8').splitlines()];assert len(jobs)==len(metadata)==300;states=defaultdict(set)
 for m,j in zip(metadata,jobs):
  assert j['job_id']==m['job_id'];assert set(j)=={'job_id','payload'};assert set(j['payload'])=={'model','messages','tools','temperature','seed','max_tokens'};states[m['state_id']].add(json.dumps(j['payload']['messages'],sort_keys=True))
 assert len(states)==60 and all(len(v)==1 for v in states.values())
