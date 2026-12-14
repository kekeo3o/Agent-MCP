from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from routing_inertia.phase3.common import ROOT
out=ROOT/'plots/phase3';plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
f=pd.read_csv(ROOT/'results/phase3/exp16_dynamic/main_v3_resource_bound/bootstrap_ci.csv')
fig,axs=plt.subplots(1,2,figsize=(9,3.5))
for ax,metric,title in zip(axs,['delta_hit','delta_server_hit'],['Reference Hit@5','Target-server Hit@5']):
    g=f[(f.k=='5')&(f.subgroup=='switch_across_servers')&(f.metric==metric)].set_index('router').reindex(['bm25','bge','hybrid'])
    if g.effect.isna().any():raise ValueError('Required actual statistics missing')
    x=np.arange(3);ax.bar(x,g.effect*100,color=['#4477AA','#CC6677','#228833']);ax.errorbar(x,g.effect*100,yerr=[100*(g.effect-g.ci_low),100*(g.ci_high-g.effect)],fmt='none',color='black',capsize=3);ax.axhline(0,color='gray',lw=.7);ax.set_xticks(x,['BM25','BGE','Hybrid']);ax.set_title(title);ax.set_ylabel('Identity effect (percentage points)')
fig.suptitle('Independent DynamicMCPBench: Cross-server steps (n=2,106; 524 tasks)',fontsize=10);fig.tight_layout()
for ext in ['png','pdf']:fig.savefig(out/('exp16_independent_cross_effect.'+ext),dpi=260,bbox_inches='tight')
plt.close(fig)
