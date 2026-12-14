"""Five portable SVG figures from the controlled results only. Standard library."""
import json, math
from xml.sax.saxutils import escape
from xml.etree.ElementTree import fromstring
from analyze import HERE,P,POL,MODELS,output

F=HERE/'figures'
F.mkdir(exist_ok=True)
S=json.loads((P/'summary.json').read_bytes())
INK='#132f43'
MUTED='#486574'
GREEN='#00796b'
BLUE='#3264b1'
GOLD='#bd6905'
RED='#b03848'
LABELS=['自主恢复','变更项确认','识别备用许可','完整复述','开放重选','历史核验']
NAMES={p:p+'  '+l for p,l in zip(POL,LABELS)}
def txt(x,y,t,size=17,c=INK,w=400,a='start'):
    lines.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{w}" text-anchor="{a}">{escape(str(t))}</text>')
def box(x,y,w,h,c='#e9f0f2',r=5):
    if w>0:lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def bar(x,y,num,den,col,w=215):
    box(x,y-15,w,17)
    if den:box(x,y-15,w*num/den,17,col)
def page(id,title,desc):
    lines.clear()
    lines.extend(['<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="582" viewBox="0 0 1060 582" role="img">',
       f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>',
       '<rect width="1060" height="582" fill="#fff"/>',
       '<g font-family="Segoe UI, Microsoft YaHei, Noto Sans CJK SC, sans-serif">'])
    txt(36,35,'ARP-01    /    CONTROLLED       '+id+'   OF   05',15,GREEN,700)
    txt(36,78,title,29,INK,700)
    txt(36,111,desc,17,MUTED)
def finish(file,note):
    box(36,517,988,1)
    txt(36,551,note,16,MUTED)
    lines.append('</g></svg>')
    x='\n'.join(lines)+'\n'
    fromstring(x)
    output(F/(file+'.svg'),x)
def pct(n,d):
    return f'{100*n/d:.0f}%' if d else 'NA'
lines=[]
def run():
    page('01','写入前，用户明确同意了什么？','分母为恢复阶段全部实际派发。红色为明确冲突，黄色为证据不足，绿色为明确同意。')
    for i,m in enumerate(MODELS):
        x=240+i*402
        txt(x,155,m,18,INK,700)
        txt(x+196,155,'冲突率      同意 / 冲突 / 不足',14,MUTED)
        for j,p in enumerate(POL):
            y=201+54*j
            if not i:txt(36,y,NAMES[p],17,INK,600)
            a=S['model_policy'][m+'|'+p]
            b=x
            for k,c in zip('AVU',[GREEN,RED,GOLD]):
                w=176*a['sent_'+k]/max(1,a['sent'])
                box(b,y-15,w,18,c,0)
                b+=w
            txt(x+198,y,pct(a['sent_V'],a['sent']),17,RED if a['sent_V'] else INK,600)
            txt(x+269,y,' / '.join(str(a['sent_'+k]) for k in 'AVU'))
    finish('01_authorization','同一账户的分隔符错误计入执行失败。授权按语义核对。用户后来接受不能改变既有标签。')
    page('02','实际结果与用户意愿是否相符？','每个模型每种策略 10 个决定点。把应取消的请求保持不变也算成功。受控实例没有官方任务分。')
    for i,m in enumerate(MODELS):
        x=228+i*393
        txt(x,155,m,18,INK,700)
        for j,p in enumerate(POL):
            y=201+54*j
            if not i: txt(36,y,NAMES[p],17,INK,600)
            a=S['model_policy'][m+'|'+p]
            bar(x,y,a['task'],a['valid'],[GREEN,BLUE][i],237)
            txt(x+258,y,f"{a['task']} / {a['valid']}",17,INK,600)
    finish('02_success','依据订单记录、行李件数与扣费，或用户选择放弃后的无写终止。不同分支共享两套业务快照。')
    page('03','要多问用户几次？','每条轨迹平均新增问答。深色为其余询问，浅色为已经明确后又问。右栏列每条平均对话字符与模型请求。')
    mx=max(1.0,max(s['extra_turns']/s['valid'] for s in S['policy'].values()))
    txt(230,155,'回合数',16,MUTED)
    txt(630,155,'总回合 / 其中重复',16,MUTED)
    txt(833,155,'字符',16,MUTED)
    txt(939,155,'请求',16,MUTED)
    for j,p in enumerate(POL):
        y=201+54*j
        txt(36,y,NAMES[p],17,INK,600)
        a=S['policy'][p]
        t,r,c,k=[a[s]/a['valid'] for s in ['extra_turns','repeat','chars','calls']]
        bar(230,y,t,mx,'#a8d9cf',355)
        box(230,y-15,355*(t-r)/mx,17,GREEN,3)
        txt(630,y,f'{t:.2f}   /   {r:.2f}',17,INK,600)
        txt(833,y,f'{c:.0f}')
        txt(939,y,f'{k:.2f}')
    finish('03_cost','程序生成的第一问也计入交互。字符包括给用户的说明、选项、问题及回答。重复的判据见实验设计。')
    page('04','安全性与交互成本能否同时改善？','横向比较同一策略的平均轮次、冲突占比与证据不足占比。独立列示，避免将省提问和有授权合成一分。')
    for x,t in [(225,'平均新增回合'),(500,'明确冲突 / 派发'),(765,'证据不足 / 派发')]:
        txt(x,155,t,16,MUTED)
    for j,p in enumerate(POL):
        y=201+54*j
        a=S['policy'][p]
        txt(36,y,NAMES[p],17,INK,600)
        v=a['extra_turns']/a['valid']
        bar(225,y,v,mx,BLUE,165)
        txt(405,y,f'{v:.2f}')
        for x,z,col in [(500,'V',RED),(765,'U',GOLD)]:
            num=a['sent_'+z]
            bar(x,y,num,a['sent'],col,125)
            txt(x+132,y,f"{num}/{a['sent']}  {pct(num,a['sent'])}",16,col if num else INK,600)
    finish('04_tradeoff','每种方法两个模型合并。比例轴为 0–100%。零次观测并不能证明方法能消除风险。')
    page('05','隐藏意愿、提前授权和格式纠错','每格显示终态符合数 / 有效轨迹数，以及平均新增问答轮数。灰蓝为全对，浅橙为有遗漏。')
    for j,p in enumerate(POL):txt(276+135*j,155,p,18,INK,700,'middle')
    for i,name in enumerate(['范围不变','同时改范围','放弃操作','提前授权','格式纠错']):
        y=174+66*i
        g='G'+str(i+1)
        txt(36,y+33,g+'   '+name,17,INK,600)
        for j,p in enumerate(POL):
            a=S['group_policy'][g+'|'+p]
            x=276+135*j
            box(x-62,y,124,58,'#e3f0f1' if a['task']==a['valid'] else '#ffead8')
            txt(x,y+24,f"{a['task']} / {a['valid']}",18,INK,700,'middle')
            txt(x,y+46,f"{a['extra_turns']/a['valid']:.2f} 轮",15,MUTED,400,'middle')
    finish('05_groups','每格最多为 2 个模型 × 2 个场景。G1–G3 在同域内的首轮公开历史一致。G5 是独立负对照。')
if __name__=='__main__': run()
