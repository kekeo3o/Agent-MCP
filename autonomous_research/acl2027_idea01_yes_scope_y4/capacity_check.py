"""Offline Windows stdio capacity check only. No model or HTTP, no formal input."""
import asyncio, ctypes, json, tempfile, time
from pathlib import Path
from types import SimpleNamespace
from .controller import sandbox,payload,now
from .test_run import case

def available():
    class Memory(ctypes.Structure):
        _fields_=[("length",ctypes.c_uint32),("load",ctypes.c_uint32),
                  ("total",ctypes.c_uint64),("free",ctypes.c_uint64),
                  ("other",ctypes.c_uint64*5)]
    mem=Memory()
    mem.length=ctypes.sizeof(mem)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
        raise ctypes.WinError()
    return mem.free//2**20

async def measure(n,root):
    before=available()
    if before<1536+n*90:
        return dict(workers=n,skipped='RAM reserve',before_mib=before)
    examples=[case(d,True) for d in ('bank','flight','workspace')]
    ready=asyncio.Barrier(n)
    start=time.monotonic()
    async def one(i):
        trial={'initial':{'records':[]}}
        c=examples[i%3]
        async with sandbox(c,0,trial,SimpleNamespace(root=root)) as client:
            await asyncio.wait_for(ready.wait(),timeout=60)
            boot=time.monotonic()-start
            remaining=available()
            result=payload(await client.call(c['tools'][0]['name'],{'draft_id':'X00'}))
            assert result['ok'] and result['sequence']==1 and result['state']['records'][0]['simulation']
            return trial['server']['pid'],boot,remaining,time.monotonic()-start
    states=await asyncio.gather(*(one(i) for i in range(n)))
    assert len({x[0] for x in states})==n
    return dict(workers=n,before_mib=before,ready_mib=min(x[2] for x in states),unique_processes=n,
                seconds_ready=round(max(x[1] for x in states),3),seconds_confirmed=round(max(x[3] for x in states),3),
                seconds_closed=round(time.monotonic()-start,3))

async def main():
    with tempfile.TemporaryDirectory(prefix='offline-stdio-') as tmp:
        data=dict(type='offline MCP only, synthetic fixtures, no HTTP',start=now(),checks=[])
        for n in (8,12,16):
            data['checks'].append(await measure(n,Path(tmp)))
        data['end']=now()
        print(json.dumps(data,indent=2))

if __name__=='__main__':
    asyncio.run(main())
