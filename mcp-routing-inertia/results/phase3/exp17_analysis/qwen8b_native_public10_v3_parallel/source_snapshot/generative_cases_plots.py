"""Actual 8B cases and scientific figures; no extrapolated tail ranks."""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .common import ROOT,REPORT,load,dump

BASE=ROOT/'results/phase3/exp15/qwen3_8b'
GROUPS=['repeat_tool','switch_same_server','switch_across_servers']
LABELS=['Repeat','Same server','Cross server']
def save(fig,name):
    out=ROOT/'plots/phase3';out.mkdir(parents=True,exist_ok=True);fig.tight_layout();fig.savefig(out/(name+'.png'),dpi=300,bbox_inches='tight');fig.savefig(out/(name+'.pdf'),bbox_inches='tight');plt.close(fig)

def plots():
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'font.family':'DejaVu Sans'})
    ci=pd.read_csv(BASE/'combined_analysis_v2/bootstrap_ci.csv')
    def values(metric):return ci[ci.metric==metric].set_index('subgroup').loc[GROUPS]
    fig,axes=plt.subplots(1,2,figsize=(9,3.5));x=np.arange(3)
    for j,(metric,label,color) in enumerate([('base_hit@5','No identity; fixed A/O','#9aa6b2'),('history_hit@5','Identity added','#386cb0')]):
        g=values(metric);axes[0].bar(x+(j-.5)*.32,g.effect*100,.3,label=label,color=color)
        axes[0].errorbar(x+(j-.5)*.32,g.effect*100,yerr=[100*(g.effect-g.ci_low),100*(g.ci_high-g.effect)],fmt='none',color='black',capsize=2)
    g=values('delta_hit@5');axes[1].bar(x,g.effect*100,color=['#4c956c','#bf7777','#bf7777']);axes[1].errorbar(x,g.effect*100,yerr=[100*(g.effect-g.ci_low),100*(g.ci_high-g.effect)],fmt='none',color='black',capsize=3);axes[1].axhline(0,color='gray',lw=.7)
    for ax in axes:ax.set_xticks(x,LABELS)
    axes[0].set_ylabel('Reference Hit@5 (%)');axes[1].set_ylabel('Identity effect (percentage points)');axes[0].legend(frameon=False,fontsize=8)
    fig.suptitle('Qwen3-8B: 500 steps / 300 tasks; unadjusted task-bootstrap 95% CI',fontsize=10);save(fig,'exp15_qwen8b_absolute_and_effect')
    fig,ax=plt.subplots(figsize=(6.5,3.5))
    for group,label,color in zip(GROUPS,LABELS,['#4c956c','#e49b3b','#386cb0']):
        g=ci[(ci.subgroup==group)&ci.metric.isin(['delta_hit@1','delta_hit@3','delta_hit@5','delta_hit@10'])].copy();g['k']=g.metric.str.extract(r'@(\d+)').astype(int);g=g.sort_values('k');ax.plot(g.k,100*g.effect,'-o',color=color,label=label)
    ax.axhline(0,color='gray',lw=.7);ax.set_xticks([1,3,5,10]);ax.set_xlabel('Requested K (effective K = min(K, menu size))');ax.set_ylabel('Identity effect on Reference Hit@K (pp)');ax.legend(frameon=False);save(fig,'exp15_qwen8b_budget_effect')
    fig,axes=plt.subplots(1,3,figsize=(10,3.3))
    for ax,metric,label in zip(axes,['delta_server_hit@5','delta_old_share@5','server_exit@5_observed'],['Target-server Hit@5 change (pp)','Old-server Top5 share change (pp)','Target-server exit event (%)']):
        g=values(metric);ax.bar(x,g.effect*100,color=['#4c956c','#e49b3b','#386cb0']);ax.errorbar(x,g.effect*100,yerr=[100*(g.effect-g.ci_low),100*(g.ci_high-g.effect)],fmt='none',color='black',capsize=2);ax.set_xticks(x,LABELS,rotation=20);ax.set_ylabel(label);ax.axhline(0,color='gray',lw=.7)
    save(fig,'exp15_qwen8b_server_visibility')
    summary=pd.read_csv(ROOT/'results/phase3/exp15_protocol_analysis/qwen3_8b_v1/summary.csv');summary=summary.set_index('protocol').loc[['legacy_top5_free','top10_free','top10_grammar']]
    fig,axes=plt.subplots(1,2,figsize=(8,3.3));labels=['Top5 free','Top10 free','Top10 grammar'];axes[0].bar(labels,summary['hit@5']*100,color='#386cb0');axes[0].set_ylabel('Reference Hit@5 (%)');axes[0].set_ylim(0,100);axes[1].bar(labels,summary.amortized_latency_seconds,color='#e49b3b');axes[1].set_ylabel('Amortized seconds per output');fig.suptitle('Fixed 20-task protocol diagnostic; main protocol chosen before outcomes',fontsize=10);save(fig,'exp15_protocol_diagnostic')
    c=pd.read_csv(ROOT/'results/phase3/exp15_censoring/qwen3_8b_v1/bootstrap_ci.csv');g=c[c.metric=='unused_entry_fraction_difference@5'].set_index('subgroup').loc[GROUPS]
    fig,ax=plt.subplots(figsize=(6.5,3.5));ax.bar(x,g.effect*100,color='#386cb0');ax.errorbar(x,g.effect*100,yerr=[100*(g.effect-g.ci_low),100*(g.ci_high-g.effect)],fmt='none',color='black',capsize=3);ax.set_xticks(x,[f'{label}\nn={int(n)}' for label,n in zip(LABELS,g.n)]);ax.axhline(0,color='gray',lw=.7);ax.set_ylabel('Unused-tool Top5 entry fraction:\nold server minus other servers (pp)');ax.set_title('Both candidate groups nonempty; descriptive, no semantic matching',fontsize=10);save(fig,'exp15_qwen8b_unused_entry_control')

