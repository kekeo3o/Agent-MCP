"""Compare only completed frozen-model panels; task-clustered intervals."""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from routing_inertia.phase3.common import ROOT

def run():
    models=['qwen3_8b','mistral7b_v03'];groups=['repeat_tool','switch_same_server','switch_across_servers'];colors=['#4477AA','#CC6677'];x=np.arange(3)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    fig,axs=plt.subplots(1,2,figsize=(9,3.5))
    for j,model in enumerate(models):
        frame=pd.read_csv(ROOT/'results/phase3/exp15'/model/'combined_analysis_v2/bootstrap_ci.csv')
        for ax,metric,title in zip(axs,['delta_hit@5','delta_server_hit@5'],['Reference Hit@5','Target-server Hit@5']):
            g=frame[frame.metric==metric].set_index('subgroup').loc[groups];pos=x+(j-.5)*.32
            ax.bar(pos,100*g.effect,width=.3,color=colors[j],label=['Qwen3-8B','Mistral-7B-v0.3'][j]);ax.errorbar(pos,100*g.effect,yerr=[100*(g.effect-g.ci_low),100*(g.ci_high-g.effect)],fmt='none',color='black',capsize=2);ax.set_title(title);ax.set_ylabel('Identity effect (percentage points)');ax.set_xticks(x,['Repeat\nn=100','Same server\nn=200','Cross server\nn=200']);ax.axhline(0,color='gray',lw=.7)
    axs[0].legend(frameon=False,fontsize=8);fig.suptitle('Frozen 500-step / 300-task panel; 95% task-bootstrap intervals',fontsize=10);fig.tight_layout()
    for ext in ['png','pdf']:fig.savefig(ROOT/'plots/phase3'/('exp15_two_family_effects.'+ext),dpi=260,bbox_inches='tight')
    plt.close(fig)
if __name__=='__main__':run()
