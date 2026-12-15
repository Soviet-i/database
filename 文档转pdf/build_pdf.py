# -*- coding: utf-8 -*-
"""把《需求规格说明书》和《设计说明书》转成 PDF。

流程：Markdown →（pandoc）→ LaTeX →（xelatex -no-pdf → xdvipdfmx）→ PDF。
正文与附录按 markdown 的原顺序拼成一份，附录排在正文末尾、各自另起一页。

用法：
    python build_pdf.py              # 两份都转
    python build_pdf.py req design   # 只转其中一份
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # 文档转pdf/
ROOT = HERE.parent                              # 仓库根目录

# 图片宽度：markdown 里的 `|740` 按这个基准宽度换算成正文宽度的百分比
WIDTH_REF = 900

# A4 减去左右页边距后的版心宽度（pt），用于扣掉表格列间距
TEXT_WIDTH_PT = (21.0 - 2.3 - 2.1) / 2.54 * 72

DOCS = {
    "req": {
        "main": ROOT / "需求规格说明书.md",
        "appendix": ROOT / "需求规格说明书-附录",
        "out": HERE / "需求规格说明书.pdf",
        "subtitle": "数据库系统原理课程设计",
    },
    "design": {
        "main": ROOT / "设计说明书.md",
        "appendix": ROOT / "设计说明书-附录",
        "out": HERE / "设计说明书.pdf",
        "subtitle": "数据库系统原理课程设计",
    },
}

# ---------------------------------------------------------------- 预处理


def split_front_matter(text: str) -> tuple[dict, str]:
    """拆出 YAML front matter。"""
    m = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, text[m.end():]


def take_cover_block(body: str) -> tuple[dict, str]:
    """从正文开头取出标题 / 项目组 / 成员表，并把这段从正文里删掉。"""
    lines = body.splitlines()
    i = 0
    title = ""
    group = ""
    members: list[tuple[str, str]] = []

    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("# "):
            title = s[2:].strip()
            i += 1
            continue
        if s.startswith("**项目组"):
            txt = s.strip("*").strip()
            for sep in ("：", ":"):
                if sep in txt:
                    group = txt.split(sep, 1)[1].strip().strip("*").strip()
                    break
            else:
                group = txt.strip("*").strip()
            i += 1
            continue
        if s.startswith("**小组成员"):
            i += 1
            continue
        if s.startswith("|"):
            # 成员表：跳过表头与分隔行，收“姓名 | 学号”
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if cells and not re.fullmatch(r"[\s:\-]+", cells[0]):
                    if len(cells) >= 2 and cells[0] not in ("姓名",):
                        members.append((cells[0], cells[1]))
                i += 1
            continue
        if s == "":
            i += 1
            continue
        break

    return {"title": title, "group": group, "members": members}, "\n".join(lines[i:])


def shift_headings(text: str, delta: int) -> str:
    """整体升降标题级别；delta=-1 时 `##` 变 `#`。"""
    if delta == 0:
        return text
    out = []
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})(\s)", line)
        if m and delta < 0:
            line = line[1:]
        elif m and delta > 0:
            line = "#" + line
        out.append(line)
    return "\n".join(out)


def strip_rules(text: str) -> str:
    """删掉章节之间的 `---` 分隔线（换页已经表达分层，PDF 里留着只是多余的黑线）。"""
    out = []
    for line in text.splitlines():
        if line.strip() == "---":
            continue
        out.append(line)
    text = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text)


def convert_images(text: str, base: Path, img_dir: Path) -> str:
    """`![说明|740](path)` → `![说明](本地副本){width=NN%}`。

    顺带把图片重编码成干净的 RGB PNG：原图是 RGBA 且带 ICC 描述，
    xdvipdfmx 读取时会认错格式；统一放进构建目录也避免路径里有中文。
    base 是相对路径的解析基准（正文是仓库根，附录分册是其所在目录）。
    """
    img_dir.mkdir(parents=True, exist_ok=True)

    def repl(m: re.Match) -> str:
        alt, width, path = m.group(1), m.group(2), m.group(3).strip()
        if width:
            pct = min(100, max(30, round(int(width) / WIDTH_REF * 100)))
        else:
            pct = 100
        src = (base / path).resolve()
        dst = img_dir / (hashlib.md5(str(src).encode("utf-8")).hexdigest()[:12] + ".png")
        if not dst.exists():
            flatten_to_rgb_png(src, dst)
        return "![%s](%s){width=%d%%}" % (alt, dst.as_posix(), pct)

    return re.sub(r"!\[([^\]]*?)(?:\|(\d+))?\]\(([^)]+)\)", repl, text)


def flatten_to_rgb_png(src: Path, dst: Path) -> None:
    """统一转成白底 RGB PNG，去掉 alpha 与色彩描述。"""
    from PIL import Image, ImageFile

    ImageFile.LOAD_TRUNCATED_IMAGES = True
    im = Image.open(src)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    im.save(dst, format="PNG")


def display_width(s: str) -> int:
    """按中文算两格估宽度，用于定表格列宽。"""
    n = 0
    for ch in s:
        n += 2 if ord(ch) > 0x2E80 else 1
    return n


def table_specs(text: str) -> list[tuple[int, str]]:
    """按各列内容长度算出 longtable 的列宽定义，顺序与文档中的表格一致。

    坑在列间距：longtable 每列两侧各有 \\tabcolsep（默认 6pt），
    首末列被 `@{}` 去掉一侧，真正的文字宽度只剩
    \\linewidth - 2*(列数-1)*\\tabcolsep，超出就会顶出版心。
    """
    specs = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if not lines[i].startswith("|"):
            i += 1
            continue
        block = []
        while i < len(lines) and lines[i].startswith("|"):
            block.append(lines[i])
            i += 1
        if len(block) < 2:
            continue
        rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in block]
        ncol = len(rows[0])          # pandoc 按表头列数生成表格
        if ncol == 0:
            continue
        weights = []
        for c in range(ncol):
            w = 6
            for r in rows[1:]:
                cell = (r[c] if c < len(r) else "").replace("`", "")
                if re.fullmatch(r"[\s:\-]*", cell):
                    continue
                w = max(w, min(display_width(cell), 46))
                # 列里最长的那个不可断开的词也要放得下，否则它会被拆得很难看
                for tok in re.split(r"[\s，。、；：（）()\[\]{}]+", cell):
                    if len(tok) > 3:
                        w = max(w, min(len(tok) * 2, 40))
            weights.append(w)
        ssum = sum(weights)
        total = max(0.45, 1.0 - (12.0 * (ncol - 1)) / TEXT_WIDTH_PT) * 0.995
        widths = [w / ssum * total for w in weights]

        # 把过窄的列抬到下限，缺口从宽列里按比例出；下限随列数收窄
        floor = min(0.11, 0.66 / ncol)
        for _ in range(20):
            small = [k for k, w in enumerate(widths) if w < floor - 1e-9]
            if not small:
                break
            deficit = sum(floor - widths[k] for k in small)
            for k in small:
                widths[k] = floor
            big = [k for k, w in enumerate(widths) if w > floor + 1e-9]
            excess = sum(widths[k] - floor for k in big)
            if excess <= 1e-9:
                break
            for k in big:
                widths[k] -= (widths[k] - floor) / excess * deficit
        if "字段类型" in rows[0]:
            # VARCHAR(200)、DATETIME(3) 等类型名需要完整显示。
            type_col = rows[0].index("字段类型")
            notes_col = rows[0].index("备注")
            delta = min(max(0.0, 0.119 - widths[type_col]), max(0.0, widths[notes_col] - floor))
            widths[type_col] += delta
            widths[notes_col] -= delta
        specs.append((ncol, "".join(
            r">{\raggedright\arraybackslash}p{%.3f\linewidth}" % w for w in widths
        )))
    return specs


# ---------------------------------------------------------------- LaTeX

PREAMBLE = r"""
\documentclass[10pt,a4paper]{report}
\usepackage[a4paper,left=2.3cm,right=2.1cm,top=2.3cm,bottom=2.0cm]{geometry}
\usepackage{fontspec}
\usepackage{xeCJK}
\usepackage{graphicx}
\usepackage{longtable}
\usepackage{booktabs}
\usepackage{array}
\usepackage{calc}
\usepackage{xcolor}
\usepackage{etoolbox}
\usepackage{indentfirst}   % 中文排版：标题后的第一段也要首行缩进
\usepackage[hidelinks]{hyperref}

