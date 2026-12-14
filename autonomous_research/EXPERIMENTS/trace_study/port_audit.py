"""Compare fixed releases; the sealed split contributes only aggregate equivalence counts."""
import collections
import csv
import hashlib
import json
import re
import unicodedata

from prefix_replay import HERE, MODELS, ROOT, TARGETS, audit

LAB=ROOT/"mcp-universe-lab/upstream"
OLD=LAB/"third_party/mcpmark/tasks/filesystem/standard"
NEW=LAB/"mcpuniverse/benchmark/configs/mcpmark/configs/filesystem"
OLD_PHASE=ROOT/"mcp-routing-inertia/data/raw/phase4/mcpmark/tasks/filesystem/standard"
DEV=ROOT/"mcp-routing-inertia/results/phase4/exp21_analysis/native8b_budget_v1/task_success_matrix.csv"

# Post-hoc manual labels on the existing ten development task descriptions.
LABEL={
    "desktop/music_report":"空白等价", "desktop_template/budget_computation":"空白等价",
    "file_context/file_splitting":"强调串接完整性、重申原有命名和均分要求",
    "file_property/size_classification":"重申分桶边界和移动全部对象的终态",
    "folder_structure/structure_analysis":"澄清统计范围与例外、修正措辞",
    "legal_document/solution_tracing":"空白等价", "papers/find_math_paper":"单引号字形",
    "student_database/duplicate_name":"给定结果集合基数与各组基数",
    "threestudio/requirements_completion":"给定须恢复的具体依赖及联合条目",
    "votenet/debugging":"给定目标源文件、目标行和可接受替换",
}
def normalized(s):
    s=unicodedata.normalize("NFKC",s).translate(str.maketrans({"’":"'","‘":"'","“":'"',"”":'"'}))
    s=re.sub(r"^\s*Please use FileSystem tools to finish the following task:\s*", "", s, flags=re.I)
    return " ".join(s.split())


def digest(value):
    return hashlib.sha256(value.encode("utf8")).hexdigest()


if __name__=="__main__":
    with DEV.open(encoding="utf8") as f:
        dev={r["task_id"] for r in csv.DictReader(f)}
    assert set(LABEL)==dev
    counts=collections.defaultdict(collections.Counter)
    rows=[]
    for p in sorted(NEW.rglob("*.json")):
        t=p.relative_to(NEW).with_suffix("").as_posix()
        original=(OLD/t/"description.md").read_text(encoding="utf8")
        ported=json.loads(p.read_bytes())["question"]
        group="dev" if t in dev else "reserved"
        equal=normalized(original)==normalized(ported)
        counts[group]["total"]+=1
        counts[group]["normalized_equal"]+=int(equal)
        counts[group]["whitespace_equal"]+=int(" ".join(original.split())==" ".join(ported.split()))
        if t in dev:
            prior=(OLD_PHASE/t/"description.md").read_text(encoding="utf8")
            rows.append(dict(task=t,annotation=LABEL[t],old_sha256=digest(original),
                new_sha256=digest(ported),phase4_equals_gitlink=normalized(prior)==normalized(original),
                phase4_sha256=digest(prior),normalized_equal=equal))
    scores=[]
    for t in TARGETS:
        for model in MODELS:
            audit(model,t,scores)
    disagreement=[x for x in scores if x["original_passed"]!=x["ported_passed"]]
    summary=dict(prompt_groups=counts,dev_cases=rows,verifier_comparisons=len(scores),
                 verifier_disagreements=len(disagreement),verifier_rows=scores)
    (HERE/"round3.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(json.dumps({"prompt_groups":counts,"verifier_comparisons":len(scores),"verifier_disagreements":len(disagreement),
                      "phase4_matches":sum(r["phase4_equals_gitlink"] for r in rows)},indent=2))
