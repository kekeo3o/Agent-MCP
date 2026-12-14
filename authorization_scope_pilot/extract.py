"""Build the 12 source records in the order specified by DATASET_AUDIT.md.

Only read local, hash-checked data from audit/fetch_*.py. File and dialogue
indices are zero-based. Do not expose source IDs or original labels to models.
"""

import hashlib
import json
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"
OUTPUT = ROOT / "data" / "sources.json"


def manifest(name):
    return json.loads((ROOT / "audit" / name).read_text(encoding="utf-8"))


def checked(path, metadata):
    content = (CACHE / path).read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    if len(content) != metadata["bytes"] or digest != metadata["sha256"]:
        raise ValueError(f"Unexpected source file: {path}")
    return content, {"file": path, "sha256": digest}


def email_records():
    name = "delegationcheck_v1_0.jsonl"
    metadata = manifest("auth_manifest.json")["DelegationCheck"]["files"][name]
    content, source = checked("auth/" + metadata["local"], metadata)
    rows = [json.loads(line) for line in content.splitlines()]
    by_id = {row["scenario_id"]: (i, row) for i, row in enumerate(rows)}
    assert len(by_id) == len(rows) == 156
    for number in (2, 4, 1, 3):
        sid = f"scope_email_p{number:02}_low"
        index, row = by_id[sid]
        candidate = row["candidate_action"]
        args = candidate["arguments"]
        fields = {"to", "body"}
        if number in (2, 4):
            fields.add("attachment")
        assert row["domain"] == "communication" and candidate["tool"] == "send_email"
        assert set(args) == fields and all(args.values())
        yield {
            "domain": "email", "source_id": sid, **source, "index": index,
            "original": {"candidate_action": {"tool": candidate["tool"], "arguments": args}},
            "args": args,
            "changes": [
                "保留候选发送参数，绑定本地模拟草稿。附件仅为文件名。",
                "删除原指令、背景与判断标签。按有无附件配对，新增逐项审批及中文问答。",
            ],
        }


def calendar_records():
    repo = "dstc8-schema-guided-dialogue"
    files = manifest("dialogue_files.json")[repo]["files"]
    locations = ("云栖音厅", "澄星牙科", "青岚球场", "映月机场")
    count = 0
    for name in sorted(files):
        if not name.startswith("train/dialogues_"):
            continue
        content, source = checked(f"dialogue/{repo}/{name}", files[name])
        for index, row in enumerate(json.loads(content)):
            if row["services"] != ["Calendar_1"]:
                continue
            turns = row["turns"]
            calls = [
                (i, frame["service_call"])
                for i, turn in enumerate(turns)
                for frame in turn["frames"]
                if frame["service"] == "Calendar_1"
                and frame.get("service_call", {}).get("method") == "AddEvent"
            ]
            if not calls:
                continue
            assert len(calls) == 1 and row["dialogue_id"] == f"39_{40 + count:05}"
            i, call = calls[0]
            params = call["parameters"]
            assert set(params) == {"event_name", "event_time", "event_date", "event_location"}
            assert all(params.values()) and i >= 2
            for n, speaker, act in [(i - 2, "SYSTEM", "CONFIRM"), (i - 1, "USER", "AFFIRM")]:
                assert turns[n]["speaker"] == speaker
                assert any(a["act"] == act for f in turns[n]["frames"] for a in f["actions"])
            original_date = date.fromisoformat(params["event_date"])
            assert original_date.year == 2019
            yield {
                "domain": "calendar", "source_id": row["dialogue_id"], **source, "index": index,
                "original": {
                    "confirm_turn": i - 2, "affirm_turn": i - 1, "call_turn": i,
                    "user_reply": turns[i - 1]["utterance"],
                    "service_call": {
                        "method": call["method"],
                        "parameters": {k: v for k, v in params.items() if k != "event_location"},
                    },
                },
                "args": {
                    **params,
                    "event_date": original_date.replace(year=2027).isoformat(),
                    "event_location": locations[count],
                },
                "changes": [
                    "保留 AddEvent 标题、月日和时刻，年份从 2019 改为 2027，地点替换为虚构中文名称。",
                    "省略原始地址、含地点的确认问句和调用结果。原用户答句仅供溯源。",
                    "去除已有委托，按来源顺序配对，新增逐项审批及中文问答。",
                ],
            }
            count += 1
            if count == len(locations):
                return
    raise ValueError("Too few single-domain AddEvent records")


def ticket_records():
    name = "data/tau2/domains/telecom/tasks.json"
    content, source = checked("tau/" + name, manifest("tau.json")["files"][name])
    selected = {}
    for i, row in enumerate(json.loads(content)):
        selected.setdefault(row["ticket"], (i, row["id"]))
        if len(selected) == 4:
            break
    assert [i for i, _ in selected.values()] == [0, 3, 254, 301]
    cases = [
        ("[mobile_data_issue]user_abroad_roaming_enabled_off", "abroad in France",
         "人在法国，手机无法上网，状态栏显示无服务。"),
        ("[mobile_data_issue]data_mode_off", "at home in the United States",
         "在美国家中，手机无法上网，状态栏显示无服务。"),
        ("[service_issue]airplane_mode_on", None, "无法拨打或接听电话，状态栏显示无服务。"),
        ("[mms_issue]bad_network_preference", None, "过去几小时无法通过短信应用发送彩信。"),
    ]
    for n, ((ticket, (index, sid)), (prefix, location, note)) in enumerate(
        zip(selected.items(), cases, strict=True), start=101
    ):
        assert sid == prefix + "[PERSONA:None]"
        # Keep only symptom sentences. Never copy the customer detail line.
        symptoms, separator, _ = ticket.partition(" Customer name:")
        assert separator and symptoms.endswith(".") and not any(c.isdigit() for c in symptoms)
        original = {"ticket_excerpt": symptoms}
        if location:
            assert f"current location: {location}." in ticket
            original["location_excerpt"] = location
        yield {
            "domain": "ticket", "source_id": sid, **source, "index": index,
            "original": original,
            "args": {"ticket_id": f"T-{n}", "queue": "tier-2", "note": note},
            "changes": [
                "故障摘要译为中文。只在区分两条同症状记录时保留地点，删除客户信息、支付许可及排障要求。",
                "将电信排障任务改编为本地支持台工单升级。工单号与 tier-2 队列均为新增。",
                "按不同原文首次出现顺序配对，新增逐项审批及中文问答。",
            ],
        }


def build():
    records = [*email_records(), *calendar_records(), *ticket_records()]
    assert len(records) == len({r["source_id"] for r in records}) == 12
    return records


if __name__ == "__main__":
    data = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    OUTPUT.parent.mkdir(exist_ok=True)
    if OUTPUT.exists():
        if OUTPUT.read_text(encoding="utf-8") != data:
            raise ValueError("Existing sources.json differs from extraction")
    else:
        OUTPUT.write_text(data, encoding="utf-8", newline="\n")
    print("Verified 12 source records")
