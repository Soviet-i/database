# -*- coding: utf-8 -*-
"""图 6-3　存储与归档架构图。

画法（热→温→冷三级存储的简化分层画法）：
- 主库、只读从库、历史库、对象存储四组：组名横条在上，组内只放方块，
  每组的口径压成组名下一行副标题，全图不写便签、不写成段文字；
- 组间只留三条箭头：异步复制、按学期／按批次归档、只存位置；
- 左侧一列是读入口：合并视图把主库近三年行与历史库分卷行按学期键并起来，
  本人查询经视图跨学期读取。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcanvas import (Canvas, INK, LINE, FILL, SOFT, HILINE, LBL, MUTE, GREY,
                     EDGE, text_w)

OUT = Path(__file__).resolve().parent / "图6-3_存储与归档架构图"

# 四层的同色系深浅：主库最深、从库次之、历史库最浅，对象存储走中性灰
HOT_F, HOT_H = "#DCE9F6", LINE
REP_F, REP_H = FILL, "#3E6A93"
ARC_F, ARC_H = SOFT, "#7E9CBC"
OBJ_F, OBJ_H = "#F2F3F5", GREY

F_T, F_S, F_TAG, F_LBL = 9.2, 7.2, 6.8, 7.2

# 版式：左轨（读入口）／中列（主库、历史库）／右列（从库、对象存储）
X_RAIL, W_RAIL = 0.0, 54.0
X_MID, W_MID = 62.0, 140.0
X_RGT, W_RGT = 220.0, 56.0
Y_TOP, H_TOP = 8.0, 64.0
Y_LOW, H_LOW = 84.0, 64.0
H_HEAD = 7.0

c = Canvas()


def chk(s, maxw, fs=F_S):
    if text_w(s, fs) > maxw:
        print("超宽：%s（%.1f > %.1f mm）" % (s, text_w(s, fs), maxw))


def group(x, y, w, h, title, head, body, subs=()):
    """存储组：组名横条 + 组体 + 横条下的一行副标题。"""
    c.rect(x, y, w, h, body, LINE, 0.9, 0, z=2)
    c.rect(x, y, w, H_HEAD, head, head, 0, z=3)
    chk(title, w - 6.8, F_T)
    c.text(x + 3.4, y + H_HEAD / 2, title, F_T, "white", "left", "center", True,
           z=5)
    yy = y + H_HEAD
    for s in subs:
        chk(s, w - 7.0)
        c.text(x + 3.4, yy + 5.4, s, F_S, MUTE, "left", "center", z=5)
        yy += 5.4
    return yy


# ---------------------------------------------------------------- 主库
group(X_MID, Y_TOP, W_MID, H_TOP, "主库（读写）", HOT_H, HOT_F,
      ["写与强一致读 · 仅留近三年在办数据"])
CARDS = [
    ("grade_item_score", "成绩明细", "264 万行 / 年", "按学期 → 学期卷"),
    ("review_answer", "评教答案", "1 760 万行 / 年", "按批次 → 批次卷"),
    ("timeslot_occupancy", "时间片占用", "200 万行 / 年", "按学期 → 学期卷"),
]
CW, CXT = 42.0, 66.0
CY, CH = 24.0, 40.0
for i, (name, cn, rows, dest) in enumerate(CARDS):
    x = CXT + i * (CW + 2.5)
    c.rect(x, CY, CW, CH, "#FFF8E4", HILINE, 0.8, 1.2, z=3)
    chk(name, CW - 4.0, 7.0)
    chk(dest, CW - 4.0, F_TAG)
    c.text(x + CW / 2, CY + 6.8, name, 7.0, INK, "center", "center", mono=True,
           z=5)
    c.text(x + CW / 2, CY + 15.4, cn, 7.6, LINE, "center", "center", True, z=5)
    c.text(x + CW / 2, CY + 23.4, rows, 7.4, INK, "center", "center", z=5)
    c.text(x + CW / 2, CY + 31.4, dest, F_TAG, HILINE, "center", "center", True,
           z=5)

# ---------------------------------------------------------------- 只读从库
group(X_RGT, Y_TOP, W_RGT, H_TOP, "只读从库", REP_H, REP_F,
      ["写与强一致读不走本库", "延迟超阈值时降级读主库"])
for i, (t, s) in enumerate([("报表 / 导出", "只经视图读"),
                            ("备份读", "每日全量交备份存储")]):
    y = Y_TOP + 23.0 + i * 18.5
    c.rect(X_RGT + 3.5, y, W_RGT - 7.0, 15.0, "#FFFFFF", REP_H, 0.7, 1.2, z=4)
    c.text(X_RGT + W_RGT / 2, y + 5.6, t, 8.4, INK, "center", "center", True,
           z=5)
    c.text(X_RGT + W_RGT / 2, y + 10.8, s, F_TAG, MUTE, "center", "center", z=5)

# ---------------------------------------------------------------- 历史库
group(X_MID, Y_LOW, W_MID, H_LOW, "历史库（按学期、批次、年度分卷）", ARC_H, ARC_F,
      ["归档表结构与主表一致，可按学期直接并集"])
VOLS = [
    ("学期卷", ["成绩明细 · 成绩记录", "选课 · 时间片占用", "每卷一个学期"]),
    ("批次卷", ["匿名答卷 · 评教答案", "整批入卷", "一个批次一卷"]),
    ("年度卷", ["审计日志", "操作留痕", "按年归档"]),
]
VW, VXT, VY, VH = 42.0, 66.0, 102.0, 36.0
for i, (vname, lines) in enumerate(VOLS):
    x = VXT + i * (VW + 2.5)
    c.rect(x, VY, VW, VH, "#FFFFFF", ARC_H, 0.7, 0, z=4)
    c.text(x + VW / 2, VY + 9.5, vname, 8.4, LINE, "center", "center", True,
           z=5)
    for j, s in enumerate(lines):
        chk(s, VW - 4.0, 7.0)
        c.text(x + VW / 2, VY + 18.5 + j * 5.5, s, 7.0, MUTE, "center",
               "center", z=5)

# ---------------------------------------------------------------- 对象存储
group(X_RGT, Y_LOW, W_RGT, H_LOW, "对象存储", OBJ_H, OBJ_F,
      ["文件不入库，也不随表归档", "主库只存受控定位与校验值"])
for i, (t, s) in enumerate([("附件桶", "借用扫描件 · 审批材料"),
                            ("材料桶", "毕设过程材料 · 终稿")]):
    y = Y_LOW + 23.0 + i * 17.5
    c.rect(X_RGT + 3.5, y, W_RGT - 7.0, 14.0, "#FFFFFF", OBJ_H, 0.7, 1.2, z=4)
    c.text(X_RGT + W_RGT / 2, y + 5.2, t, 8.4, INK, "center", "center", True,
           z=5)
    c.text(X_RGT + W_RGT / 2, y + 10.2, s, F_TAG, MUTE, "center", "center", z=5)

# ---------------------------------------------------------------- 左轨：读入口
c.box(X_RAIL, 10.0, W_RAIL, 30.0, "本人查询", 9.4, fill="#FFFFFF", edge=LINE,
      lw=0.9, r=1.6, bold=True, sub="跨学期成绩单\n学籍证明", fs_sub=7.4)

VX, VY, VW2, VH2 = X_RAIL, 56.0, W_RAIL, 48.0
c.rect(VX, VY, VW2, VH2, "#FFFFFF", LINE, 0.9, 1.6, z=2)
c.text(VX + 4.4, VY + 8.6, "合并视图", 9.4, LINE, "left", "center", True, z=5)
c.line([(VX + 3.0, VY + 13.6), (VX + VW2 - 3.0, VY + 13.6)], GREY, 0.5,
       (0, (2.0, 1.8)), z=4)
for i, s in enumerate(["主库 · 近三年行", "历史库 · 分卷行", "按学期键并集 · 只读"]):
    chk(s, VW2 - 8.0, 7.2)
    c.text(VX + 4.4, VY + 21.0 + i * 7.4, s, 7.2, INK if i < 2 else MUTE,
           "left", "center", z=5)

# ---------------------------------------------------------------- 组间箭头
# 主库 → 只读从库
c.arrow([(X_MID + W_MID, Y_TOP + 22.0), (X_RGT, Y_TOP + 22.0)])
c.text((X_MID + W_MID + X_RGT) / 2, Y_TOP + 17.6, "异步复制", F_LBL, LBL,
       "center", "center", z=7, halo=True)

# 主库 → 历史库
c.arrow([(X_MID + 34.0, Y_TOP + H_TOP), (X_MID + 34.0, Y_LOW)])
c.text(X_MID + 38.0, (Y_TOP + H_TOP + Y_LOW) / 2, "按学期 / 按批次归档", F_LBL,
       LBL, "left", "center", z=7, halo=True)

# 主库 → 对象存储（文件入桶，库内只留定位）
c.line([(X_MID + 128.0, Y_TOP + H_TOP), (X_MID + 128.0, 79.0),
        (X_RGT + 28.0, 79.0), (X_RGT + 28.0, Y_LOW)], z=2, arrow=True)
c.text((X_MID + 128.0 + X_RGT + 28.0) / 2, 75.8, "只存位置", F_LBL, LBL,
       "center", "center", z=7, halo=True)

# 主库 / 历史库 → 合并视图
c.line([(X_MID, Y_TOP + 58.0), (VX + VW2, Y_TOP + 58.0)], EDGE, 0.9,
       (0, (2.6, 1.8)), 2, arrow=True)
c.line([(X_MID, 110.0), (VX + VW2 + 4.0, 110.0),
        (VX + VW2 + 4.0, 98.0), (VX + VW2, 98.0)], EDGE, 0.9, (0, (2.6, 1.8)), 2,
       arrow=True)

# 合并视图 → 本人查询
c.arrow([(VX + 26.0, VY), (VX + 26.0, 40.0)])
c.text(VX + 29.6, 48.0, "跨学期查询", F_LBL, LBL, "left", "center", z=7,
       halo=True)

c.save(str(OUT))