\setmainfont{Times New Roman}
\setsansfont{Arial}
\setCJKmainfont[BoldFont=SimHei]{SimSun}
\setCJKsansfont{SimHei}

% 带圈数字、罗马数字、方块圆点这些符号在西文字体里没有字形，
% 交给中文字体排，否则 PDF 里会变成方框。
\xeCJKDeclareCharClass{CJK}{%
  "2460 -> "24FF, % ①-⑳
  "2160 -> "217F, % Ⅰ-Ⅻ
  "25A0 -> "25FF, % ■●▲
  "2227, "2208, "2605, "2264, "2265, "2260%
}

% ⇒ 与 ✓ 连宋体都没有，单独指一个带全这些字形的字体
\newfontfamily\symfont{Segoe UI Symbol}

\linespread{1.28}
\setlength{\parindent}{2em}
\setlength{\parskip}{0.15em}
\setlength{\LTpre}{0.5em}
\setlength{\LTpost}{0.7em}
\sloppy
\raggedbottom
\pagestyle{plain}

% ---- 标题：全部不编号（编号已经写在标题文字里），黑体，四级字号递减
\makeatletter
\def\@makeschapterhead#1{%
  \vspace*{2pt}%
  {\parindent\z@\raggedright\normalfont\sffamily\bfseries\fontsize{16.5}{22}\selectfont #1\par\nobreak}%
  \vspace{14pt}}
