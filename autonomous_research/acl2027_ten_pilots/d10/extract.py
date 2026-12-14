"""Recreate a minimal index. Do not redistribute upstream tasks."""
import json,hashlib,httpx
from pathlib import Path
P=Path(__file__).parent
REV='a24bfd5f1a6ad7ad3c5d5204525272c6488225ac'
def extract():
    hashes={}
    def get(n):
        f=P.parent/'.cache'/(n+'.json')
        if not f.exists():
            f.parent.mkdir(exist_ok=True)
            r=httpx.get(f'https://raw.githubusercontent.com/JiayuJeff/PlanBench-XL/{REV}/src/data/retail/{n}.json',timeout=60)
            r.raise_for_status()
            f.write_bytes(r.content)
        hashes[n]=hashlib.sha256(f.read_bytes()).hexdigest()
        return json.loads(f.read_bytes())
    targets=set('audit_status intent_status payment_status refund_status requested_time return_status'.split())
    tools={x['name']:x for x in get('baseline_tools')}
    out=[]
    for x in get('tasks'):
        y=x['target_datatype']
        if y not in targets:continue
        pair=x['one_available_path'][-2:]
        if len(pair)<2 or not all(len(tools[v]['input_datatypes'])==1 for v in pair):continue
        a,b=(tools[k] for k in pair)
        assert a['output_datatype']==b['input_datatypes'][0] and b['output_datatype']==y
        out.append(dict(dataset='PlanBench-XL',kind='adapted_path',id=x['task_id'],ops=pair,
                   types=[a['input_datatypes'][0],a['output_datatype'],y]))
        targets.remove(y)
    assert len(out)==6
    return dict(revision=REV,hashes=hashes,rows=out)
if __name__=='__main__':
    (P/'index.json').write_text(json.dumps(extract(),indent=2)+'\n',encoding='utf8')
