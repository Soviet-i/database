"""把本目录的 TikZ 源编译为 PDF，再渲染成 PNG（供 Markdown／Obsidian 嵌入）。

用法（Windows, PyMuPDF 已安装）：
    python render_figs.py                # 编译全部 .tex
    python render_figs.py 图3-1          # 只编译文件名含该串的
可选参数： --dpi 400

两条环境限制（本机实测，勿删）：
1. xelatex 直接调用时，其子进程 xdvipdfmx 在本机沙箱下无法写出 PDF，
   因此分两步：`xelatex -no-pdf` 出 .xdv，再由本脚本直接调用 `xdvipdfmx` 出 .pdf。
2. xdvipdfmx 对含中文的 cwd 路径不友好，故一律在 %TEMP%\\dsh-figbuild 下编译，
   再把 PDF／PNG 复制回本目录的中文文件名。
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
BUILD = Path(os.environ["TEMP"]) / "dsh-figbuild"
DPI = 300

args = sys.argv[1:]
if "--dpi" in args:
    i = args.index("--dpi")
    DPI = int(args[i + 1])
    del args[i:i + 2]
pattern = args[0] if args else ""

tex_files = sorted(p for p in HERE.glob("*.tex") if pattern in p.name)
if not tex_files:
    sys.exit("ERROR: no .tex matched " + repr(pattern))

BUILD.mkdir(parents=True, exist_ok=True)


def run(cmd):
    return subprocess.run(
        cmd, cwd=BUILD, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )


for tex in tex_files:
    print("==> " + tex.name + "  (build in " + str(BUILD) + ")")
    for stale in ("fig.xdv", "fig.pdf"):
        (BUILD / stale).unlink(missing_ok=True)
    shutil.copyfile(tex, BUILD / "fig.tex")

    # 第一步：排版，只出 xdv
    p1 = run(["xelatex", "-no-pdf", "-interaction=nonstopmode", "-halt-on-error", "fig.tex"])
    if p1.returncode != 0:
        bad = [ln for ln in p1.stdout.splitlines() if ln.startswith("!") or ln.startswith("l.")]
        sys.exit("TYPESET FAILED: " + tex.name + "\n" + "\n".join(bad[-12:] or p1.stdout.splitlines()[-12:]))

    # 第二步：xdv -> pdf（由本进程直接调起）
    p2 = run(["xdvipdfmx", "fig.xdv"])
    pdf_tmp = BUILD / "fig.pdf"
    if not pdf_tmp.exists() or pdf_tmp.stat().st_size == 0:
        sys.exit("PDF DRIVER FAILED: " + tex.name + "\n" + "\n".join(p2.stdout.splitlines()[-12:]))

    pdf = tex.with_suffix(".pdf")
    png = tex.with_suffix(".png")
    shutil.copyfile(pdf_tmp, pdf)

    doc = pymupdf.open(pdf)
    page = doc[0]
    zoom = DPI / 72.0
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    pix.save(png)
    w_cm, h_cm = page.rect.width / 72 * 2.54, page.rect.height / 72 * 2.54
    doc.close()
    print("    PDF %.1f x %.1f cm | PNG %d x %d px @ %d dpi" % (w_cm, h_cm, pix.width, pix.height, DPI))
