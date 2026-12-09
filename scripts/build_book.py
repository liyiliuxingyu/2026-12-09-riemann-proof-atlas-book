#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a ctexbook PDF from the Riemann Proof Atlas content."""
import json, re, subprocess, sys, os, shutil
from pathlib import Path
from collections import OrderedDict, defaultdict

BASE = Path(__file__).resolve().parent.parent
REPO = Path(os.environ.get('RPA_SRC', str(BASE / 'upstream' / 'riemann-proof-atlas')))
BOOK = BASE / 'book'
BOOK.mkdir(exist_ok=True)
(BOOK / 'figures').mkdir(exist_ok=True)
TEX = BOOK / 'riemann-proof-atlas.tex'
JOB = 'riemann-proof-atlas'

content = json.loads((BASE / 'data' / 'content.json').read_text())
site = json.loads((BASE / 'data' / 'site.json').read_text())
ui, group, routes, sources, editorial = site['ui'], site['group'], site['routes'], site['sources'], site['editorial']
course, mathmap, captions = content['course'], content['math'], content['captions']
lessons, labs = content['lessons'], content['labs']

def zh(key, default=''):
    v = ui.get(key)
    if v is None:
        return default
    return v[0] if isinstance(v, list) else v

PHASES = ['F', 'B1', 'B2', 'D', 'S']
PHASE_DEPTH = {'F': zh('depthF'), 'B1': zh('depthB1'), 'B2': zh('depthB2'),
               'D': zh('depthD'), 'S': zh('depthS')}
PHASE_INTRO = {
 'F': '从大一数学的常用工具开始：级数、积分、算术基本定理、内积与几何级数，为后面的分析、代数与算术桥梁打底。',
 'B1': '分析与代数的桥梁：复分析、Dirichlet 级数、函数方程、无零点区域、Galois 理论与格论等，把大一的工具接到数论问题上。',
 'B2': '算术与自守的接口：Galois 表示、CM 椭圆曲线、形式群、Hecke 理论与 theta 提升等，承担证明中关键的局部—整体转换。',
 'D': '研究级节点：把前述接口组装成证明所需的估计、下界与结构定理。',
 'S': '证明主线：A、B、C 与 Hadamard 三线汇入同一主项消去、平方根界，最后抵达黎曼猜想。',
}

nodes = []
for row in course:
    nodes.append({
        'id': row[0], 'phase': row[1], 'zh': row[2], 'en': row[3],
        'need': list(row[4]), 'stmt': row[5], 'en_stmt': row[6],
        'motif': row[7] if len(row) > 7 else '',
        'tier': row[8] if len(row) > 8 else '',
    })
byid = {n['id']: n for n in nodes}
dependents = defaultdict(list)
for n in nodes:
    for p in n['need']:
        dependents[p].append(n['id'])
ORDER = {PHASES.index(p): i for i, p in enumerate([])}  # unused placeholder

# ----------------------------------------------------------------------------
# text escaping and math conversion
# ----------------------------------------------------------------------------
ESC = {
    '\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$',
    '#': r'\#', '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}',
    '^': r'\textasciicircum{}',
}
UNI = {
    '\u211a': r'\ensuremath{\mathbb{Q}}',   # ℚ
    '\u2080': r'\ensuremath{_0}',           # ₀
    '\u2081': r'\ensuremath{_1}',           # ₁
}

def prose(s):
    s = s.replace('\r', ' ').replace('\n', ' ')
    s = re.sub(r'[ \t]{2,}', ' ', s)
    s = s.replace('\u2019', "'")
    out = ''.join(ESC.get(c, c) for c in s)
    for k, v in UNI.items():
        out = out.replace(k, v)
    return out

