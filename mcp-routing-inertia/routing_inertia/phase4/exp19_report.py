"""Plot and report actual frozen two-model confirmation, including counterevidence."""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .common import ROOT,REPORT,RESULT,load,dump,sha
def main():
 out=RESULT/'exp19/analysis_v1';s=pd.read_csv(out/'summary.csv');s=s[s.population=='all_attempts'];ci=pd.read_csv(out/'bootstrap_ci.csv');primary=pd.read_csv(out/'primary_holm.csv');plots=ROOT/'plots/phase4';plots.mkdir(parents=True,exist_ok=True);models=['qwen3_8b','mistral7b_v03'];groups=['repeat','same','cross'];colors=['#4477aa','#ee7733']
 fig,axes=plt.subplots(2,2,figsize=(9,6))
 for col,model in enumerate(models):
  g=s[s.model==model].set_index('group').loc[groups];x=np.arange(3);axes[0,col].bar(x-.18,100*g['base_hit@5'],.36,label='No identity',color=colors[0]);axes[0,col].bar(x+.18,100*g['identity_hit@5'],.36,label='Identity',color=colors[1]);axes[0,col].set_ylim(0,100);axes[0,col].set_title(model);axes[0,col].set_xticks(x,['Repeat (100)','Same (200)','Cross (400)']);axes[0,col].set_ylabel('Reference Hit@5 (%)');axes[0,col].legend(fontsize=8)
  c=ci[(ci.population=='all_attempts')&(ci.model==model)&(ci.metric=='delta_hit@5')].set_index('group').loc[groups];y=100*c.effect;axes[1,col].errorbar(x,y,yerr=np.vstack([y-100*c.ci_low,100*c.ci_high-y]),fmt='o',color=colors[0],capsize=4);axes[1,col].axhline(0,color='grey',lw=1);axes[1,col].set_xticks(x,groups);axes[1,col].set_ylabel('Identity effect (pp), 95% task CI')
 for ax in axes.flat:ax.spines[['top','right']].set_visible(False)
 fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(plots/f'exp19_dynamic_absolute_and_effect.{ext}',dpi=250)
 plt.close(fig)
 fig,axes=plt.subplots(1,2,figsize=(9,3.6))
 for ax,model in zip(axes,models):
  g=s[(s.model==model)&(s.group=='cross')].iloc[0];x=np.arange(4);values=[g['harm@5'],g['gain@5'],g['server_exit@5'],g['server_gain@5']];ax.bar(x,100*np.array(values),color=['#cc6677','#228833','#cc6677','#228833']);ax.set_xticks(x,['Tool exit','Tool gain','Server exit','Server gain'],rotation=20);ax.set_title(model+' / Cross, 400 tasks');ax.set_ylabel('Event fraction (%)');ax.spines[['top','right']].set_visible(False)
 fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(plots/f'exp19_cross_exit_gain.{ext}',dpi=250)
 plt.close(fig)
 fig,ax=plt.subplots(figsize=(5.5,3.6))
 for model,color in zip(models,colors):
  g=s[(s.model==model)&(s.group=='cross')].iloc[0];ax.plot([1,3,5,10],[100*g[f'delta_hit@{k}'] for k in [1,3,5,10]],marker='o',label=model,color=color)
 ax.axhline(0,color='grey',lw=1);ax.set(xlabel='K',ylabel='Cross identity effect (pp)',xticks=[1,3,5,10]);ax.legend(fontsize=8);ax.spines[['top','right']].set_visible(False);fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(plots/f'exp19_cross_k_sensitivity.{ext}',dpi=250)
 plt.close(fig)
 report='# 独立数据强模型确认：Exp19实际结果\n\nDynamic的检索统计在Phase III已被观察；本轮是新增任务的生成式评估，不是完全未见的数据集。本轮与Atlas构成跨Benchmark验证，不能把同数据的切分当新Benchmark。\n\nDynamicMCPBench正式面板700步、469个独立任务；每模型Cross400任务/400步、Same200任务/200步、Repeat100任务/100步。同面板、两种固定排列、2×2身份/AO条件。每模型5600评价行、5138唯一生成，两模型共11200评价行、10276唯一生成，无非法输出。原100任务pilot和新20任务协议面板均任务级排除。\n\n主要估计量先在步骤内平均两种AO背景和两排列，再做10000次任务簇paired bootstrap（seed271828）；同任务Cross/Same对照有200个任务。Same条件化于这些匹配Cross任务，不能将不配对组均值相减当主对照。富集面板不等于自然比例总体。\n\n|模型|分组|基线Hit@5|身份后Hit@5|净效应pp|95%CI pp|Gain|Harm|\n|---|---|---:|---:|---:|---|---:|---:|\n'
 for model in models:
  for group in groups:
   r=s[(s.model==model)&(s.group==group)].iloc[0];c=ci[(ci.population=='all_attempts')&(ci.model==model)&(ci.group==group)&(ci.metric=='delta_hit@5')].iloc[0];report+=f"|{model}|{group}|{100*r['base_hit@5']:.3f}%|{100*r['identity_hit@5']:.3f}%|{100*c.effect:+.3f}|[{100*c.ci_low:.3f}, {100*c.ci_high:.3f}]|{100*r['gain@5']:.3f}%|{100*r['harm@5']:.3f}%|\n"
 report+='\n## 八项冻结主比较\n\n|模型|终点|效应pp|95%CI pp|Holm p|独立任务|\n|---|---|---:|---|---:|---:|\n'
 for r in primary.itertuples():report+=f'|{r.model}|{r.group}/{r.metric}|{100*r.effect:+.3f}|[{100*r.ci_low:.3f}, {100*r.ci_high:.3f}]|{r.p_holm:.6f}|{int(r.n_tasks)}|\n'
 report+='\n本轮没有复现Cross参考工具的净损害。两模型效应方向均为提升，Mistral Cross +6.188pp经八项校正仍显著；Qwen +3.125pp未通过该家族校正（p≈0.0606），不能说已证明无效应或稳健提升。Mistral Repeat提升也通过该家族校正。两模型任务内Cross−Same的CI均含0，不支持Server特异性。\n\nCross个体Harm仍有Qwen6.875%、Mistral6.250%，但Gain分别10.000%、12.438%，事件率不是净损害，更不是Agent失败率。目标Server退出分别3.125%和5.750%，进入更多，净效应为+1.625/+1.250pp。不能因退出事件非零就宣称任务不可完成；替代路径尚未核验。\n\n与Atlas上的Mistral负效应方向不同，说明数据/任务和模型存在异质性；这反对“所有较强LLM跨Benchmark普遍受害”的强假设。不能据此断言纯文本检索器缺陷是唯一机制，也不能将不同数据上的面板效应解释为干净的数据集因果效应。Dynamic的任务由成功录制轨迹派生、目标改写与参考路径筛选可能影响阶段线索。\n\n同一AO字段及菜单在配对条件逐字等价，身份删除不重新分配AO预算；候选沿用真实名称/描述/参数名压缩视图，完整Schema仅保留引用哈希。两个原生tokenizer逐输入审计通过，无超上下文截断。Top10外排名未知，只报MRR@K、可观察进出，不伪造全排名。valid-only与all-attempts完全一致，因为正式生成全部合法。\n\n探索性K、AO背景、spillover比较不纳入八项确认家族；大量探索比较须警惕多重比较。效应区间为未校正95%区间，p值使用中心化task-bootstrap近似，再作冻结家族Holm校正；最小未校正分辨率为1/10001。这不是随机化执行实验的因果检验。没有设定等效检验，不能作零效应证明。\n\n完整逐样本排名、输入、源SHA、主比较及诊断表见[analysis_v1](../../results/phase4/exp19/analysis_v1)。原始生成保留在各模型formal700_v1，归档SHA已核验。\n'
 (REPORT/'EXTERNAL_LLM_CONFIRMATION.md').write_text(report,encoding='utf8');dump(REPORT/'exp19_report_provenance.json',dict(summary_sha256=sha(out/'summary.csv'),primary_sha256=sha(out/'primary_holm.csv'),plots=['exp19_dynamic_absolute_and_effect','exp19_cross_exit_gain','exp19_cross_k_sensitivity']))
if __name__=='__main__':main()
