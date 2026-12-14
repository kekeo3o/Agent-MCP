"""Freeze Harbor task directory IDs from the immutable release without reading task contents."""
import hashlib
import json
from pathlib import Path
import httpx

HERE = Path(__file__).resolve().parent
SEED = "IF2-20261210"
COMMITS = {"harbor-framework/harbor-datasets":"37db108843a49bb31a592e37a75e2c40dc3f9749",
           "harbor-framework/adapters":"1e2b71eabe9c9edd811835b9e2a821dbf29e6fb6",
           "harbor-framework/harbor":"c8fa3b9484c7497b030bbde44b03721c87549c4c",
           "RUCKBReasoning/SpreadsheetBench":"49b73a94775fb489063f60ca1865e3a650079a79",
           "HF:KAKA22/SpreadsheetBench":"ab0b742b0fc95b946f212d80ac7771b5531272e4"}


def key(task_id):
    return hashlib.sha256(f"{SEED}|{task_id}".encode("utf8")).hexdigest()


if __name__ == "__main__":
    repo = "harbor-framework/harbor-datasets"
    url = f"https://api.github.com/repos/{repo}/contents/datasets/spreadsheetbench-verified?ref={COMMITS[repo]}"
    response = httpx.get(url, timeout=45, follow_redirects=True)
    response.raise_for_status()
    ids = sorted(x["name"] for x in response.json() if x["type"]=="dir")
    assert len(set(ids)) == len(ids) == 400
    chosen = sorted(ids,key=lambda x:(key(x),x))[:18]
    obj = {"family":"SpreadsheetBench Verified 400 -> Harbor","pins":COMMITS,"seed":SEED,
           "sort":"ascending sha256(UTF8(seed + '|' + raw Harbor directory ID)); tiebreak task ID",
           "frame":"all 400 directories of the fixed published Harbor dataset; verify native mapping after sampling",
           "n":18,"ids":ids,"selected":chosen,"selected_digest":{x:key(x) for x in chosen},
           "include":"All 18 ranked IDs regardless of findings. No outcome filtering or replacements.",
           "missing":"Missing upstream, worksheet or ambiguous mapping remains in denominator as H. All semantic labels multi-label.",
           "scope":"Compare native single-round code-generation protocol on verified_400 with released Harbor terminal task. Native multi-round is a sensitivity channel. Information can migrate between prompt and allowed tools without being lost.",
           "exposure":"No selected task prompt, workbook value, specific diff or model result inspected before this freeze. Search snippets of public adapter documentation mentioned family-level changes; this is purposive family selection, random-by-hash tasks."}
    path = HERE/"freeze.json"
    payload = (json.dumps(obj,indent=2,ensure_ascii=False)+"\n").encode("utf8")
    if path.exists() and path.read_bytes()!=payload:
        raise SystemExit("Frozen sampling manifest differs")
    path.write_bytes(payload)
    print("frozen",len(ids),len(chosen),hashlib.sha256(payload).hexdigest())
