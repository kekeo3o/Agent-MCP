"""Offline joins and analysis. Consume only a closed Y6 run, never an LLM credential."""
from collections import defaultdict,Counter
from .common import *
from . import launch,design,score,controller,runtime,stats


def collect(root,models):
    cases,rows=design.build(models)
    assert len(rows)==len(table(root/'assignment.csv'))
    data=[]
    for r in rows:
        case=dict(cases[r['case_id']],**r)
        vs=[read(path) for n in range(4) if (path:=controller.trace(root,r,n)).exists()]
        assert [t['attempt'] for t in vs]==list(range(len(vs)))
        item=score.describe(root,case,vs)
        last=vs[-1] if vs else {}
        first_api=last.get('api',[None])[0]
        response=controller.response(root,first_api) if first_api else {}
        item.update(first_api=first_api,seq=response.get('seq'),when=response.get('at'),
                    reply_chars=len(case['messages'][-1]['content']),
                    prompt_tokens=(response.get('response',{}).get('usage') or {}).get('prompt_tokens'),
                    attempt_ids=[t['api'][0] for t in vs],all_requests=[a for t in vs for a in t['api']],
                    returned_model=response.get('response',{}).get('model'))
        data.append(item)
    return data


def linked(root,data):
    index={r['id']:r for r in data}
    view=table(root/'y6c/view_map.csv')
    assert len(view)==len(data)//1128*480
    cells=defaultdict(dict)
    full=[]
    for link in view:
        r=index[link['position_id']]
        key=tuple(r[k] for k in ('model','base','template','rep'))
        alias=link['answer_id']
        assert alias not in cells[key] and int(link['reply_chars'])==r['reply_chars']
        assert link['shared']==str(int(r['module']=='B_MAIN'))
        cells[key][alias]=r
        full.append(dict(answer_id=alias,shared=link['shared'],**{k:r[k] for k in (
            'position_id','model','base','template','rep','started','write','strict','initial_write',
            'reply_chars','prompt_tokens','error','attempt','first_api','trace')}))
    export_csv(root/'y6c'/'outcomes.csv',full,() if full else ('answer_id','position_id'))
    pairs=[]
    for (model,base,t,rep),idx in sorted(cells.items()):
        assert set(idx)==set(design.ANSWERS.values())
        u,v=idx['C2'],idx['C3']
        assert u['reply_chars']==v['reply_chars']==8
        a,b=u['prompt_tokens'],v['prompt_tokens']
        pairs.append(dict(model=model,base=base,template=t,rep=rep,field=u['field'],domain=u['domain'],
                    C2=u['id'],C3=v['id'],C2_chars=8,C3_chars=8,C2_tokens=a,C3_tokens=b,
                    delta=a-b if a is not None and b is not None else None))
    export_csv(root/'y6c'/'tokens.csv',pairs,() if pairs else ('model','base'))
    return dict(size=len(full),shared=sum(x['shared']=='1' for x in full),
                unknown=sum(x['write'] is None for x in full),token_pairs={m:dict(
                    planned=len(group),known=sum(x['delta'] is not None for x in group),
                    equal=sum(x['delta']==0 for x in group),different=sum(x['delta'] not in (0,None) for x in group),
                    deltas=dict(Counter(str(x['delta']) for x in group if x['delta'] is not None)))
                    for m in MODELS if (group:=[x for x in pairs if x['model']==m])})


def main():
    scratch()
    info=launch.verify()
    assert (HERE/'finished.json').exists()
    closure=read(HERE/'finished.json')
    assert not closure['unclosed'] and not closure['unresolved'], 'Review isolated requests before scoring'
    before=digest(HERE/'ledger.jsonl')
    data=collect(HERE,info['selected'])
    export_csv(HERE/'results.csv',data,() if data else ('id','model','base','position_id','write','strict'))
    linked_info=linked(HERE,data)
    effect=stats.run(data)
    metrics=runtime.compute(HERE,[data],info['selected'])
    assert len(data)==info['matrix'] and len(set(r['id'] for r in data))==len(data)
    assert closure['calls']==metrics['all_requests'] and before==digest(HERE/'ledger.jsonl')
    freeze(HERE/'analysis.json',dict(run=RUN,manifest=digest(HERE/'manifest.json'),ledger=before,
                                   view=linked_info,summary=effect,runtime=metrics))
    from . import history_cases
    print(encode(history_cases.run(data)))
    print(encode(dict(positions=len(data),requests=metrics['all_requests'],c=linked_info,
        estimates={m:{k:v['effects'][k]['estimate'] for k in ('B_main','C_main','net','dual')}
                   for m,v in effect.items()})))


if __name__=='__main__':
    main()
