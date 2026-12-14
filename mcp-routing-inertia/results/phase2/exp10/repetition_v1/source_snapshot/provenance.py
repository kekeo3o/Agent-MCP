"""Strict resume guard for experiment-specific helpers beyond the shared engine."""
from pathlib import Path
from ..common import load,dump
from .core import P2,digest

def guard(out,files,resume=False):
    out=Path(out)
    if not out.resolve().is_relative_to(P2.resolve()): raise ValueError('Experiment path escapes Phase II results')
    files=[Path(p) for p in files]+[Path(__file__)]; hashes={p.name:digest(p) for p in files}; manifest=out/'inference_helper_sources.json'
    if manifest.exists():
        if load(manifest)!=hashes: raise ValueError('Inference helper changed; preserve old run and select a new explicit run name')
    else:
        if resume and (out/'rows.jsonl').exists(): raise ValueError('Existing partial run lacks helper-source guard; do not silently certify it')
        out.mkdir(parents=True,exist_ok=True); dump(manifest,hashes)
    return hashes
