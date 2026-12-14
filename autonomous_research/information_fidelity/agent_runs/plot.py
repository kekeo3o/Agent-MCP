"""Render a compact figure from the finalized empirical cells."""
import json
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


folder=Path(__file__).resolve().parent
rows=json.loads((folder/"results.json").read_bytes())["episodes"]
models=["GLM-5.3","DeepSeek-V4-Pro"]
statuses={"completed":"stop","incomplete_or_round_limit":"round cap","output_limit":"token cap","infrastructure_error":"API error"}
groups=[("A. ThreeStudio: final file vs. verifier",
         ["original","ported","repaired","equivalent"],["Source","Released port","Repaired","Paraphrase"]),
        ("B. Order lookup: final answer vs. world-specific target",
         ["neutral_w0","neutral_w1","noted_w0","noted_w1","conflict_w1"],
         ["No note / W0","No note / W1","True note / W0","True note / W1","Stale note / W1"])]
by_cell={(r["model"],r["arm"]):r for r in rows}
fig,axes=plt.subplots(2,1,figsize=(10,4.35),layout="constrained")
for ax,(title,arms,labels) in zip(axes,groups):
    ax.set_title(title,loc="left",fontsize=11,fontweight="bold")
    for y,model in enumerate(models):
        for x,arm in enumerate(arms):
            cell=by_cell[model,arm]
            accept=cell.get("original_verifier",cell.get("answer_verifier"))
            status=cell["completion"]
            color="#d7eae4" if accept else ("#dfe1e4" if status=="infrastructure_error" else "#f7dcc6")
            if arm in groups[0][1]:
                verdict="file passed" if accept else "file failed"
            else:
                verdict="correct" if accept else "no correct answer"
            ax.add_patch(Rectangle((x,y),1,1,facecolor=color,edgecolor="white",lw=2))
            ax.text(x+.5,y+.40,verdict,ha="center",va="center",fontsize=9,fontweight="bold")
            ax.text(x+.5,y+.72,statuses[status],ha="center",va="center",fontsize=8)
    ax.set_xlim(0,len(arms))
    ax.set_ylim(2,0)
    ax.set_xticks([x+.5 for x in range(len(arms))],labels,fontsize=8)
    ax.set_yticks([.5,1.5],models,fontsize=9)
    ax.tick_params(axis="both",length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
fig.savefig(folder/"outcomes.png",dpi=190)
