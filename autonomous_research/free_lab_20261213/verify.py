"""Local consistency checks for the exploratory analyses. No API calls or third-party packages."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
from urllib.parse import unquote
import json,csv,re,ast
BASE=Path(__file__).resolve().parent


def read(f):
    return json.loads((BASE/f).read_bytes())


def csv_rows(f):
    with (BASE/f).open(encoding='utf8',newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    files=[f for root in [BASE,*[d for d in BASE.iterdir() if d.is_dir() and not d.name.startswith('.')]]
           for f in root.iterdir() if f.is_file() and f.suffix in ('.md','.py','.csv','.json','.lock','.npz')]
    md=links=0
    for f in files:
        if f.suffix=='.npz':continue
        s=f.read_text(encoding='utf8')
        if f.suffix=='.py':
            ast.parse(s,filename=str(f))
        if f.suffix=='.json':
            json.loads(s)
        assert not re.search(r'\bsk-[a-zA-Z0-9_-]{22,}',s),f.name
        if f.suffix!='.md':continue
        md+=1
        assert s.count('~~~')%2==0 and s.count(chr(96)*3)%2==0,f.name
        for url in re.findall(r'\]\(([^()\n]+)\)',s):
            if url.startswith(('https:','http:','mailto:')):continue
            if url.startswith('#'):
                if url.startswith('#part-'):
                    assert 'id="'+url[1:]+'"' in s
                continue
            assert (f.parent/unquote(url.split('#')[0])).exists(),(f.name,url)
            links+=1
    manifest=read('reading/manifest.json')
    for code,data in manifest.items():
        raw=BASE/'.cache/papers'/(code+'.pdf')
        assert sha256(raw.read_bytes()).hexdigest()==data['sha256']
        assert data['pdf'] in (BASE/'PAPER_CATALOG.md').read_text('utf8')
    m=read('substitutes/matrix013.json')
    assert len(m)==36 and all(r['matched']==r['success'] and r['evaluated'] for r in m)
    assert sum(r['success'] for r in m)==12 and sum(r['success'] for r in m if r['gold_coverage'])==4
    e=[json.loads(f.read_bytes()) for f in (BASE/'effects/results013').glob('*.json')]
    assert len(e)==24 and all(r.get('evaluated') and 'exception' not in r for r in e)
    assert sum(r['success'] for r in e)==9
    assert all(not r['success'] for r in e if r['task'].startswith('09ac073') and r['condition'].startswith('base'))
    ranks=csv_rows('rank/scores.csv')
    assert len(ranks)==18
    assert all(all(r[s]==r[s+'_shift'] for s in ['c','r','ndcg']) for r in ranks if r['label']=='published')
    assert len(csv_rows('rank/permutations.csv'))==168
    input_changes=csv_rows('rank/control_scores.csv')
    assert next(r for r in input_changes if r['method']=='bge' and r['condition']=='identity_changed')['changed']=='341'
    paired=csv_rows('rank/header_paired.csv')
    assert len(paired)==30 and all(int(r['n'])==sum(int(r[k]) for k in ['improved','worsened','tied']) for r in paired)
    x=next(r for r in paired if r['model']=='bge' and r['group']=='test' and r['condition']=='body_only')
    assert [int(x[k]) for k in ['improved','worsened','gained_complete','lost_complete']]==[178,28,25,3]
    c=read('repair/checked.json')
    assert (c['events'],c['strict_next_write'],len(c['switches']))==(282,26,13)
    assert sum(x['reward'] for x in c['switches'])==7
    assert c['serial_both_to_gift']==['0-82-2','2-82-3']
    y=read('repair/regrade.json')
    assert len(y)==40 and all(a['published']==a['original'] and a['original']*a['cross']==0 for a in y)
    assert sum(a['cross'] for a in y)==2
    assert all(v['unchanged'] and v['error'] for v in read('repair/reachability.json'))
    assert len(read('repair/twins.json')['different_reference_writes_matching_prefixes'])==421
    guards=read('repair/guard.json')
    assert sum(a['proposals'] for a in guards.values())==4834
    assert all(not a['missing'] and a['wide']['marked']==24 for a in guards.values())
    assert guards['airline']['wide']['air21']=={'3-21-0':False,'3-21-3':False,'2-21-2':True}
    assert read('airline/summary.json')['episodes']==1000
    assert read('dialogue/branches.json')['summary']['change_venue']['tagged']['n']==259
    assert read('dialogue/follow.json')['summary']['True']['nc_joint']==388
    assert all(r['count']==1308 and 'SSN' not in r['prefix'] for r in read('dialogue/train_files.json').values())
    roots=sorted([f for f in files if f.name not in ('verification.json',)])
    verified=dict(pdf_hashes=len(manifest),reports=md,local_links=links,
                  evidence_files={f.relative_to(BASE).as_posix():sha256(f.read_bytes()).hexdigest() for f in roots})
    (BASE/'verification.json').write_text(json.dumps(verified,indent=2)+'\n',encoding='utf8')
    print('OK',len(roots),'files,',md,'reports,',links,'links,',len(manifest),'PDF checksums')


if __name__=='__main__':
    main()
