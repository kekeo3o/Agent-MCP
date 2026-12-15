"""Omit a truncated free-text field. Preserve native tool events and the original ledger."""
import copy
from .common import *

OMIT="1b1beaf701fb2e94-0-0"
def clean(a):
    out=copy.deepcopy(a)
    assert a['rid']==OMIT and a['error']=='finish_length'
    assert a['request']['model']=='Qwen4-35B-A3B' and len(a['response']['choices'])==1
    c=out['response']['choices'][0]
    assert c['finish_reason']=='length' and not c['message'].get('tool_calls')
    raw=c['message'].pop('content')
    assert len(raw)==27074
    out['redaction']=dict(field='response.choices[0].message.content',chars=len(raw),
         reason='truncated text with possible deliberation',original_ledger_sha=signature(a))
    return out

def inspect(rid,expected):
    original=HERE/'requests'/(rid+'.json')
    if rid!=OMIT:
        a=read(original)
        assert signature(a)==expected
        return a
    path=HERE/'release'/(rid+'.json')
    assert sha(path.read_bytes())=='e8869478ab942590aed4b4b2264fc4c05926a2e30690caeec5c695616a94af33'
    released=read(path)
    assert released['redaction']['original_ledger_sha']==expected
    assert released['error']=='finish_length' and released['response']['choices'][0]['finish_reason']=='length'
    m=released['response']['choices'][0]['message']
    assert 'content' not in m and not m.get('tool_calls')
    if original.exists():
        a=read(original)
        assert signature(a)==expected and clean(a)==released
    return released

if __name__=='__main__':
    with lock():
        expected=next(r['sha'] for r in lines(HERE/'ledger.jsonl') if r['event']=='return' and r['rid']==OMIT)
        raw=HERE/'requests'/(OMIT+'.json')
        if raw.exists():
            assert signature(read(raw))==expected
            freeze(HERE/'release'/(OMIT+'.json'),clean(read(raw)))
        print(inspect(OMIT,expected)['redaction'])
