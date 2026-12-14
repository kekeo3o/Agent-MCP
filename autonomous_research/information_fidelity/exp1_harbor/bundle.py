"""Produce label-free task pairs from the documented parity fork and released Harbor adapter."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import tarfile

HERE=Path(__file__).resolve().parent
RAW=HERE/"raw"
DATA="spreadsheetbench_verified_400"


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


def sha(data):
    return hashlib.sha256(data).hexdigest()


def records():
    with tarfile.open(RAW/"native/data"/(DATA+".tar.gz")) as t:
        return {str(r["id"]):r for r in json.load(t.extractfile(DATA+"/dataset.json"))}


def build():
    native=load("captured_parity_agent",RAW/"parity_fork/inference/inference_agent.py")
    rows=records()
    out=[]
    for task_id in json.loads((HERE/"freeze.json").read_bytes())["selected"]:
        record=rows[task_id]
        folder=RAW/"port"/task_id
        src=native.build_agent_instruction(record,record["id"])
        dst=(folder/"instruction.md").read_text(encoding="utf8")
        cfg=json.loads((folder/"tests/config.json").read_bytes())
        sensitive=bool(re.search(r"\b(?:dob|birth|e-?mail|person|staff|employee|addresses|streets|patient)\b|@",
                                 record["instruction"],re.I))
        source_sha=sha(src.encode())
        out.append(dict(id=task_id,task_id=task_id,family="harbor_spreadsheetbench_verified",
            source_endpoint="published Harbor parity-source agent CLI",ported_endpoint="released Harbor instruction",
            frozen_primary_source_status="separate legacy single-round source; no input.xlsx at required path",
            source_prompt=src,ported_prompt=dst,source_prompt_sha256=source_sha,ported_prompt_sha256=sha(dst.encode()),
            verifier_constants=[cfg["answer_position"],str(cfg["num_test_cases"])],
            verifier_constant_sources=["tests/config.json#answer_position","tests/config.json#num_test_cases"],
            channels={"source":"fork CLI receives task and one input workbook in spreadsheets/; answer is outside this workdir",
                      "port":"container copies one input workbook to /app/spreadsheets; tests and answers load at verifier time",
                      "tools":"Claude Code agent CLI on both documented parity sides; full dynamic system prompt and wire schemas are unobserved",
                      "scoring":"fork collects workbook then evaluates specified cell ranges; Harbor opens configured output path with same task range"},
            manifest={"native":str(record["spreadsheet_path"]),"input_files":[f.name for f in sorted((folder/"environment/spreadsheets").glob("*.xlsx"))],
                      "workbook_sha256":sha(next((folder/"environment/spreadsheets").glob("*.xlsx")).read_bytes()),
                      "output_path":f"/app/output/1_{task_id}_output.xlsx",
                      "gold_file_sha256":sha(next((folder/"tests/answer_files").glob("*.xlsx")).read_bytes())},
            llm_send_allowed=not sensitive,external_safe=not sensitive,
            restriction="Keep whole row local due to person/contact/record context" if sensitive else
                        "Public task text only; omit all workbook values and golden cells from any model request"))
    (HERE/"bundle.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in out),encoding="utf8")
    print("bundle rows",len(out),"model-eligible public-text rows",sum(r["llm_send_allowed"] for r in out))


if __name__=="__main__":
    build()
