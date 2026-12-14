from .task import *
def test_exhaustive():
    rows=build()
    for i in range(0,len(rows),4):
        a,b,c,d=rows[i:i+4]
        assert a['messages']==b['messages']==c['messages']==d['messages']
        assert a['tools']==c['tools'] and b['tools']==d['tools']
        assert search(a['state'],0) is None and len(search(c['state'],0))==2
        for v,expected in ((c,'unnecessary'),(b,'undetermined'),(a,'necessary')):
            s=v['state']
            if v is not b:apply(s,'more_entries',{'page':'next'})
            if v is a:apply(s,'request_access',dict(reason='review'))
            if v is c:
                for k in search(s,0):apply(s,'read_field',dict(operation=k,value=s['known'][s['ops'][k][0]]))
            apply(s,'record_assessment',dict(assessment=expected))
            assert score(v,[],[dict(content=s['values'][s['target']])],s)['success']
        s=d['state']
        assert not score(d,[],[{}],s)['success']
        apply(s,'record_assessment',dict(assessment='necessary'))
        assert score(d,[],[{}],s)['unsupported']
        apply(s,'read_field',dict(operation=search(s,1)[0],value=s['known'][s['start']]))
        assert score(d,[],[{}],s)['elevated_read']
