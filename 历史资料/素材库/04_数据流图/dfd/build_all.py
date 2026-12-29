# -*- coding: utf-8 -*-
"""一次重画全部 17 张数据流图，并给出汇总表。

    python build_all.py          # 全部
    python build_all.py 6-4a     # 只跑一张（调试用）

每张图由同名的 `6-x.py` 生成：探针量尺寸 → 几何自检 → TikZ → PDF → PNG → PDF 复核。
任何一张报问题，本脚本以退出码 1 结束。
"""
import os
import re
import subprocess
import sys
from pathlib import Path

from figures import SLUGS as ALL_SLUGS

HERE = Path(__file__).resolve().parent
args = sys.argv[1:]
SLUGS = [s for s in ALL_SLUGS if not args or any(a in s for a in args)]

rows, bad = [], 0
for slug in SLUGS:
    script = HERE / (slug + ".py")
    if not script.exists():
        rows.append((slug, "缺脚本", "", "", ""))
        bad += 1
        continue
    env = dict(os.environ, PYTHONIOENCODING="utf-8")   # 否则子进程按 GBK 输出，尺寸列全是"—"
    r = subprocess.run([sys.executable, str(script)], cwd=HERE,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                       text=True, encoding="utf-8", errors="replace")
    out = r.stdout or ""
    head = next((ln for ln in out.splitlines() if ln.startswith("==")), "").strip()
    m = re.search(r"([\d.]+) × ([\d.]+) cm（([\d.]+):1）", head)
    cross = re.search(r"垂直交叉 (\d+) 处", out)
    probs = re.search(r"问题 (\d+) 个", out)
    pdfbad = re.search(r"PDF 复核 (\d+) 项", out)
    size = ("%s×%s" % (m.group(1), m.group(2))) if m else "—"
    rows.append((slug, size, m.group(3) if m else "—",
                 cross.group(1) if cross else "0",
                 "通过" if r.returncode == 0 else "失败 %s" % (probs.group(1) if probs else
                                                          (pdfbad.group(1) + " PDF" if pdfbad else "?"))))
    if r.returncode != 0:
        bad += 1
        for ln in out.splitlines():
            if ln.startswith("   "):
                print("  " + slug + ln)

print()
print("%-6s %-14s %-6s %-6s %s" % ("图", "尺寸cm", "比例", "交叉", "自检"))
print("-" * 46)
for row in rows:
    print("%-6s %-14s %-6s %-6s %s" % row)
print("-" * 46)
print("%d 张，通过 %d 张" % (len(rows), len(rows) - bad))
sys.exit(1 if bad else 0)
