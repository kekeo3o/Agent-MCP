"""One separately named replacement only for transport failure before any reply or event."""
from .runner import *

def eligible(t):
    return (not t['events'] and len(t['api'])==1 and t['error'] in {
        'http_500','http_502','http_503','http_504','ReadTimeout','ConnectTimeout','ConnectError',
        'RemoteProtocolError','ReadError','http_429'} and 'response' not in t['api'][0])

def prepare():
    verify()
    retry=[]
    for c in cases():
        t=load(result_path(c))
        if eligible(t):
            c=dict(c,original=c['uid'])
            retry.append(identify(c,'supplement'))
    put(FROZEN/'supplement.json',dict(cases=retry,creator_hash=digest(Path(__file__).read_bytes()),
        policy="One delayed supplemental observation after primary coverage. Transport failure prior to first response and zero proposed calls only."))
    return retry

def main():
    with exclusive():
        append(RUN/'commands.jsonl',dict(time=now(),cmd='supplement '+' '.join(sys.argv[1:])))
        todo=prepare()
        print('pre-tool transport gaps',len(todo))
        if todo:asyncio.run(work(todo,'--allow-real' in sys.argv))
if __name__=='__main__':main()