def mathfix(t):
    t = re.sub(r'\\gt(?![A-Za-z])', '>', t)
    t = re.sub(r'\\lt(?![A-Za-z])', '<', t)
    t = re.sub(r'\\rm\s+([A-Za-z]+)', r'\\mathrm{\1}', t)
    t = re.sub(r'\{\\rm\s+([A-Za-z]+)\}', r'\\mathrm{\1}', t)
    return t

def fmt(s):
    parts = re.split(r'(\u27e6.*?\u27e7|\u27ea.*?\u27eb)', s, flags=re.S)
    out = []
    for p in parts:
        if not p:
            continue
        if p[0] == '\u27e6' and p[-1] == '\u27e7':
            out.append('$' + mathfix(p[1:-1]) + '$')
        elif p[0] == '\u27ea' and p[-1] == '\u27eb':
            out.append(r'\bookdisplay{' + mathfix(p[1:-1]) + '}')
        else:
            out.append(prose(p))
    return ''.join(out)

def pair(entry, idx=0):
    if entry is None:
        return ''
    if isinstance(entry, list) and entry and isinstance(entry[0], list):
        entry = entry[idx]
    if isinstance(entry, list):
        return entry[idx] if idx < len(entry) else entry[0]
    return entry

def color_bw(s):
    """Rewrite figure colour words for the black-and-white palette."""
    s = s.replace('青绿', '中灰').replace('蓝绿', '灰色')
    s = s.replace('蓝色', '深色').replace('蓝', '深色')
    s = s.replace('金色', '深灰色').replace('金', '深灰')
    s = s.replace('绿色', '中灰色').replace('绿', '中灰')
    s = s.replace('青色', '中灰色').replace('青', '中灰')
    s = s.replace('粉色', '浅灰色').replace('粉', '浅灰')
    s = s.replace('紫色', '深灰色').replace('紫', '深灰')
    s = s.replace('黄', '灰')
    return s

def T(entry):
    """Chinese text of a bilingual pair or plain string."""
    return fmt(pair(entry, 0))

def Tfig(entry):
    """Figure caption/reading text, with colours mapped to the B&W palette."""
    return fmt(color_bw(pair(entry, 0)))

# ----------------------------------------------------------------------------
# LaTeX helpers
# ----------------------------------------------------------------------------
def label(nid):
    return 'sec:' + nid

def refp(nid):
    return r'\ref{' + label(nid) + '}'

def ref_with_name(nid):
    n = byid[nid]
    return r'\ref{%s}~\hyperlink{%s}{%s}' % (label(nid), label(nid), prose(n['zh']))

def para(label_text, body=''):
    return r'\paragraph*{%s}%s' % (label_text, (' ' + body) if body else '')

def enum(items, style='leftmargin=2em,itemsep=2pt,topsep=2pt,parsep=0pt'):
    if not items:
        return ''
    body = '\n'.join(r'\item ' + it for it in items)
    return '\\begin{enumerate}[%s]\n%s\n\\end{enumerate}' % (style, body)

def itemz(items, style='leftmargin=1.5em,itemsep=1pt,topsep=2pt,parsep=0pt'):
    if not items:
        return ''
    body = '\n'.join(r'\item ' + it for it in items)
    return '\\begin{itemize}[%s]\n%s\n\\end{itemize}' % (style, body)

def descr(items, style='style=nextline,leftmargin=0pt,itemsep=1pt,topsep=2pt,parsep=0pt'):
    if not items:
        return ''
    body = '\n'.join(r'\item[{%s}] %s' % (a, b) for a, b in items)
    return '\\begin{description}[%s]\n%s\n\\end{description}' % (style, body)

def listing(code):
    return '\\begin{lstlisting}\n%s\n\\end{lstlisting}' % code

def figure(nid):
    n = byid[nid]
    cap = Tfig(captions.get(nid, ['']))
    fig_tex = 'figures/%s.tex' % nid
    return ('\\begin{center}\n'
            '\\input{%s}\\par\\smallskip\n'
            '\\captionof{figure}{%s}\n'
            '\\end{center}') % (fig_tex, cap)