\def\@makechapterhead#1{\@makeschapterhead{#1}}
\renewcommand\section{\@startsection{section}{1}{\z@}%
  {-2.2ex\@plus -1ex \@minus -.2ex}{1.0ex\@plus .2ex}%
  {\normalfont\sffamily\bfseries\fontsize{12}{16}\selectfont}}
\renewcommand\subsection{\@startsection{subsection}{2}{\z@}%
  {-2.0ex\@plus -1ex \@minus -.2ex}{0.8ex\@plus .2ex}%
  {\normalfont\sffamily\bfseries\fontsize{11}{15}\selectfont}}
\renewcommand\subsubsection{\@startsection{subsubsection}{3}{\z@}%
  {-1.9ex\@plus -1ex \@minus -.2ex}{0.7ex\@plus .2ex}%
  {\normalfont\sffamily\bfseries\normalsize}}
\makeatother

% ---- 图说（markdown 的 > 引用）排成浅灰小字块
\renewenvironment{quote}%
  {\begin{list}{}{\leftmargin=1.5em\rightmargin=0.8em\listparindent=0pt\itemindent=0pt}\item\relax\small\color{black!68}}%
  {\end{list}}

\setlength{\emergencystretch}{3em}

% pandoc 列表用到的宏（自己写模板要补上）
\providecommand{\tightlist}{%
  \setlength{\itemsep}{0.35em}\setlength{\parskip}{0pt}}
