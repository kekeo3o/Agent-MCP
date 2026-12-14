import argparse
import json
from routing_inertia.common import ROOT,load,dump

def main():
    p=argparse.ArgumentParser(); p.add_argument('stage',choices=['profile','history','toolret','analyze','reports']); p.add_argument('--config',default='configs/full.json'); p.add_argument('--run-name',default=None); p.add_argument('--toolret-run-name',default='toolret_full')
    a=p.parse_args(); c=load(ROOT/a.config)
    if a.stage=='profile':
        from routing_inertia.data import atlas,toolret
        from routing_inertia.common import setup_run
        out=setup_run(a.run_name or 'exp0',c)
        atlas_profile=atlas(out); toolret_profile=toolret(out)
        print(json.dumps(atlas_profile,ensure_ascii=True,indent=2)); print(json.dumps(toolret_profile,ensure_ascii=True,indent=2)[:2000])
        dump(out/'metrics.json',dict(status='completed',atlas_tasks=atlas_profile['tasks_parsed'],toolret_queries=toolret_profile['queries']))
        (out/'dataset_profile.md').write_text('# 实际公开数据画像\n\n## MCP-Atlas\n\n```json\n'+json.dumps(atlas_profile,ensure_ascii=False,indent=2)+'\n```\n\n## ToolRet\n\n```json\n'+json.dumps({k:v for k,v in toolret_profile.items() if k not in ['query_example','tool_example']},ensure_ascii=False,indent=2)+'\n```\n',encoding='utf-8')
    elif a.stage=='history':
        from routing_inertia.experiment import run_history
        run_history(c,a.run_name or 'atlas_full')
    elif a.stage=='toolret':
        from routing_inertia.toolret_experiment import run_toolret
        run_toolret(c,a.run_name or 'toolret_full')
    elif a.stage=='analyze':
        from routing_inertia.analysis import analyze
        analyze(c,a.run_name or 'atlas_full')
    elif a.stage=='reports':
        from routing_inertia.report import generate
        generate(a.run_name or 'atlas_full',a.toolret_run_name)

if __name__=='__main__': main()
