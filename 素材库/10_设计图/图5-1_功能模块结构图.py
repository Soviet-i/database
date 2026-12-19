# -*- coding: utf-8 -*-
"""图 5-1　系统功能模块结构图。

画法（结构图 / structure chart 规范）：
- 模块一律矩形，框内写模块号与模块名；调用关系用自调用方指向被调用方的连线；
- 顶框为系统，第二层并列 8 个业务模块，右侧一个虚线组框圈住 5 个公共支撑模块，
  组框与 8 个业务模块同挂在顶框的母线上，箭头指向组框而不是组内某一个框；
- 业务模块之下挂本模块的用例（与表 5-1 一一对应，取用例简称）；
- 公共支撑用双边框矩形，是结构图里"库模块"的记号：可被任一业务模块调用，
  因此组内 5 个框彼此不连线、不挂下级框，也不画指向它的单条调用线。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcanvas import Canvas, INK, LINE, FILL, HILINE, HIFILL, EDGE, GREY

OUT = Path(__file__).resolve().parent / "图5-1_功能模块结构图"

MODULES = [
    ("M1", "课程与选课", ["开课计划维护", "教学班维护", "自动 / 手动排课", "学生选课",
                          "学生退选", "调课申请", "调课审批", "免听申请", "免听审批"]),
    ("M2", "考试", ["考试安排", "考表发布与查询", "缓考申请", "缓考审批"]),
    ("M3", "成绩", ["生成成绩记录清单", "录入并提交成绩", "成绩审核与发布", "申请修改成绩",
                    "成绩查卷", "成绩查询与统计"]),
    ("M4", "学籍", ["维护学生基本信息", "提交学籍异动申请", "审批学籍异动", "学籍异动生效",
                    "毕业资格审核", "学籍查询与证明"]),
    ("M5", "教室", ["教室资源维护", "教室借用申请", "借用审批", "教室使用统计"]),
    ("M6", "教师", ["维护教师基本信息", "维护职称与授课资格", "教师信息查询与统计"]),
    ("M7", "评教", ["发布评价批次", "学生提交课程评价", "汇总发布评教结果", "满意度网上调查"]),
    ("M8", "毕业设计", ["课题申报与审核", "学生申请选题", "教师确认选题", "过程材料提交审核",
                        "毕设成绩录入发布", "题目变更申请与审批", "导师变更申请与审批"]),
]
SUPPORTS = [
    ("S1", "身份与鉴权"),
    ("S2", "时间安排与冲突"),
    ("S3", "名额占用与释放"),
    ("S4", "两级审批"),
    ("S5", "审计与日志"),
]

# ---------------------------------------------------------------- 尺寸
X0 = 16.0
PITCH = 31.0
W_MOD, H_MOD = 28.0, 15.0
W_LEAF, H_LEAF = 24.0, 9.0
Y_MOD = 32.0
Y_LEAF = 53.0
GAP_LEAF = 3.0
Y_ROOT, H_ROOT = 6.0, 14.0
ROOT_W = 64.0

W_SUP, H_SUP = 28.0, 12.0
SUP_STEP = 20.0
GRP_PAD = 4.0
GRP_Y = 32.0
SUP_Y0 = GRP_Y + 10.0

c = Canvas()

# 列位置
cols = [X0 + i * PITCH for i in range(len(MODULES))]
centers = [x + W_MOD / 2 for x in cols]
X_SUP = cols[-1] + PITCH + 6.0          # 组框内 S 框的左边缘
GRP_X = X_SUP - GRP_PAD
GRP_W = W_SUP + 2 * GRP_PAD
sup_cx = GRP_X + GRP_W / 2              # 组框中心，母线由此垂下
root_cx = (centers[0] + sup_cx) / 2

y_sup_last = SUP_Y0 + (len(SUPPORTS) - 1) * SUP_STEP + H_SUP
GRP_H = y_sup_last + GRP_PAD - GRP_Y

# ---------------------------------------------------------------- 顶层
c.box(root_cx - ROOT_W / 2, Y_ROOT, ROOT_W, H_ROOT, "高校教务管理系统", 10.4,
      fill=FILL, edge=LINE, lw=1.1, bold=True)

# 顶框 → 8 个业务模块 + 公共支撑组框（母线型调用线）
bar_y = Y_ROOT + H_ROOT + 6.0
c.line([(root_cx, Y_ROOT + H_ROOT), (root_cx, bar_y)], EDGE, 0.9)
c.line([(centers[0], bar_y), (sup_cx, bar_y)], EDGE, 0.9)
for x in centers:
    c.line([(x, bar_y), (x, Y_MOD)], EDGE, 0.9, arrow=True)
# 公共支撑与业务模块同为顶框的下级：箭头指向组框，不指向组内某一个框
c.line([(sup_cx, bar_y), (sup_cx, GRP_Y)], EDGE, 0.9, arrow=True)

# ---------------------------------------------------------------- 业务模块 + 用例
for i, (code, name, leaves) in enumerate(MODULES):
    x = cols[i]
    c.box(x + (PITCH - W_MOD) / 2, Y_MOD, W_MOD, H_MOD, "%s %s" % (code, name),
          8.2, bold=False, fill=FILL, edge=LINE, lw=0.9)
    spine = x + 1.5
    y_last = Y_LEAF + (len(leaves) - 1) * (H_LEAF + GAP_LEAF)
    # 模块底 → 竖脊（沿本列左缘）→ 各用例
    c.line([(spine, Y_MOD + H_MOD), (spine, y_last + H_LEAF / 2)], EDGE, 0.8)
    for j, leaf in enumerate(leaves):
        y = Y_LEAF + j * (H_LEAF + GAP_LEAF)
        c.box(x + (PITCH - W_LEAF) / 2, y, W_LEAF, H_LEAF, leaf, 7.0,
              fill="#FFFFFF", edge=EDGE, lw=0.6)
        c.line([(spine, y + H_LEAF / 2), (x + (PITCH - W_LEAF) / 2, y + H_LEAF / 2)],
               EDGE, 0.8)

# ---------------------------------------------------------------- 公共支撑（库模块组框）
# 组框是顶框的一个下级：虚线圆角框，与图 3-1 圈业务模块、公共支撑同一套版式
c.rect(GRP_X, GRP_Y, GRP_W, GRP_H, "none", GREY, 0.7, 1.6,
       (0, (2.6, 1.8)), z=2)
c.text(sup_cx, GRP_Y + 5.0, "公共支撑", 8.4, INK, "center", "center", True, z=6)

for i, (code, name) in enumerate(SUPPORTS):
    y = SUP_Y0 + i * SUP_STEP
    # 库模块记号：双边框矩形，表示可被任一业务模块调用
    c.rect(X_SUP, y, W_SUP, H_SUP, HIFILL, HILINE, 0.9, 0, None, z=3)
    c.rect(X_SUP + 0.9, y + 0.9, W_SUP - 1.8, H_SUP - 1.8, "none", HILINE,
           0.5, 0, None, z=4)
    c.text(X_SUP + W_SUP / 2, y + H_SUP / 2, "%s %s" % (code, name), 7.0, INK,
           "center", "center", z=5)

c.save(str(OUT))