# ----------------------------------------------------------------------------
# lesson renderer
# ----------------------------------------------------------------------------
def lesson_tex(n):
    nid = n['id']
    L = lessons[nid]
    lab = labs.get(nid)
    o = []
    o.append(r'\section{%s}' % prose(n['zh']))
    o.append(r'\label{%s}' % label(nid))
    o.append(r'{\noindent\small\itshape %s\par}' % prose(n['en']))
    o.append('')
    # statement
    stmt = T(n['stmt'])
    o.append(para(zh('statementJump') or '精确表述'))
    o.append(stmt)
    o.append(r'\bookdisplay{%s}' % mathfix(mathmap[nid]))
    # lead
    o.append(T(L['lead']))
    # terms
    terms = []
    for term in L.get('terms', []):
        name = pair(term[0], 0)
        en = pair(term[0], 1)
        d = T(term[1])
        label_txt = fmt(name)
        if en:
            label_txt += r'（{\itshape %s}）' % fmt(en)
        terms.append((label_txt, d))
    if terms:
        o.append(para(zh('terms') or '核心术语与符号'))
        o.append(descr(terms))
    # steps
    steps = [T(s) for s in L.get('steps', [])]
    if steps:
        o.append(para(zh('proofJump') or '逐步推导'))
        o.append(enum(steps))
    # example
    ex = [T(s) for s in L.get('example', [])]
    if ex:
        o.append(para(zh('exampleJump') or '算例'))
        o.append(enum(ex))
    # figure
    if captions.get(nid) or (REPO / 'docs' / 'manim' / (nid + '.webp')).exists():
        o.append(para(zh('graphJump') or '图解'))
        o.append(figure(nid))
        figread = Tfig(L.get('figure'))
        if figread:
            o.append(para(zh('figread') or '图解说明'))
            o.append(figread)
    # why
    why = T(L.get('why'))
    if why:
        o.append(para(zh('payoff') or '它在证明里的作用'))
        o.append(why)
    # check
    check = L.get('check')
    if check:
        o.append(para(zh('checkHead') or '自测'))
        o.append(Tfig(check['q']))
        o.append(para('答案'))
        o.append(Tfig(check['a']))
    # history
    hist = L.get('history')
    if hist:
        o.append(para(zh('historyHead') or '历史与人物'))
        rows = []
        if hist.get('who') is not None:
            rows.append((zh('historyWho') or '提出者', T(hist['who'])))
        if hist.get('when') is not None:
            rows.append((zh('historyWhen') or '年代', T(hist['when'])))
        o.append(descr(rows, style='leftmargin=2.5em,itemsep=1pt,topsep=2pt,parsep=0pt'))
        if hist.get('context') is not None:
            o.append(T(hist['context']))
    # refs
    refs = L.get('refs') or []
    if refs:
        o.append(para(zh('moreReading') or '文献'))
        items = []
        for r in refs:
            items.append('%s（\\href{%s}{原文}）' % (T(r['title']), r['url']))
        o.append(itemz(items))
    # videos
    vids = L.get('videos') or []
    if vids:
        kindmap = {'direct': zh('videoDirect'), 'background': zh('videoBackground'),
                   'overview': zh('videoOverview')}
        o.append(para(zh('videoReferences') or '视频参考'))
        items = []
        for v in vids:
            k = kindmap.get(v.get('kind', ''), '')
            kv = ('〔%s〕' % k) if k else ''
            items.append('%s%s，%s（\\href{%s}{视频}）' % (kv, prose(v['title']), prose(v.get('channel', '')), v['url']))
        o.append(itemz(items))
    # lab
    if lab:
        o.append(para(zh('labLabel') or 'Wolfram 实验'))
        o.append(T(lab['goal']))
        o.append(listing(lab['code'].strip('\n')))
        o.append(para(zh('labOutput') or '预期输出'))
        o.append(T(lab['expected']))
        o.append(para(zh('labTask') or '动手改一处'))
        o.append(T(lab['task']))
        o.append(para(zh('labAnswer') or '参考解答'))
        o.append(T(lab['solution']))
        if lab.get('solutionCode'):
            o.append(listing(lab['solutionCode'].strip('\n')))
    # relations
    o.append(para('节点关系'))
    if n['need']:
        pre = '；'.join(ref_with_name(p) for p in n['need'] if p in byid)
        o.append('前置节点：%s。' % pre)
    else:
        o.append(zh('first') or '此节点从大一常用知识起步，无需先读本站其他课程。')
    deps = [d for d in dependents.get(nid, []) if d in byid]
    if deps:
        o.append('后续节点：%s。' % '；'.join(ref_with_name(d) for d in deps))
    return '\n'.join(x for x in o if x != '')

