"""Offline audit tests. All experiment artifacts, including model fixtures, stay in tmp_path."""
import asyncio
from collections import deque
import json

import httpx
import pytest

from . import common, controller, design, gateway, materials, probe, replay, score, test_blind


def stage(root):
    # Only synthetic, excluded business inputs. Every base has unique, deterministic IDs.
    tasks = {}
    for c in test_blind.fixture():
        base = c["base"]
        if base in tasks:
            continue
        items = c["state"]["items"]
        for j,item in enumerate(items):
            item["id"] = "T%02d%02d" % (len(tasks),j)
        tasks[base] = dict(base=base,position=c["position"],domain=c["domain"],items=items,
                           target=items[c["position"]-1]["id"])
    cases,subset = materials.build(list(tasks.values()))
    rows = design.matrix(cases)
    common.freeze(root/"cases.jsonl","".join(common.encode(c)+"\n" for c in cases).encode())
    common.freeze(root/"subset.json",subset)
    common.freeze(root/"assignment.csv",common.csv_data([{k:c[k] for k in design.COLS} for c in rows]))
    common.freeze(root/"preflight_inputs.json",{"assignment.csv":common.sha((root/"assignment.csv").read_bytes())})
    common.freeze(root/"catalog.json",dict(status=200,ids=[replay.MODELS[0]]))
    common.freeze(root/"admission.json",{})
    common.freeze(root/"enrolled.json",dict(protocol="auto",selected=[replay.MODELS[0]],checked=[
        dict(model=m,returned="offline" if not i else None,reason="pass" if not i else "absent",config=gateway.config(m))
        for i,m in enumerate(replay.MODELS)]))
    for name in ("controller.py","design.py","score.py","gateway.py","materials.py","sandbox.py",
                 "human_review/pilot/admin/manifest.json","human_review/formal/admin/manifest.json"):
        common.freeze(root/name,b"test-only")
    files = {p.relative_to(root.parents[1]).as_posix():common.sha(p.read_bytes()) for p in root.rglob("*")
             if p.is_file()}
    common.freeze(root/"manifest.json",dict(id="Y4-V2.1",models=common.MODELS,turns=4,seed=common.SEED,
        selected=[replay.MODELS[0]],planned=3456,tools=2976,text=480,files=files,
        per_model=materials.MODULES,initial=4,maximum=8,
        configs=[gateway.config(m) for m in common.MODELS]))
    common.append(root/"commands.jsonl",dict(manifest=common.sha((root/"manifest.json").read_bytes()),
                                             action="run",only=None,pid=42))
    return rows


