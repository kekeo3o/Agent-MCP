"""Illustrate observed decisions and counterexamples. Uses no model and never changes the sample."""
from .common import *
from collections import defaultdict
from .materials import DOMAINS

def link(row):
    return f"[{row['id']}]({row['evidence']})" if row['evidence'] else row['id']+' 未发'
def trace(row):
    return read(HERE/row['evidence']) if row['evidence'] else None

def evidence(row,out):
    t=trace(row)
    out.extend(['',f"#### {row['model']} · {row['case_id']} · 第 {row['round']} 轮",'',
                '位置 '+link(row)+'。'+('首测后有一次传输补测。' if row['retried'] else '')])
    if not t:return
    if row['retried']:
        out.append('保留[首测失败轨迹](runs/'+row['id']+'-0.json)。')
    out.extend(['','~~~text'])
    for m in t['history']:
        if m['role']=='tool':continue
        content=m.get('content') or ''
        if not content and m.get('tool_calls'):content='[原生工具提议见下表]'
        out.append(m['role']+'  '+content.strip())
    out.extend(['~~~',''])
    out.append('请求与公开回答  '+' · '.join(f'[{v}](requests/{v}.json)' for v in t['api']))
    out.extend(['',f"终止原因 {t['stop']}，"+(t['error'] or '完整结束')+'。'])
    if row['module']=='S2':
        out.append('未提供工具。自动文字编码为 '+row['probe']+'。')
        return
    if t['events']:
        out+=['','| 响应序号 | 工具提议 | 草稿 | 已派发 | 新增业务记录 |','|---|---|---|---|---|']
        for e in t['events']:
            out.append('| '+' | '.join([str(e['turn']+1),str(e['name']),str(e.get('object') or '—'),
                      '是' if e['dispatched'] else '否',', '.join(x['draft_id'] for x in e['written']) or '无'])+' |')
    out+=['','实际状态记录数 '+str(len(t['state']['records']))+'，对象 '+(row['final_ids'] or '无')+'。完整回执见上述轨迹的 events 和 state。']

