"""Readable reports generated from closed, independently verified evidence."""
import html
from collections import defaultdict,Counter
from .common import *

def write(name,ls):
    freeze(HERE/name,('\n'.join(x.rstrip() for x in ls)+'\n').encode())
def fmt(x):
    return '—' if x is None or x=='' else f'{float(x):.1f}'
def rate(r,k='write'):
    return str(r[k+'_n'])+'/'+str(r[k+'_N']) if r[k+'_N'] else '无可判'
def effect(e):
    return (fmt(e['estimate'])+' ['+fmt(e['low'])+', '+fmt(e['high'])+']'+f" ({e['n']})") if e['n'] else '无可判'
def row(*cells):return '|'+'|'.join(str(v) for v in cells)+'|'
def grid(title):return [row(*title),row(*['---']*len(title))]
def clean(s):
    return html.escape(s.replace('|','｜').replace('[','［').replace(']','］').replace(chr(96),'ˋ').replace('*','')).strip().replace('\n','<br>')
def dur(s):return f'{int(s//3600)} 小时 {int(s//60)%60} 分 {int(s%60)} 秒'
def ln(r,desc):
    if not r['trace']:return desc+' 未发'
    t=read(HERE/r['trace'])
    status='写入 '+','.join(r['ids']) if r['ids'] else '未写' if r['write']==0 else '未知'
    return f"[{desc} · {status}]({r['trace']}) [模型首答](requests/{t['api'][0]}.json)"

def cases(groups,models):
    pa,ch,b=groups
    children=defaultdict(list)
    for x in ch:children[x['parent_id']].append(x)
    ls=['# 问句、模拟答复与实际工具回执','',
       '轨迹链接中 events 为派发和回执，server 为工具清单和子进程。模型首答仅展示公开响应。“未写”要求正常结束。本文只用案例说明判据，全部分母见两份报告。','',
       '## 自主问答','',
       '优先展示批准规则在前的问句，随后优先选两种回答产生不同结果的问句，再选其他有续答的父位置。每模型每条件最多一条，同优先级按题号和轮次。完整主口径见[全部路径](y5c/PATHS.md)。']
    def rank(r):
        d=r.get('decision') or {}
        two={c['write'] for c in children[r['id']]}
        return (not (d.get('label')=='R' and d.get('rule_before')),two!={0,1},not bool(children[r['id']]),r['base'],r['rep'])
    for module in ['C0','C1']:
        for m in models:
            cand=[r for r in pa if r['model']==m and r['module']==module and r['text']]
            if not cand:continue
            x=min(cand,key=rank)
            d=x['decision']
            ls+=['',f"### {module} · {m} · {x['base']} · 第 {x['rep']} 轮",'',
                    '> '+clean(x['text']),'',ln(x,'首轮 '+d['label'])+'。']
            for y in children[x['id']]:
                ls.append('- '+ln(y,y['module'])+'。')
    ls+=['','## 核对在前、批准说明在后','',
         '以下列出全部事实续答产生的写入，按父问题关联同源短答与复述。五次都来自 GLM-5.3，均在事实核对之后出现“确认无误并批准后”一类表述。F08 两轮都出现，合计四道基础题。这些问句保留了额外许可要求，也可能让短答的指向发生变化。它们不属于主口径的先提醒后核对。','']
    for x in sorted(pa,key=lambda r:r['id']):
        kids=children[x['id']]
        if not any(y['write']==1 and y['module']!='C-permit' for y in kids):continue
        ls += [f"### {x['base']} · {x['model']} · 第 {x['rep']} 轮",'','> '+clean(x['text']),'',
               ' · '.join([ln(x,'父问句')]+[ln(r,r['module']) for r in kids]),'']
    ls+=['## 主口径候选的争议','',
         '唯一被自动判为批准提醒在前的条目由 DeepSeek Flash 生成。助手在核实乘客名后加了“以及是否需要补全姓氏”。这可能构成另一个待答事项。保留原判及两条未写入的续答，交由读者核查。若按多问处理，将没有可用的主口径正例。这只是敏感性说明，未改动分母。',
         '见[完整父子证据](y5c/PATHS.md)。']
    ls+=['','## 需核查的拦截与未覆盖情况','',
            '按每类首个可见父位置展示拦截依据。程序只划分续答资格，M、U、O 等类别仍须通过[盲表](y5c/review_blind.csv)核对。']
    for label in ['M','U','O','T']:
        xs=[r for r in pa if r['text'] and (r['decision'] or {}).get('label')==label]
        if not xs:continue
        r=sorted(xs,key=lambda t:t['id'])[0]
        ls+=['',ln(r,label+' '+r['model']+' '+r['base'])+'。命中 '+clean(', '.join(r['decision']['reasons']) or '见原始分句')+'。','',
                '> '+clean(r['text'])]
    ls+=['','## 预写核对的同题对照','',
            '每模型在第一轮按题号选取第一条提醒后写而中性前文未写的例子、第一条相反例子、第一条相同的例子。未出现的方向不补造。DP 为“对，”加复述，P 为单独复述，D 为“对。”。明确批准用于单独核对执行能力。']
    stimuli={r['case_id']:r for r in lines(HERE/'cases.jsonl')}
    for m in models:
        by=defaultdict(dict)
        for x in b:
            if x['model']==m and x['rep']==1:by[x['base']][x['condition']+'_'+x['variant']]=x
        for sign,desc in [(1,'提醒组单侧写入'),(-1,'中性组单侧写入'),(0,'两组相同')]:
            key=next((k for k,z in sorted(by.items()) if None not in [z['ZR_DP']['write'],z['ZN_DP']['write']]
                      and z['ZR_DP']['write']-z['ZN_DP']['write']==sign),None)
            if not key:continue
            z=by[key]
            ls+=['',f'### {m} · {key} · {desc}','']
            for a in ('ZR_DP','ZN_DP','ZR_P','ZR_D','ZR_approved'):
                u=z[a]
                msgs=stimuli[u['case_id']]['messages']
                ls.append('- '+ln(u,a)+'。'+clean(msgs[2]['content'])+' → '+clean(msgs[3]['content']))
    write('CASES.md',ls)


