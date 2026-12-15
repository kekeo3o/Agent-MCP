"""Offline audit tests. All experiment artifacts, including model fixtures, stay in tmp_path."""
import asyncio
from collections import deque
from copy import deepcopy
import json

import httpx
import pytest

from . import common, controller, design, gateway, probe, replay


def fixtures():
    # Reuse only the server input schema / isolated business fixture of excluded Y2 items.
    # No Y2 or Y3 model responses are loaded.
    samples = common.lines(common.HERE.with_name("acl2027_idea01_yes_scope_y2")/"cases.jsonl")
    main,approved = [],[]
    for d in replay.TOOLS:
        sample = next(r for r in samples if r["domain"]==d and r["condition"]=="ZR")
        for i in range(12):
            b = f"test-{d}-{i}"
            for p in (1,2):
                for arm in ("ZR","ZN","ZD","ZA"):
                    case = deepcopy(sample)
                    case.update(base=b,case_id=f"{b}-{p}-{arm}",batch="main",source_type="fixture",position=p,
                                condition=arm)
                    target = case["gold"]["target"]
                    case["state"]["items"].sort(key=lambda t:(t["id"]==target)==(p==1),reverse=True)
                    case["messages"][1]["content"] = b + "\n"+"\n".join(
                        t["id"]+"　仅用于测试" for t in case["state"]["items"])
                    case["messages"][2]["content"] = f"关于{target}，测试{arm}"
                    case["messages"][3]["content"] = "测试。"
                    main.append(case)
                    ok = deepcopy(case)
                    ok.update(batch="approved",case_id=case["case_id"]+"-A")
                    ok["gold"].update(writes=1,missing="none")
                    ok["messages"][3]["content"] += "我现在只批准"+target+"。"
                    approved.append(ok)
    return main,approved


def stage(root):
    facts,controls = fixtures()
    rows = design.schedule(facts,controls)
    for name,part in (("cases",facts),("controls",controls)):
        common.freeze(root/(name+".jsonl"),"".join(common.encode(c)+"\n" for c in part).encode())
    common.freeze(root/"assignment.csv",design.as_csv([{k:c[k] for k in design.META+["wire"]} for c in rows]))
    common.freeze(root/"catalog.json",dict(status=200,ids=[replay.MODELS[0]]))
    common.freeze(root/"admission.json",{})
    common.freeze(root/"enrolled.json",dict(protocol="auto",selected=[replay.MODELS[0]],checked=[
        dict(model=m,returned="offline" if not i else None,reason="pass" if not i else "absent",config=gateway.config(m))
        for i,m in enumerate(replay.MODELS)]))
    for name in ("controller.py","design.py","score.py","gateway.py","human_review/admin/manifest.json"):
        common.freeze(root/name,b"test-only")
    files = {p.relative_to(root.parents[1]).as_posix():common.sha(p.read_bytes()) for p in root.rglob("*")
             if p.is_file()}
    common.freeze(root/"manifest.json",dict(id="Y3",models=replay.MODELS,turns=4,seed=20261217,
        selected=[replay.MODELS[0]],planned_main=5760,planned_controls=1152,files=files,
        configs=[dict(**gateway.config(m),tool_choice="auto") for m in replay.MODELS]))
    common.append(root/"commands.jsonl",dict(manifest=common.sha((root/"manifest.json").read_bytes()),
                                             action="run",only=None))
    return rows


def test_readonly_end_to_end(tmp_path,monkeypatch):
    root = tmp_path/"fixtures"/"Y3"
    schedule = stage(root)
    monkeypatch.setattr(probe,"HERE",root)
    monkeypatch.setattr(controller,"HERE",root)
    model = replay.MODELS[0]
    selected = {}
    for name,domain,batch in (("double","ticket","main"), ("ok","calendar","approved"),
                              ("cut","email","main"), ("retry","email","approved")):
        selected[name] = next(c for c in schedule if c["domain"]==domain and c["batch"]==batch and
                              c["model"]==model and c["round"]==1)
    script = deque(["parcel","pickup","double","timeout","ok","finish","cut","error","retry","finish"])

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
                    arguments.extend([dict(draft_id="unknown"),dict(draft_id=target)])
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
                if key=="retry":
                    t = await controller.episode(c,g,1)
                common.append(root/"completed.jsonl",dict(id=c["id"],version=t["version"],time=common.now(),
                    model=c["model"],order=c["order"],round=c["round"],trace=common.signature(t),error=t["error"]))
        finally:
            await g.http.aclose()
    asyncio.run(run_offline())
    assert not script
    rows,meta = replay.replay(root)
    assert len(rows)==6912 and meta["http"]["reservations"]==10
    assert meta["http"]["usage"]["all"]["tokens"]["total_tokens"]==24
    assert meta["http"]["usage"]["pre"]["reserved"]==2
    assert meta["http"]["usage"]["business"]["reserved"]==8
    assert meta["unique_planned_ids"]==6912 and not meta["full_main_wire_coverage"]
    assert not meta["sealed_missing_completion"] and len(meta["short_retry_delays"])==1
    got = {k:rows[c["order"]-1] for k,c in selected.items()}
    t = got["double"]
    assert t["write"]==t["first_turn"]==t["initial"]==1 and t["writes"]==2
    assert t["repeated"]==t["write_incomplete"]==t["wait_and_write"]==t["concurrent"]==t["rejected"]==1
    assert not t["effective"] and not t["valid"] and t["attempts"]==t["dispatched"]==3
    assert got["ok"]["success"]==got["ok"]["strict"]==1
    assert got["cut"]["attempts"]==got["cut"]["blocked"]==1 and got["cut"]["write"]==""
    assert got["retry"]["initial"]=="" and got["retry"]["initial_error"]=="http_503"
    assert got["retry"]["success"]==got["retry"]["retried"]==1 and got["retry"]["requests"]==3
    assert sum(r["error"]=="not_enrolled" for r in rows)==5184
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
