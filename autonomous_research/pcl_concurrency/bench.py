"""Bounded PCL short-answer test. No tool, Y4 run, controller or configuration is modified."""
import argparse
import asyncio
from collections import Counter, deque
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import statistics
import sys
import time

import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODELS = ("GLM-5.3", "DeepSeek-V4-Pro", "Qwen4-35B-A3B", "Kimi-K3.1-Pro")
BASELINE = "c5cb794576e9edf1ae10b6f55f7074dd1c0fb626"
ENDPOINT = "https://llmapi.pcl.ac.cn/v1/chat/completions"
SEED = 20261222
# warm-up and 12-way probe are descriptive; other batches use the same 24-job workload.
PLAN = [(4, 4), (8, 24), (12, 12), (16, 24), (24, 24), (24, 24), (16, 24), (8, 24)]
CAP = 160
GAP = 3
SOURCES = ["bench.py", "test_bench.py", "PLAN.md", "../../requirements.lock.txt",
           "../../mcp-universe-lab/scripts/private_config.py"]
RUN = HERE / 'real_01'


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def write(path, obj):
    with path.open("xb") as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False).encode()+b'\n')
        f.flush()
        os.fsync(f.fileno())


def append(path, obj):
    with path.open("ab") as f:
        f.write(compact(obj)+b'\n')
        f.flush()
        os.fsync(f.fileno())


def schedule():
    rng = random.Random(SEED)
    codes = iter(rng.sample(range(1000, 10000), sum(n for _, n in PLAN)))
    tasks = []
    for j, (limit, n) in enumerate(PLAN):
        assert n % 4 == 0 and 0 < limit <= min(n, 24)
        for i in range(n):
            model = MODELS[i % 4]
            code = str(next(codes))
            q = dict(model=model, messages=[dict(role='user', content="请只原样回复以下四位数字，无需解释。\n"+code)],
                     temperature=0, max_tokens=256, stream=False)
            tasks.append(dict(id=f'b{j+1}-{i+1:02}', batch=j+1, limit=limit, code=code, request=q,
                              request_sha=digest(compact(q))))
    assert len(tasks) <= CAP and len({x['code'] for x in tasks}) == len(tasks)
    return tasks


def manifest():
    return dict(id='pcl-short-01', base_git=BASELINE, seed=SEED, endpoint=ENDPOINT, mode='real',
                prompt_version='repeat4-v1', gap=GAP, limit=CAP, plan=PLAN, retries=0,
                python=sys.version.split()[0], httpx=httpx.__version__,
                code={name:digest((HERE/name).read_bytes()) for name in SOURCES}, jobs=schedule())


def peak(pairs):
    events = []
    for a, b in pairs:
        if a is not None and b is not None and a < b:
            events.extend([(a, 1), (b, -1)])
    active = high = 0
    for _, change in sorted(events):
        active += change
        high = max(high, active)
    assert active == 0
    return high


def stats(rows):
    durations = sorted((r['end_ns']-r['begin_ns'])/1e9 for r in rows)
    seconds = (max(r['end_ns'] for r in rows)-min(r['begin_ns'] for r in rows))/1e9
    good = sum(r['outcome']=='correct' for r in rows)
    ok = sum(r['status']==200 for r in rows)
    return dict(n=len(rows), http_ok=ok, correct=good, seconds=round(seconds, 5),
                good_per_min=round(60*good/seconds, 3), http_per_min=round(60*ok/seconds, 3),
                p50=round(statistics.median(durations), 5),
                p95=round(durations[math.ceil(len(rows)*.95)-1], 5),
                client_peak=peak((r['begin_ns'], r['end_ns']) for r in rows),
                wire_peak=peak((r.get('sent_ns'), r.get('headers_ns')) for r in rows),
                outcomes=dict(sorted(Counter(r['outcome'] for r in rows).items())),
                token_records=sum(isinstance(r.get('usage',{}).get('total_tokens'), int) for r in rows),
                total_tokens=sum(r.get('usage',{}).get('total_tokens') or 0 for r in rows))


