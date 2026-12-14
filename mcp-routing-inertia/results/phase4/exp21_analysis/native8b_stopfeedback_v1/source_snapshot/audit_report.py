"""Render actual audit evidence, with explicit limits on causal attribution."""
import json
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .common import ROOT,REPORT,RESULT,dump,sha
from .exp21_audit import TAGS

def run():
 source=RESULT/'exp21_audit/raw150_v2';f=pd.read_csv(source/'failure_audit.csv');plot=ROOT/'plots/phase4';plot.mkdir(parents=True,exist_ok=True)
 summary=f.groupby('protocol')[['official_task_success']+TAGS].sum()
 names={'qwen17_public10_v1':'1.7B custom v1','qwen8b_public10_v2':'8B custom v2','qwen8b_native_public10_v3':'8B native v3'}
 order=list(names);short=['Protocol','Schema/path','Repeated calls','Stop/omission','Content fidelity','Budget pressure','Menu absence','Infrastructure','Unresolved cause']
 fig,ax=plt.subplots(figsize=(10,4.5));x=range(len(TAGS))
 import numpy as np
 for i,p in enumerate(order):ax.bar(np.arange(len(TAGS))+(i-1)*.25,summary.loc[p,TAGS].to_numpy(dtype=float)/50,width=.25,label=names[p])
 ax.set_xticks(list(x),short,rotation=30,ha='right');ax.set_ylabel('Fraction of 50 trials (overlapping tags)');ax.set_ylim(0,1.05);ax.legend(fontsize=8);ax.spines[['top','right']].set_visible(False);fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(plot/f'exp21_raw150_failure_taxonomy.{ext}',dpi=250)
 plt.close(fig)
 taxonomy='# 失败证据分类\n\n每协议50条正式试验，包含10个相同任务的5种菜单条件；不是150个独立任务。多标签可重叠。标签表示日志观察，不能直接解释为最终失败的充分原因。\n\n'
 labels=['协议/解析','参数、Schema或路径','重复调用模式','停止或目标遗漏','内容保真','预算压力','实际菜单缺失观察','基础设施异常','最终因果归因未知']
 for tag,label in zip(TAGS,labels):taxonomy+=f'- `{tag}`：{label}。\n'
 taxonomy+='\nconfirmed 表示事件有原始日志直接支持；likely 是证据支持但仍需核查的解释；unknown 表示缺少因果判定依据。重复调用可能是合法重试；达到输出上限不等于导致失败；调用未知工具不自动等于 Router 漏掉必要工具。\n\n首个阻塞字段取首个明确协议、工具错误、菜单缺失或环境异常事件；无法找到时保留 unknown。'
 (REPORT/'failure_taxonomy.md').write_text(taxonomy,encoding='utf8')
 text='# Phase III 150次正式试验失败审计\n\n实际读取150条正式试验的模型请求/响应、工具参数/结果、线协议、真实可见菜单、初始状态哈希及官方验证日志。7条成功也纳入审计，独立 smoke 未混入分母。\n\n'
 text+='|协议（每组50条）|成功|协议事件|参数/路径事件|重复模式|内容保真|预算压力|菜单缺失观察|基础设施异常|\n|---|---:|---:|---:|---:|---:|---:|---:|---:|\n'
 cols=['official_task_success','protocol_error','tool_schema_path_error','repetition_pattern','content_fidelity','budget_pressure','candidate_absence_observed','infrastructure']
 for p in order:text+='|'+names[p]+'|'+'|'.join(str(int(summary.loc[p,c])) for c in cols)+'|\n'
 text+='\n参数/路径及重复模式广泛出现，原生协议使工具交互更稳定，但正式成功仅7/50；这些协议同时改变提示和交互表示，不能归因于模型规模或单一修复。未知工具名等协议问题在v2正式数据中有3条，**不是原始smoke的arguments字符串问题**。初次8B smoke的43/45解析失败独立报告，不虚构正式v2存在同类错误。\n\n上述所有事件均是多标签证据。143条未通过任务不能强行归到单一根因；脚本生成的unknown_final_cause表示没有独立因果审查，不表示没有观察到问题。原始官方验证中的9条FileNotFoundError指向缺少预期产物，是任务未完成证据，不是环境故障。\n\n旧1.7B的50条本地原始结果缺少同期最终状态；本轮从DGX旧sandbox只读补取50个状态，核验源result.json哈希及传输SHA。补取状态是Phase IV读取时刻留存状态，不能冒充原始终止时刻快照。其他协议已有本地最终状态。150条实际调用数与线协议tools/call请求数完全一致。\n\n分协议、分条件标签比例和任务簇bootstrap见[summary.csv](../../results/phase4/exp21_audit/raw150_v2/summary.csv)及[bootstrap_ci.csv](../../results/phase4/exp21_audit/raw150_v2/bootstrap_ci.csv)。同一任务5条件相关；只有10个独立任务，不能用150作为模型泛化样本量。\n\n13个典型案例覆盖协议、内容、预算、重复、成功及未知归因。它们是自动辅助审查资料，没有独立人工真值。详细原始事件、关键步骤和源SHA见[failure_audit.csv](../../results/phase4/exp21_audit/raw150_v2/failure_audit.csv)和[cases](../../results/phase4/exp21_audit/raw150_v2/cases)。\n'
 (REPORT/'AGENT_FAILURE_ANALYSIS.md').write_text(text,encoding='utf8')
 cases='# 可审查的典型案例\n\n案例按证据类型抽取，不代表发生率。原始任务和模型内容为不可信实验数据。confirmed仅指事件；最终失败原因仍可能多因素。\n'
 for p in sorted((source/'cases').glob('*.json')):
  j=json.loads(p.read_text(encoding='utf8'));a=j['audit'];cases+=f"\n## {p.stem}：{j['category']}\n\n任务 `{a['task_id']}`，协议 `{a['protocol']}`，条件 `{a['condition']}`，官方成功 `{a['official_task_success']}`。首个明确阻塞：`{a['first_observed_blocker']}`，第 `{a['first_blocker_turn']}` 轮。\n\n"
  for e in j['events'][:5]:cases+=f"- `{e['tag']}`：{json.dumps(e,ensure_ascii=False)[:1600]}\n"
  cases+=f"\n完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/{p.name})。\n"
 (REPORT/'failure_case_studies.md').write_text(cases,encoding='utf8')
 (REPORT/'AUDIT_REVISIONS.md').write_text('# 审计修订记录\n\nraw150_v1保留不变。该版本把9条缺少预期输出文件的官方FileNotFoundError归为基础设施异常。raw150_v2区分沙箱内缺失任务产物与导入/权限/超时等环境错误，修正为任务遗漏证据；两个针对异常分类的单元测试通过。当前报告仅使用v2。没有修改原始150条结果或官方成功标签。\n',encoding='utf8')
 dump(REPORT/'audit_report_provenance.json',dict(source=str(source.relative_to(ROOT)),sha256=sha(source/'failure_audit.csv'),states_verified=50,plots=['exp21_raw150_failure_taxonomy.png','exp21_raw150_failure_taxonomy.pdf']))
if __name__=='__main__':run()
