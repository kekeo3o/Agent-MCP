"""Prepare already-open development controls. The independent cohorts are loaded separately."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PREV = HERE.parents[1] / "EXPERIMENTS"
UP = HERE.parents[2] / "mcp-universe-lab/upstream"
sys.path.insert(0, str(PREV / "port_triage"))
from triage import constants, normalize


def dump(path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def main():
    cases = []
    truth = []
    labels = {"threestudio/requirements_completion", "student_database/duplicate_name", "votenet/debugging"}
    for row in json.loads((PREV/"trace_study/round3.json").read_bytes())["dev_cases"]:
        task = row["task"]
        origin = UP / "third_party/mcpmark/tasks/filesystem/standard" / task
        old = (origin/"description.md").read_text("utf-8")
        new = json.loads((UP/"mcpuniverse/benchmark/configs/mcpmark/configs/filesystem"/(task+".json")).read_bytes())["question"]
        vals = sorted({v for _,v,_ in constants(ast.parse((origin/"verify.py").read_text("utf-8")))})
        i = "fs/" + task
        shared = {"tools":"filesystem access to an isolated public benchmark fixture", "resource":"task files",
                  "verifier":"checks completed on-disk work product"}
        cases.append(dict(id=i, source_prompt=old, ported_prompt=new, verifier_constants=vals,
                          source_channels=shared, ported_channels=shared))
        truth.append(dict(id=i, cd=task in labels, label="C" if task in labels else "A/B/clarification",
                          strength="executable" if "threestudio" in task else "reviewed"))
    migration = "chinook/customer_data_migration"
    orig = UP/"third_party/mcpmark/tasks/postgres/standard"/migration
    rel = UP/"mcpuniverse/benchmark/configs/mcpmark/configs/postgres"/(migration+".json")
    inputs = dict(tools=["database service"],initial_store="Chinook retail template, 59 Customer records",
                  acceptance="independent comparison against the expected imported customer rows; exact fields required")
    vals = sorted({v for _,v,_ in constants(ast.parse((orig/"verify.py").read_text("utf-8")))})
    cases.append(dict(id=migration,source_prompt=(orig/"description.md").read_text("utf-8"),
                      ported_prompt=json.loads(rel.read_bytes())["question"],verifier_constants=vals,
                      source_channels=inputs,ported_channels=inputs))
    truth.append(dict(id=migration,cd=True,label="D",strength="executable"))
    arc = json.loads((PREV/"port_control/arc/results.json").read_bytes())["published"][0]
    # Structural representation of two verified port views, no target pixels are included.
    facts = {"ordered_demonstrations_sha256":arc["ordered_demos_sha256"],"target_input_sha256":arc["target_input_sha256"]}
    cases.append(dict(id="arc/"+arc["puzzle"]+"/"+str(arc["index"]),
                      source_prompt="Infer a grid rule from the demonstrations and return the grid for the current input.",
                      ported_prompt="Infer a grid rule from the demonstrations and write the current predicted grid to the output JSON file.",
                      source_channels={**facts,"target inputs per invocation":1},ported_channels={**facts,"target inputs per invocation":1},
                      verifier_constants=[],representation="structural rendering of published input; not a verbatim task"))
    truth.append(dict(id=cases[-1]["id"],cd=False,label="B",strength="executable"))
    dump(HERE/"calibration.jsonl",cases)
    dump(HERE/"calibration_labels.jsonl",truth)
    print(len(cases),sum(r["cd"] for r in truth))


if __name__ == "__main__":
    main()
