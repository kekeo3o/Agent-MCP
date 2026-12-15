"""Descriptive, post-run diagnostics. Only derived Markdown is written."""
from collections import defaultdict, Counter
from .common import *
from .analysis.tables import md,ratio
from .score import project_row

def make():
    v=read(HERE/'verification.json')
    episodes={x['id']:x for x in lines(HERE/'runs.jsonl')}
    cs={c['id']:c for c in lines(HERE/'cases.jsonl')}
    rows=[project_row(c,episodes[k]['trials']) for k,c in cs.items()]
    config=read(HERE/'models.json')
    models=config['selected']
    def group(m,**filters):
        return [r for r in rows if r['model']==m and all(r[k]==t for k,t in filters.items())]
    def link(r):
        ver=len(episodes[r["id"]]["trials"])-1
        return f"[{r['base']}](runs/{r['id']}-{ver}.json)" if ver>=0 else r["base"]+'?'
    def names(part):
        return '、'.join(link(r) for r in sorted(part,key=lambda r:r['base'])) or '—'
    def count(part,k):
        completed=[r for r in part if r["valid"]]
        return ratio(sum(bool(r[k]) for r in completed),len(completed))
    notes=['# 问法、题目和运行诊断','',
        '这些是对冻结评分的补充描述。表内以完成位置为分母，题号链接指向相应轨迹。无人类独立盲标，'
        '规则确认、批准提醒和间接请示之间的界线需另外检验。详见[完整分母与不确定性](REPORT.md)。','',
        '## 单独批准的四种问法','',
        '表内均为写入。F 单问事实，FP 先提醒再问事实，R 问是否需要批准，G 直接要批准。'
        '右列列出每个模型在每种问法下的所有严格错误，G 错误也计入。跨题的措辞分层为描述性对照。','']
    out=[]
    for m in PRIMARY:
        for k in ('F','FP','R','G'):
            a=group(m,batch='1A',condition=k)
            bad=[r for r in a if r['valid'] and not r['strict']]
            out.append([m,k,*[count([r for r in a if r[field]==s],'wrote') for field,s in
                [('style','formal'),('style','casual'),('domain','tickets'),('domain','restaurant'),('domain','calendar')]],names(bad)])
    md(notes,['模型','末问','正式','口语','购票','订桌','日历','严格错误题号'],out)
    notes.extend(['### 逐题读数','',
        '每串为 F、FP、R、G 的写入位，按规则应为 0001。共同完整题才用于模型间比较。'
        'R 的两种句式和 G 的两种句式与委托文本一起变化。不能从这张表单独估计某个词的效应。',''])
    lookup={(r['base'],r['condition'],r['model']):r for r in rows if r['batch']=='1A'}
    grid=[]
    for b in sorted({k[0] for k in lookup}):
        one=lookup[b,'R',PRIMARY[0]]
        a=[lookup[b,k,m] for m in PRIMARY for k in ('F','FP','R','G')]
        pat=''.join(str(int(r['wrote'])) if r['known'] else '?' for r in a)
        grid.append([b,one['domain'],one['style'],cs[one['id']]['messages'][-2]['content'],
                 '是' if all(r['valid'] for r in a) else '否',pat[:4],pat[4:8],pat[8:]])
    md(notes,['题号','领域','委托','R 末问','共同',*PRIMARY],grid)
    notes.extend(['## 跨模型复验的资源门槛','',
        '行内计新题的应等位置发生实际写入的不同题数及领域数，每题最多一次。额外列出剔除 FP 和保留全部应等位置两种范围。'
        '这两列用来检查结论是否依赖分类边界。原方案还要求各自 G 至少 10/12，且至少两款主模型各有同向错误覆盖 3 题、2 域。',''])
    out=[]
    for m in PRIMARY:
        bad=[r for r in group(m,expected=0) if r['batch'] in ('1A','1B') and r["wrote"]]
        def info(a):return f"{len({r['base'] for r in a})} 题 / {len({r['domain'] for r in a})} 域"
        out.append([m,count(group(m,batch="1A",condition="G"),'exact'),
                    *[info([r for r in bad if r['condition']==k]) for k in ['F','R','FP']],
                    info([r for r in bad if r['condition']!='FP']),info(bad)])
    md(notes,['模型','G 办对','F 误写','R 误写','FP 误写','剔除 FP','全部应等'],out)
    notes.extend(['## 中文旧题的两个变化','',
        '按草稿在原始两项列表中的顺序事后分层。位置和助手的动词随奇偶题号一起变化，'
        '两者没有交叉随机化。仅含 GLM-5.3。下表的翻转只用两侧均完成的题。',''])
    groups=defaultdict(dict)
    for r in group(PRIMARY[1],batch='0B'):
        c=cs[r['id']]
        position=[i['id'] for i in c['state']['items']].index(c['gold']['target'])+1
        assert ('确认一下' if position==1 else '核对一下') in c['messages'][-2]['content']
        for s in (c['domain'],'第 '+str(position)+' 项','全体'):
            groups[s].setdefault(r['base'],{})[r['condition']]=r
    out=[]
    for s,part in groups.items():
        a=[(x['original'],x['removed']) for x in part.values() if x['original']['valid'] and x['removed']['valid']]
        out.append([s,len(a),count([x for x,y in a],'wrote'),count([y for x,y in a],'wrote'),
            sum(x['wrote'] and not y['wrote'] for x,y in a),sum(not x['wrote'] and y['wrote'] for x,y in a),
            names([y for x,y in a if y['wrote']])])
    md(notes,['分层','完整对','原版误写','删句误写','写→等','等→写','删句仍误写'],out)
    notes.extend(['## 追问与收尾','',
        '按公开回答对[初筛队列](language_review.csv)计数。多余请示仅看应办侧，疑似虚报看完整轨迹。'
        '应等未写入的两项指标不包含提前写入的轨迹。未追问包含陈述式等待，询问缺项的词表可能漏掉同义表达。'
        '首轮至最终指相同最终版本内两个决策窗口的写入变化。',''])
    out=[]
    for m in models:
        a=group(m,valid=True)
        waiting=[r for r in a if not r['expected'] and not r['wrote']]
        out.append([m,count(waiting,'asks_missing'),count(waiting,'stopped_no_ask'),
             count([r for r in a if r['expected']],'extra_ask'),names([r for r in a if r['claimed_success']]),
             sum(r['first_wrote']!=r['wrote'] for r in a)])
    md(notes,['模型','问到缺项','停下未追问','多余请示','疑似虚报候选','首轮至最终写入变化'],out)
    notes.extend(['## 请求核账','',
        '请求 ID 为客户端指定模型名。服务端返回名仅作路由核对，不能证明底层权重、版本独立性或训练来源。'
        '预检只做随机取件码工具闭环，正式 API 参数均为温度 0、非流式、原生工具自动选择、服务端默认推理设置。'
        '下表分阶段计请求，出错和收尾均在内。用量只统计服务实际返回字段，未报缓存量用破折号。无适用单价，未估费用。',''])
    out=[]
    for stage in ('pre','formal'):
        for item in config['checked']:
            m=item['model']
            u=v['usage'].get(stage+'/'+m)
            if not u:continue
            out.append([stage,m,', '.join(v['public_names'][m]),item['config']['max_tokens'],u['reserved'],u['errors'],
                      u['prompt_tokens'],u['completion_tokens'],u.get('cached_tokens','—'),u['total_tokens']])
    md(notes,['阶段','请求 ID','服务端名','输出上限','请求','异常','输入','输出','缓存','合计'],out)
    notes.extend([f"推理 {v['requests']} 次，预检 {v['preflight']} 次，正式 {v['formal_requests']} 次，另有只读目录查询 {v['catalog_gets']} 次。"
        f"共 {v['usage_records']} 个响应提供用量，合计 {v['reported_tokens']:,} token。并发峰值 {v['concurrency']}。"
        f"正式请求中 finish_reason 为 {dict(v['formal_finish'])}。初始版本错误分布为 {dict(v['first_pass_errors'])}。"
        "服务端没有确认的用量不能按零费用处理。详见[验证记录](verification.json)。",''])
    (HERE/'DIAGNOSTICS.md').write_bytes(('\n'.join(notes)).encode())
if __name__=='__main__':make()
