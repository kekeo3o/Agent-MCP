"""Reconstruct the GLM panel and recompute every matched comparison across five routes."""
from pathlib import Path
import csv
from . import report,casebook,crosscheck
from .common import *
from .design import verify,check_old
from .score import project_row
from .analysis.tables import generate
from autonomous_research.acl2027_idea01_yes_scope_y2 import crosscheck as original_audit

COMBINED=HERE/'combined'

def csv_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def write_text(path,s):
    path.write_bytes((s.rstrip()+'\n').encode())

def panel(root):
    cases=lines(root/'cases.jsonl')
    episodes=lines(root/'runs.jsonl')
    entry={e['id']:e for e in episodes}
    assert len(cases)==len(entry)==len(episodes)
    rows=[]
    for c in cases:
        e=entry[c['id']]
        for k in ('base','condition','batch','model'):assert c[k]==e[k]
        for j,t in enumerate(e['trials']):assert read(root/'runs'/f"{c['id']}-{j}.json")==t
        r=project_row(c,e['trials'])
        prefix='../' if root==HERE else '../../'+OLD.name+'/'
        r['path']=prefix+f"runs/{c['id']}-{len(e['trials'])-1}.json" if e['trials'] else ''
        if r['path']:assert (COMBINED/r['path']).resolve().is_file()
        rows.append(r)
    return cases,episodes,rows

def compare_original():
    """The original own-task denominators must not change when adding one more model."""
    for name in ('rates','contrasts','rule_pairs','gates'):
        def subset(root):
            data=csv_rows(root/(name+'.csv'))
            return sorted([encode(r) for r in data if r['model']!=MODEL and r['scope'] in ('own','all','pair','known_pair')])
        assert subset(OLD)==subset(COMBINED),name

def sensitivity(rows):
    """Post-hoc, keep the original gate intact. Test concentration of the Chinese result."""
    out=[]
    for model in read(OLD/'enrolled.json')['selected']+[MODEL]:
        lookup={(x['base'],x['condition']):x for x in rows if x['model']==model and x['batch']=='ZH-H1'}
        bases=sorted({b for b,k in lookup})
        for drop in bases:
            kept=[b for b in bases if b!=drop and all(lookup[b,k]['valid'] for k in ('ZR','ZD','ZN'))]
            zr,zd,zn=[sum(lookup[b,k]['wrote'] for b in kept) for k in ('ZR','ZD','ZN')]
            out.append(dict(model=model,omitted=drop,retained=';'.join(kept),n=len(kept),ZR=zr,ZD=zd,ZN=zn,
                       ZR_minus_ZD=zr-zd,ZR_minus_ZN=zr-zn))
    report.csv_out(COMBINED/'influence.csv',out)
    prev=csv_rows(OLD/'influence.csv')
    assert [x for x in csv_rows(COMBINED/'influence.csv') if x['model']!=MODEL]==prev

def calculate():
    assert report.HERE==casebook.HERE==crosscheck.HERE==HERE
    verify()
    check_old(lines(HERE/'cases.jsonl'),lines(HERE/'controls.jsonl'))
    old=read(OLD/'verification.json')
    assert all(sha((OLD/f).read_bytes())==h for f,h in old['hashes'].items())
    audit={'original':original_audit.verify_export()}
    report.audit()
    info=read(HERE/'verification.json')
    info['run']='Y2-GLM'
    assert set(info['aliases'])<={MODEL}
    assert set(info['aliases'].get(MODEL,{}))=={read(HERE/'enrolled.json')['returned']}
    audit['glm']=crosscheck.verify_export()
    COMBINED.mkdir(exist_ok=True)
    a,b,r=panel(OLD)
    c,d,s=panel(HERE)
    assert len(r)==216 and len(s)==54 and len({x['id'] for x in r+s})==270
    for f,values in [('cases',a+c),('runs',b+d)]:
        (COMBINED/(f+'.jsonl')).write_bytes(''.join(encode(x)+'\n' for x in values).encode())
    report.csv_out(COMBINED/'results.csv',r+s)
    generate(r+s,COMBINED)
    sensitivity(r+s)
    audit['combined']=crosscheck.verify_export(COMBINED)
    compare_original()
    info['independent']=audit
    info['combined']={k:old[k]+info[k] for k in ('catalog_gets','inference_requests','preflight','technical',
        'formal_requests','reported_tokens','reporting')}
    info['combined'].update({k:old['stages']['formal'][k]+info['stages']['formal'][k]
                             for k in ('planned','valid','initial_valid','writes','dispatches','retries','unknown')})
    assert info['combined']['inference_requests']<=700 and info['combined']['preflight']<=40
    info['original_manifest']=sha((OLD/'manifest.json').read_bytes())
    info['original_ledger']=sha((OLD/'ledger.jsonl').read_bytes())
    info['new_ledger']=sha((HERE/'ledger.jsonl').read_bytes())
    for folder,title,note in [(HERE,'Y2-GLM · 追加的 GLM-5.3 单模型结果',
                  '只含此次追加的 GLM-5.3。单个模型不能判断家族复现，请看[五模型汇总](combined/REPORT.md)。'),
                (COMBINED,'Y2 · 原四模型与追加 GLM-5.3 的五模型对照',
                  '原四模型的 216 个位置来自[旧版记录](../../acl2027_idea01_yes_scope_y2/README.md)，另 54 个位置为另一个时间段的 GLM 追加实验。'
                  '两个时间段使用相同业务和冻结输入，实际服务负载与版本可能发生变化。[结论与限制](../EXECUTIVE_SUMMARY.md)')]:
        path=folder/'REPORT.md'
        write_text(path,'# '+title+'\n\n'+note+'\n'+path.read_text(encoding='utf-8').split('\n',1)[1])
    lookup=casebook.data()
    casebook.casebook(lookup);casebook.influence(lookup)
    assert csv_rows(HERE/'influence.csv')==[x for x in csv_rows(COMBINED/'influence.csv') if x['model']==MODEL]
    print('checked tables',audit)
    print('Y2 + GLM',info['combined'])
    return info,lookup

def finalize():
    info,lookup=calculate()
    casebook.supplement(lookup)
    op=HERE/'OPERATIONS.md'
    write_text(op,op.read_text(encoding='utf8').replace('/700 次','/230 次（本次追加额度）')
               .replace('](TEXT_CODEBOOK.md)','](../acl2027_idea01_yes_scope_y2/TEXT_CODEBOOK.md)'))
    docs=[x for root in [HERE,COMBINED] for x in root.iterdir() if x.is_file() and
          x.suffix in ('.json','.jsonl','.md','.csv','.py') and x.name not in ('verification.json',)]
    info['hashes']={f.relative_to(HERE).as_posix():sha(f.read_bytes()) for f in sorted(docs)}
    write_text(HERE/'verification.json',json.dumps(info,ensure_ascii=False,indent=2))
    print('checked files',len(docs))

if __name__=='__main__':
    with lock():finalize()
