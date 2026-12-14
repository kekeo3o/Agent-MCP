"""Audit completed deliverables and preserve final code identity without Git."""
import hashlib,json,time
from pathlib import Path
import pyarrow.parquet as pq
from routing_inertia.phase3.common import ROOT,REPORT,verify_prior

def checksum(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def run():
    paths=['exp13/main_v2','exp13_semantic_matching/main_v1','exp14/main_v1','exp14/audited_names_v2','exp14/group_controls_v2','exp14_progress8b/main_v1','exp15/qwen3_8b/combined_analysis_v2','exp15/mistral7b_v03/combined_analysis_v2','exp15_mechanism/qwen3_8b_v1','exp15_progress/qwen3_8b_v1','exp16_dynamic/main_v3_resource_bound','exp16/qwen3_8b/dynamic100_analysis','exp17_analysis/qwen17_public10_v1','exp17_analysis/qwen8b_public10_v2','exp17_analysis/qwen8b_native_public10_v3_parallel']
    rows=[]
    for name in paths:
        folder=ROOT/'results/phase3'/name
        required=['summary.csv','metrics.json','bootstrap_ci.csv','run_config.json','execution.log'];sample=next((folder/n for n in ['per_sample_results.parquet','per_sample_results.csv'] if (folder/n).exists()),None)
        missing=[n for n in required if not (folder/n).exists()]
        if sample is None:missing.append('per_sample_results.parquet/csv')
        row=dict(run=name,missing=missing,files={})
        for file in [folder/n for n in required]+([sample] if sample else []):
            if file.exists():row['files'][file.name]=dict(bytes=file.stat().st_size,sha256=checksum(file))
        if sample and sample.suffix=='.parquet':row['sample_rows']=pq.ParquetFile(sample).metadata.num_rows
        rows.append(row)
    figures=[]
    for png in sorted((ROOT/'plots/phase3').glob('*.png')):figures.append(dict(stem=png.stem,png=png.exists(),pdf=png.with_suffix('.pdf').exists(),png_sha256=checksum(png),pdf_sha256=checksum(png.with_suffix('.pdf')) if png.with_suffix('.pdf').exists() else None))
    files=[p for pattern in ['routing_inertia/phase3/*.py','scripts/phase3*.py','configs/phase3*.json','requirements-phase3*','tests/test_phase3*.py','reports/phase3/source_snapshots/*.py'] for p in ROOT.glob(pattern) if p.is_file()]
    manifest={str(p.relative_to(ROOT)):checksum(p) for p in sorted(set(files))}
    integrity=[]
    for model,model_manifest in [('qwen3_8b','dgx_model_download_manifest.json'),('mistral7b_v03','mistral_model_download_manifest.json')]:
        for gpu in [1,2,3,4]:
            worker=ROOT/'results/phase3/exp15'/model/'formal500_4gpu_v1'/f'gpu{gpu}'
            identity=json.loads((worker/'inference/run_config.json').read_text())['identity']
            integrity.append(dict(model=model,gpu=gpu,source_matches=checksum(REPORT/'source_snapshots/infer_formal_20261209.py')==identity['script_sha256'],model_manifest_matches=checksum(REPORT/model_manifest)==identity['model_manifest_sha256'],jobs_match=checksum(worker/'jobs.jsonl')==identity['jobs_sha256']))
    (REPORT/'formal_model_source_integrity.json').write_text(json.dumps(integrity,indent=2))
    from scripts.phase3_audit_native_wire import run as audit_wire
    wire=audit_wire()
    documents=list(REPORT.glob('*.md'))+[ROOT/'README_PHASE3.md',ROOT/'RESEARCH_PLAN_PHASE3.md']
    result=dict(time=time.time(),prior_preservation=verify_prior(),analysis_runs=rows,scientific_figures=figures,formal_model_integrity=integrity,native_wire_integrity=wire,document_sha256={str(p.relative_to(ROOT)):checksum(p) for p in documents},git_commit=None,git_note='Git unavailable; no repository .git found at project/parent. Exact code SHA256 below.',source_sha256=manifest)
    (REPORT/'FINAL_DELIVERABLE_AUDIT.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(dict(runs=len(rows),missing={r['run']:r['missing'] for r in rows if r['missing']},figures=len(figures),prior=result['prior_preservation']),indent=2))
    assert not any(r['missing'] for r in rows) and not result['prior_preservation']['mismatches']
    assert all(f['pdf'] for f in figures) and all(r['source_matches'] and r['model_manifest_matches'] and r['jobs_match'] for r in integrity)
    return result
if __name__=='__main__':run()
