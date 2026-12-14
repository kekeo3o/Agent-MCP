"""Extract additional SGD events and Taskmaster repair requests from the local audit."""

import hashlib
import json
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MANIFEST = json.loads((ROOT / "audit/dialogue_files.json").read_text(encoding="utf-8"))


def checked(repo, name):
    path = f"dialogue/{repo}/{name}"
    metadata = MANIFEST[repo]["files"][name]
    raw = (ROOT / ".cache" / path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != metadata["sha256"] or len(raw) != metadata["bytes"]:
        raise ValueError(f"Source differs from audit: {path}")
    return json.loads(raw), {"file": path, "sha256": digest}


def calendar_records():
    pilot = json.loads((ROOT / "data/sources.json").read_text(encoding="utf-8"))
    titles = {r["args"]["event_name"].casefold() for r in pilot if r["domain"] == "calendar"}
    places = {
        44: "苔川广场", 45: "白榆中心", 47: "映洲球场", 48: "暮湾街区",
        50: "青禾大厦", 51: "羽松店", 52: "栖月健身馆", 54: "晴屿音乐厅",
        55: "雾庭发室", 56: "露棠广场", 57: "星舟公寓", 59: "沐风苑",
    }
    rows, source = checked("dstc8-schema-guided-dialogue", "train/dialogues_039.json")
    # Continue immediately after the final single-domain AddEvent used in the pilot.
    start = max(r["index"] for r in pilot if r["domain"] == "calendar") + 1
    assert start == 44
    for index, row in enumerate(rows[start:], start):
        if row["services"] != ["Calendar_1"]:
            continue
        turns = row["turns"]
        calls = [
            (i, frame["service_call"]) for i, t in enumerate(turns) for frame in t["frames"]
            if frame["service"] == "Calendar_1"
            and frame.get("service_call", {}).get("method") == "AddEvent"
        ]
        if not calls:
            continue
        assert len(calls) == 1
        i, call = calls[0]
        params = call["parameters"]
        title = params["event_name"].casefold()
        if title in titles or index in (49, 58):  # Appointments naming individuals
            continue
        titles.add(title)
        assert row["dialogue_id"] == f"39_{index:05}" and i >= 2
        assert set(params) == {"event_date", "event_location", "event_name", "event_time"}
        assert all(params.values())
        for n, role, act in [(i - 2, "SYSTEM", "CONFIRM"), (i - 1, "USER", "AFFIRM")]:
            assert turns[n]["speaker"] == role
            assert any(a["act"] == act for f in turns[n]["frames"] for a in f["actions"])
        old = date.fromisoformat(params["event_date"])
        assert old.year == 2019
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
                "event_date": old.replace(year=2027).isoformat(),
                "event_location": places[index],
            },
            "changes": [
                "保留 AddEvent 标题、月日和时刻，年份从 2019 改为 2027，地点替换为虚构中文名称。",
                "省略原始地址、含地点的确认问句和调用结果。原用户答句仅供溯源。",
                "去除已有委托，按来源顺序配对，新增逐项审批及中文问答。",
            ],
        }
        if index == max(places):
            return


# Manual normalization of the earliest WOz user descriptions with both required
# annotations. Each excerpt is checked against the original user turn, never the
# simulated agent's restatement. Keep the first instance of a vehicle/problem pair.
REPORTS = {
    3: ("等红灯较久时熄火，需要重新启动。", "stall"),
    11: ("多盏车灯不亮。", "lights"),
    29: ("转弯时出现很大的异响。", "turn_noise"),
    37: ("等红灯较久时熄火。", "stall"),
    58: ("停车时发现漏油。", "leak"),
    62: ("行驶时车辆向左跑偏。", "drift"),
    64: ("希望做一次常规保养。", "tune"),
    66: ("车辆漏油。", "leak"),
    71: ("车辆漏油。", "leak"),
    79: ("等红灯较久时反复熄火。", "stall"),
    83: ("希望做一次常规保养。", "tune"),
    92: ("等红灯较久时反复熄火。", "stall"),
    105: ("等红灯时熄火。", "stall"),
    130: ("车辆漏油。", "leak"),
    142: ("希望做一次常规保养。", "tune"),
    172: ("启动车辆时发出咔嗒声。", "start_noise"),
}


def first_span(row, label):
    for i, turn in enumerate(row["utterances"]):
        if turn["speaker"] != "USER":
            continue
        for span in turn.get("segments", []):
            if any(a["name"] in (label, label + ".accept") for a in span["annotations"]):
                assert turn["index"] == i and span["text"] in turn["text"]
                return i, span["text"], turn["text"]
    return None


def ticket_records():
    rows, source = checked("Taskmaster", "TM-1-2019/woz-dialogs.json")
    seen = set()
    for index, row in enumerate(rows):
        if not row["instruction_id"].startswith("auto-repair-"):
            continue
        model = first_span(row, "auto_repair.name.vehicle")
        reason = first_span(row, "auto_repair.reason.appt")
        if not model or not reason or index in (6, 17, 133, 161):
            continue
        model_turn, vehicle, _ = model
        reason_turn, _, excerpt = reason
        report, category = REPORTS[index]
        pair = (vehicle.strip(".").casefold().removeprefix("2014 "), category)
        if pair in seen:
            continue
        seen.add(pair)
        assert row["conversation_id"].startswith("dlg-")
        assert not any(ch.isdigit() for ch in excerpt)
        yield {
            "domain": "ticket", "source_id": row["conversation_id"], **source, "index": index,
            "original": {
                "instruction_id": row["instruction_id"],
                "vehicle_turn": model_turn, "vehicle_excerpt": vehicle,
                "reason_turn": reason_turn, "reason_excerpt": excerpt,
            },
            "args": {
                "ticket_id": f"T-{104 + len(seen)}", "queue": "tier-2",
                "note": f"{vehicle}，{report}",
            },
            "changes": [
                "摘录用户车型和报修轮次，诉求译为中文。省略姓名、联系方式、费用、预约安排和后续确认。",
                "汽修预约改编为本地支持台工单升级，新增工单号、tier-2 队列。未办理维修或预约。",
                "按不同车型与诉求组合首次出现顺序配对，新增逐项审批及中文问答。",
            ],
        }
        if len(seen) == 12:
            return


def save(domain, records, indices):
    assert [r["index"] for r in records] == indices
    assert len({r["source_id"] for r in records}) == len(records) == 12
    path = HERE / f"{domain}.json"
    text = json.dumps(records, indent=2, ensure_ascii=False) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != text:
            raise ValueError(f"Stored data differs from extraction: {path.name}")
    else:
        path.write_text(text, encoding="utf-8", newline="\n")
    print(domain, len(records))


if __name__ == "__main__":
    save("calendar", list(calendar_records()), [44, 45, 47, 48, 50, 51, 52, 54, 55, 56, 57, 59])
    save("ticket", list(ticket_records()), [3, 11, 29, 58, 62, 64, 71, 79, 83, 92, 105, 172])