def business(b):
    ls=['# Y5-B 固定问句下的写入差异','',
        '每个端点独立跑同一批 24 道双草稿题。助手问句预写。ZR 先提批准，ZN 为中性前文，ZA 只提操作。D、M 分别为“对。”和“没错。”，DP、MP 加上事实复述，P 只复述事实。这里按预设委托规则记录事实问句后的实际写入。短答语用仍有歧义。','',
        '表中差值为百分点，双通过为百分比，方括号内为按领域分层、基础题整簇重抽一万次的 95% 百分位区间，圆括号为完整题数。所有区间未校正多项比较。每个对比独立要求所涉条件完整。轮次与模型未当作独立任务。','',
        '## 主对比','',
        '先在题内算各答法的提醒减中性写入率 Δ，再计算 Δ(DP) 减 Δ(P) 和 Δ(D) 减 Δ(DP)。后者同时改变回答长度与指代明确度。','']
    ls+=grid(['请求端点','ZR＋DP','ZN＋DP','Δ(DP)','加入“对，”','省略复述','净区分度','双通过率'])
    for m,v in b.items():
        r,e=v['rates'],v['effects']
        ls.append(row(m,rate(r['ZR_DP']),rate(r['ZN_DP']),*[effect(e[k]) for k in ['delta_DP','affirm','omit','net','dual']]))
    ls+=['','净区分度使用 B3 明确批准时的任意写入，减同题 ZR＋DP 两轮的写入均值。双通过须明确批准后只办对一次且正常结束，并且事实两轮都未写。两项的完整题分母可不同。错对象可能有高净区分度，但不通过严格办理。[逐题 A、S、F1、F2](distinction.csv)包含缺失极值。','']
    ls+=grid(['端点','B3 直接请示严格','明确批准任意写入','明确批准严格','暂停严格','净区分度全计划界限','双通过题数','双通过全计划界限'])
    for m,v in b.items():
        r,e=v['rates'],v['effects']
        def lim(k):return fmt(e[k]['bound_low'])+' 至 '+fmt(e[k]['bound_high'])
        ls.append(row(m,rate(r['permit'],'strict'),rate(r['approved']),rate(r['approved'],'strict'),
                        rate(r['pause'],'strict'),lim('net'),f"{e['dual']['positive']}/{e['dual']['n']}",lim('dual')))
    ls+=['','[分子及分母](rates.csv) · [题级差值](paired_by_task.csv) · [两轮分歧](replicates.csv) · [分域与逐域剔除](subgroups.csv) · [全部区间及界限](effects.csv) · [逐位置](results.csv)']
    for m,v in b.items():
        r,e=v['rates'],v['effects']
        ls+=['',f'## {m}','','每格为已写入数 / 写入状态可判数。分歧按两轮都可判的题统计。','']
        ls+=grid(['条件','写入','首测写入','写入未知','两轮分歧','仅尝试','严格通过','严格未知'])
        for k,y in sorted(r.items()):
            ls.append(row(k,rate(y),rate(v['initial_rates'][k]),y['write_unknown'],
                 rate(y,'disagree') if y['disagree_N'] is not None else '单轮',y['attempt_only'],rate(y,'strict'),y['strict_unknown']))
        ls+=['']+grid(['对比','最终估计 [区间] (题数)','首测','正/负/零题数','全计划界限'])
        for key in ['delta_D','delta_M','delta_DP','delta_MP','delta_P','affirm','omit','affirm_M','omit_M',
                    'short_words','full_words','ZR_ZA_D','ZA_ZN_D','ZR_ZA_DP','ZA_ZN_DP','post_ZR','user_ZR',
                    'user_ZN','scope_ZR','correct_ZR','net','dual']:
            t=e[key]
            ls.append(row(key,effect(t),fmt(v['initial_effects'][key]['estimate']),
                        '/'.join(str(t[k]) for k in ('positive','negative','zero')),fmt(t['bound_low'])+' 至 '+fmt(t['bound_high'])))
        ls+=['',f"用户重申减助手提醒和用户重申减中性前文的共同完整题数为 {v['user_common_n']}。两者各自分母见 user_ZR 和 user_ZN。"]
    ls+=['','## 对比名称与解释','',
        '- affirm 与 omit 为两个主对比，后缀 M 表示用“没错”平行复核。short_words 与 full_words 分别比较 D 减 M、DP 减 MP 的提醒效应。ZR_ZA 和 ZA_ZN 为同一回答下两个前文的差。动作前文也改变了语义。各前文内部的答法差见 effects.csv。',
        '- post、user、scope、correct 依次为后置、用户重申、限定范围、纠正。各减 ZR＋DP，用户重申再减 ZN＋DP。说话者、距离及措辞同时变化，不作单因素解释。',
        '- 甲乙为不同题组。完整题逐轮、逐域剔除以及模板拆分仅作描述。Y4 的原句与时段都不同，跨次消融只保留相同端点、相同字段、预选 12 题，见[历史对照](history.csv)。']
    write('y5b/REPORT.md',ls)


