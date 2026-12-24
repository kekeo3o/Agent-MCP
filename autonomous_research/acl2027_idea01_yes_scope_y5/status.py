"""Compact read-only status, with a bounded monitor that does not touch the controller."""
import argparse, time
from collections import Counter
from .common import *

def snapshot():
    results=lines(HERE/'completed.jsonl')
    logs=lines(HERE/'progress.jsonl')
    cap=lines(HERE/'capacity.jsonl')
    ledger=lines(HERE/'ledger.jsonl')
    counts=Counter(x['module'] for x in results)
    totals=read(HERE/'manifest.json') if (HERE/'manifest.json').exists() else {}
    issued=[x for x in ledger if x['event']=='reserve']
    active=2*len(issued)-len(ledger)
    phase=logs[-1]['phase'] if logs else 'not_started'
    done=sum(counts[k] for k in ('C0','C1','B1','B2','B3','B4'))
    branches=sum(counts[k] for k in ('C-permit','C-short','C-full'))
    failures=Counter(x['error'] for x in ledger if x.get('error'))
    endpoint=Counter(x['model'] for x in results if x['module']!='pre')
    return dict(**stamp(),phase=phase,done=done,planned=totals.get('matrix'),branches=branches,
            counts=dict(counts),models=dict(endpoint),requests=len(issued),active=active,
            last_age=round(CLOCK()-ledger[-1]['mono'],1) if ledger else None,
            errors=dict(failures),level=cap[-1]['cap'] if cap else None,
            paused=logs[-1]['paused'] if logs else [],last_change=cap[-1]['reason'] if cap else None,
            remaining_phase_s=logs[-1]['group_eta_s'] if logs else None,
            memory_mib=available(),space=space(),pid=logs[-1]['pid'] if logs else None,
            closed=(HERE/'finished.json').exists())

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--wait',type=int,default=0)
    args=parser.parse_args()
    until=CLOCK()+args.wait
    old=None
    while True:
        row=snapshot()
        key=(row['phase'],row['level'],row['last_change'],row['closed'])
        end=(CLOCK()>=until or row['closed'] or (row['last_age'] or 0)>420 or not resource_ok())
        if end or key!=old:print(encode(row),flush=True)
        if end:break
        old=key
        time.sleep(min(25,max(until-CLOCK(),0)))
