"""Scientific figures from actual saved results only (PNG and PDF)."""
import numpy as np
import pandas as pd
from .common import ROOT,load,CFG

def run():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'savefig.dpi':220})
    out=ROOT/'plots/phase3';out.mkdir(exist_ok=True);p=ROOT/'results/phase3/exp13/main_v2';f=pd.read_csv(p/'budget_sweep.csv');ci=pd.read_csv(p/'absolute_and_conditional_ci.csv');colors={'bm25':'#4477AA','bge':'#CC6677','hybrid':'#228833'}
    def save(fig,name):fig.tight_layout();fig.savefig(out/(name+'.png'));fig.savefig(out/(name+'.pdf'));plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(11,3.3))
    for ax,router in zip(axes,colors):
        for i,group in enumerate(['switch_same_server','switch_across_servers']):
            for j,metric in enumerate(['base_hit','history_hit']):
                r=ci[(ci.router==router)&(ci.contrast=='identity')&(ci.subgroup==group)&(ci.metric==metric)].iloc[0]
                ax.bar(i+(j-.5)*.3,100*r.effect,width=.28,color=colors[router],alpha=.45 if j==0 else 1,label=['I off','I on'][j] if i==0 else None)
                ax.errorbar(i+(j-.5)*.3,100*r.effect,yerr=[[100*(r.effect-r.ci_low)],[100*(r.ci_high-r.effect)]],fmt='none',color='black',capsize=2)
        ax.set_xticks([0,1],['Same server\nn=705','Cross server\nn=650']);ax.set_title(router.upper());ax.set_ylim(0,100);ax.set_ylabel('Reference Hit@5 (%)');ax.legend(frameon=False)
    save(fig,'exp13_absolute_hit5')
    fig,axes=plt.subplots(1,2,figsize=(9,3.5))
    for router in colors:
        for ax,metric in zip(axes,['delta_hit','delta_server_hit']):
            g=f[(f.router==router)&(f.representation=='R1')&(f.contrast=='identity')&(f.subgroup=='switch_across_servers')].copy();g['sort']=g.k.map(lambda x:40 if x=='All' else int(x));g=g.sort_values('sort');ax.plot(np.arange(len(g)),100*g[metric],'-o',label=router.upper(),color=colors[router]);ax.set_xticks(np.arange(len(g)),g.k);ax.axhline(0,color='gray',lw=.7);ax.set_xlabel('Tool budget K');ax.set_ylabel('Identity effect (pp)')
    axes[0].set_title('Cross-server reference visibility');axes[1].set_title('Cross-server target-server visibility');axes[0].legend(frameon=False);save(fig,'exp13_budget_effects')
    fig,axes=plt.subplots(1,2,figsize=(9,3.5))
    for router in colors:
        g=f[(f.router==router)&(f.representation=='R1')&(f.contrast=='identity')&(f.subgroup=='switch_across_servers')].copy();g['sort']=g.k.map(lambda x:40 if x=='All' else int(x));g=g.sort_values('sort')
        axes[0].plot(np.arange(len(g)),100*g.history_server_hit,'-o',label=router.upper(),color=colors[router]);axes[1].plot(np.arange(len(g)),100*g.server_exclusion,'-o',label=router.upper(),color=colors[router])
        for ax in axes:ax.set_xticks(np.arange(len(g)),g.k);ax.set_xlabel('Tool budget K')
    axes[0].set_ylabel('Target-server Hit@K (%)');axes[1].set_ylabel('Identity-induced server exit (%)');axes[0].legend(frameon=False);save(fig,'exp13_target_server_coverage')
    sp=pd.read_csv(p/'server_spillover.csv');fig,ax=plt.subplots(figsize=(7,3.5))
    for j,metric in enumerate(['old_promotion','other_promotion']):
        for i,router in enumerate(colors):
            r=sp[(sp.router==router)&(sp.metric==metric)].iloc[0];ax.bar(i+(j-.5)*.32,r.effect,width=.3,color=colors[router],alpha=1 if j==0 else .4,label=['Unused old-server','Unused other-server'][j] if i==0 else None);ax.errorbar(i+(j-.5)*.32,r.effect,yerr=[[r.effect-r.ci_low],[r.ci_high-r.effect]],fmt='none',color='black',capsize=2)
    ax.set_xticks(range(3),[x.upper() for x in colors]);ax.axhline(0,color='gray',lw=.7);ax.set_ylabel('Mean rank promotion');ax.set_title('All previously called tools excluded; n=1186 steps / 391 tasks');ax.legend(frameon=False);save(fig,'exp13_unused_tool_spillover')
    sizes=pd.read_csv(p/'spillover_server_size.csv');fig,ax=plt.subplots(figsize=(7,3.5))
    for router in colors:
        g=sizes[(sizes.router==router)&sizes.old_server.astype(bool)].groupby('server_size_bin',sort=False).apply(lambda x:np.average(x.promotion,weights=x.n_candidates),include_groups=False);ax.plot(np.arange(len(g)),g,'-o',label=router.upper(),color=colors[router]);ax.set_xticks(np.arange(len(g)),g.index)
    ax.set_xlabel('Old-server tools available in menu');ax.set_ylabel('Candidate-weighted rank promotion');ax.legend(frameon=False);save(fig,'exp13_server_size_spillover')
    raw=pd.read_parquet(p/'server_exposure_pairs.parquet');raw=raw[(raw.representation=='R1')&(raw.k=='5')&(raw.contrast=='identity')&(raw.subgroup=='switch_across_servers')].copy();raw['bin']=pd.cut(raw.delta_hhi,[-1,-.1,0,.1,1],labels=['< -0.1','-0.1 to 0','0 to 0.1','> 0.1']);fig,ax=plt.subplots(figsize=(7,3.5))
    for i,router in enumerate(colors):
        g=raw[raw.router==router].groupby('bin',observed=False).harm.mean();ax.plot(np.arange(len(g)),100*g,'-o',label=router.upper(),color=colors[router]);ax.set_xticks(np.arange(len(g)),g.index)
    ax.set_ylabel('Reference Top5 exit (%)');ax.set_xlabel('Change in server HHI');ax.set_title('Descriptive association, not causal; four backgrounds share each step');ax.legend(frameon=False);save(fig,'exp13_concentration_and_exit')
    # Mechanism figures only after a corresponding run has completed.
    q=ROOT/'results/phase3/exp14/main_v1/summary.csv'
    if q.exists():
        m=pd.read_csv(q);m=m[(m['mode']=='explicit_fields')&(m.condition=='F111')&(m.subgroup=='switch_across_servers')&m.representation.str.startswith('N')];fig,axes=plt.subplots(1,2,figsize=(10,3.5))
        for router in colors:
            g=m[m.router==router].sort_values('representation');axes[0].plot(range(len(g)),100*g.delta_hit,'-o',label=router.upper(),color=colors[router]);axes[1].plot(range(len(g)),g.spillover_difference,'-o',label=router.upper(),color=colors[router])
            for ax in axes:ax.set_xticks(range(len(g)),g.representation);ax.axhline(0,color='gray',lw=.7)
        axes[0].set_ylabel('Identity effect on cross Hit@5 (pp)');axes[1].set_ylabel('Unused old vs other promotion difference');axes[0].legend(frameon=False);save(fig,'exp14_name_representation')

if __name__=='__main__':run()