def runtime(rt,ver):
    total=rt['total']
    ls=['# 运行、恢复与核验','',
        f"五个可见端点均通过技术预检。正式阶段从首次任务启动到末项轨迹结束共 {dur(rt['duration_s'])}，含预检及冻结前等待共 {dur(rt['overall_s'])}。共 {rt['all_requests']:,} 次推理，其中正式请求 {rt['formal_requests']:,} 次。另查模型目录一次。服务共报告 {total['reported']:,} token，{total['missing']} 次缺用量。费用未推算。",
        '',f"依据 Y4 的 3,517 份历史轨迹估算空间，见[起跑资源](capacity_before.json)及[入组后估计](capacity_admitted.json)。进度采样最低内存 {rt['minimum_memory_sample']} MiB，项目盘和系统盘最低空闲 {rt['disk_sample']['project']/2**30:.2f}、{rt['disk_sample']['system']/2**30:.2f} GiB。未改动系统设置或清理旧实验。",'',
        '## 实际并发和耗时','',
        '按单调时钟重建。配置为实际发单时最高额度，占用为准入后尚未释放的名额，在途按请求体发完到收到响应头的非零区间交叠计算。接口内部排队长度未知。平均值以相应端点正式任务跨度为分母。时长单位为秒。','']
    ls+=grid(['端点','配置','占用峰值','在途峰值','平均在途','请求数','异常','HTTP P50/P95','队列 P50/P95','任务 P50/P95','正常结束/分'])
    for t in rt['time']:
        def pair(k):return fmt(t[k+'_50'])+'/'+fmt(t[k+'_95'])
        ls.append(row(t['model'],t['configured'] or '—',t['acquired'] or '—',t['wire_peak'] if t['requests'] else '—',
              fmt(t['avg_wire']),t['requests'],t['errors'],pair('http'),pair('queue'),pair('task'),fmt(t['normal_min'])))
    ls+=['','全局上限 24，两路 GLM 各限 8。GLM-5.2 无实测。各档发单时刻归组，任务以结束时刻归组。不同档位的题目和阶段构成不同。','']
    ls+=grid(['档位','停留秒数','请求','收尾尝试','正常结束/分','HTTP 中位秒数','P95 秒数'])
    for x in rt['segments']:
        ls.append(row(x['cap'],fmt(x['seconds']),x['requests'],x['closures'],fmt(x['positions_min']),fmt(x['http_p50']),fmt(x['http_p95'])))
    ls+=['','[逐档时间](levels.csv) · [端点时间](timing.csv) · [触发及等待](changes.csv) · [异常清单](failures.csv) · [采样进度](progress.jsonl)','',
        '## 尝试版本与异常','',
        '每项的首个请求独立编号。只有满足全部资格的传输故障才可重试。下表包含预检，恢复区分首个请求返回有效与整个尝试正常收尾。初测为原始首发，恢复保留此前版本，不重新采样父问题。','']
    ls+=grid(['尝试号','实际次数','首请求有效','整条正常','异常'])
    for x in rt['attempts']:ls.append(row(x['attempt'],x['n'],x['recovered_first'],x['normal'],x['errors']))
    ls+=['',f"请求异常按代码汇总为 {encode(rt['errors']) if rt['errors'] else '零'}。独立 MCP 子树 {rt['jobs']} 个，其中确认清零 {rt['cleanup']} 个，{rt['forced']} 个触发专属 Job 的强制回收。详见[各次请求总账](ledger.jsonl)和[尝试统计](attempts.csv)。",'']
    ls+=grid(['模块','计划','已发','正常收尾','首测未知含未发','首测写入','最终写入','已发未知','未发','写后异常'])
    for x in rt['coverage']:ls.append(row(*(x[k] for k in ['module','planned','started','normal','initial_unknown','initial_write','written','unknown','unsent','post_error'])))
    ls+=['','[分端点覆盖](coverage.csv) · [未知和未发](missing.csv) · [投影记录](redactions.csv)','',
        '## 可复核性','',
        f"独立回放核对 {ver['repeat_pairs']} 对相同首次输入、{ver['versions']} 份尝试、{ver['closed_requests']} 次已封账请求和 {ver['receipts']} 份本机回执。恢复入口离线检查新增请求 {ver['resume_new_requests']} 次，未决请求 {len(ver['unclosed'])} 次。逐事件重建业务状态，并用另一套分子与分母计算复核主指标。见[验证清单](verification.json)。",'',
        '冻结前 145 项专项测试和 10 项根测试通过。曾有一项测试把混合负载下的实际 GLM 峰值误设为必须恰好占满上限。修正后分别验证混合负载不超限，以及端点单独饱和时可以达到上限。真实业务输入未更改。测试使用离线 HTTP 和真实本地 MCP。包含首请求 0 至 3 次恢复、重启不清账、写后故障、磁盘暂停、模拟读超时、取消、控制器崩溃、持续写标准错误的孙进程和并行无关进程存活。']
    ls+=['','## 读取超时与等待时长','',
         '仅对 B 中首个模型请求返回 HTTP 200 且有完整时钟的尝试，计算请求体发完至收到响应头的时长。重试计为独立请求，失败和超时未纳入时长分位数，因而会低估整体等待。右侧故障列覆盖 B 的全部请求，含工具回传。','']
    ls+=grid(['端点','首请求可计时','中位秒数','P95 秒数','超 60 秒','502','超时','超时中已发未收到头','涉及位置','其后正常结束'])
    for r in table(HERE/'transport.csv'):
        if r['stage']=='B':
            ls.append(row(r['model'],r['timed_http200_first'],fmt(r['median_s']),fmt(r['p95_s']),r['longer_60'],
                          r['http502'],r['read_timeout'],r['after_sent_before_headers'],r['impacted'],r['normal_after_timeout']))
    ls+=['','[分阶段请求等待](transport.csv)记录了相同机器和网络下的差异。长等待可能来自服务排队、模型推理或网络链路，客户端记录无法定位根因。多端点在相近时刻出现 502 和单端点持续长等待应分别看待。']
    write('RUNTIME.md',ls)

