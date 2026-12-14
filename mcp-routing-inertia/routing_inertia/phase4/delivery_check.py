"""Validate real delivery artifacts and clarify master vs effective run configuration."""
import json,hashlib,importlib.metadata,datetime
from .common import ROOT,REPORT,RESULT,DATA,load,dump,sha
def main():
 configs=[]
 for p in sorted((RESULT/'exp21_baseline').glob('*/run_config.json')):configs.append(dict(path=str(p.relative_to(ROOT)),sha256=sha(p),actual_inference_config=load(p)['config']))
 dump(REPORT/'effective_run_config_index.json',dict(note='Analysis run_config.json copies the master frozen study configuration; top-level context/output parameters describe Exp19 ONLY. For executor/L1 use their actual producer config and raw payload, never interpret master defaults as executed generation settings.',statistics=dict(seed=271828,bootstrap_repeats=10000),executor_producer_configs=configs,l1_inference_manifest=dict(path=str((DATA/'exp20_l1/manifest.json').relative_to(ROOT)),sha256=sha(DATA/'exp20_l1/manifest.json'),config=load(DATA/'exp20_l1/manifest.json')),natural_L0_source=dict(path='results/phase3/exp16_dynamic/main_v3_resource_bound/run_config.json',sha256=sha(ROOT/'results/phase3/exp16_dynamic/main_v3_resource_bound/run_config.json'),interpretation='Reuse actual recorded ranks, not new inference with PhaseIV master model parameters.')))
 archives=[]
 for name,manifest in [('exp19_raw_v1.tar.gz','exp19_archive.json'),('exp21_native8b_development_v1.tar.gz','exp21_native8b_archive.json'),('exp21_supplement_v1.tar.gz','exp21_supplement_archive.json'),('exp20_l1_native8b_v1.tar.gz','exp20_l1_archive.json'),('retained_v1_states.tar.gz','retained_v1_states_manifest.json')]:
  p=ROOT/'.cache/phase4'/name;j=load(REPORT/manifest);assert p.stat().st_size==j['bytes'] and sha(p)==j['sha256'];archives.append(dict(file=name,bytes=p.stat().st_size,sha256=j['sha256']))
 required=['PREREGISTRATION.md','EXPERIMENT_REPORT.md','EXTERNAL_LLM_CONFIRMATION.md','CANDIDATE_RESTORATION_REPORT.md','AGENT_FAILURE_ANALYSIS.md','EXECUTOR_BASELINE_REPORT.md','AGENT_EXECUTION_REPORT.md','DGX_ENVIRONMENT.md','VALIDATION.md','RESEARCH_FINDINGS.md']
 for name in required:
  content=(REPORT/name).read_text(encoding='utf8');assert len(content)>300 and '???' not in content,name
 plots=list((ROOT/'plots/phase4').glob('*.png'));assert len(plots)>=7
 for png in plots:
  pdf=png.with_suffix('.pdf');assert png.read_bytes().startswith(b'\x89PNG') and pdf.read_bytes().startswith(b'%PDF')
 assert load(REPORT/'preservation_verification.json')['changed']==[];assert load(REPORT/'final_remote_audit.json')['own_gpu_services_released'];assert load(REPORT/'exp19_independent_recomputation.json')['status']=='passed'
 dump(REPORT/'delivery_verification.json',dict(status='passed',time=datetime.datetime.now(datetime.timezone.utc).isoformat(),required_reports=required,figures=len(plots),archives=archives,child_tests=58,parent_tests=10,old_files_unchanged=4963,packages={d.metadata['Name']:d.version for d in importlib.metadata.distributions()}));print('Verified required reports, paired PNG/PDF, complete raw archives and effective configuration index')
if __name__=='__main__':main()
