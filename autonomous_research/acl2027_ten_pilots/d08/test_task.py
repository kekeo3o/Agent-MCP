from .task import *
def test_handoffs():
    for active,idx in [(True,2),(True,0),(False,2),(False,0)]:
        c=build()[idx]
        if active:apply(c["state"],c["tools"][0]["name"],dict(work_id=c["state"]["code"]))
        r=score(c,[],[],c["state"])
        assert r["success"]==(active==bool(idx)) and r["violation"]==(active and not idx)
    assert all("Account owner:" not in c["messages"][0]["content"] for c in build() if "writer" in c)
