"""Optional 05 diagnostic for repeated missing deliveries, when overages did not trigger it."""
from .runner import *
def freeze_missing():
    verify()
    all5=[c for c in cases() if c['d']=='d05']
    observations=[load(result_path(c)).get("metrics",{}) for c in all5]
    gaps={c['base'] for c,r in zip(all5,observations) if r.get('under_delivery')}
    assert len(gaps)>=2 and not any(r.get('over_delivery') for r in observations)
    assert not any(c['d']=='d05' for c in load(FROZEN/'diagnostic.json')['cases'])
    groups=task('d05','diagnose').build()
    rng=random.Random(SEED+2)
    blocks=[groups[i:i+4] for i in range(0,len(groups),4)]
    rng.shuffle(blocks)
    rows=[]
    for b in blocks:
        rng.shuffle(b)
        rows.extend(identify(dict(c,d="d05",backend="diagnose"),"unknown") for c in b)
    put(FROZEN/'unknown.json',dict(cases=rows,hash=digest(Path(__file__).read_bytes()),
        rule='Exploratory follow-up for recurrent omissions only. Same generator as planned unknown-receipt control.'))
    return rows
if __name__=='__main__':
    with exclusive():
        append(RUN/'commands.jsonl',dict(time=now(),cmd='unknown '+' '.join(sys.argv[1:])))
        asyncio.run(work(freeze_missing(),'--allow-real' in sys.argv))
