"""Separate, offline rank diagnostic using the repository's own cached router assets."""
import json,hashlib,sys,os
from pathlib import Path
here=Path(__file__).resolve().parent
router=here.parents[1]/'mcp-routing-inertia'
sys.path.insert(0,str(router))
os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
from routing_inertia.retrieval import BM25Okapi,tokenize,order,INSTRUCTION
from transformers import AutoTokenizer, AutoModel
import torch
torch.set_num_threads(4)
path=router/'.cache/bge-small-en-v1.5'
tk=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
model=AutoModel.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_safetensors=True).eval()
out=[]
cases=[json.loads(x) for x in (here/'frozen/cases.jsonl').read_bytes().splitlines()]
for c in cases:
    if c["d"]!="d10" or c['condition']!='low_more':continue
    ops=c["state"]["ops"]
    texts=[f"{k}: {i} -> {o} ({'extended' if l else 'standard'})" for k,(i,o,l) in ops.items()]
    query=c['messages'][0]['content'].split('First five')[0].strip()
    bm=BM25Okapi(list(map(tokenize,texts))).get_scores(tokenize(query))
    with torch.inference_mode():
        z=model(**tk([INSTRUCTION+query]+texts,padding=True,truncation=True,max_length=512,return_tensors="pt")).last_hidden_state[:,0]
        z=torch.nn.functional.normalize(z,p=2,dim=1)
        dp=(z[1:]@z[0]).numpy()
    for typ,scores in [('BM25',bm),('BGE-small',dp)]:
        ranking=[list(ops)[i] for i in order(scores)]
        out.append(dict(base=c['base'],ranker=typ,ranking=ranking,query=query,documents=texts,
          path=c['gold']['paths'][0],hits5=len(set(ranking[:5])&set(c['gold']['paths'][0]))))
result=dict(hashes={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in [router/'routing_inertia/retrieval.py',path/'model.safetensors',path/'tokenizer.json',router/'requirements.lock.txt']},data=out)
(here/'evidence/retrieval.json').write_text(json.dumps(result,indent=1)+'\n',encoding='utf8')
for r in ['BM25','BGE-small']:
    print(r,sum(x['hits5']==2 for x in out if x['ranker']==r),'/6')