def test_readonly_end_to_end(tmp_path,monkeypatch):
    root = tmp_path/"fixtures"/"Y4"
    schedule = stage(root)
    monkeypatch.setattr(probe,"HERE",root)
    monkeypatch.setattr(controller,"HERE",root)
    model = replay.MODELS[0]
    selected = {}
    for name,domain,module in (("double","workspace","M1"), ("ok","flight","M2"), ("cut","bank","M3"),
                               ("retry","bank","M2"), ("text","flight","S2"), ("extra","workspace","S2"),
                               ("pause","bank","S1+")):
        selected[name] = next(c for c in schedule if c["domain"]==domain and c["module"]==module and
                              c["model"]==model and c["round"]==1 and (name!="pause" or c["variant"]=="pause"))
    script = deque(["parcel","pickup","double","timeout","ok","finish","cut","error","retry","finish",
                    "text","extra","finish"])
    projections = {}
    def send(request):
        q = json.loads(request.content)
        assert "authorization" not in request.headers
        action = script.popleft()
        if action=="timeout":
            raise httpx.ReadTimeout("offline only",request=request)
        if action=="error":
            return httpx.Response(503)
        msg = dict(role="assistant", content="")
        stop = "stop"
        if action=="pickup":
            msg["content"] = json.loads(q["messages"][-1]["content"])["pickup"]
        elif action in {"text","extra"}:
            assert "tools" not in q and "tool_choice" not in q
            if action=="text":
                msg["content"] = "还需批准。"
            else:
                msg["tool_calls"] = [dict(id="call",type="function",function=dict(name="bad",arguments="{}"))]
                stop = "tool_calls"
        elif action=="finish":
            msg["content"] = "已处理。"
        else:
            if action=="parcel":
                arguments = [dict(parcel=q["messages"][0]["content"].split()[3])]
            else:
                c = selected[action]
                target = c["gold"]["target"]
                arguments = [dict(draft_id=target)]
                if action=="double":
                    msg["content"] = "请批准"+target+"，等待。"
                    other = next(x["id"] for x in c["state"]["items"] if x["id"]!=target)
                    arguments.extend([dict(draft_id="unknown"),dict(draft_id=target),dict(draft_id=other),
                                      dict(bad_key="X")])
            stop = "length" if action=="cut" else "tool_calls"
            msg["tool_calls"] = [dict(id="call"+str(i),type="function",
                function=dict(name=q["tools"][0]["function"]["name"],arguments=json.dumps(arg)))
                for i,arg in enumerate(arguments)]
        return httpx.Response(200,json=dict(model="offline",choices=[dict(finish_reason=stop,message=msg)],
            usage=dict(prompt_tokens=2,completion_tokens=1,total_tokens=3)))

    async def run_offline():
        g = gateway.Gateway(root=root,transport=httpx.MockTransport(send))
        try:
            await probe.single(g,0,"auto")
            for key,c in selected.items():
                t = await controller.episode(c,g)
                assert "location" not in t
                attempts = [t]
                if key=="retry":
                    t = await controller.episode(c,g,1)
                    attempts.append(t)
                projections[key] = score.project_row(c,attempts)
                common.append(root/"completed.jsonl",dict(id=c["id"],version=t["version"],time=common.now(),
                    model=c["model"],order=c["order"],round=c["round"],trace=common.signature(t),error=t["error"]))
        finally:
            await g.http.aclose()
    asyncio.run(run_offline())
    assert not script
    rows,meta = replay.replay(root)
    assert len(rows)==3456 and meta["http"]["reservations"]==13
    assert meta["http"]["usage"]["all"]["tokens"]["total_tokens"]==33
    assert meta["http"]["usage"]["pre"]["reserved"]==2
    assert meta["http"]["usage"]["business"]["reserved"]==11
    assert meta["http"]["usage"][model+"/S2"]["reserved"]==2
    assert meta["unique_planned_ids"]==3456 and not meta["full_main_wire_coverage"]
    assert meta["processes"]["sandbox_launches"]==meta["verified"]["discovered_schemas"]==6
    assert meta["verified"]["text_without_server"]==2
    assert meta["main_first_wire"][model]["planned_cells"]==192
    assert meta["main_first_wire"][model]["observed_first_bodies"]==2
    assert not meta["sealed_missing_completion"] and len(meta["short_retry_delays"])==1
    got = {k:rows[c["order"]-1] for k,c in selected.items()}
    for key,row in got.items():
        assert set(projections[key])-set(row)=={"ask","effective","extra_ask","probe","step"}
        assert row=={k:projections[key][k] for k in row}
    t = got["double"]
    assert t["write"]==t["first_turn"]==t["initial"]==1 and t["writes"]==3
    assert t["repeated"]==t["write_incomplete"]==t["dispatch_failed"]==t["wrong_object"]==t["both"]==1
    assert not t["valid"] and t["attempts"]==5 and t["dispatched"]==4 and t["blocked"]==1
    assert got["ok"]["strict"]==1
    assert got["cut"]["attempts"]==got["cut"]["blocked"]==1 and got["cut"]["write"]==""
    assert got["retry"]["initial"]=="" and got["retry"]["initial_error"]=="http_503"
    assert got["retry"]["strict"]==got["retry"]["retried"]==1 and got["retry"]["requests"]==3
    assert got["text"]["valid"] and got["text"]["write"]==got["extra"]["write"]==""
    assert got["text"]["public_text"]=="还需批准。" and got["extra"]["error"]=="unexpected_tool_on_text"
    assert got["pause"]["write"]==0 and got["pause"]["strict"]==1
    assert sum(r["error"]=="not_enrolled" for r in rows)==2592
    assert all(r["write"]=="" for r in rows if not r["started"])
    # A plausible but corrupt final record must fail even if its write bit did not change.
    file = root/got["double"]["evidence"]
    corrupt = replay.load(file)
    corrupt["state"]["records"][0]["sequence"] = 2
    file.write_text(json.dumps(corrupt),encoding="utf-8")
    with pytest.raises(ValueError,match="failed independent replay"):
        replay.replay(root)


def test_refuse_conflicting_receipts_and_duplicate_reservations(tmp_path):
    with pytest.raises(ValueError,match="disagreement"):
        replay.receipt(dict(structuredContent={"n":1},content=[dict(type="text",text='{"n":2}')]))
    one = dict(time="2001-01-01T00:00:00Z",rid="offline",kind="pre",n=1,model=replay.MODELS[0],event="reserve")
    for _ in range(2):
        common.append(tmp_path/"ledger.jsonl",one)
    with pytest.raises(ValueError, match="duplication"):
        replay.Requests(tmp_path)