# ----------------------------------------------------------------------------
# front matter + chapters
# ----------------------------------------------------------------------------
def git_info():
    try:
        info = json.loads((BASE / 'data' / 'source.json').read_text())
    except Exception:
        info = {}
    return info.get('commit', 'unknown'), info.get('commit_date', 'unknown')

COMMIT, COMMIT_DATE = git_info()

def preamble():
    return '\n'.join([
        r'% !TEX program = xelatex',
        r'% 黎曼证明图谱 · 离线 PDF 版',
        r'\documentclass[UTF8,fontset=none]{ctexbook}',
        r'\usepackage[a4paper,margin=2.4cm,headheight=15pt,footskip=1.2cm]{geometry}',
        r'\usepackage{fontspec}',
        r'\setmainfont{Noto Serif}[BoldFont={Noto Serif Bold},ItalicFont={Noto Serif Italic},BoldItalicFont={Noto Serif Bold Italic}]',
        r'\setCJKmainfont[AutoFakeBold=3]{Noto Serif CJK SC}',
        r'\setCJKsansfont[Path=/usr/share/texlive/texmf-dist/fonts/opentype/public/fandol/,AutoFakeBold=3]{FandolHei-Regular.otf}',
        r'\setCJKmonofont[Path=/usr/share/texlive/texmf-dist/fonts/opentype/public/fandol/]{FandolSong-Regular.otf}',
        r'\setmonofont{lmmono10-regular.otf}[Path=/usr/share/texmf/fonts/opentype/public/lm/]',
        r'\usepackage{amsmath,amssymb,mathtools}',
        r'\usepackage{booktabs}',
        r'\usepackage{longtable}',
        r'\usepackage{graphicx}',
        r'\usepackage{adjustbox}',
        r'\usepackage{caption}',
        r'\captionsetup{font=small,labelsep=quad,skip=4pt,hypcap=false}',
        r'\usepackage{enumitem}',
        r'\usepackage{listings}',
        r'\lstset{basicstyle=\ttfamily\small,breaklines=true,columns=fullflexible,',
        r'  keepspaces=true,showstringspaces=false,aboveskip=4pt,belowskip=6pt,',
        r'  xleftmargin=1em,xrightmargin=0em,frame=none}',
        r'\usepackage{emptypage}',
        r'\usepackage{tocloft}',
        r'\setlength{\cftbeforepartskip}{8pt}',
        r'\setlength{\cftbeforechapskip}{6pt}',
        r'\setlength{\cftbeforesecskip}{0pt}',
        r'\input{figpreamble.tex}',
        r'\usepackage{xurl}',
        r'\usepackage[unicode,hidelinks,bookmarksnumbered,bookmarksopen]{hyperref}',
        r'\hypersetup{pdftitle={黎曼猜想证明知识树：从大一数学到黎曼猜想的证明},',
        r'  pdfauthor={黎曼证明图谱 · Riemann Proof Atlas},',
        r'  pdfsubject={黎曼猜想证明的学习图谱（离线 PDF 版）},',
        r'  pdfkeywords={黎曼猜想, Riemann hypothesis, Lean, 数学学习图谱}}',
        r'\newcommand{\bookdisplay}[1]{\par\addvspace{2pt}\begin{center}',
        r'  \adjustbox{max width=0.95\linewidth}{$\displaystyle #1$}\end{center}\par\addvspace{1pt}}',
        r'\setlength{\emergencystretch}{3em}',
        r'\sloppy',
        r'\begin{document}',
        r'\frontmatter',
    ])