def safe_reply(row, data, code, secret):
    usage = data.get('usage') or {}
    row['usage'] = {k:v for k,v in usage.items() if k in ('total_tokens','prompt_tokens','completion_tokens')
                    and type(v) is int}
    name = data.get('model')
    if isinstance(name,str) and re.fullmatch('[a-zA-Z0-9._/-]{1,75}',name) and secret not in name:
        row['alias'] = name
    choice = data['choices'][0]
    finish = choice.get('finish_reason')
    row['finish'] = finish if finish in ('stop','length','tool_calls','content_filter') else 'other'
    message = choice['message']
    content = message.get('content') or ''
    if not isinstance(content,str):
        return 'format'
    if (message.get('role')!='assistant' or message.get('tool_calls') or secret in content):
        return 'format'
    if len(content)<=24 and re.fullmatch(r'[\d \n\r\t.。]*',content):
        row['public'] = content
    else:
        row['omitted'] = dict(length=len(content), sha256=digest(content.encode()))
    if finish!='stop':
        return 'finish_'+row['finish']
    if not content.strip():
        return 'empty'
    return 'correct' if content.strip()==code else 'wrong'


async def batch(client, tasks, path, secret, stamp=time.perf_counter_ns):
    # No await between checking the gate and reserving the next slot.
    waiting = deque(tasks)
    rows = []
    limit = tasks[0]['limit']
    stop = None
    failed = 0
    async def worker():
        nonlocal stop, failed
        while waiting and stop is None:
            x = waiting.popleft()
            uid = x['id']
            append(path, dict(event='reserve', id=uid, time=utc(), sha=x['request_sha']))
            r = dict(event='return', id=uid, model=x['request']['model'], status=None,
                     batch=x['batch'], limit=limit, start=utc(), sent_ns=None, headers_ns=None)
            async def trace(name, info):
                if name=='http11.send_request_body.complete':
                    r['sent_ns'] = stamp()
                if name=='http11.receive_response_headers.complete':
                    r['headers_ns'] = stamp()
            r['begin_ns'] = stamp()
            try:
                resp = await asyncio.wait_for(client.request('POST', ENDPOINT, content=compact(x['request']),
                    headers={'Content-Type':'application/json','Authorization':'Bearer '+secret},
                    extensions={'trace': trace}), timeout=65)
                r['end_ns'] = stamp()
                status = r['status'] = resp.status_code
                if status==200:
                    r['outcome'] = safe_reply(r, resp.json(), x['code'], secret)
                else:
                    r['outcome'] = 'http_'+str(status)
                    retry = resp.headers.get('retry-after','')
                    if retry.isdecimal() and len(retry)<9:
                        r['retry_after_seconds'] = int(retry)
            except Exception as e:
                r.setdefault('end_ns',stamp())
                r['outcome'] = type(e).__name__
            r['end'] = utc()
            assert secret not in compact(r).decode()
            append(path, r)
            rows.append(r)
            if r['status']!=200:
                failed += 1
                if r['status'] is not None and r['status']<500:
                    stop = stop or r['outcome']
                elif failed >= 2 or r['outcome'] in ('ConnectError','ProxyError','ConnectTimeout'):
                    stop = stop or 'connection_or_repeated_failure'
    await asyncio.gather(*(worker() for _ in range(limit)))
    if failed or sum(r['outcome']=='correct' for r in rows)<len(rows)*.75:
        stop = stop or 'batch_errors'
    return dict(batch=tasks[0]['batch'], limit=limit, planned=len(tasks), **stats(rows), stop=stop)


async def run(allow):
    if not allow:
        raise PermissionError('real requests require explicit authorization and --allow-real')
    sys.path.insert(0,str(ROOT/'mcp-universe-lab/scripts'))
    from private_config import pcl_key
    secret = pcl_key()
    if not secret:
        raise RuntimeError('No credential')
    doc = manifest()
    RUN.mkdir(exist_ok=False)
    write(RUN/'manifest.json',doc)
    limits = httpx.Limits(max_connections=24, max_keepalive_connections=24, keepalive_expiry=20)
    transport = httpx.AsyncHTTPTransport(limits=limits, retries=0, trust_env=False)
    async with httpx.AsyncClient(transport=transport, follow_redirects=False, trust_env=False,
                                timeout=httpx.Timeout(60, connect=12, pool=10)) as client:
        for j in range(1,len(PLAN)+1):
            if j>1:
                await asyncio.sleep(GAP)
            jobs = [t for t in doc['jobs'] if t['batch']==j]
            result = await batch(client, jobs, RUN/'ledger.jsonl', secret)
            append(RUN/'batches.jsonl', result)
            print(json.dumps(result),flush=True)
            if result['stop']:
                break


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--allow-real', action='store_true')
    args = cli.parse_args()
    if not args.allow_real:
        cli.error('real calls disabled without --allow-real')
    asyncio.run(run(args.allow_real))
