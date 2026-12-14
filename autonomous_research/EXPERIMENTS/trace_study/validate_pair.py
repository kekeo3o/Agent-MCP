"""Summarize complete or censored wire records, trace receipts and an offline schema control."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess

from paired_prompt import HERE, LAB, write_json


def schema_control():
    runtime = LAB / "runtime/filesystem"
    node = LAB / "runtime/node" / ("node.exe" if os.name=="nt" else "bin/node")
    js = """
import {z} from 'zod';
import {z as v3} from 'zod/v3';
import {zodToJsonSchema} from 'zod-to-json-schema';
console.log(JSON.stringify({installed:zodToJsonSchema(z.object({path:z.string()})),
                            compat:zodToJsonSchema(v3.object({path:v3.string()}))}));
"""
    clean = {k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","PATH","TEMP","TMP"}}
    result = subprocess.run([str(node),"--input-type=module","-e",js], cwd=runtime, env=clean,
                            check=True, capture_output=True, text=True,timeout=10)
    packages = ["@modelcontextprotocol/server-filesystem","zod","zod-to-json-schema"]
    return {"versions": {p:json.loads((runtime/"node_modules"/p/"package.json").read_bytes())["version"] for p in packages},
            "conversion":json.loads(result.stdout)}


def summarize(trial):
    out = {}
    menus = []
    protocol = json.loads((trial/"protocol.json").read_bytes())
    for arm in protocol["order"]:
        folder = trial / arm
        wire = json.loads((folder/"wire.json").read_bytes())
        received = [r for r in wire if "response" in r]
        schemas = wire[0]["request"]["tools"]
        menus.append(schemas)
        missing = [t["function"]["name"] for t in schemas if "properties" not in t["function"]["parameters"]]
        all_tools = []
        for span in json.loads((folder/"spans.json").read_bytes()):
            all_tools.extend(event for event in span["records"] if event["data"].get("type") == "tool")
        all_tools.sort(key=lambda e:e["timestamp"])
        use = []
        for event in all_tools:
            d = event["data"]
            ok = not (d.get("error") or d["response"].get("isError"))
            row = {"name":d["tool_name"],"ok":ok}
            args = d.get("arguments",{})
            if "path" in args:
                # Logged fixture-relative labels also work on non-Windows replay.
                row["path_tail"] = str(args["path"]).replace("\\","/").partition("/workspace")[2].lstrip("/")
            if not ok:
                row["error"] = d["response"]["content"][0]["text"]
            use.append(row)
        summary = json.loads((folder/"summary.json").read_bytes())
        out[arm] = {"http_attempts":len(wire),"statuses":[x.get("status") for x in wire],
                    "recorded_sdk_exception_types":[x["sdk_exception_type"] for x in wire if x.get("sdk_exception_type")],
                    "response_model_counts":dict(Counter(r["response"].get("model") for r in received)),
                    "finish_reasons":[r["response"]["choices"][0]["finish_reason"] for r in received],
                    "recorded_input_tokens":sum(r["response"]["usage"]["prompt_tokens"] for r in received),
                    "recorded_output_tokens":sum(r["response"]["usage"]["completion_tokens"] for r in received),
                    "usage_complete":len(received)==len(wire),"tool_calls":len(all_tools),"tool_receipts":use,
                    "incomplete_tool_schemas":missing,"seconds":summary["seconds"],"verdict":summary["verdict"],
                    "framework_terminal_message":summary.get("agent_answer")}
    assert menus[0] == menus[1]
    assert sum(row["http_attempts"] for row in out.values()) <= 2*protocol.get("max_rounds",6)
    correct = protocol.get("fixed_schema",False)
    if correct:
        assert all(not row["incomplete_tool_schemas"] for row in out.values())
    path = "round5_live.json" if correct else "round4_live.json"
    write_json(HERE/path,{"run":trial.name,"order":protocol["order"],"ordered_menus_identical":True,
               "arms":out,"node_schema_control":schema_control()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",default="20261210T035204Z")
    args = parser.parse_args()
    summarize(HERE/"live"/args.run)
