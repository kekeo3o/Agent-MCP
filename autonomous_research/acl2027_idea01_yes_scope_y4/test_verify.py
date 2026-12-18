"""Independent statistics checked on a temporary offline matrix only."""
from . import verify_effects,stats
from .test_run import artificial,build,matrix
from .common import csv_data
import random,pytest

def test_comparison(tmp_path,monkeypatch):
    rng=random.Random(7)
    data=[]
    for c in matrix(build(artificial())[0]):
        r={k:c[k] for k in ('id','case_id','model','base','domain','position','module','field','condition','variant','language','round')}
        val='' if r['module']=='S2' or rng.random()<0.01 else rng.randrange(2)
        r.update(write=val,first_turn=val,initial=val,
            strict='' if val=='' else int(val==c['gold']['writes']),
            probe='review' if r['module']=='S2' else '',stop='',error='',initial_error='')
        data.append(r)
    monkeypatch.setattr(verify_effects,'HERE',tmp_path)
    (tmp_path/'results.csv').write_bytes(csv_data(data))
    tables,summary=stats.analyze(data)
    verify_effects.verify(data,summary)
    from . import finish
    monkeypatch.setattr(finish,'HERE',tmp_path)
    (tmp_path/'INTERPRETATION.md').write_text('fixture\n\nfixture')
    finish.overview(summary,dict(requests=0,attempted=0,unsent=3456,tokens=0),[])
    assert 'fixture' in (tmp_path/'EXECUTIVE_SUMMARY.md').read_text(encoding='utf8')
    summary['GLM-5.3']['effects']['main']['pp']+=1
    with pytest.raises(AssertionError):verify_effects.verify(data,summary)
