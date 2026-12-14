"""Two frozen retrievers. No external inference, no network, no training."""
import os
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', CUDA_VISIBLE_DEVICES='',
                  TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS="2",MKL_NUM_THREADS="2")
from pathlib import Path
from collections import Counter
from importlib.metadata import version
from hashlib import sha256
import re, math, json, zipfile
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModel

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
MODEL = LAB.parents[1] / 'mcp-routing-inertia/.cache/bge-small-en-v1.5'
PREFIX = "Represent this sentence for searching relevant passages: "
ARCHIVE = LAB/'substitutes/cache/in_n_out.zip'
DATA = 'data/appworld/'
torch.set_num_threads(2)


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def bm25(queries, docs):
    def tok(s):
        return re.findall('[a-z0-9]+',s.lower())
    docs = [Counter(tok(d)) for d in docs]
    n=len(docs)
    avg=sum(sum(d.values()) for d in docs)/n
    df=Counter(t for d in docs for t in d)
    inv={t:math.log(1+(n-f+.5)/(f+.5)) for t,f in df.items()}
    keys=[]
    for d in docs:
        reg=1.5*(.25+.75*sum(d.values())/avg)
        keys.append({t:inv[t]*f*2.5/(f+reg) for t,f in d.items()})
    return np.array([[sum(d.get(t,0.) for t in tok(q)) for d in keys] for q in queries])


def bge(queries,docs,meta):
    opts=dict(local_files_only=True,trust_remote_code=False)
    tokenizer=AutoTokenizer.from_pretrained(MODEL,**opts)
    model=AutoModel.from_pretrained(MODEL, use_safetensors=True,**opts).to('cpu').eval()
    @torch.inference_mode()
    def embed(texts,key):
        outputs=[]
        max_length=0
        for i in range(0,len(texts),32):
            x=tokenizer(texts[i:i+32],padding=True,truncation=False,return_tensors='pt')
            max_length=max(max_length,x.input_ids.size(1))
            assert max_length<=512
            outputs.append(torch.nn.functional.normalize(model(**x).last_hidden_state[:,0],p=2,dim=1))
        meta[key+'_max_tokens']=max_length
        return torch.cat(outputs)
    return (embed([PREFIX+q for q in queries],'query')@embed(docs,'doc').T).numpy()


def main():
    rows=json.loads((LAB/'substitutes/alignment013.json').read_bytes())['records']
    with zipfile.ZipFile(ARCHIVE) as z:
        qa=json.loads(z.read(DATA+'tool_retrieval/retrieval_test_data.json'))
        docs=json.loads(z.read(DATA+'api_documentation/apis.json'))
    assert len(qa)==len(rows)==492 and len(docs)==456
    document={d['name']:d['name']+' '+d['description'] for d in docs if not d['name'].startswith('supervisor.')}
    names=sorted(document)
    assert len(names)==450
    queries=[]
    for i,r in enumerate(rows):
        assert i+1==r['index']
        dep=qa[i]['api_dependency']
        gold=set(dep) | {a for d in dep.values() for values in d.values() for a in values}
        assert sorted(t for t in gold if not t.startswith('supervisor.'))==r['retrieval_set']
        queries.append(qa[i]['query'])
    info=dict(model=MODEL.name,query_prefix=PREFIX,document='name space description',
              versions={k:version(k) for k in ['numpy','torch','transformers','tokenizers']},
              files={f.name:digest(f) for f in [*sorted(MODEL.glob('*.*')),ARCHIVE,Path(__file__)]})
    for f in [bm25,bge]:
        texts=[document[k] for k in names]
        scores=f(queries,texts,info) if f is bge else f(queries,texts)
        assert scores.shape==(492,450) and np.isfinite(scores).all()
        ranks=np.argsort(-scores,axis=1,kind='stable')
        np.savez_compressed(HERE/(f.__name__+'.npz'),scores=scores,ranks=ranks,
                            names=names,tasks=[r['task'] for r in rows])
        print(f.__name__,scores.shape,flush=True)
    (HERE/'settings.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
