# 黎曼猜想证明知识树 · 离线 PDF 工程

[「黎曼证明图谱」](https://goldengrape.github.io/riemann-proof-atlas/) 的离线 PDF 版本工程：把站点 86 个双语学习节点整理成一本中文书，86 幅图解全部用 TikZ 黑白矢量重绘，用 ctexbook 默认版式排版。

- 成品：[book/riemann-proof-atlas.pdf](book/riemann-proof-atlas.pdf)（A4，259 页，约 1.6 MB）
- 版式：ctexbook 默认格式，A4，正文 10pt，页边距 2.4 cm
- 内容：中文正文，保留英文标题、英文术语与英文文献标题；每课含精确表述、术语、推导、算例、图解、作用、自测、历史、文献、视频、Wolfram 实验与节点关系
- 附录：第 7 章「资料与阅读边界」（含原站资料清单与三处校正）、附录 A 节点依赖总表、附录 B 英文标题索引
- 图解：86 幅全部为 TikZ 黑白矢量图，PDF 中无任何位图

![示例页](docs/previews/sample-page.png)

## 目录结构

- `book/riemann-proof-atlas.tex` — 书稿（由内容数据生成）
- `book/figpreamble.tex` — 图的前导：TikZ 库、黑白灰阶配色、图题栏宏
- `book/figures/*.tex` — 86 幅 TikZ 图
- `book/riemann-proof-atlas.pdf` — 编译成品
- `data/content.json` — 站点内容数据（课程、86 课正文、图注、Wolfram 实验等）
- `data/site.json` — 站点界面文字、五站主线、资料清单
- `data/source.json` — 上游站点与提交信息
- `scripts/build_book.py` — 由数据生成书稿 tex（含图注颜色词转灰阶说法）
- `scripts/make_tikz.py` — 由上游 Manim/SVG 场景代码生成 86 幅 TikZ 图（可选）
- `scripts/dump.cjs`、`scripts/extract_site.cjs` — 从上游仓库提取数据（可选）
- `docs/previews/` — 预览页图片

## 构建

依赖：XeLaTeX（TeX Live 2023 或更新）、Python 3；字体 Noto Serif CJK SC、DejaVu Sans、Fandol、Latin Modern（TeX Live 自带）。

```sh
make            # 生成并编译 book/riemann-proof-atlas.pdf（3 遍 XeLaTeX，生成目录与交叉引用）
```

也可以手动编译：

```sh
cd book
xelatex -interaction=nonstopmode riemann-proof-atlas.tex
xelatex -interaction=nonstopmode riemann-proof-atlas.tex
xelatex -interaction=nonstopmode riemann-proof-atlas.tex
```

只重新生成书稿 tex（不编译）：

```sh
python3 scripts/build_book.py
```

### 可选：从上游站点重新生成图与数据

上游仓库需另克隆到 `upstream/riemann-proof-atlas`（或设置环境变量 `RPA_SRC`）：

```sh
git clone https://github.com/goldengrape/riemann-proof-atlas.git upstream/riemann-proof-atlas
python3 scripts/build_book.py
RPA_SRC=upstream/riemann-proof-atlas python3 scripts/make_tikz.py
node scripts/dump.cjs
node scripts/extract_site.cjs
```

`make_tikz.py` 会读取上游 `manim/render_figures.py` 里的场景绘制指令，把 SVG 图元与公式标签机械翻译成 TikZ，因此图的构图、坐标与配色逻辑与站点原图一致，只是输出为白底黑白灰阶。

## 数据与出处

- 站点：<https://goldengrape.github.io/riemann-proof-atlas/>
- 源码：<https://github.com/goldengrape/riemann-proof-atlas>（本工程依据提交 `385b467`，2026-12-08）
- 站点资料核对日期：2026-12-07
- 本工程仅做离线排版与 TikZ 黑白重绘，正文内容取自站点，未改动数学内容；图片版权归原站及原作者。

## 构建环境

- TeX Live 2023（Debian），XeLaTeX，ctexbook
- 中文字体 Noto Serif CJK SC（正文）、DejaVu Sans（图内文字）、Fandol（图题栏备用/等宽）
- 公式字体为 Latin Modern / Computer Modern

[![](https://img.shields.io/badge/powered_by-dsh-4D6BFE?style=flat-square&logo=deepseek&logoColor=white)](https://github.com/deepseek-ai/deepseek-harness)