def cases(model='qwen3_8b',case_dir='qwen8b',model_label='Qwen3-8B'):
    base=ROOT/'results/phase3/exp15'/model
    paired=pd.read_parquet(base/'combined_analysis_v2/identity_pairs.parquet');frame=pd.concat([pd.read_parquet(base/name/'per_sample_results.parquet') for name in ['common300_v1','extension200_v1']],ignore_index=True)
    index=frame.set_index(['task_id','step_id','menu_seed','condition']);tasks=load(ROOT/'data/processed/atlas_tasks.json')
    jobs={x['job_id']:x for x in map(json.loads,(ROOT/'data/processed/phase3/llm/formal500_top10.jsonl').read_text(encoding='utf8').splitlines())}
    masks=[('cross_reference_harm',(paired.subgroup=='switch_across_servers')&(paired['harm@5']>0)),
        ('cross_reference_gain',(paired.subgroup=='switch_across_servers')&(paired['gain@5']>0)),
        ('cross_joint_server_crowding',(paired.subgroup=='switch_across_servers')&(paired['crowd_server@5_observed']>0)),
        ('cross_unused_old_entry_without_reference_harm',(paired.subgroup=='switch_across_servers')&(paired['unused_old_new_count@5']>0)&(paired['harm@5']==0)),
        ('same_reference_harm',(paired.subgroup=='switch_same_server')&(paired['harm@5']>0)),
        ('same_reference_gain',(paired.subgroup=='switch_same_server')&(paired['gain@5']>0)),
        ('repeat_reference_gain',(paired.subgroup=='repeat_tool')&(paired['gain@5']>0)),
        ('cross_no_top5_change',(paired.subgroup=='switch_across_servers')&(paired['harm@5']==0)&(paired['gain@5']==0))]
    selection=[];seen=set()
    for category,mask in masks:
        count=0
        for _,row in paired[mask].sort_values(['task_id','step_id','pair','menu_seed']).iterrows():
            key=(row.task_id,int(row.step_id))
            if key in seen:continue
            selection.append((category,row));seen.add(key);count+=1
            if count==3:break
    selection=selection[:20];out=REPORT/'cases'/case_dir;out.mkdir(parents=True,exist_ok=True);lines=[f'# {model_label}实际配对案例','', '按预先列出的正反事件类别、task_id顺序抽取，最多每类3例，共20例。案例用于人工审查，不估计总体发生率。参考工具之外的路径尚未执行核验；Top10外名次未知。','']
    for number,(category,row) in enumerate(selection,1):
        low,high=row.pair.split('->');b=index.loc[(row.task_id,row.step_id,row.menu_seed,low)];h=index.loc[(row.task_id,row.step_id,row.menu_seed,high)]
        before=list(b.ranking);after=list(h.ranking)
        refs=list(b.reference_tools);previous=list(b.previous_tools)
        def ranks(names,rank):return {name:(rank.index(name)+1 if name in rank else None) for name in names}
        payloads={condition:jobs[record.job_id]['messages'] for condition,record in [(low,b),(high,h)]}
        record=dict(case_id=number,model=model,baseline_job_id=b.job_id,identity_job_id=h.job_id,category=category,task_id=row.task_id,step_id=int(row.step_id),subgroup=row.subgroup,menu_seed=int(row.menu_seed),pair=row.pair,
            original_task=tasks[row.task_id]['user_query'],actual_model_messages=payloads,completed_reference_prefix=tasks[row.task_id]['batches'][:int(row.step_id)],
            native_to_display_id=json.loads(b.candidate_mapping_json),reference_tools=refs,previous_tools=previous,
            baseline_ranking=before,identity_ranking=after,baseline_reference_rank=ranks(refs,before),identity_reference_rank=ranks(refs,after),
            baseline_previous_rank=ranks(previous,before),identity_previous_rank=ranks(previous,after),
            baseline_raw_output=b.raw_output,identity_raw_output=h.raw_output,unranked_policy='null=not observed inTop10,not rank11',alternative_paths_executed=False)
        dump(out/f'case_{number:03d}.json',record)
        lines.extend([f'## Case {number}: {category}',f'任务 `{row.task_id}`，step {int(row.step_id)}，{row.pair}，菜单种子{int(row.menu_seed)}。',f'参考工具：`{", ".join(refs)}`。前工具：`{", ".join(previous)}`。',f'参考名次：{ranks(refs,before)} → {ranks(refs,after)}。完整任务、历史、菜单及输出见 `case_{number:03d}.json`。',''])
    assert len(selection)==20
    (out/'INDEX.md').write_text('\n'.join(lines),encoding='utf8')
if __name__=='__main__':plots();cases()
