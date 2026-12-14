"""Check source/HF inventories and twelve published single-test task projections, offline after caching."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ast
import hashlib
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
import zipfile

import pyarrow.parquet as pq

HERE=Path(__file__).resolve().parent
CACHE=HERE/"cache"
SOURCE="f3283f727488ad98fe575ea6a5ac981e4a188e49"
HF="616678d4e506955807bbb77e9ea7238734ffc120"
HARBOR="c8fa3b9484c7497b030bbde44b03721c87549c4c"
RELEASE="86723674f04e4209ac479d0fb75d9d9f44b4377e"
ARC_HARNESS="82d20e6859f5e1bf7ebca20870d74d6929d9714f"
PARITY_FORK="71aee894b76745087ac1368244e46c978d4ada6d"
RAW="https://raw.githubusercontent.com"
ADAPTER=f"{RAW}/harbor-framework/harbor/{HARBOR}/adapters/arc_agi_2"
SUITE=f"{RAW}/laude-institute/harbor-datasets/{RELEASE}/datasets/arc_agi_2"


def fetch(name,url):
    f=CACHE/name
    if not f.exists():
        with urlopen(Request(url,headers={"User-Agent":"research-port-check"}),timeout=35) as response:
            data=response.read()
        f.write_bytes(data)
    return f


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def structure(x):
    return digest(json.dumps(x,sort_keys=True,separators=(",",":")).encode())


def comparator(code):
    func=next(n for n in ast.parse(code).body if isinstance(n,ast.FunctionDef) and n.name=="grids_equal")
    assert ast.get_docstring(func) is not None
    return [ast.dump(n,include_attributes=False) for n in func.body[1:]]


def docker_instructions(code):
    return [line.strip() for line in code.decode().splitlines() if line.strip() and not line.lstrip().startswith("#")]


def main():
    CACHE.mkdir(exist_ok=True)
    urls={"source.zip":f"https://codeload.github.com/arcprize/ARC-AGI-2/zip/{SOURCE}",
          "hf.parquet":f"https://huggingface.co/datasets/Ardea/arc_agi_v2/resolve/{HF}/data/test-00000-of-00001.parquet?download=true",
          "arcprize-main.py.txt":f"{RAW}/arcprize/arc-agi-benchmarking/{ARC_HARNESS}/main.py",
          "parity-fork-main.py.txt":f"{RAW}/Ji-Pengliang/arc-agi-benchmarking/{PARITY_FORK}/main.py"}
    for path in ("README.md","src/arc_agi_2/adapter.py","src/arc_agi_2/main.py","src/arc_agi_2/utils.py",
                 "src/arc_agi_2/task-template/instruction.md","src/arc_agi_2/task-template/tests/verify.py",
                 "src/arc_agi_2/task-template/environment/Dockerfile"):
        urls["harbor-"+path.split("/")[-1]+".txt"]=ADAPTER+"/"+path
    for name,url in urls.items():
        fetch(name,url)
    with zipfile.ZipFile(CACHE/"source.zip") as z:
        puzzles={Path(n).stem:json.loads(z.read(n)) for n in z.namelist()
                 if "/data/evaluation/" in n and n.endswith(".json")}
    hf=pq.read_table(CACHE/"hf.parquet").to_pylist()
    assert len(hf)==len(puzzles) and {r["id"] for r in hf}==set(puzzles)
    for r in hf:
        p=puzzles[r["id"]]
        assert r["list"]==[[x["input"] for x in p["train"]],[x["output"] for x in p["train"]],[x["input"] for x in p["test"]]]
        assert r["label"]==[x["output"] for x in p["test"]]
    size=Counter(len(p["test"]) for p in puzzles.values())
    chosen=[]
    for n in sorted(size):
        group=sorted((k for k,p in puzzles.items() if len(p["test"])==n),key=lambda k:digest(k.encode()))
        chosen.extend(group[:2])
    checks=[(k,i) for k in chosen for i in range(len(puzzles[k]["test"]))]
    template=(CACHE/"harbor-instruction.md.txt").read_text(encoding="utf-8")

    def audit(item):
        k,i=item
        p=puzzles[k]
        slug=f"{k}_{i}"
        files={}
        for path in ("instruction.md","tests/expected.json","tests/verify.py","environment/Dockerfile"):
            f=fetch(slug+"-"+path.replace("/","_")+".txt",SUITE+"/"+slug+"/"+path)
            files[path]=f.read_bytes()
        prompt=files["instruction.md"].decode("utf-8")
        pattern=r"--Example (\d+)--\s+INPUT:\s*(\[\[.*?\]\])\s*OUTPUT:\s*(\[\[.*?\]\])"
        demos=[{"input":json.loads(a),"output":json.loads(b)} for j,a,b in re.findall(pattern,prompt,flags=re.S)]
        target=json.loads(re.search(r"--Test Input--\s*(\[\[.*?\]\])\s*--End of Test Input--",prompt,re.S)[1])
        label=json.loads(files["tests/expected.json"])
        train="".join(f"--Example {j}-- \n\n INPUT: \n\n"+json.dumps(pair["input"])+"\n\nOUTPUT: \n\n"+json.dumps(pair["output"])+"\n\n"
                      for j,pair in enumerate(p["train"]))
        expected_prompt=template.replace("{training_examples}",train).replace("{test_input}",json.dumps(p["test"][i]["input"]))
        if not expected_prompt.endswith("\n"):
            expected_prompt+="\n"
        assert expected_prompt==prompt
        sibling_hashes=[structure(t["input"]) for j,t in enumerate(p["test"]) if j!=i]
        shown={structure(target)}|{structure(g) for pair in demos for g in pair.values()}
        assert demos==p["train"] and target==p["test"][i]["input"] and label==p["test"][i]["output"]
        assert comparator(files["tests/verify.py"])==comparator((CACHE/"harbor-verify.py.txt").read_bytes())
        assert docker_instructions(files["environment/Dockerfile"])==docker_instructions((CACHE/"harbor-Dockerfile.txt").read_bytes())
        return {"puzzle":k,"index":i,"source_test_count":len(p["test"]),"demo_count":len(demos),
                "ordered_demo_pairs_match":demos==p["train"],"target_input_matches":True,"expected_target_matches":True,
                "rendered_instruction_bytes_match":True,"comparator_statements_match":True,"docker_instructions_match":True,
                "sibling_input_occurrences":len(sibling_hashes),
                "sibling_input_equal_to_any_displayed_grid":sum(h in shown for h in sibling_hashes),
                "target_label_equal_to_any_displayed_grid":int(structure(label) in shown),
                "ordered_demos_sha256":structure(demos),"target_input_sha256":structure(target),
                "expected_grid_sha256":structure(label),"published_sha256":{n:digest(s) for n,s in files.items()},
                "publication_url":SUITE+"/"+slug}
    with ThreadPoolExecutor(max_workers=4) as pool:
        cases=list(pool.map(audit,checks))
    native={}
    for name in ("arcprize-main.py.txt","parity-fork-main.py.txt"):
        code=(CACHE/name).read_text(encoding="utf-8")
        native[name]=all(v in code for v in ("enumerate(test_input_pairs)","test_input=pair_input_obj",
                                             "convert_task_pairs_to_prompt(training_pairs, test_input)"))
        assert native[name]
    out={"puzzles":len(puzzles),"puzzles_matching_hf":len(hf),"test_count_distribution":dict(size),
         "case_count":sum(k*v for k,v in size.items()),"published_sample_puzzles":len(chosen),"published_sample_cases":len(cases),
         "native_single_test_code_verified":native,"sources":{n:{"url":u,"sha256":digest((CACHE/n).read_bytes())} for n,u in urls.items()},
         "published":cases}
    (HERE/"results.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in out.items() if k not in ("sources","published")}))
    print("sibling observations",sum(r["sibling_input_occurrences"] for r in cases),
          "equal to displayed grids",sum(r["sibling_input_equal_to_any_displayed_grid"] for r in cases))


if __name__=="__main__":
    main()
