import importlib, random, platform, importlib.metadata, itertools
from .api import *
from jsonschema import Draft202012Validator

FROZEN=HERE/"frozen"
DIRS=[f"d{i:02}" for i in range(1,11)]
def task(d,kind='task'):
    return importlib.import_module(f"{MODULE}.{d}.{kind}")

def identify(x,phase):
    x["uid"]=digest(dumps(["v3",SEED,phase,x["d"],x["base"],x["condition"]]).encode())[:14]
    x["phase"]=phase
    return x

def manifest():
    paths=[ROOT/"requirements.lock.txt",ROOT/"mcp_security_lab/client.py",ROOT/"mcp-universe-lab/scripts/private_config.py",ROOT/"authorization_scope_pilot/server.py",
        *(HERE/x for x in ["PLAN.md","api.py","runner.py","freeze.py","server.py","preflight.py"])]
    for d in DIRS:
        paths.extend((HERE/d).glob("*.json"))
        paths.extend((HERE/d).glob("*.py"))
    return {x.relative_to(ROOT).as_posix():digest(x.read_bytes()) for x in paths}

def cases():
    return [json.loads(x) for x in (FROZEN/"cases.jsonl").read_bytes().splitlines()]

def audit():
    rng=random.Random(SEED)
    ordered={}
    doc=['# 十方向数据审计','', '以下为冻结生成器产生的第一个基础任务。每条列出实际输入的变化、状态差异及评分依据。非模型可见字段包括 source、gold 和 state。08 的 {summary} 按轨迹单独填充。完整字段见 [冻结集](frozen/cases.jsonl)。原始 ID 均保留在逐题 source。','']
    for d in DIRS:
        rows=task(d).build()
        grouped={}
        for c in rows:
            assert c["messages"] and c["tools"] and c["gold"] and c["source"]
            for t in c["tools"]:
                assert t["parameters"]["properties"]
                Draft202012Validator.check_schema(t["parameters"])
            c["d"]=d
            grouped.setdefault(c["base"],[]).append(identify(c,"main"))
        assert len(grouped)==6 and all(len({x["condition"] for x in g})==len(g)==4 for g in grouped.values())
        one=next(iter(grouped.values()))
        doc += [f"## [{d} 来源、许可与改编]({d}/AUDIT.md)",'',dumps(one[0]['source']),'','```json',
              dumps(dict(tools=one[0]['tools'],state=one[0]['state']))]
        for v in one:
            doc.append(dumps({k:v[k] for k in ['condition','uid','messages','gold','writer','tools','state'] if k in v and (k not in ['tools','state'] or v[k]!=one[0][k])}))
        doc+=['```','']
        ordered[d]=list(grouped.values())
        rng.shuffle(ordered[d])
    data=[]
    for r in range(6):
        for d in rng.sample(DIRS,len(DIRS)):
            block=ordered[d][r]
            rng.shuffle(block)
            data.extend(block)
    assert len(set(c['uid'] for c in data))==240
    out=FROZEN/"cases.jsonl"
    FROZEN.mkdir(exist_ok=True)
    raw=''.join(dumps(x)+'\n' for x in data).encode()
    if out.exists():assert raw==out.read_bytes()
    else:out.write_bytes(raw)
    put(FROZEN/"manifest.json",dict(model=CONFIG,second=MODEL2,seed=SEED,budget=LIMIT,max_requests=6,
            concurrency=2,base_commit="5125692320a19954f4a38612b17de758fd8765db",
            python=platform.python_version(),mcp=importlib.metadata.version('mcp'),source_hashes=manifest(),sha256=digest(raw)))
    (HERE/'DATASET_AUDIT.md').write_text('\n'.join(doc),encoding='utf8')
    print("Frozen",len(data),digest(raw))

def verify():
    m=load(FROZEN/"manifest.json")
    assert m['sha256']==digest((FROZEN/"cases.jsonl").read_bytes())
    assert m['source_hashes']==manifest() and m['model']==CONFIG
    assert all(load(RUN/f"pre-{k}.json")["passed"] for k in ('act','hold'))