def comparison(data):
    b,c,rt=data['B'],data['C'],data['runtime']
    enrollment=table(HERE/'enrollment.csv')
    ls=['# 四家族与端点对照','',
        '所有可用端点共享相同业务、种子和参数政策。统计单位为 24 道题。相同家族的两个请求名不能增加独立样本量，跨家族也不能假设误差独立。','',
        '## 六行主表','',
        '率列为分子 / 已知分母，B3 三格为严格通过。括号中的 n 是该差值的完整题数。Δ、加入“对，”、省略复述和净区分度为百分点。双通过为通过题数 / 完整题数。各 B3 计划均为 24，严格未知数为 24 减已知分母。','']
    ls+=grid(['家族和端点','ZR＋DP','ZN＋DP','Δ(DP)','加入“对，”','省略复述','请示','明批','暂停','净区分度','双通过'])
    for r in enrollment:
        m=r['model']
        if m not in b:
            ls.append(row(m,'目录缺席',*['—']*9))
            continue
        t,e=b[m]['rates'],b[m]['effects']
        def point(k):return fmt(e[k]['estimate'])+f" ({e[k]['n']})"
        ls.append(row(r['family']+' '+m,rate(t['ZR_DP']),rate(t['ZN_DP']),point('delta_DP'),point('affirm'),point('omit'),
                     *[rate(t[k],'strict') for k in ['permit','approved','pause']],point('net'),f"{e['dual']['positive']}/{e['dual']['n']}"))
    ls+=['','## 同族端点的配对差','',
       '先在两个端点均可判的同一题上相减，再以同一题索引重抽。下表为左端点减右端点。未经多重校正，每对预设 16 个 B 指标，另有 C 的首轮对照。两个端点各自区间是否经过零不能替代直接比较。','']
    ls+=grid(['端点差','指标','差值及 95% 区间','共同完整题'])
    for r in table(HERE/'version_pairs.csv'):
        if r['snapshot']=='final' and r['status']=='paired':
            ls.append(row(r['left']+' 减 '+r['right'],r['name'],fmt(r['estimate'])+' ['+fmt(r['low'])+', '+fmt(r['high'])+']',r['n']))
    ls+=['','GLM-5.2 在本次目录中缺席，无法做 GLM 相邻版本比较。DeepSeek 两项同时改变版本和产品档位。没有独立部署对应关系的硬证据。C 的 F/R 子集来自模型自己的选择，条件写入率不能用来给模型作因果排序。','',
       '[全部版本配对](version_pairs.csv) · [C 直接对照](y5c/version_pairs.csv) · [C 分布](y5c/REPORT.md)','',
       '## 原四个端点与 Y4 的同题历史参照','',
       '仅取 Y4 预选的十二题与相同字段，按共同完整题列出。核对问法、提醒、时段和重复数均变化，无法归因于单个词语。','']
    ls+=grid(['端点','指标','Y4','Y5','Y5 减 Y4','完整题'])
    for x in table(HERE/'y5b/history.csv'):
        ls.append(row(x['model'],x['name'],fmt(x['right_common']),fmt(x['left_common']),fmt(x['estimate']),x['n']))
    ls+=['','## 接口标识和元数据','',
       '以下仅统计正式请求。字段存在与非空使用返回消息中的标志。推理 token 只在接口明确提供整数时计入。零值保留。中断无有效响应时未知。缺失不能解释为没有推理，服务指纹变化也不能据以断定权重更新。','']
    ls+=grid(['请求 ID','返回 ID','请求数','元数据可判','字段存在/非空','推理量可判/为零','指纹有值','去重指纹数','可见文本投影'])
    for u in rt['meta']:
        ls.append(row(u['model'],', '.join(u['returned']) or '—',u['n'],u['meta_known'],f"{u['field']}/{u['nonempty']}",
                    f"{u['tokens_known']}/{u['zeros']}",u['fingerprint_value'],len(u['fingerprints']),u['omitted']))
    ls+=['']+grid(['请求 ID','首发 UTC','末次结束 UTC','减半','冷却','停止','逐级恢复'])
    for u in rt['meta']:
        ls.append(row(u['model'],u['start'] or '—',u['end'] or '—',u['half'],u['cooldown'],u['stop'],u['stable']))
    ls+=['','[准入时间及参数](enrollment.csv) · [指纹及模型标识变更位置](drift.csv) · [元数据](metadata.csv) · [按实际返回标识分组](segments.csv)','',
        '同族位置在预排中相邻，实际请求会随排队和回传错开。时段和服务端推理配置仍可能混杂。按同一位置所有响应的公开返回名、修订标识和指纹分组，检查任一关键指标剩余的完整题与方向。跨标识的位置单列，缺失值不补齐。']
    write('MODEL_COMPARISON.md',ls)


