"""Balanced positive/negative real cases; no independent human adjudication claim."""
import json
import pandas as pd
from .common import ROOT,DATA,RESULT,REPORT,load,dump,h,sha
def main():
 source=RESULT/'exp19/analysis_v1';pairs=pd.read_parquet(source/'identity_pairs.parquet');tasks={t['task_id']:t for t in load(ROOT/'data/processed/phase3/dynamic/tasks.json')};out=RESULT/'exp19/case_review_v1';assert not out.exists();out.mkdir(parents=True);index=[]
 for model in ['qwen3_8b','mistral7b_v03']:
  for tag,column in [('gain','gain@5'),('harm','harm@5')]:
   f=pairs[(pairs.model==model)&(pairs.group=='cross')&(pairs[column]==1)].copy();f['hash']=f.apply(lambda r:h([271828,r.task_id,int(r.step_id),r.background,int(r.menu_seed)]),axis=1);f=f.sort_values('hash').drop_duplicates('task_id').head(5);assert len(f)==5
   for _,r in f.iterrows():
    task=tasks[r.task_id];case_id=f'case_{len(index)+1:03d}';record=dict(case_id=case_id,selection='Fixed hash,5CrossGain+5CrossHarm/model; not prevalence sample',model=model,event=tag,task_id=r.task_id,step_id=int(r.step_id),background=r.background,menu_seed=int(r.menu_seed),user_query=task['user_query'],actual_history_prefix=task['batches'][:int(r.step_id)],reference_next_tools=json.loads(r.reference_tools_json),baseline_ranking=json.loads(r.baseline_ranking_json),identity_ranking=json.loads(r.identity_ranking_json),actual_candidate_id_mapping=json.loads(r.candidate_mapping_json),full_true_schemas=task['schemas'],source_trace_id=task['source_trace_id'],source_pair_sha256=sha(source/'identity_pairs.parquet'),independent_human_review=False,causal_task_execution_effect='unknown')
    dump(out/(case_id+'.json'),record);index.append(dict(case_id=case_id,model=model,event=tag,task_id=r.task_id,step_id=int(r.step_id),background=r.background,menu_seed=int(r.menu_seed)))
 dump(out/'case_index.json',index);text='# Exp19可审查正反案例\n\n两个模型各按固定hash选5个Cross Gain及5个Cross Harm，共20个真实不同案例，不是发生率样本，也没有独立人工因果真值。保存真实任务、完整历史前缀、真实Schema、候选ID映射及配对Top10排名；没有当前或未来参数/反馈进入前缀。参考工具只作为审查标签。\n\n|案例|模型|事件|任务/步骤|\n|---|---|---|---|\n'
 for r in index:text+=f"|[{r['case_id']}](../../results/phase4/exp19/case_review_v1/{r['case_id']}.json)|{r['model']}|{r['event']}|{r['task_id']} / {r['step_id']}|\n"
 (REPORT/'EXP19_CASE_STUDIES.md').write_text(text,encoding='utf8')
if __name__=='__main__':main()
