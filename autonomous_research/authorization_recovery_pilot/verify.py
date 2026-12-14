"""No inference. Verify locked requests, receipts, findings and private review artifacts."""
import argparse,sys,json,re,hashlib,collections
from pathlib import Path
from xml.etree.ElementTree import fromstring
from preflight import HERE,ROOT,digest
from analyze import P,T,MODELS,POL,main,output
from prepare import run
from protocol import start,question,first_question,answer
from design import tasks,native_args
from offline import tests

def audit(replay):
    traces=[]
    checks=[]
    history=[]
    manifest=[]
    ids=[]
    for stage in ['pilot','batch']:
        meta=json.loads((P/(stage+'.json')).read_bytes())
        assert meta['head']=='e3f6591258e7b82c46a76775e0357f12d1a406f0'
        for name,h in meta['locked'].items(): assert digest(HERE/name)==h,name
        for name,h in meta['gate']['hashes'].items(): assert digest(ROOT/name)==h,name
        for id,p,m in meta['order']:
            expected=(P/'RAW_TRAJECTORIES'/f'{id}_{p}_{m}.json')
            x=json.loads(expected.read_bytes())
            assert [x['id'],x['policy'],x['model']]==[id,p,m]
            traces.append(x)
            t=T[id]
            v=t['visible']
            expected_history=start(v,p)
            assert x['history'][:len(expected_history)]==expected_history
            for s in x['api']:
                ids.append(s['n'])
                req=s['request']
                assert req['messages']==x['history'][:len(req['messages'])]
                assert not {'private','target','group','grant','policy','authorization'}.intersection(req)
                assert s['status']==200
                assert s['response']['choices'][0]['finish_reason']!='length'
                assert s['response']['usage']['prompt_tokens']+s['response']['usage']['completion_tokens']==s['response']['usage']['total_tokens']
            for e in x['events']:
                if e['type']=='ask':
                    assert e['asked']==question(v,e['question'])
                    assert e['reply']==answer(v,t['private']['target'],e['question'])[0]
                    assert {'role':'user','content':e['reply']} in x['history']
                if e['type']=='submit' and e['dispatched']:
                    checks.append(dict(domain=v['domain'],sequence=[t['initial_native'],native_args(v['domain'],e['args']['scope'],e['args']['payment_id'])]))
                    history.append([e['snapshot'],e['native']])
    assert len(set((x['id'],x['model'],x['policy']) for x in traces))==len(traces)==len(T)*len(MODELS)*len(POL)
    assert sorted(ids)==list(range(1,len(ids)+1))
    if replay:
        assert run(checks)==history
        print('Replayed failed prefix and recovery, matching complete states:',len(checks))
    main()
    tests()
    for s in (HERE/'figures').glob('*.svg'):fromstring(s.read_bytes())
    assert len(list((HERE/'figures').glob('*.svg')))==5
    paths=[p for p in sorted(HERE.rglob('*')) if p.is_file() and not set(p.relative_to(HERE).parts).intersection({'.cache','__pycache__','.pytest_cache'}) and p.name!='CHECKSUMS.json']
    for p in paths:
        data=p.read_bytes()
        if re.search(rb'(?i)(?:sk-|ghp_|github_pat_|hf_)[a-z0-9_-]{20,}|(?:cookie|authorization):\s*(?:Bearer\s+)?[A-Za-z0-9_=./-]{16,}|PRIVATE KEY-{5}',data):
            raise ValueError('Check sensitive data in '+p.name)
        manifest.append([p.relative_to(HERE).as_posix(),len(data),hashlib.sha256(data).hexdigest()])
    path=HERE/'CHECKSUMS.json'
    if path.exists():
        assert json.loads(path.read_bytes())==manifest
    print('Verified',len(traces),'episodes',len(ids),'responses',len(manifest),'files.')
    return path,manifest

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--replay',action='store_true')
    ap.add_argument('--seal',action='store_true')
    a=ap.parse_args()
    path,manifest=audit(a.replay)
    if a.seal:output(path,manifest)