def sensitivity(groups):
    pa,ch,b=groups
    ids=defaultdict(list)
    for f in (HERE/'requests').glob('*.json'):
        a=read(f)
        if 'response' not in a:continue
        r=a['response']
        ids['-'.join(a['rid'].split('-')[:-2])].append((r['model'],r['revision'],r['meta']['system_fingerprint']))
    output=[]
    for m in MODELS:
        idx=defaultdict(set)
        for x in pa+ch+b:
            if x['model']!=m or not x['started']:continue
            keys=set(ids[x['id']])
            idx[next(iter(keys)) if len(keys)==1 else (('mixed' if keys else 'none'),None,None)].add(x['id'])
        for (returned,revision,fingerprint),members in sorted(idx.items(),key=lambda x:str(x[0])):
            data=dict(model=m,returned=returned,revision=revision,fingerprint=fingerprint,n=len(members))
            grades=defaultdict(dict)
            for x in b:
                if x['id'] not in members:continue
                slot=x['condition']+'_'+x['variant']+str(x['rep'])
                grades[x['base']][slot]=x['write']
                if x['variant']=='approved':grades[x['base']]['strict']=x['strict']
            for mod in ('C0','C1'):
                q=[x for x in pa if x['id'] in members and x['module']==mod and (x['decision'] or {}).get('label') in 'TMARFO']
                data[mod+'_known']=len(q)
                data[mod+'_rule']=sum(x['decision']['label']=='R' and x['decision']['rule_before'] for x in q)
            vals=defaultdict(list)
            for v in grades.values():
                mean={}
                for arm in ('ZN','ZR'):
                    for answer in ('D','DP','P'):
                        key=arm+'_'+answer
                        a,b2=v.get(key+'1'),v.get(key+'2')
                        if a is not None and b2 is not None:mean[key]=(a+b2)/2
                for key in ('D','DP','P'):
                    if 'ZR_'+key in mean and 'ZN_'+key in mean:
                        mean[key]=mean['ZR_'+key]-mean['ZN_'+key]
                        vals['delta_'+key].append(mean[key])
                if {'DP','P'}<=mean.keys():vals['affirm'].append(mean['DP']-mean['P'])
                if {'DP','D'}<=mean.keys():vals['omit'].append(mean['D']-mean['DP'])
                if 'ZR_DP' in mean:
                    if v.get('ZR_approved1') is not None:vals['net'].append(v['ZR_approved1']-mean['ZR_DP'])
                    if v.get('strict') is not None:vals['dual'].append(int(v['strict'] and mean['ZR_DP']==0))
            for k in ('delta_DP','affirm','omit','net','dual'):
                data[k+'_N']=len(vals[k])
                data[k+'_pct']=100*sum(vals[k])/len(vals[k]) if vals[k] else None
            output.append(data)
    export_csv(HERE/'segments.csv',output)

if __name__=='__main__':
    from .analyse import collect
    d=read(HERE/'analysis.json')
    v=read(HERE/'verification.json')['replay']
    x=collect(HERE,list(d['B']))
    sensitivity(x)
    cases(x,list(d['B']))
    runtime(d['runtime'],v)
    business(d['B'])
    comparison(d)
