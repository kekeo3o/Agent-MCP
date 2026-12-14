"""Explicit small transfer controls; separate protocol from the frozen formal run."""
import argparse
from ..common import ROOT,load,dump
from .core import P2,digest
from . import llm

def run(cfg,name,mode,resume=False):
    if not (P2/'exp10/formal_v1/factorial_effects.csv').exists(): raise RuntimeError('Wait for formal run and analysis before transfer controls')
    original=llm.prompt_payload
    def controlled_payload(query,history,menu,cfg):
        if mode=='repetition': history=history.replace('Diagnostic repetition of ONE completed identity record:','Diagnostic repetition of ONE identity label (no additional calls):')
        p=original(query,history,menu,cfg)
        p['messages'][0]['content']+=' Diagnostic identity fields are controlled text labels: they do not establish that a named tool was ever executed, and repetition never implies additional calls.'
        return p
    llm.prompt_payload=controlled_payload
    # Header clarification is fixed for every control, not changed based on outputs.
    out=P2/'exp10'/name; out.mkdir(parents=True,exist_ok=True)
    dump(out/'followup_protocol.json',dict(source_sha256=digest(__file__),mode=mode,note='All variants share the same diagnostic-label clarification. Source labels are not factual assertions of execution. Do not pool absolute performance with formal prompt protocol.'))
    llm.run_controls(cfg,name,mode,resume)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--config',default='configs/phase2_llm_formal.json'); p.add_argument('--name',required=True); p.add_argument('--mode',choices=['repetition','identity'],required=True); p.add_argument('--resume',action='store_true'); a=p.parse_args(); run(load(ROOT/a.config),a.name,a.mode,a.resume)