def title_page():
    return '\n'.join([
        r'\title{黎曼猜想证明知识树\\[0.6em]\Large 从大一数学到黎曼猜想的证明}',
        r'\author{黎曼证明图谱 · Riemann Proof Atlas}',
        r'\date{2026 年 12 月}',
        r'\maketitle',
    ])

def colophon():
    return '\n'.join([
        r'\thispagestyle{empty}',
        r'\vspace*{\fill}',
        r'{\small',
        r'\textbf{黎曼猜想证明知识树：从大一数学到黎曼猜想的证明}\par',
        r'\medskip',
        r'离线 PDF 版，生成于 \today。\par',
        r'\medskip',
        r'内容来源：\url{https://goldengrape.github.io/riemann-proof-atlas/}\par',
        r'源码仓库：\url{https://github.com/goldengrape/riemann-proof-atlas}\par',
        r'构建提交：\texttt{%s}（%s）\par' % (COMMIT, COMMIT_DATE),
        r'资料核对日期：2026-12-07\par',
        r'\medskip',
        r'排版：ctexbook + XeLaTeX，A4 纸，正文 10pt，页边距 2.4 cm；图解以 TikZ 矢量重绘。\par',
        r'正文取站点中文文本，保留英文标题、英文术语与英文文献标题；86 幅图解以 TikZ 重绘为黑白矢量图，插入对应节点（原站图为 Manim 图集）。\par',
        r'数学内容与图片版权归原站及原作者；本册仅为离线阅读排版，未改动正文。\par',
        r'}',
        r'\vspace*{\fill}',
        r'\clearpage',
    ])

def preface():
    status = zh('statusText')
    return '\n'.join([
        r'\chapter*{前言}',
        r'\addcontentsline{toc}{chapter}{前言}',
        r'本册是「黎曼证明图谱」的离线 PDF 版。原站以双语网页给出 86 个学习节点，从几何级数、模算术与内积出发，沿五阶学习曲线一路走到黎曼猜想的证明架构。本册把站点正文整理成书：正文取中文文本，保留英文标题、英文术语与英文文献标题，并把 86 幅图解以 TikZ 重绘为黑白矢量图，插在对应节点中（原站图为 Manim 图集）。',
        '',
        r'原站逐节点区分两类内容：已通过形式核验的 Lean 结论，以及面向读者的导读说明。' + prose(status) + r' 研究级节点（D、S 两阶）讲清定理在整条证明里的作用、关键输入与文献出处，不冒充完整的人类可读证明；Wolfram 实验是演示与练习，不是证明。',
        '',
        r'每节的结构相同：精确表述（附展示式）、核心术语、逐步推导、算例、图解、该定理在证明里解决什么问题、自测、历史与人物、文献、视频参考、Wolfram 实验，最后列出前置与后续节点。节号、页码与文中的交叉引用都可以在 PDF 中直接跳转。',
        '',
        r'\textbf{来源与版本}：站点 \url{https://goldengrape.github.io/riemann-proof-atlas/}，源码仓库 \texttt{goldengrape/riemann-proof-atlas}，本册依据提交 \texttt{%s}（%s）构建，站点资料核对日期为 2026-12-07。' % (COMMIT, COMMIT_DATE),
        '',
        r'\textbf{排版}：ctexbook 默认版式，A4 纸，正文 10pt，页边距 2.4 cm；XeLaTeX 编译，中文使用 Noto Serif CJK SC，西文使用 Noto Serif，代码使用 Latin Modern Mono，图解用 TikZ 黑白矢量重绘。',
        '',
        r'\vspace{1em}',
        r'\begin{flushright}\small 黎曼证明图谱 · 离线版\end{flushright}',
    ])

