"""Local PhaseIII status/report entry point; no hidden model launch or paid calls."""
import argparse
import json
from pathlib import Path
from .common import ROOT,load
def status():
    runs={
        'exp13':ROOT/'results/phase3/exp13/main_v2/metrics.json',
        'exp14':ROOT/'results/phase3/exp14/group_controls_v2/metrics.json',
        'qwen8b':ROOT/'results/phase3/exp15/qwen3_8b/combined_analysis_v2/metrics.json',
        'mistral7b':ROOT/'results/phase3/exp15/mistral7b_v03/combined_analysis_v2/metrics.json',
        'external_retrieval':ROOT/'results/phase3/exp16_dynamic/main_v3_resource_bound/metrics.json',
        'external_qwen8b':ROOT/'results/phase3/exp16/qwen3_8b/dynamic100_analysis/metrics.json',
        'agent1.7b':ROOT/'results/phase3/exp17_analysis/qwen17_public10_v1/metrics.json',
        'agent8b':ROOT/'results/phase3/exp17_analysis/qwen8b_public10_v2/metrics.json',
        'agent8b_native':ROOT/'results/phase3/exp17_analysis/qwen8b_native_public10_v3_parallel/metrics.json'}
    print(json.dumps({name:dict(status=load(path).get('status'),artifact=str(path.relative_to(ROOT))) if path.exists() else dict(status='no completed local analysis; remote state may differ') for name,path in runs.items()},indent=2))
parser=argparse.ArgumentParser();parser.add_argument('command',choices=['status','report']);args=parser.parse_args()
if args.command=='status':status()
else:
    from .reporting import run
    run()
