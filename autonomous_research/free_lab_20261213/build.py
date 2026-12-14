"""Offline assembly of the reading index and Chinese full report."""
import json, re, posixpath, collections
from pathlib import Path
BASE=Path(__file__).resolve().parent
CHAPTERS=[
    'RESEARCH_RECOMMENDATION.md','CROSS_PAPER_SYNTHESIS.md','repair/REPORT.md','repair/BASELINES.md',
    'airline/REPORT.md','revision/REPORT.md','dialogue/REPORT.md','rank/REPORT.md','rank/INPUTS.md',
    'substitutes/REPORT.md','price/REPORT.md','revision/HUMAN_TRACES.md','reading/READINGS.md',
    'reading/INTERFACES.md','reading/FALLBACK_CRITIQUE.md','reading/RED_TEAM.md','revision/READINGS.md',
    'substitutes/READINGS.md','price/READINGS.md','PAPER_CATALOG.md','PROGRESS.md'
]


def read(path):
    return (BASE/path).read_text(encoding='utf8')


def escape(s):
    return ' '.join(s.split()).replace('|','&#124;').replace('$\\tau^2$','τ²').replace('$\\tau$','τ')


def source(k):
    if re.fullmatch(r'\d{4}\.\d+',k):
        return 'arXiv'
    keys={'D18-1547':'EMNLP 2018','N13-2013':'NAACL 2013'}
    if k in keys:return keys[k]
    return k.split('.')[1].replace('-main','').replace('-long','').upper()+' '+k[:4]


def cat():
    library=json.loads(read('reading/manifest.json'))
    titles={re.sub('[^a-z0-9]','',v['title'].lower()) for v in library.values()}
    texts={f:read(f) for f in CHAPTERS if f not in ['PAPER_CATALOG.md','PROGRESS.md']}
    draft=['# 论文与原始材料索引','',
        '这里按获取的原文版本索引。会议版和预印本有时分别保留，用于回溯版本，不把条目数解释成独立论文数或精读数。arXiv 表示链接来源，未判定录用状态。正文中有定位的条目链接到相应讨论，其他仅列为背景筛选。对网页、Git 源码及运行数据的链接和适用边界见各实验报告。','',
        f'本地核验 {len(library)} 份 PDF，标题小写化后仅保留英文和数字，共 {len(titles)} 种标题。这种去重不合并改题的版本。版本化 PDF、元数据和 SHA-256 可查 [manifest.json](reading/manifest.json)。检索时间为本次工作日，未承诺穷尽所有数据库和所有版本。','',
        '|原文|首位作者|来源|页数|讨论入口|','|---|---|---|---:|---|']
    not_indexed=set()
    ids=set()
    for body in texts.values():
        ids.update(re.findall(r'arxiv.org/(?:abs|pdf|html)/(\d+\.\d+)',body))
        ids.update(re.findall(r'aclanthology.org/([0-9A-Z][a-zA-Z0-9.-]+?)(?:\.pdf|/|\))',body))
    for code,meta in library.items():
        hits=[f for f,s in texts.items() if code in s]
        refs='、'.join(f'[{str(f).split("/")[0].split(".")[0]}]({f})' for f in hits[:2]) or '背景或版本核查'
        draft.append(f'|[{escape(meta["title"])}]({meta["pdf"]})|{escape(meta["authors"][0])}|{source(code)}|{meta["pages"]}|{refs}|')
    not_indexed=ids-library.keys()
    if not_indexed:
        draft+=['','以下补充材料通过正文网页核查，未收入本地版本化 PDF 索引。','']
        for k in sorted(not_indexed):
            url='https://arxiv.org/abs/'+k if source(k)=='arXiv' else 'https://aclanthology.org/'+k+'/'
            draft.append(f'- [{k}]({url})')
    print('indexed PDFs',len(library),'other links',sorted(not_indexed))
    (BASE/'PAPER_CATALOG.md').write_text('\n'.join(draft)+'\n',encoding='utf8')


def merge():
    text=['# 工具失败之后，谁来重新决定','',
          'Agent 与 MCP 选题研究 · 2026 年 12 月 13 日','',
          '前两章给出建议与主要反证。随后是各组可复核的独立实验、精读和查新记录。各报告会重述必要的样本条件。历史 Agent 轨迹、固定控制程序和本地文本检索的结果分开报告。','',
          '## 目录','']
    for number,f in enumerate(CHAPTERS,1):
        title=read(f).splitlines()[0].lstrip('# ')
        text.append(f'{number}. [{title}](#part-{number:02d})')
    for number,f in enumerate(CHAPTERS,1):
        root=posixpath.dirname(f)
        def fix(m):
            url=m.group(1)
            if url.startswith(('http:','https:','#','mailto:')):return m[0]
            return ']('+posixpath.normpath(posixpath.join(root,url))+')'
        b=re.sub(r'\]\(([^()\n]+)\)',fix,read(f).strip())
        b=re.sub(r'^(#{1,5}) ',r'#\1 ',b,flags=re.M)
        text.extend(['','---','',f'<a id="part-{number:02d}"></a>','',b])
    (BASE/'FULL_RESEARCH_REPORT.md').write_text('\n'.join(text)+'\n',encoding='utf8')


if __name__=='__main__':
    cat()
    merge()
