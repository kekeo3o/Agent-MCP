"""Fetch public papers and release sources; record exact versions and content hashes."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

HERE=Path(__file__).resolve().parent
CACHE=HERE/"cache/papers"
PAPERS={"sweplus_preprint":"2410.06992","benchguard":"2604.24955","aba":"2605.26079","transcript":"2607.27518",
        "harbor":"2609.04298","best_practices":"2507.02825","spoilers":"2610.22760","unreliable":"2610.16067"}
RELEASES={"sweplus_conference":"https://openreview.net/pdf/f39d33e424d2af8ca2a6e1380c41eddfcaa49122.pdf",
          "terminal21":"https://www.tbench.ai/news/terminal-bench-2-1",
          "tau3":"https://taubench.com/blog/tau3-task-fixes.html",
          "sweplus_archive":"https://zenodo.org/api/records/18005835"}


def fetch(name,url):
    file=CACHE/name
    if not file.exists():
        with urlopen(Request(url,headers={"User-Agent":"Mozilla/5.0 information fidelity research"}),timeout=32) as r:
            content=r.read()
        file.write_bytes(content)
    data=file.read_bytes()
    return data,dict(url=url,sha256=sha256(data).hexdigest(),bytes=len(data))


def collect(pair):
    key,val=pair
    info={"name":key}
    try:
        if key in RELEASES:
            _,info["release"]=fetch(key+(".pdf" if "conference" in key else ".html"),val)
        else:
            page,info["index"]=fetch(key+"_abs.html","https://arxiv.org/abs/"+val)
            versions=re.findall(r"\[v(\d+)\]",page.decode("utf-8","replace"))
            version=max(map(int,versions)) if versions else 1
            info["resolved_version"]=version
            address="https://arxiv.org/html/"+val+"v"+str(version)
            try:
                doc,info["body"]=fetch(key+"_full.html",address)
                if b"ltx_" not in doc:
                    raise ValueError("No article HTML")
            except Exception:
                _,info["body"]=fetch(key+".pdf","https://arxiv.org/pdf/"+val+"v"+str(version))
    except Exception as exc:
        info["error"]=type(exc).__name__
    return info


if __name__=="__main__":
    CACHE.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(collect,{**PAPERS,**RELEASES}.items()))
    (HERE/"references.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
    print([(r["name"],r.get("resolved_version"),r.get("error","ok")) for r in rows])
