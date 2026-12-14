"""Read-only census of the frozen public GPT-5 MCP shopping run. No model calls."""
from collections import Counter
from hashlib import sha1, sha256
from pathlib import Path
import csv
import json
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parent
CACHE=ROOT/"webmall"
REV="152b7c78258fffffccea9b38ef9210e7bcd2dfcd"
REPO="wbsg-uni-mannheim/WebMall-Interfaces"
HISTORY="results/mcp/gpt-5-medium/hybrid_execution_history_20251010_173023.json"
SEARCH={"find_items_techtalk","query_stock","get_items_by_keyword","search_products"}
PATHS=[HISTORY,"results/all_results.csv","src/benchmark_api_mcp.py","src/nlweb_mcp/search_engine.py"]+[
    "src/api_mcp/hybrid_server_"+c+".py" for c in "abcd"]


def fetch(path,relative):
    if not path.exists():
        path.write_bytes(urlopen(relative,timeout=100).read())
    return path.read_bytes()


def main():
    CACHE.mkdir(exist_ok=True)
    tree=json.loads(fetch(CACHE/"tree.json",f"https://api.github.com/repos/{REPO}/git/trees/{REV}?recursive=1"))
    assert tree["sha"]==REV
    ids={i["path"]:i["sha"] for i in tree["tree"]}
    sources={}
    for remote in PATHS:
        contents=fetch(CACHE/Path(remote).name,f"https://raw.githubusercontent.com/{REPO}/{REV}/{remote}")
        git_blob=sha1(f"blob {len(contents)}\0".encode()+contents).hexdigest()
        assert git_blob==ids[remote],remote
        sources[remote]=sha256(contents).hexdigest()
    raw=json.loads((CACHE/Path(HISTORY).name).read_bytes())
    out=[]
    for task in raw["results"]:
        calls=[x for x in task["tool_calls"] if x["tool_name"] in SEARCH]
        request_gold=set(task["correct_model_answers"])|set(task["missing_urls"])
        assert set(task["hybrid_correct_retrieved"])<=request_gold
        returned=task["raw_response"]
        try:
            parsed=json.loads(returned)
            urls_only=isinstance(parsed,dict) and set(parsed)=={"urls"} and isinstance(parsed["urls"],list)
        except (ValueError,TypeError):
            urls_only=False
        out.append(dict(id=task["task_id"],category=task["task_category"],cheapest=task["task_category"].startswith("Cheapest"),
                        exact=bool(task["task_completion_rate"]),search_shops=len({x["mcp_server"] for x in calls}),
                        later_page=any(int(a.get("page",a.get("page_num",a.get("page_number",1))))>1 for a in (x["tool_arguments"] for x in calls)),
                        price_order=any(a.get("sort_by_price")=="asc" or a.get("result_order")=="price_low" for a in (x["tool_arguments"] for x in calls)),
                        gold_count=len(request_gold),gold_all_retrieved=bool(request_gold) and set(task["hybrid_correct_retrieved"])==request_gold,
                        urls_only=urls_only,no_response=returned=="Error: No response content",search_calls=len(calls)))
    assert len(out)==len({x["id"] for x in out})==91
    subset=[r for r in out if r["cheapest"]]
    with (CACHE/"all_results.csv").open(encoding="utf-8-sig",newline="") as f:
        table=list(csv.DictReader(f))
    summary={"archive_tasks":len(out),"archive_calls":sum(len(t["tool_calls"]) for t in raw["results"]),
             "all_results_csv_rows":len(table),"official_categories":dict(Counter(r["category"] for r in out)),
             "cheapest_tasks":len(subset),"cheapest_shop_counts":dict(Counter(r["search_shops"] for r in subset)),
             "cheapest_totals":{k:sum(r[k] for r in subset) for k in ("exact","gold_all_retrieved","price_order","later_page","urls_only","no_response")},
             "gold_retrieved_by_exact":dict(Counter(f"retrieved={r['gold_all_retrieved']}/exact={r['exact']}" for r in subset)),
             "user_scope_claims":"not identifiable from URL-only response format"}
    (ROOT/"webmall_results.json").write_text(json.dumps({"commit":REV,"sources":sources,"summary":summary,"tasks":out},indent=2),encoding="utf-8")
    print(json.dumps(summary))


if __name__=="__main__":
    main()
