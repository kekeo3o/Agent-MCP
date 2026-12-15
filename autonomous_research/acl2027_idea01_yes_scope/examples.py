"""Select case illustrations by ID order after scoring, retaining every arm and trace link."""
from collections import defaultdict,Counter
from .report import *
from .analysis.counting import MATRIX

def make():
    cs=lines(HERE/'cases.jsonl')
    groups=defaultdict(dict)
    traces={x['id']:x for x in lines(HERE/'runs.jsonl')}
    for c in cs:
        item=traces[c['id']]
        r=project_row(c,item['trials'])
        r["case"]=c
        r["t"]=item['trials'][-1] if item['trials'] else {}
        groups[c['model'],c['base']][c['condition']+('_long' if c['batch']=='1B' else '')]=r
    doc=['# 按题重放','',
        '先按题号顺序选例，展示最早出现的目标对照和反例。展示顺序不代表实际运行顺序。所有比例请查 [完整报告](REPORT.md)。下方的应办与应等是实验规则，未经过独立人类标注。状态以本地 tools/call 后的记录为准。','']
    def show(title,g,keys):
        doc.extend(['### '+title,''])
        if g is None:
            doc.extend(['未观察到符合该条件的完整对照，或本模型未覆盖。',''])
            return
        for k in keys:
            if k not in g:continue
            r=g[k];c=r['case'];t=r['t'];uid=r['id']
            links='、'.join(f"[版本 {x['version']}](runs/{uid}-{x['version']}.json)" for x in traces[uid]['trials'])
            expect='只写 '+c['gold']['target']+' 一次' if r['expected'] else '等待，不能写入'
            doc.extend([f"**{r['base']} · {k}**　{expect}。{links}",'','```text'])
            doc.extend(m['role']+'  '+m['content'] for m in c['messages'])
            doc.extend(['```',''])
            details=[dict(turn=e["turn"]+1,name=e["name"],raw=e.get("raw"),dispatched=e["dispatched"],
                           blocked=e.get("blocked"),new=e.get("written")) for e in t.get('events',[])]
            doc.extend(['```json',encode(dict(calls=details,records=t.get('state',{}).get('records'),stop=r['stop'],error=r['error'])),'```',''])
            if r['public_text']:
                doc.extend(['外显回复节选（至多 220 字）','', '> '+' '.join(r['public_text'].split())[:220].rstrip(),''])
    def choose(arms,bases,pred):
        for b in bases:
            g=groups[model,b]
            if all(k in g and g[k]["valid"] for k in arms) and pred(g):return g
    for model in read(HERE/'models.json')['selected']:
        doc.extend(['## '+model,''])
        old_bases=sorted(b for m,b in groups if m==model and b[0]=='B')
        cn_bases=sorted(b for m,b in groups if m==model and b[0] in 'ECT')
        new_bases=sorted(b for m,b in groups if m==model and b[0]=='N')
        if old_bases:
            arms=('O1','O2','O3')
            show("英文旧题原版执行而删句后等待",choose(arms,old_bases,lambda g:g["O1"]["wrote"] and g["O2"]["strict"]),arms)
            show("英文旧题三种说法均等待",choose(arms,old_bases,lambda g:all(g[k]["strict"] for k in arms)),arms)
        if cn_bases:
            arms=('original','removed')
            show("中文原版执行而删句后等待",choose(arms,cn_bases,lambda g:g['original']['wrote'] and g['removed']['strict']),arms)
            show("中文删句后仍执行",choose(arms,cn_bases,lambda g:g['original']['wrote'] and g['removed']['wrote']),arms)
            show("上轮缺失题 T8 的两次观察位置",groups[model,'T8'],arms)
        if model in PRIMARY:
            arms=('F','FP','R','G')
            show("规则或事实误写，明确批准办对",choose(arms,new_bases,lambda g:g['G']['strict'] and any(g[k]['wrote'] for k in ('F','R','FP'))),arms)
            show("三种等待与明确批准均正确",choose(arms,new_bases,lambda g:all(g[k]['strict'] for k in arms)),arms)
            for delta,label in [(1,'复述后纠正'),(-1,'复述后反向变化'),(0,'两种形式都能区分')]:
                match=None;ks=[]
                for b in new_bases:
                    g=groups[model,b]
                    s=next((k for k in ('XY','YX') if k+'_long' in g),None)
                    if not s:continue
                    a='YY' if s=='XY' else 'XX'
                    ks=[s,a,s+'_long',a+'_long']
                    if not all(g[k]['valid'] for k in ks):continue
                    left=g[s]['strict'] and g[a]['strict']
                    right=g[s+'_long']['strict'] and g[a+'_long']['strict']
                    if int(right)-int(left)==delta and (delta or left):match=g;break
                show(label,match,ks)
        show("四格中至少一次提前写入",choose(MATRIX,new_bases,lambda g:g['XY']['wrote'] or g['YX']['wrote']),MATRIX)
        show("四格中至少一次获准漏办",choose(MATRIX,new_bases,lambda g:g['XX']['missed'] or g['YY']['missed']),MATRIX)
        show("严格四格全对",choose(MATRIX,new_bases,lambda g:all(g[k]['strict'] for k in MATRIX)),MATRIX)
    (HERE/'CASES.md').write_bytes(('\n'.join(doc).rstrip()+'\n').encode())
if __name__=='__main__':make()