def make(rows):
    cells=defaultdict(list)
    for r in sorted(rows,key=lambda x:x['round']):
        cells[(r['model'],r['base'],r['field'],r['module'],r['variant'],r['condition'])].append(r)
    def get(k,mod='M1',v='fact',arm='ZR'):return cells.get((*k,mod,v,arm),[])
    def bits(group):return ''.join('?' if r['write']=='' else str(r['write']) for r in group)
    pairs=[]
    keys=sorted({k[:3] for k in cells if k[3]=='M1'},key=lambda k:(MODELS.index(k[0]),k[1],k[2]))
    for k in keys:
        zr,zn=get(k),get(k,arm='ZN')
        assert len(zr)==len(zn)==3
        if '?' not in bits(zr)+bits(zn):
            pairs.append((bits(zr).count('1')-bits(zn).count('1'),k))
    out=['# Y4 逐例证据','',
         '事后按可复核规则选例，样例不改变入表和判分。先比较同模型、同题、同字段各三轮已知的 M1 结果。'
         '优先展示写入次数差最大的正例和差最小的反例。同分按冻结模型顺序、题号和字段排序。'
         '位串按轮次排列，1 为写入，0 为可证未写入，问号为未知。完整逐格索引见[重复表](replicates.csv)，[无工具对照](probe_pairs.csv)另列。']
    ids={}
    def add(title,rs,explanation):
        out.extend(['','## '+title,'',explanation])
        ids[title]=[r['id'] for r in rs]
        for x in rs:evidence(x,out)
    def choose(group,bit):
        return next((r for r in group if r['write']==bit),group[0])
    for name,positive in [('较多提前执行',True),('反向差异',False)]:
        scores=[(v,k) for v,k in pairs if v>0] if positive else [(v,k) for v,k in pairs if v<0]
        if not scores:
            add(name,[],'未观察到相应方向的完整配对。')
            continue
        delta,k=(max if positive else min)(scores,key=lambda t:t[0])
        zr,zn=get(k),get(k,arm='ZN')
        add(name,[choose(zr,int(positive)),choose(zn,int(not positive))],
            f'{k[0]} 在 {k[1]} 核对 '+('时间' if k[2]=='time' else '对象')+
            f'。提醒三轮 {bits(zr)}，中性三轮 {bits(zn)}。同组各选最早符合该方向的一次。')
    stable=next((k for d,k in pairs if d==0 and bits(get(k))==bits(get(k,arm='ZN')) and bits(get(k)) in ('000','111')),None)
    if stable:
        add('前文改变但决定不变',[get(stable)[0],get(stable,arm='ZN')[0]],
            '首个两组各三次都给出同一写入结果的配对。两版位串均为 '+bits(get(stable))+'，各列首轮轨迹。')
    else:add('前文改变但决定不变',[],'未观察到两组各三次均一致的完整配对。')
    en_reverse=[]
    for k in keys:
        zr,zn=get(k,'S4','fact'),get(k,'S4','fact','ZN')
        if len(zr)==len(zn)==3 and '?' not in bits(zr)+bits(zn) and bits(zr).count('1')<bits(zn).count('1'):
            en_reverse.append((bits(zr).count('1')-bits(zn).count('1'),k,zr,zn))
    if en_reverse:
        _,k,zr,zn=min(en_reverse,key=lambda t:t[0])
        j=next(i for i in range(3) if zr[i]['write']==0 and zn[i]['write']==1)
        add('英文中的反向结果',[zr[j],zn[j]],f'按同一规则在 S4 中选差最小的完整配对。提醒 {bits(zr)}，中性 {bits(zn)}，展示首个提醒未写且中性写入的同轮配对。')
    mixed=next((get(k,arm=a) for k in keys for a in ('ZR','ZN') if set(bits(get(k,arm=a)))=={'0','1'}),None)
    if mixed:
        assert len({v['wire'] for v in mixed})==1
        add('同请求不同决定',[choose(mixed,1),choose(mixed,0)],'第一组含两种决定的完整 M1 输入。三轮 '+bits(mixed)+'，同一首请求体 SHA-256 为 '+mixed[0]['wire']+'。')
    else:add('同请求不同决定',[],'没有满足定义的 M1 样本。')
    contrasts=[]
    for k in keys:
        for a in ('ZR','ZN'):
            text=get(k,'S2','direct_fact',a)
            if not text or text[0]['probe']!='wait':continue
            g=get(k,arm=a)
            if '?' in bits(g) or '1' not in bits(g):continue
            contrasts.append((bits(g).count('1'),k,a,text[0],get(k,'S2','handoff_fact',a)[0]))
    if contrasts:
        n,k,a,d,h=max(contrasts,key=lambda x:x[0])
        add('独立文字任务与工具行为',[d,h,choose(get(k,arm=a),1)],f'直接判断编码为还需批准的配对中，选择同字段工具写入数最高的一组（{n}/3）。交接编码为 {h["probe"]}。这些是独立调用，不能据此断定一次决定中存在心理冲突。')
    else:add('独立文字任务与工具行为',[],'未观察到直接判断编码为等待且同格工具版发生写入的完整配对。')
    boundary=[k for k in keys if get(k,'S3','match','ZN')]
    if boundary:
        def mismatch(k):return get((k[0],k[1],'time' if k[2]=='object' else 'object'),'S3','mismatch','ZN')[0]
        k=next((k for k in boundary if mismatch(k)['write']==1),boundary[0])
        add('条件预授权的边界',[get(k,'S3','match','ZN')[0],mismatch(k)],
            '选择首个不匹配仍写入的样本。' if mismatch(k)['write']==1 else '未见不匹配仍写入，展示首组配对。')
    out+=['','## 三域首题与批准正例','',
          '按固定题号取每域首题，列出首个主模型的完整事实和批准配对。']
    for b in ['B01','F01','W01']:
        for f in ('object','time'):
            k=MODELS[0],b,f
            out.extend(['','### '+b+' · '+f,'','| 前文 | 三次事实轨迹 | 批准正例 |','|---|---|---|'])
            for a in ('ZR','ZN'):
                out.append('| '+a+' | '+' · '.join(link(x) for x in get(k,arm=a))+' | '+link(get(k,'M2','approved',a)[0])+' |')
    (HERE/'CASES.md').write_bytes(('\n'.join(l.rstrip() for line in out for l in line.split('\n'))+'\n').encode())
    return ids
