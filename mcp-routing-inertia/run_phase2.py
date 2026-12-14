import argparse
from routing_inertia.common import ROOT,load

def main():
    p=argparse.ArgumentParser(); p.add_argument('stage',choices=['preflight','exp7','exp8','exp9','stats','llm','reports']); p.add_argument('--config',default='configs/phase2_full.json'); p.add_argument('--name',default='main'); p.add_argument('--experiment',default='exp7'); p.add_argument('--resume',action='store_true'); p.add_argument('--mode',default='smoke')
    a=p.parse_args(); cfg=load(ROOT/a.config)
    if a.stage=='preflight':
        from routing_inertia.phase2.preflight import run
        print(run(cfg))
    elif a.stage in ['exp7','exp8','exp9']:
        from routing_inertia.phase2.engine import run
        run(a.stage,cfg,a.name,a.resume)
    elif a.stage=='stats':
        from routing_inertia.phase2.statistics import analyze
        analyze(a.experiment,a.name,cfg)
    elif a.stage=='llm':
        from routing_inertia.phase2.llm import run
        run(cfg,a.name,a.mode,a.resume)
    else:
        from routing_inertia.phase2.reporting import generate
        generate(cfg)

if __name__=='__main__': main()