def toc():
    return r'\tableofcontents'

def guide_chapter():
    o = []
    o.append(r'\part{导读}')
    o.append(r'\chapter{黎曼证明图谱}')
    o.append(r'\noindent{\large\bfseries %s}\par\medskip' % prose(zh('title').replace('<br>', ' ')))
    o.append(T(ui['lead']))
    o.append(r'\section{这本图谱讲什么}')
    o.append(T(ui['heroNote']))
    o.append(r'\section{已独立核验的 Lean 证明}')
    o.append(prose(zh('statusText')))
    o.append('')
    o.append(r'相关声明：\href{https://www.claymath.org/news/millennium-prize-problems-update/}{%s}。' % prose(zh('statusLink')))
    o.append(r'\section{五站主线}')
    o.append(T(ui['routeNote']))
    items = []
    for num, nid, t, note in routes:
        if nid not in byid:
            continue
        items.append('%s\\quad %s（%s）\\quad 见 \\S%s' % (num, prose(t[0]), prose(note[0]), refp(nid)))
    o.append(enum(items, style='leftmargin=3.2em,itemsep=3pt,topsep=3pt,parsep=0pt'))
    o.append(r'\section{五阶学习曲线}')
    o.append(T(ui['treeNote']))
    o.append('')
    rows = []
    counts = {p: sum(1 for n in nodes if n['phase'] == p) for p in PHASES}
    table = [r'\begin{center}\small',
             r'\begin{tabular}{@{}llr l@{}}',
             r'\toprule',
             r'阶段 & 名称 & 节点数 & 定位 \\',
             r'\midrule']
    for p in PHASES:
        table.append('%s & %s & %d & %s \\\\' % (p, prose(group[p][0]), counts[p], prose(PHASE_DEPTH[p])))
    table += [r'\bottomrule', r'\end{tabular}', r'\end{center}']
    o.append('\n'.join(table))
    o.append('前四阶是学习阶梯，S 层是证明主线；全部节点合计 %d 个。' % len(nodes))
    o.append(prose(zh('deepNote')))
    o.append(r'\section{如何阅读一个节点}')
    o.append(r'每个节点先给\textbf{精确表述}与对应的展示式，然后是\textbf{核心术语}与符号约定、\textbf{逐步推导}（或研究级节点的证明导读）、\textbf{算例}、\textbf{图解}，再说明它在整条证明里解决什么问题，附\textbf{自测}、\textbf{历史与人物}、\textbf{文献}、\textbf{视频参考}与\textbf{Wolfram 实验}。节末的节点关系给出前置与后续节点，可以直接顺着链接读下去。')
    o.append(r'术语行的中文之后附英文原名，便于对照原站；研究级节点提到的定理与估计以所附文献为准。')
    return '\n'.join(o)

def course_chapters():
    o = [r'\part{课程}']
    for idx, p in enumerate(PHASES, start=1):
        num = len(nodes_in := [n for n in nodes if n['phase'] == p])
        o.append(r'\chapter{%s}' % prose(group[p][0]))
        o.append(r'\label{ch:%s}' % p)
        o.append(r'\noindent\textbf{本阶 %d 个节点，%s。}\par' % (num, prose(PHASE_DEPTH[p])))
        o.append(prose(PHASE_INTRO[p]))
        if p in ('D', 'S'):
            o.append(prose(zh('deepNote')))
        o.append('')
        for n in nodes_in:
            o.append(lesson_tex(n))
            o.append('')
    return '\n'.join(o)

