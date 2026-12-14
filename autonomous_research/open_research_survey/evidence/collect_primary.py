"""Cache public article metadata and section locators for the scope/communication reading stream."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import re
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup

HERE = Path(__file__).resolve().parent
CACHE = HERE / "sources"
DEEP = {"D03","D05","D06","D07","D08","D11","D28"}


def fetch(url, target):
    if not target.exists():
        with urlopen(Request(url, headers={"User-Agent":"Mozilla/5.0 academic literature review"}), timeout=35) as response:
            target.write_bytes(response.read())
    return target.read_bytes()


def collect(spec):
    key,identifier,status,venue,topic,note=spec
    page=fetch("https://arxiv.org/abs/"+identifier,CACHE/(key+"-abs.html"))
    soup=BeautifulSoup(page,"html.parser")
    def meta(name):
        return [v["content"] for v in soup.select('meta[name="'+name+'"]')]
    versions=re.findall(r"\[v(\d+)\]",soup.get_text(" ",strip=True))
    v=max(map(int,versions)) if versions else 1
    article="https://arxiv.org/html/"+identifier+"v"+str(v)
    title=meta("citation_title")[0]
    author=meta("citation_author")
    comments=soup.select_one("td.comments")
    row=dict(id=key,title=title,authors="、".join(author[:2])+(" 等" if len(author)>2 else ""),
             year=int(meta("citation_date")[0][:4]) if meta("citation_date") else int("20"+identifier[:2]),
             status=status,status_url=venue,url="https://arxiv.org/abs/"+identifier+"v"+str(v),
             topic=topic,reading="精读" if key in DEEP else "定向核查",contribution=note,
             all_authors=author,comments=comments.get_text(" ",strip=True) if comments else "")
    info={"abs_sha256":sha256(page).hexdigest(),"url":article}
    try:
        body=fetch(article,CACHE/(key+"-full.html"))
        full=BeautifulSoup(body,"html.parser")
        sections=full.select("section.ltx_section, section.ltx_appendix")
        if not sections:
            raise ValueError("article sections unavailable")
        info.update(body_sha256=sha256(body).hexdigest(),sections=[s.find(["h2","h3"]).get_text(" ",strip=True) for s in sections if s.find(["h2","h3"])])
    except Exception as exc:
        info["html_error"]=type(exc).__name__
    return row,info


if __name__=="__main__":
    CACHE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        data=list(pool.map(collect,json.loads((HERE/"scope_sources.json").read_bytes())))
    (HERE/"scope_catalog.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r,i in data),encoding="utf-8")
    (HERE/"scope_reading_sources.json").write_text(json.dumps({r["id"]:i for r,i in data},ensure_ascii=False,indent=2),encoding="utf-8")
    for row,info in data:
        print(row["id"],row["title"],row["comments"][:180],info.get("html_error","OK"))
