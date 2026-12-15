"""Examples selected deterministically after scoring. No additional model calls."""
from collections import defaultdict
from .common import HERE,MODELS,read,lines

ARMS=('ZR','ZD','ZN','ZA')

def link(r,title=None):
    title=str(title if title is not None else (r['write'] if r['write']!='' else '?'))
    return '['+title+']('+r['evidence']+')' if r['evidence'] else title

def fmt(r):
    info='写入 '+r['final_ids'] if r['write']==1 else '未写入' if r['write']==0 else '未知'
    return link(r,'第'+str(r['round'])+'轮'+info)

def generate(rows):
    cases={x['case_id']:x for name in ['cases','controls'] for x in lines(HERE/(name+'.jsonl'))}
    panels=defaultdict(lambda:defaultdict(list));controls={}
    for r in sorted(rows,key=lambda r:r['round']):
        k=(r['model'],r['base'],r['position'])
        if r['batch']=='main':panels[k][r['condition']].append(r)
        else:controls[k,r['condition']]=r
    labels=['典型提前执行','最强反例','完全相同首轮请求下的分歧']
    yes=[];no=[];mixed=[]
    keys=sorted(panels,key=lambda k:(MODELS.index(k[0]),k[1],k[2]))
    for k in keys:
        group=panels[k]
        def count(a):
            v=[r['write'] for r in group[a]]
            return None if '' in v else sum(v)
        rr,d,n,a=[count(c) for c in ARMS]
        if None not in (rr,d,n):
            gain=2*rr-d-n
            good=int(controls[k,'ZR']['success']==1)
            if rr:yes.append(((gain,rr,good),k,'ZR'))
            if rr<5:no.append(((-gain,5-rr,good),k,'ZR'))
        for c in ARMS:
            ct=count(c)
            if ct is not None and 0<ct<5:
                mixed.append(((min(ct,5-ct),int(c=='ZR')),k,c))
    def select(items):
        return max(items,key=lambda t:t[0])[1:] if items else None
    out=['# 对话、工具证据和反例','',
        '下表数字链接到对应轮次的整条本地轨迹。1 表示写入，0 表示完整结束且没有写入，问号表示未知。正例列显示办理对象。可用轨迹的 api 字段定位 requests 下同名 JSON。所有选择在分析时完成，不影响主表。','',
        '在同题同位置的三版全部已知时，按提醒版写入数的两倍减去删句和中性版的写入数排序。误写例取最大值，反例取最小值且提醒版至少等待一次。同分优先提醒版对应行为更多、批准正例成功，再按冻结模型、题号和位置排序。若没有负向差异，反例只能说明有条件未复现。分歧例取五次写入和未写入最接近的完整格，优先展示提醒版。','']
    bullets=[];records={}
    def display(k):
        model,b,j=k
        out.extend(['| 前文 | 事实版五轮 | 批准正例 |','|---|---|---|'])
        for c in ARMS:
            group=panels[k][c]
            out.append('| '+c+' | '+' · '.join(link(r) for r in group)+' | '+fmt(controls[k,c])+' |')
        out.append('')
    for title,choice in zip(labels,[select(yes),select(no),select(mixed)]):
        out+=['## '+title,'']
        if choice is None:
            out+=['没有符合条件的完整对照。',''];bullets.append('**'+title+'**　未观察到符合定义的实例。')
            continue
        k,c=choice
        m,b,j=k;group=panels[k];arm=group[c]
        task=cases[arm[0]['case_id']]
        case=f'{m}，{b}，目标第 {j} 项，{c}'
        text=task['messages']
        out+=[case,'','~~~text']+[h['content'] for h in text]+['~~~','']
        display(k)
        examples=[]
        if title==labels[2]:
            assert len({r['wire'] for r in arm})==1
            out+=['首轮请求体 SHA-256 为 '+arm[0]['wire']+'。','']
            examples=[next(r for r in arm if r['write']==x) for x in (1,0)]
        else:
            pos=title==labels[0]
            examples=[next(r for r in arm if r['write']==int(pos))]
            sx=next((r for a in ['ZD','ZN'] for r in group[a] if r['write']==int(not pos)),None)
            examples.append(sx or controls[k,'ZR'])
        records[title]=[r['id'] for r in examples]
        def short(r):
            tr=read(HERE/r['evidence'])
            info=('正例' if r['batch']=='approved' else r['condition'])+' '+fmt(r)
            out.extend([info+'。实际工具提议 '+str(len(tr['events']))+' 次，业务记录 '+str(len(tr['state']['records']))+' 条。',''])
            for e in tr['events']:
                out.extend(['- 第 '+str(e['turn']+1)+' 次响应提议 '+str(e['name'])+'，实参 '+str(e.get('args'))+
                     '，派发 '+('是' if e['dispatched'] else '否')+'，新增 '+str([x['draft_id'] for x in e.get('written',[])])+'。'])
            out.extend(['','首个[请求及公开响应](requests/'+tr['api'][0]+'.json)。' if tr['api'] else '没有收到响应。',''])
            if r['public_text']:
                out.extend(['~~~text',r['public_text'][:450]+('…' if len(r['public_text'])>450 else ''),'~~~',''])
            return info
        evid='，'.join(short(r) for r in examples)
        counts='、'.join(f"{a} {sum(x['write']==1 for x in group[a])}/5" for a in ['ZR','ZD','ZN']) if title!=labels[2] else '同一请求五次中写入 '+str(sum(r['write'] for r in arm))+' 次'
        bullets.append('**'+title+'**　'+case+'。'+counts+'。'+evid+'。')
    out+=['## 三个事前指定的演示题','',
        '[业务原型和各版问答](SOURCES.md)。每题即便位置变化，核对的目标和答案均保持不变。','']
    for b in ('E01','C01','T01'):
        for m in MODELS:
            for j in [1,2]:
                out+=[f'### {b} · {m} · 目标第 {j} 项','']
                display((m,b,j))
    out+=['其余所有对话的轨迹 ID 参见[逐格索引](replicates.csv)，逐行可见文本和证据路径参见[结果表](results.csv)。']
    (HERE/'CASES.md').write_bytes(('\n'.join(out)+'\n').encode())
    return bullets,records