"""


def build_cover(title: str, subtitle: str, group: str,
                members: list[tuple[str, str]], teacher: str) -> str:
    member_rows = "\n".join(
        "  %s & %s \\\\" % (tex_escape(n), tex_escape(sid)) for n, sid in members
    )
    group_line = ""
    if group:
        group_line = (
            "{\\sffamily\\fontsize{13}{20}\\selectfont 项目组：%s\\par}\n\\vspace{0.9cm}\n"
            % tex_escape(group)
        )
    return (
        "\\begin{titlepage}\n"
        "\\thispagestyle{empty}\n"
        "\\centering\n"
        "\\vspace*{3.0cm}\n\n"
        "{\\sffamily\\bfseries\\fontsize{30}{40}\\selectfont %s\\par}\n\n"
        "\\vspace{1.2cm}\n"
        "{\\sffamily\\fontsize{15}{20}\\selectfont %s\\par}\n\n"
        "\\vspace{1.0cm}\n"
        "{\\color{black!45}\\rule{9cm}{0.6pt}\\par}\n\n"
        "\\vspace{1.8cm}\n"
        "%s"
        "{\\sffamily\\fontsize{13}{20}\\selectfont\n"
        "\\begin{tabular}{r@{\\hspace{1.2em}}l}\n"
        "%s\n"
        "\\end{tabular}\\par}\n\n"
        "\\vfill\n"
        "{\\sffamily\\fontsize{13}{20}\\selectfont 指导教师：%s\\par}\n"
        "\\vspace{2.2cm}\n"
        "\\end{titlepage}\n"
        "\\setcounter{page}{1}\n"
    ) % (tex_escape(title), tex_escape(subtitle), group_line,
         member_rows, tex_escape(teacher))


def tex_escape(s: str) -> str:
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"),
                 ("$", r"\$"), ("#", r"\#"), ("_", r"\_"),
                 ("{", r"\{"), ("}", r"\}")):
        s = s.replace(a, b)
    return s


def pandoc_to_tex(md_path: Path) -> str:
    cmd = [
        "pandoc", str(md_path),
        "-f", "markdown+pipe_tables+implicit_figures",
        "-t", "latex",
        "--top-level-division=chapter",
        "--wrap=preserve",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0:
        sys.stderr.write(res.stderr.decode("utf-8", "replace"))
        raise SystemExit("pandoc 失败")
    return res.stdout.decode("utf-8")


def star_headings(tex: str) -> str:
    """所有标题都不编号：编号已经写在标题文字里了。"""
    for name in ("chapter", "section", "subsection", "subsubsection"):
        tex = re.sub(r"\\%s\{" % name, r"\\%s*{" % name, tex)
        tex = re.sub(r"\\%s\*\{([^{}]*)\}\\label\{[^{}]*\}" % name, r"\\%s*{\1}" % name, tex)
    # 目录/书签用的 hyperlink 包一层也行，这里标题没编号，直接去掉空 label
    tex = re.sub(r"\\label\{[^{}]*\}\s*", "", tex)
    return tex


def constrain_images(tex: str) -> str:
    """所有图片都加高度上限：竖长的流程图按宽度缩放会超出页面。"""
    limit = r"height=0.84\textheight,keepaspectratio"

    def repl(m: re.Match) -> str:
        opts = (m.group(1) or "")[1:-1].strip()
        opts = (opts + "," + limit) if opts else limit
        return "\\includegraphics[%s]" % opts

    return re.sub(r"\\includegraphics(\[[^\]]*\])?", repl, tex)


def rewrite_figures(tex: str) -> str:
    """把 figure + \\caption 换成"居中图片 + 手写图题"，避免出现 Figure 1: 这种英文角标。"""
    pat = re.compile(
        r"\\begin\{figure\}\s*(?:\\centering\s*)?"
        r"\\includegraphics(\[[^\]]*\])?\{([^{}]*)\}\s*"
        r"\\caption\{((?:[^{}]|\\.)*)\}\s*"
        r"\\end\{figure\}",
        re.S,
    )

    def repl(m: re.Match) -> str:
        opts = m.group(1) or ""
        path = m.group(2)
        cap = m.group(3)
        return (
            "\\begin{center}\n"
            "\\includegraphics%s{%s}\\par\\nobreak\\vspace{5pt}\n"
            "{\\sffamily\\small %s}\\par\n"
            "\\end{center}\n" % (opts, path, cap)
        )

    tex = pat.sub(repl, tex)
    # 没被 implicit_figures 收进 figure 的图片，补成居中等宽
    tex = re.sub(
        r"(?<!center\}\n)\\includegraphics(\[[^\]]*\])?\{([^{}]*)\}(?!\\par\\nobreak)",
        lambda m: "\\begin{center}\\includegraphics%s{%s}\\end{center}"
        % (m.group(1) or "", m.group(2)),
        tex,
    )
    # 图与紧跟其后的图说尽量留在同一页
    tex = re.sub(r"\\end\{center\}\s*\n+(\\begin\{quote\})",
                 r"\\end{center}\\nopagebreak[4]\n\n\1", tex)
    return tex


def inner_of(colspec: str) -> str:
    """`{@{}llc@{}}` → `llc`；已经是列定义本身的原样返回。"""
    s = colspec.strip()
    if s.startswith("{@{}") and s.endswith("@{}}"):
        return s[4:-4]
    return s


def fix_longtables(tex: str, specs: list[str]) -> str:
    """给每张 longtable 换成算好的列宽，并按列数调小字号。

    pandoc 生成的表头形如 ``\\begin{longtable}[]{@{}llc@{}}``，
    这里用括号配对定位列定义，不靠正则。
    """
    marker = "\\begin{longtable}[]"
    out = []
    pos = 0
    idx = 0
    while True:
        start = tex.find(marker, pos)
        if start < 0:
            break
        brace = tex.find("{", start + len(marker))
        if brace < 0:
            break
        depth = 0
        end = brace
        for j in range(brace, len(tex)):
            if tex[j] == "{":
                depth += 1
            elif tex[j] == "}":
                depth -= 1
                if depth == 0:
                    end = j
                    break
        old = tex[brace:end + 1]
        want_cols, new = specs[idx] if idx < len(specs) else (0, "")
        idx += 1
        if want_cols == 0 or new.count("p{") != want_cols:
            new = inner_of(old)           # 兜底：用 pandoc 原来的列定义
            ncol = max(1, new.count("p{"))
        else:
            ncol = want_cols
        size = r"\footnotesize" if ncol >= 6 else r"\small"
        out.append(tex[pos:start])
        out.append("\\begingroup" + size + "\n")
        out.append(marker + "{@{}" + inner_of(new) + "@{}}")
        pos = end + 1
    out.append(tex[pos:])
    tex = "".join(out)

    lines = tex.splitlines()
    res = []
    for line in lines:
        if line.startswith("\\begin{longtable}"):
            res.append(line)
            continue
        if line.startswith("\\end{longtable}"):
            res.append(line)
            res.append("\\endgroup")
            continue
        res.append(line)
    return "\n".join(res)


def wrap_symbol_fonts(tex: str) -> str:
    """⇒（逻辑蕴含）和 ✓（对勾）宋体里没有字形，套上符号字体。"""
    for ch in ("⇒", "✓", "⇔", "∅", "≠", "⊕", "↦"):
        tex = tex.replace(ch, "{\\symfont %s}" % ch)
    return tex


def breakable_texttt(tex: str) -> str:
    """让 `\\texttt{timeslot_occupancy}` 这类长标识符可以在 `_`、`,` 等处折行。

    否则列宽不够时它会直接压到右边一列上，两列文字叠印，读起来像乱码。
    """
    out = []
    pos = 0
    tag = "\\texttt{"
    while True:
        i = tex.find(tag, pos)
        if i < 0:
            break
        depth = 0
        end = i + len(tag) - 1
        for j in range(i + len(tag) - 1, len(tex)):
            if tex[j] == "{":
                depth += 1
            elif tex[j] == "}":
                depth -= 1
                if depth == 0:
                    end = j
                    break
        inner = tex[i + len(tag):end]
        if len(inner) > 8:
            inner = inner.replace("\\_", "\\_\\allowbreak{}")
            for ch in (",", "=", "+", "/"):
                inner = inner.replace(ch, ch + "\\allowbreak{}")
            out.append(tex[pos:i + len(tag)])
            out.append(inner)
            pos = end
        else:
            out.append(tex[pos:end])
            pos = end
    out.append(tex[pos:])
    return "".join(out)


def attach_table_captions(tex: str) -> str:
    """把表题挪进 longtable 的首行，避免表题留在一页底部、表格翻到下一页。

    表题只出现在第一页：首行之后接 `\\endfirsthead`，续页仍用原来的表头。
    """
    marker = "\\begin{longtable}[]{@{}"
    out = []
    pos = 0
    search = 0
    while True:
        lt = tex.find(marker, search)
        if lt < 0:
            break
        spec_end = tex.find("@{}}", lt)
        head_end = tex.find("\\endhead", lt)
        top_rule = tex.find("\\toprule", lt)
        if spec_end < 0 or head_end < 0 or top_rule < 0 or top_rule > head_end:
            search = lt + 1
            continue

        # Pandoc 3.9 会在表题与 longtable 之间插入 LTcaptype 分组。
        # 只匹配同一行的完整表题，保留分组及其结束括号。
        cap_start = tex.rfind("\\textbf{", pos, lt)
        cap_text = None
        if cap_start >= 0:
            caption = re.match(r"\\textbf\{((?:表 |附表 )[^\n]+)\}[ \t]*\r?\n", tex[cap_start:lt])
            if caption and tex[cap_start:lt].count("\n") <= 5:
                cap_text = caption.group(1)
                cap_end = cap_start + caption.end(1)

        spec_text = tex[lt + len(marker):spec_end]
        ncol = spec_text.count("p{")
        hdr = tex[top_rule:head_end]
        cont = "\\multicolumn{%d}{@{}l@{}}{\\small（续）}\\\\[1.5pt]\n" % ncol

        if cap_text is None:
            # 没有表题的表（如附录里的用例文本表），只给续页加「（续）」
            head = hdr
            prefix = ""
            start_at = lt
        else:
            head = "\\multicolumn{%d}{@{}l@{}}{\\sffamily\\bfseries %s}\\\\[1.5pt]\n" % (ncol, cap_text) + hdr
            prefix = tex[cap_end + 1:lt]      # 表题与表格之间的 `\begingroup\small` 等
            start_at = cap_start

        new = (prefix + marker + spec_text + "@{}}\n" + head
               + "\\endfirsthead\n" + cont + hdr + "\\endhead")
        out.append(tex[pos:start_at])
        out.append(new)
        pos = head_end + len("\\endhead")
        search = pos
    out.append(tex[pos:])
    return "".join(out)


# ---------------------------------------------------------------- 主流程


def build(key: str) -> Path:
    cfg = DOCS[key]
    raw = cfg["main"].read_text(encoding="utf-8")
    yaml_meta, body = split_front_matter(raw)
    cover_meta, body = take_cover_block(body)

    parts = [shift_headings(strip_rules(body), -1)]
    if cfg["appendix"].is_dir():
        for ap in sorted(cfg["appendix"].glob("*.md")):
            text = ap.read_text(encoding="utf-8")
            _, text = split_front_matter(text)
            parts.append(strip_rules(text))
    md = "\n\n".join(p.strip() + "\n" for p in parts)

    build_dir = HERE / "_build" / key
    build_dir.mkdir(parents=True, exist_ok=True)
    img_dir = build_dir / "img"

    # 正文的图相对仓库根，附录分册的图相对各自目录，分别解析
    body_md = convert_images(shift_headings(strip_rules(body), -1), ROOT, img_dir)
    chunks = [body_md]
    if cfg["appendix"].is_dir():
        for ap in sorted(cfg["appendix"].glob("*.md")):
            text = ap.read_text(encoding="utf-8")
            _, text = split_front_matter(text)
            chunks.append(convert_images(strip_rules(text), ap.parent, img_dir))
    md = "\n\n".join(p.strip() + "\n" for p in chunks)

    md_path = build_dir / f"{key}.md"
    md_path.write_text(md, encoding="utf-8")

    specs = table_specs(md)
    # longtable 旧版无法识别 Pandoc 的 none 计数器，表题使用文档自带编号。
    tex = pandoc_to_tex(md_path).replace(r"\def\LTcaptype{none}", "")
    tex = constrain_images(tex)
    tex = star_headings(tex)
    tex = rewrite_figures(tex)
    tex = wrap_symbol_fonts(tex)
    tex = breakable_texttt(tex)
    tex = tex.replace(r"},\texttt{", r"},\allowbreak{}\texttt{")
    tex = fix_longtables(tex, specs)
    tex = attach_table_captions(tex)

    cover = build_cover(
        cover_meta["title"], cfg["subtitle"], cover_meta["group"],
        cover_meta["members"], yaml_meta.get("teacher", ""),
    )
    meta = "\\hypersetup{pdftitle={%s},pdfauthor={%s},pdfsubject={%s}}\n" % (
        tex_escape(cover_meta["title"]),
        tex_escape("、".join(n for n, _ in cover_meta["members"])),
        tex_escape(cfg["subtitle"]),
    )
    full = (PREAMBLE + meta + "\n\\begin{document}\n" + cover
            + "\n\\clearpage\n" + tex + "\n\\end{document}\n")
    tex_path = build_dir / f"{key}.tex"
    tex_path.write_text(full, encoding="utf-8")

    run(["xelatex", "-no-pdf", "-interaction=nonstopmode", "-halt-on-error", tex_path.name], build_dir)
    xdv = build_dir / f"{key}.xdv"
    if not xdv.exists():
        raise SystemExit("xelatex 没有产出 xdv")
    tmp_pdf = build_dir / f"{key}.pdf"
    run(["xdvipdfmx", "-q", "-o", tmp_pdf.name, xdv.name], build_dir)

    out = cfg["out"]
    out.write_bytes(tmp_pdf.read_bytes())

    # 转好的图片是纯中间产物，占几十 MB，构建成功后清掉
    shutil.rmtree(img_dir, ignore_errors=True)
    return out


def run(cmd: list[str], cwd: Path) -> None:
    res = subprocess.run(cmd, cwd=str(cwd), capture_output=True)
    if res.returncode != 0:
        log = (cwd / (Path(cmd[-1]).stem + ".log"))
        tail = ""
        if log.exists():
            tail = log.read_text(encoding="utf-8", errors="replace")[-3000:]
        sys.stderr.write(res.stdout.decode("utf-8", "replace")[-2000:])
        sys.stderr.write("\n--- log tail ---\n" + tail)
        raise SystemExit("%s 失败" % cmd[0])


def main() -> None:
    keys = sys.argv[1:] or list(DOCS)
    for key in keys:
        if key not in DOCS:
            raise SystemExit("未知文档：%s（可选 %s）" % (key, ", ".join(DOCS)))
        out = build(key)
        print("%s -> %s (%.1f KB)" % (key, out.name, out.stat().st_size / 1024))


if __name__ == "__main__":
    main()
