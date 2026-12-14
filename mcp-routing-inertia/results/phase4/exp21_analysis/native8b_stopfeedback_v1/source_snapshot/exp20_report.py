"""Evidence-layered report: visibility and action prediction, no execution rescue."""
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .common import ROOT,REPORT,RESULT,load,dump,sha
def main():
 natural=RESULT/'exp20/natural_visibility_v1';l1=RESULT/'exp20_l1/analysis_v1';s=pd.read_csv(natural/'summary.csv');c=pd.read_csv(natural/'bootstrap_ci.csv');a=pd.read_csv(l1/'summary.csv');ac=pd.read_csv(l1/'bootstrap_ci.csv');plots=ROOT/'plots/phase4';plots.mkdir(parents=True,exist_ok=True)
 fig,axes=plt.subplots(1,2,figsize=(9,3.5));routers=['bm25','bge','hybrid'];x=np.arange(3)
 for ax,metric,label in zip(axes,['exit','server_exit'],['Reference tool exit','Target server exit']):
  g=s[(s.k==5)&(s.group=='cross')].set_index('router').loc[routers];other='gain' if metric=='exit' else 'server_gain';ax.bar(x-.18,100*g[metric],.36,label='Exit',color='#cc6677');ax.bar(x+.18,100*g[other],.36,label='Gain',color='#228833');ax.set_xticks(x,routers);ax.set_title(label+' / Cross');ax.set_ylabel('Event fraction (%)');ax.legend(fontsize=8);ax.spines[['top','right']].set_visible(False)
 fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(plots/f'exp20_natural_visibility.{ext}',dpi=250)
 plt.close(fig)
 fig,ax=plt.subplots(figsize=(6,3.5));g=a[a.tool_category=='exit'].set_index('condition').loc[['A','B','C','D','E']];ax.bar(np.arange(5),100*g.legal_reference_match,color=['#999999','#4477aa','#228833','#cc6677','#aa3377']);ax.set_xticks(np.arange(5),['A: All','B: History','C: Oracle','D: Matched','E: No identity']);ax.set_ylabel('Schema-valid reference action (%)');ax.set_title('L1 only: 26 Exit tasks; no MCP execution');ax.spines[['top','right']].set_visible(False);fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(plots/f'exp20_offline_action_matching.{ext}',dpi=250)
 plt.close(fig)
 text='# Candidate Restoration：分层证据报告\n\n最高完成层级为 **L1离线下一动作预测**。L0候选菜单已构建并审计；没有完成L2实际进度或L3任务续跑。8B执行器未通过公开任务AllTools门槛，不能把以下数字解释为真实Oracle Rescue成功率。\n\n## L0自然分布\n\n复算Phase III保留的Dynamic7855步、1390任务，三个固定检索器、K=3/5/10。读取真实原始排名，没有新训练或重新生成检索排名。仅使用F000→F100及F011→F111两个AO背景，与Exp19口径一致；原Phase III报告平均四种背景，数值不能直接混用。以下为Cross2106步/524任务，先在步骤内平均两背景，再做10000次任务bootstrap。\n\n|路由器|基线Hit5|身份后Hit5|净变化pp|工具Exit|工具Gain|Server Exit|Server Gain|\n|---|---:|---:|---:|---:|---:|---:|---:|\n'
 for r in s[(s.k==5)&(s.group=='cross')].itertuples():text+=f'|{r.router}|{100*r.base_hit:.3f}%|{100*r.identity_hit:.3f}%|{100*r.delta_hit:+.3f}|{100*r.exit:.3f}%|{100*r.gain:.3f}%|{100*r.server_exit:.3f}%|{100*r.server_gain:.3f}%|\n'
 text+='\n这是原保留分布中的统计，不是富集Exp19面板总体，也不是所有公开原始任务的无筛选总体。原排除规则未变。逐背景的Exit/Gain/Stable-hit/Stable-miss及Server类别在candidate_population.csv，分组独立任务数由原始task_id保留。\n\n每检索器按固定hash抽30个Exit任务、10个Gain、10个Stable-hit、10个Stable-miss，共180个菜单状态（跨检索器107个不同任务）。同一检索器内任务不重复。保持B/C/D/E的K=5；C将一个参考工具恢复到B的最后槽位，D同槽替换为按基线排名、描述长度、旧Server类别匹配的真实非参考候选，并保存seed0/1/2随机替换菜单。稳定类别C/D为显式无变化对照。A完整菜单仅作能力诊断。\n\n参考标签用于C的诊断菜单及D排除已标注参考；普通B/E排序、任务和历史未使用标签。不向Executor标记实验组、重要工具或目标参数。所有Schema为真实公开Schema，菜单差异保留完整字节。候选有用性只标plausible：成功参考调用并非已验证当前子目标必要性。替代路径及被替换槽位是否也必要均unknown，没有独立人工审核。v1 metrics内“labels enterC only”的过强措辞由本报告澄清为C/D构造，原run不覆盖。\n\n## L1真实生成的下一动作\n\n使用预选BM25的60个冻结状态，原始任务+最近两个已完成批次，参数/观察仅取前缀；不提供当前目标参数或未来结果。A/B/C/D/E的消息完全相同，只有工具菜单变化。全Schema、Qwen3-8B原生模板、FP16、temperature0、seed0、16k上下文、2048输出。任何组原生token计数超限，就在推理前共同排除该状态的五组；9状态排除，保留51个独立任务、255个实际评价尝试、191唯一payload。相同payload也实际重复生成，原始重复保留，统计只按任务，不当独立复制。\n\nExit保留26任务；Gain8、Stable-hit8、Stable-miss9。没有推理基础设施错误。用禁用外部引用的JSON Schema验证器检查结构；结构合法不等于参数语义正确。\n\n|Exit组|结构合法参考动作|分母|\n|---|---:|---:|\n'
 for r in a[a.tool_category=='exit'].itertuples():text+=f'|{r.condition}|{100*r.legal_reference_match:.3f}%|{r.tasks}|\n'
 text+='\n|比较（Exit条件性）|参考动作增量pp|任务bootstrap95%CI pp|\n|---|---:|---|\n'
 for r in ac[(ac.tool_category=='exit')&(ac.metric=='legal_reference_match')].itertuples():text+=f'|{r.contrast}|{100*r.effect:+.3f}|[{100*r.ci_low:.3f}, {100*r.ci_high:.3f}]|\n'
 text+='\nC−B及C−D均为+26.923pp，但这是**参考动作匹配**，不是进度或任务成功。Exit的B和D不含参考工具，零参考匹配在很大程度上由构造决定；C−D因此不能证明“恢复工具比其他工具更能推进任务”。D可能提供合理替代路径，尚未执行核验。C仍有19/26任务未输出结构合法参考动作；参考可见性不是充分条件。A只有4/26参考匹配，也不能因它未匹配就判定任务失败。\n\nL1探索三比较的Holm结果另存，未将其当预注册的真实进度比较。26个条件性Exit任务及共同上下文筛选限制外推；不能把自然Exit率与L1匹配增量相乘得到总体Agent成功率。正常重检索成本、真实替代路径、C−D进度特异性均未识别。\n\n## 尚不能给出的结论\n\nDynamic录制世界缺少可恢复live后端；不能以录制反馈冒充MCP返回。公开filesystem执行器仍有明显能力地板，故L2/L3和Exp21-C按门槛停止。本轮不声称发现候选退出导致实际任务失败，不宣称提出有效缓解方法或安全漏洞。下一项关键证据是合格冻结Executor上的真实状态、同K B/C/D/E配对进度验证，不能由更多排名或L1样本替代。\n\n原始菜单/源SHA见[natural_visibility_v1](../../results/phase4/exp20/natural_visibility_v1)，实际模型输出、Schema结构诊断、任务CI见[L1 analysis_v1](../../results/phase4/exp20_l1/analysis_v1)。所有L1 actual_execution=false，真实MCP调用数为0。\n'
 (REPORT/'CANDIDATE_RESTORATION_REPORT.md').write_text(text,encoding='utf8');dump(REPORT/'exp20_report_provenance.json',dict(natural_summary_sha256=sha(natural/'summary.csv'),l1_summary_sha256=sha(l1/'summary.csv'),highest_evidence_level='L1',live_rescue_status='blocked_executor_gate'))
if __name__=='__main__':main()
