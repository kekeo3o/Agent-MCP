"""Present observed zero counts clearly and preserve the staged budget order."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from .common import ROOT,RESULT
def main():
 s=pd.read_csv(RESULT/'exp21_analysis/native8b_budget_v1/summary.csv').set_index('stage').loc[['native8192_1024_cap1800','output4096_only','context16384','full_observations']]
 labels=['8k / 1024\ncap 1800','8k / 4096\ncap 1800','16k / 4096\ncap 1800','16k / 4096\nfull return'];fig,axes=plt.subplots(1,3,figsize=(10,3.2));x=np.arange(4)
 for ax,metric,title in zip(axes,['official_task_success','length_outputs','repeated_exact_calls'],['Official success (10 development tasks)','Length-limit outputs / trial','Repeated exact calls / trial']):
  values=s[metric].to_numpy();ax.bar(x,values,color='#4477aa');ax.set_xticks(x,labels,fontsize=7);ax.set_title(title,fontsize=9);ax.spines[['top','right']].set_visible(False);ax.set_ylim(bottom=0)
  if not values.any():
   ax.set_ylim(0,1)
   for i in x:ax.text(i,.035,'0/10' if metric=='official_task_success' else '0',ha='center',fontsize=8)
 axes[0].axhline(.6,color='#cc6677',ls='--',label='Engineering gate');axes[0].legend(fontsize=7);fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(ROOT/'plots/phase4'/f'exp21_native8b_budget_v1.{ext}',dpi=250)
 plt.close(fig)
if __name__=='__main__':main()
