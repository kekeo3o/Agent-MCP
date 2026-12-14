"""Read-only public-endpoint diagnostics; never inspect credentials or proxies."""
import concurrent.futures
import json
from pathlib import Path
import socket
import subprocess
import time

root = Path.home()/'txk/projects/mcp-routing-inertia/phase3'
def check(host):
    record = dict(host=host)
    try:
        record['ipv4'] = sorted({x[4][0] for x in socket.getaddrinfo(host, 443, socket.AF_INET)})
    except OSError as exc:
        record['dns_error'] = str(exc)
    process = subprocess.run(['curl', '-sS', '-I', '--connect-timeout', '8', '--max-time', '15',
                              '-w', '\nHTTP=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect}\n',
                              'https://'+host], capture_output=True, text=True)
    record.update(exit_code=process.returncode, stdout=process.stdout, stderr=process.stderr)
    if host == 'modelscope.cn' and record.get('ipv4'):
        ip = record['ipv4'][0]
        pinned = subprocess.run(['curl', '-sS', '-I', '--connect-timeout', '8', '--max-time', '15',
                                 '--resolve', f'{host}:443:{ip}', 'https://'+host], capture_output=True, text=True)
        record['dns_bypass_test'] = dict(ip=ip, exit_code=pinned.returncode, stdout=pinned.stdout, stderr=pinned.stderr)
    return record

with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    records = list(pool.map(check, ['huggingface.co', 'modelscope.cn', 'files.pythonhosted.org']))
payload = dict(unix=time.time(), tests=records, note='TLS verification enabled; no network/system configuration changes')
(root/'reports/network_audit_v2.json').write_text(json.dumps(payload, indent=2))
print(json.dumps(payload))
