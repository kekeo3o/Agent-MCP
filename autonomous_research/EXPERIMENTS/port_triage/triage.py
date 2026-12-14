"""Static port triage. Inputs are restricted to the ten development CSV entries."""
from __future__ import annotations

import ast
import csv
import hashlib
import json
from pathlib import Path
import re
import unicodedata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "mcp-universe-lab/upstream"
DEV = ROOT / "mcp-routing-inertia/results/phase4/exp21_analysis/native8b_budget_v1/task_success_matrix.csv"
ORIGINAL = SOURCE / "third_party/mcpmark/tasks/filesystem/standard"
PORT = SOURCE / "mcpuniverse/benchmark/configs/mcpmark/configs/filesystem"
WORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()
WORD_NUMBERS = re.compile(r"\b(?:"+"|".join(WORDS)+r")\b", re.I)
IDENT = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_.+\-/:]*$")


def normalize(text):
    text = unicodedata.normalize("NFKC",text).translate(str.maketrans({"’":"'","‘":"'","“":'"',"”":'"'}))
    text = re.sub(r"^\s*Please use FileSystem tools to finish the following task:\s*", "", text, flags=re.I)
    return " ".join(text.split())


def as_tokens(text):
    return WORD_NUMBERS.sub(lambda m:str(WORDS.index(m[0].lower())),normalize(text).lower())


def occurs(value,text):
    return bool(re.search(r"(?<![\w])"+re.escape(value)+r"(?![\w])",text))


def constants(tree):
    doc_nodes=set()
    for node in ast.walk(tree):
        if isinstance(node,(ast.Module,ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and node.body:
            first=node.body[0]
            if isinstance(first,ast.Expr) and isinstance(first.value,ast.Constant) and isinstance(first.value.value,str):
                doc_nodes.add(first)
    def visit(node):
        if node in doc_nodes or isinstance(node,ast.Raise):
            return
        if isinstance(node,ast.Call):
            name = node.func.id if isinstance(node.func,ast.Name) else getattr(node.func,"attr","")
            if name in {"print","debug","info","warning","error","exception","critical"}:
                return
        if isinstance(node,ast.Constant):
            v = node.value
            if type(v) in (float,int) and abs(v)>=2:
                yield "number",str(v),node.lineno
            elif isinstance(v,str) and len(v.strip())>=4:
                s=normalize(v).lower().strip()
                if IDENT.fullmatch(s):
                    yield "identifier_or_path",s,node.lineno
                elif len(s)<=110 and re.search(r"\w\s*(?:==|!=|<=|>=|::|\(|\[|=)\s*\w",s):
                    yield "expression",s,node.lineno
            return
        if isinstance(node,ast.Assert):
            yield from visit(node.test)
            return
        for child in ast.iter_child_nodes(node):
            yield from visit(child)
    yield from visit(tree)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def audit_one(task, verifier_task=None):
    if not re.fullmatch(r"[a-z_]+/[a-z_]+",task):
        raise ValueError("Invalid development task ID")
    verifier_task = verifier_task or task
    old=(ORIGINAL/task/"description.md").read_text(encoding="utf-8")
    new=json.loads((PORT/(task+".json")).read_text(encoding="utf-8"))["question"]
    verifier=(ORIGINAL/verifier_task/"verify.py").read_text(encoding="utf-8")
    before,after=as_tokens(old),as_tokens(new)
    hits={}
    for kind,atom,line in constants(ast.parse(verifier)):
        if occurs(atom,before) or not occurs(atom,after):
            continue
        key=(kind,atom)
        hits.setdefault(key,[]).append(line)
    match_list=[{"kind":k,"value":a,"lines":sorted(set(v))} for (k,a),v in sorted(hits.items())]
    return {"task":task,"changed":normalize(old)!=normalize(new),"value_rule":bool(hits),
            "nonnumeric_rule":any(k!="number" for k,_ in hits),"matches":match_list,
            "hashes":{"old":digest(old),"new":digest(new),"verifier":digest(verifier)}}


def main():
    with DEV.open(encoding="utf-8") as inp:
        names=sorted({r["task_id"] for r in csv.DictReader(inp)})
    assert len(names)==10
    return [audit_one(t) for t in names]


if __name__=="__main__":
    rows=main()
    (HERE/"features.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps([(r["task"],r["changed"],[(v["kind"],v["value"]) for v in r["matches"]]) for r in rows],indent=2))
