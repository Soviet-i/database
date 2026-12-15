# -*- coding: utf-8 -*-
"""独立复核：只看编译出来的 PDF，不看模型。

    python audit_all.py            # 复核全部 17 张
    python audit_all.py 图6-4      # 只复核文件名含该串的

查三件事（与 dfd_lib.verify_pdf 同一套判据，但这里不依赖任何布局模型）：
  1. 文字压线：图内文字与任一条线的间距 < 0.16 cm；
  2. 文字压框：图内文字与任一个方框的距离 < 0.10 cm；
  3. 线穿框：一条线整个穿过方框内部。
图例的四个词（外部实体／处理／数据存储／数据流）本来就压在它自己的小框上，按词跳过。
"""
import sys
from pathlib import Path

import pymupdf

from dfd_lib import verify_pdf, PT2CM

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
args = sys.argv[1:]
pdfs = sorted(p for p in ROOT.glob("图6-*.pdf") if not args or any(a in p.name for a in args))

if not pdfs:
    sys.exit("没有找到 PDF")

total = 0
print("%-26s %-13s %-6s %s" % ("图", "尺寸cm", "比例", "独立复核"))
print("-" * 60)
for pdf in pdfs:
    doc = pymupdf.open(str(pdf))
    page = doc[0]
    w, h = page.rect.width * PT2CM, page.rect.height * PT2CM
    doc.close()
    issues = verify_pdf(pdf)
    total += len(issues)
    print("%-26s %-13s %-6s %s" % (pdf.stem, "%.1f×%.1f" % (w, h), "%.2f" % (w / h),
                                   "通过" if not issues else "%d 项" % len(issues)))
    for s in issues[:8]:
        print("     " + s)
print("-" * 60)
print("合计 %d 项" % total)
sys.exit(1 if total else 0)