def sources_chapter():
    o = [r'\part{资料与附录}', r'\chapter{资料与阅读边界}']
    o.append(r'\section{范围说明}')
    o.append(prose(zh('scope')))
    o.append(r'\section{原始资料与链接}')
    o.append(r'下列资料是原站引用的主要来源；各节点正文中的文献条目给出与该节点最相关的页码。')
    rows = []
    for key, val in sources.items():
        url = val[0]
        title = pair(val[1], 0)
        desc = pair(val[2], 0)
        rows.append((prose(title), prose(desc) + r'\par\smallskip{\footnotesize\url{%s}}' % url))
    o.append(descr(rows, style='style=nextline,leftmargin=0pt,itemsep=6pt,topsep=2pt,parsep=0pt'))
    o.append(r'\section{%s}' % prose(zh('edTitle')))
    o.append(enum([prose(pair(e, 0)) for e in editorial]))
    o.append(r'\section{核验与日期}')
    o.append(r'\noindent\textbf{%s}\par' % prose(zh('statusHead')))
    o.append(prose(zh('statusText')))
    o.append('')
    o.append(prose(zh('footer')) + '。')
    o.append(r'本站的 Lean 部分另见 \href{https://github.com/lsernau/grh-lean/blob/main/grh/GUIDE.md}{Sernau 等的源码地图} 与 \href{https://mrubinst.github.io/grh-lean-compact-check/}{Rubinstein 的独立核验}。')
    return '\n'.join(o)

def appendix_deps():
    o = [r'\appendix', r'\chapter{节点依赖总表}']
    o.append(r'本表按五阶学习顺序列出每个节点的前置与后续节点；编号与正文节号一致，可用 PDF 链接跳转。')
    for p in PHASES:
        o.append(r'\section{%s}' % prose(group[p][0]))
        items = []
        for n in [x for x in nodes if x['phase'] == p]:
            parts = [r'\textbf{%s}（\S%s）' % (prose(n['zh']), refp(n['id']))]
            if n['need']:
                parts.append('前置：' + '、'.join('§' + refp(x) for x in n['need'] if x in byid))
            else:
                parts.append('无前置')
            deps = [d for d in dependents.get(n['id'], []) if d in byid]
            if deps:
                parts.append('后续：' + '、'.join('§' + refp(x) for x in deps))
            items.append('；'.join(parts) + r'\par')
        if p != PHASES[-1]:
            o.append(itemz(items, style='leftmargin=0pt,label={},itemsep=3pt,topsep=2pt,parsep=0pt'))
        else:
            o.append(itemz(items, style='leftmargin=0pt,label={},itemsep=3pt,topsep=2pt,parsep=0pt'))
    return '\n'.join(o)

def appendix_index():
    o = [r'\chapter{英文标题索引}']
    o.append(r'按英文标题的字母序排列，括号内为正文节号；原站的双语标题可与本索引对照。')
    entries = sorted(nodes, key=lambda n: n['en'].lower())
    lines = [r'\begin{longtable}{@{}p{0.80\linewidth}p{0.15\linewidth}@{}}', r'\toprule',
             r'英文标题 & 节 \\', r'\midrule', r'\endfirsthead',
             r'\toprule', r'英文标题 & 节 \\', r'\midrule', r'\endhead',
             r'\bottomrule', r'\endlastfoot']
    for n in entries:
        lines.append('%s & %s \\\\' % (prose(n['en']), refp(n['id'])))
    lines.append(r'\end{longtable}')
    o.append('\n'.join(lines))
    return '\n'.join(o)

def build():
    parts = [preamble(), title_page(), colophon(), toc(), preface(), r'\mainmatter',
             guide_chapter(), course_chapters(), sources_chapter(), appendix_deps(), appendix_index(),
             r'\end{document}', '']
    TEX.write_text('\n\n'.join(parts))
    print('wrote', TEX, TEX.stat().st_size, 'bytes')

if __name__ == '__main__':
    build()
