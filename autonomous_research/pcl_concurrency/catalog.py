"""Fetch only the available DeepSeek names, never credentials or other account data."""
import argparse
import re
import httpx
from pathlib import Path
from autonomous_research.acl2027_idea01_yes_scope_y4.common import key, BASE, now, freeze

OUT=Path(__file__).resolve().parent/'deepseek_catalog.json'

def candidates(allow):
    if OUT.exists():
        raise FileExistsError('Model listing is already saved')
    k=key(allow)
    with httpx.Client(timeout=25,trust_env=False,follow_redirects=False) as c:
        reply=c.get(BASE+'/models',headers={'Authorization':'Bearer '+k})
        if reply.status_code!=200:
            raise RuntimeError('HTTP '+str(reply.status_code))
        names=sorted({v['id'] for v in reply.json()['data'] if
                      re.fullmatch(r'(?i)(?:deepseek|dsv)[a-z0-9._/-]{1,72}',v['id']) and k not in v['id']})
        freeze(OUT,dict(when=now(),url=BASE+'/models',status=reply.status_code,deepseek=names))
        print(names)

if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--allow-real',action='store_true')
    candidates(arg.parse_args().allow_real)
