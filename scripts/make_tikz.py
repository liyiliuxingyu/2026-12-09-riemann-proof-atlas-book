#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Translate the atlas Manim/SVG scenes into TikZ pictures.

The original docs/manim/*.webp are produced by manim/render_figures.py:
each scene builds a Canvas of SVG primitives (rect/line/polyline/path/circle)
plus KaTeX labels (tex/text) at pixel coordinates on a 1056x500 stage.
We re-run the same scene functions with a Canvas subclass that emits TikZ,
so the TikZ figures inherit the original geometry exactly.
"""
import sys, types, re, os, math
from pathlib import Path

# --- stub playwright so render_figures can be imported without a browser ----
fake = types.ModuleType("playwright")
sync = types.ModuleType("playwright.sync_api")
sync.sync_playwright = lambda *a, **k: None
sys.modules["playwright"] = fake
sys.modules["playwright.sync_api"] = sync
RPA_SRC = Path(os.environ.get("RPA_SRC", str(Path(__file__).resolve().parent.parent / "upstream" / "riemann-proof-atlas")))
sys.path.insert(0, str(RPA_SRC / "manim"))
import render_figures as rf

SYS_HOME = Path(__file__).resolve().parent.parent
OUT = SYS_HOME / "book" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1056.0, 500.0
FIGW_CM = 13.2
CM = FIGW_CM / W                 # cm per canvas pixel
PT = CM * 28.4527559055          # pt per canvas pixel
H_CM = H * CM

COLORS = {
    "#111e38": "rpaBG",
    "#1e3259": "rpaGrid",
    "#17284a": "rpaPanel",
    "#526995": "rpaEdge",
    "#eaf1ff": "rpaWhite",
    "#b9c9ea": "rpaSub",
    "#84a7ff": "rpaBlue",
    "#ffd49d": "rpaGold",
    "#78e0c3": "rpaMint",
    "#f7aebb": "rpaPink",
    "#c7b8ff": "rpaViolet",
    "#28406e": "rpaHdrRule",
    "#172a4f": "rpaStageIn",
}
MARKER_COLOR = {
    "arr-blue": "rpaBlue", "arr-gold": "rpaGold", "arr-mint": "rpaMint",
    "arr-pink": "rpaPink", "arr-edge": "rpaEdge",
}

def cname(hexcol):
    if hexcol in COLORS:
        return COLORS[hexcol]
    raise KeyError("unknown color " + str(hexcol))

def X(x):
    return x * CM

def Y(y):
    return (H - y) * CM

def fmtnum(v):
    s = "%.4f" % v
    s = s.rstrip("0").rstrip(".")
    return s if s else "0"

def ptstr(px):
    return "%.3fpt" % (px * PT)

def dashopt(dash):
    vals = [float(v) for v in dash.split()]
    if len(vals) == 2:
        return "dash pattern=on %s off %s" % (ptstr(vals[0]), ptstr(vals[1]))
    if len(vals) == 4:
        return "dash pattern=on %s off %s on %s off %s" % tuple(ptstr(v) for v in vals)
    raise ValueError("bad dash " + dash)

TEXT_ESC = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
    "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

def esc_text(s):
    return "".join(TEXT_ESC.get(ch, ch) for ch in s)

def mathfix(t):
    t = re.sub(r"\\gt(?![A-Za-z])", ">", t)
    t = re.sub(r"\\lt(?![A-Za-z])", "<", t)
    t = re.sub(r"\\rm\s+([A-Za-z]+)", r"\\mathrm{\1}", t)
    t = re.sub(r"\{\\rm\s+([A-Za-z]+)\}", r"\\mathrm{\1}", t)
    return t

class TikZCanvas(rf.Canvas):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.ops = []

    def _style(self, *, stroke=None, stroke_width=1.6, fill="none", fill_opacity=1.0, dash="", marker_end=""):
        opts = []
        if stroke and stroke != "none":
            opts.append("draw=" + cname(stroke))
            opts.append("line width=" + ptstr(stroke_width))
        else:
            opts.append("draw=none")
        if fill and fill != "none":
            opts.append("fill=" + cname(fill))
            if fill_opacity < 0.999:
                opts.append("fill opacity=%.3f" % fill_opacity)
        else:
            opts.append("fill=none")
        if dash:
            opts.append(dashopt(dash))
        if marker_end:
            col = MARKER_COLOR[marker_end]
            length = 7.0 * stroke_width * PT
            width = 5.6 * stroke_width * PT
            opts.append("-{Triangle[length=%.2fpt,width=%.2fpt]}" % (length, width))
        return ",".join(opts)

    def rect(self, x, y, w, h, *, fill="none", fill_opacity=1.0, stroke="#526995",
             stroke_width=1.8, rx=10, dash=""):
        st = self._style(stroke=stroke, stroke_width=stroke_width, fill=fill,
                         fill_opacity=fill_opacity, dash=dash)
        if rx:
            st += ",rounded corners=" + fmtnum(rx * CM) + "cm"
        x1, y1 = X(x), Y(y + h)
        x2, y2 = X(x + w), Y(y)
        self.ops.append(r"\draw[%s] (%s,%s) rectangle (%s,%s);" % (st, fmtnum(x1), fmtnum(y1), fmtnum(x2), fmtnum(y2)))

    def line(self, x1, y1, x2, y2, *, stroke="#526995", stroke_width=2.0,
             dash="", marker_end=""):
        st = self._style(stroke=stroke, stroke_width=stroke_width, dash=dash,
                         marker_end=marker_end)
        self.ops.append(r"\draw[%s] (%s,%s) -- (%s,%s);" % (
            st, fmtnum(X(x1)), fmtnum(Y(y1)), fmtnum(X(x2)), fmtnum(Y(y2))))

    def polyline(self, pts, *, stroke="#84a7ff", stroke_width=3.0, fill="none",
                 fill_opacity=0.0, close=False, dash="", marker_end=""):
        st = self._style(stroke=stroke, stroke_width=stroke_width, fill=fill,
                         fill_opacity=fill_opacity, dash=dash, marker_end=marker_end)
        coords = " -- ".join("(%s,%s)" % (fmtnum(X(px)), fmtnum(Y(py))) for px, py in pts)
        if close:
            coords += " -- cycle"
        self.ops.append(r"\draw[%s] %s;" % (st, coords))

    def circle(self, cx, cy, r, *, fill="#ffd49d", fill_opacity=1.0,
               stroke="none", stroke_width=0, dash=""):
        st = self._style(stroke=stroke, stroke_width=stroke_width, fill=fill,
                         fill_opacity=fill_opacity, dash=dash)
        self.ops.append(r"\draw[%s] (%s,%s) circle[radius=%scm];" % (
            st, fmtnum(X(cx)), fmtnum(Y(cy)), fmtnum(r * CM)))

    def path(self, d, *, stroke="#84a7ff", stroke_width=2.2, fill="none",
             fill_opacity=1.0, dash="", marker_end=""):
        # The only path() use in the corpus is a pair of full circles:
        #   M x1,y1 A r,r 0 1 0 x2,y2  A r,r 0 1 0 x1,y1
        m = re.fullmatch(
            r"M\s*([\d.]+),([\d.]+)\s*A\s*([\d.]+),([\d.]+)\s+0\s+1\s+0\s+([\d.]+),([\d.]+)\s*A\s*([\d.]+),([\d.]+)\s+0\s+1\s+0\s+([\d.]+),([\d.]+)",
            d.strip())
        if m:
            x1, y1 = float(m.group(1)), float(m.group(2))
            r = float(m.group(3))
            x2, y2 = float(m.group(5)), float(m.group(6))
            cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            self.circle(cx, cy, r, fill=fill, fill_opacity=fill_opacity,
                        stroke=stroke, stroke_width=stroke_width, dash=dash)
            return
        raise ValueError("unsupported SVG path: " + d)

    # tex/text/axes inherited from rf.Canvas: labels are collected in self.labels,
    # axes() calls self.line/self.tex which are routed to TikZ here.

# gray fraction of ink (0 = black ... 1 = white) for text labels; labels are
# kept a little darker than the corresponding line colour for legibility.
LABEL_GRAY = {
    "rpaWhite": 0.0, "rpaSub": 0.30, "rpaBlue": 0.10, "rpaGold": 0.25,
    "rpaMint": 0.35, "rpaPink": 0.42, "rpaViolet": 0.20, "rpaEdge": 0.30,
    "rpaGrid": 0.55,
}

def label_cmd(item):
    name = cname(item["color"])
    g = LABEL_GRAY.get(name, 0.30)
    pct = int(round((1.0 - g) * 100))
    color = "black" if pct == 100 else "black!%d" % pct
    size_pt = item["size"] * PT
    lead = size_pt * 1.15
    anchor = {"center": "center", "left": "west", "right": "east"}.get(item.get("anchor") or "center")
    at = "(%s,%s)" % (fmtnum(X(item["x"])), fmtnum(Y(item["y"])))
    if item["kind"] == "tex":
        content = "$" + mathfix(item["content"]) + "$"
        font = r"font=\fontsize{%.2f}{%.2f}\selectfont" % (size_pt, lead)
        return r"\node[anchor=%s,text=%s,%s,inner sep=0pt] at %s {%s};" % (
            anchor, color, font, at, content)
    txt = esc_text(item["content"])
    style = r"\ttfamily" if item.get("mono") else r"\sffamily"
    if (item.get("weight") or 0) >= 700:
        style += r"\bfseries"
    font = style + r"\fontsize{%.2f}{%.2f}\selectfont" % (size_pt, lead)
    return r"\node[anchor=%s,text=%s,font={%s},inner sep=0pt] at %s {%s};" % (
        anchor, color, font, at, txt)

# route scene Canvas() construction to the TikZ emitter
rf.Canvas = TikZCanvas

HEADER_BASELINE_PX = 40.4
HEADER_RULE_PX = 55.6

def scene_to_tikz(sid):
    cv = rf.SCENES[sid]()
    lines = [r"\begin{tikzpicture}[x=1cm,y=1cm]"]
    lines.append(r"\clip (0,0) rectangle (%s,%s);" % (fmtnum(FIGW_CM), fmtnum(H_CM)))

    # header formula (left) and tag (right); shrunk to fit by \rpafigheader.
    # Scenes without any header text render no header rule at all.
    if cv.header_tex or cv.tag_tex:
        lines.append(r"\draw[draw=rpaHdrRule,line width=%s] (%s,%s) -- (%s,%s);" % (
            ptstr(1.0), fmtnum(X(48)), fmtnum(Y(HEADER_RULE_PX)), fmtnum(X(1008)), fmtnum(Y(HEADER_RULE_PX))))
        if cv.header_tex:
            lines.append(r"\node[anchor=base west,inner sep=0pt] at (%s,%s) {\rpafigheader{%s}{%s}};" % (
                fmtnum(X(48)), fmtnum(Y(HEADER_BASELINE_PX)), mathfix(cv.header_tex), mathfix(cv.tag_tex or "")))
    lines.extend(cv.ops)
    for item in cv.labels:
        lines.append(label_cmd(item))
    lines.append(r"\end{tikzpicture}")
    return "\n".join(lines)


def main():
    ids = sorted(rf.SCENES)
    only = sys.argv[1:]
    if only:
        ids = [i for i in ids if i in only]
    n = 0
    for sid in ids:
        tex = scene_to_tikz(sid)
        (OUT / (sid + ".tex")).write_text(tex + "\n")
        n += 1
    print("wrote", n, "tikz figures to", OUT)

if __name__ == "__main__":
    main()
