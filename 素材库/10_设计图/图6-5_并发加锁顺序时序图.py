# -*- coding: utf-8 -*-
"""图 6-5　并发加锁顺序时序图（第 6.4 节配图）。

画法（时间图变体：纵轴为请求、横轴为时间，不是常规竖排生命线）：
- 三条水平生命线 R1／R2／R3 等距排列，横条状态带写该请求此刻在做什么；
- 两个学生争的是同一个教学班行（已选人数计数），各自的占用行互不相干；
  教务排考锁考试行，再按规范键升序锁教室占用行与监考教师占用行；
- 等待段用斜线填充的灰带，写明被谁挡住；
- 锁获取画成贯穿三行的竖直虚线，锁名标在取得该锁的请求行上方；
- 事务边界画在行下方的虚线括线，两端带刻度，括线两端对齐首条状态带与"提交"带。
图内不写标题、不写图例、不加页脚说明，判定口径写在正文。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcanvas import (Canvas, INK, LINE, FILL, HIFILL, EDGE, LBL, MUTE, GREENF,
                     GREY)

OUT = Path(__file__).resolve().parent / "图6-5_并发加锁顺序时序图"

# ---------------------------------------------------------------- 尺寸与坐标
X0, X1 = 62.0, 292.0           # 时间轴起止
AXIS_Y = 8.0
H = 12.0                       # 状态带高
ROW = [30.0, 70.0, 112.0]      # 三条请求行的带顶
LBL_R = 52.0                   # 左侧请求名的右缘
LOCK_C = "#9FB0BF"             # 锁事件竖线
HATCH_C = "#C2CDD7"            # 等待斜线

c = Canvas()


# ---------------------------------------------------------------- 小工具
def band(x0, x1, y, s, fill=FILL, fs=7.8, color=INK, edge=LINE, lw=0.75, tx=None):
    c.rect(x0, y, x1 - x0, H, fill, edge, lw, 0.0, z=2)
    c.text((x0 + x1) / 2 if tx is None else tx, y + H / 2 + 0.15, s, fs,
           color, "center", "center", z=5)


def hatch(x0, x1, y, step=3.1):
    """45° 斜线填充（等待段），裁到带内。"""
    w, h = x1 - x0, H
    k = -h
    while k < w:
        t0 = max(0.0, -k / h)
        t1 = min(1.0, (w - k) / h)
        if t1 > t0:
            c.line([(x0 + k + t0 * h, y + t0 * h),
                    (x0 + k + t1 * h, y + t1 * h)], HATCH_C, 0.45, None, 2.3)
        k += step


def wait_band(x0, x1, y, s, fs=7.4, step=3.1, tx=None):
    c.rect(x0, y, x1 - x0, H, "#F2F4F6", GREY, 0.6, 0.0, z=2)
    hatch(x0, x1, y, step)
    c.text((x0 + x1) / 2 if tx is None else tx, y + H / 2 + 0.15, s, fs, MUTE,
           "center", "center", z=5, halo=True)


def lockline(x):
    c.line([(x, AXIS_Y + 3.0), (x, ROW[2] + H + 0.6)], LOCK_C, 0.55,
           (0, (2.2, 2.0)), 3)


def lockname(x, y, name, key=None, ha="left", fs=7.2, gap=4.1):
    c.text(x, y, name, fs, EDGE, ha, "center", mono=True, z=6, halo=True)
    if key:
        c.text(x, y + gap, key, fs, LBL, ha, "center", mono=True, z=6, halo=True)


def tbound(x0, x1, y, tag):
    """事务括线：水平段与状态带留 2.6 mm，两端刻度向上 1.9 mm。"""
    c.line([(x0, y), (x1, y)], MUTE, 0.7, (0, (2.2, 1.8)), z=2)
    for x in (x0, x1):
        c.line([(x, y - 1.9), (x, y)], MUTE, 0.75, None, z=2)
    c.text(x0 + 1.4, y + 2.9, tag, 7.4, MUTE, "left", "center", True, z=5)


# ---------------------------------------------------------------- 时间轴
c.line([(X0, AXIS_Y), (X1 + 2.0, AXIS_Y)], GREY, 0.7, None, 2, True)
for tx in (70, 94, 124, 146, 180, 186, 234, 248, 274, 292):
    c.line([(tx, AXIS_Y), (tx, AXIS_Y + 2.0)], GREY, 0.5, None, 2)
c.text(0.0, AXIS_Y - 3.2, "请求 ↓", 7.4, MUTE, "left", "center")
c.text(X1 + 1.0, AXIS_Y - 3.4, "时间 →", 7.4, MUTE, "right", "center")

# ---------------------------------------------------------------- 锁事件竖线
for lx in (70, 94, 124, 146, 180, 186, 234):
    lockline(lx)

# ---------------------------------------------------------------- R1 学生 A 选课
y1 = ROW[0]
band(70, 100, y1, "取教学班行锁", HIFILL)
band(100, 124, y1, "校验与写入", FILL)
band(124, 168, y1, "取占用行锁\n（规范键升序）", HIFILL, fs=7.4, tx=146)
band(168, 186, y1, "提交", GREENF, fs=7.6)
lockname(72.0, 20.4, "teaching_class: TC001")
lockname(126.0, 20.4, "timeslot_occupancy", "(2026-1, student, S0301)")

# ---------------------------------------------------------------- R2 学生 B 选同一教学班
y2 = ROW[1]
wait_band(104, 186, y2, "等待学生 A 释放（教学班行 TC001）", fs=7.4, tx=145)
band(186, 210, y2, "取教学班行锁", HIFILL, fs=7.4)
band(210, 234, y2, "校验与写入", FILL, fs=7.6)
band(234, 274, y2, "取占用行锁\n（规范键升序）", HIFILL, fs=7.4, tx=254)
band(274, 292, y2, "提交", GREENF, fs=7.6)
lockname(188.0, 59.0, "teaching_class: TC001")
lockname(236.0, 59.0, "timeslot_occupancy", "(2026-1, student, S0302)")

# ---------------------------------------------------------------- R3 教务排考
y3 = ROW[2]
band(94, 118, y3, "取考试行锁", HIFILL)
band(118, 146, y3, "校验时段与教室", FILL)
band(146, 180, y3, "取教室占用行锁", HIFILL, fs=7.4)
band(180, 214, y3, "取教师占用行锁", HIFILL, fs=7.4)
band(214, 248, y3, "锁考生并写入\n三类占用", FILL)
band(248, 274, y3, "提交", GREENF, fs=7.6)
lockname(96.0, 103.0, "exam: EX07")
lockname(148.0, 103.0, "timeslot_occupancy", "(2026-1, room, R305)")
lockname(182.0, 103.0, "timeslot_occupancy", "(2026-1, teacher, T006)")

# ---------------------------------------------------------------- 左侧请求名
for y, main, sub in [
    (y1 + H / 2, "学生 A · 选课", "教学班 TC001"),
    (y2 + H / 2, "学生 B · 选同一教学班", "教学班 TC001"),
    (y3 + H / 2, "教务 · 排考", "考试 EX07"),
]:
    c.text(LBL_R, y - 2.4, main, 9.2, INK, "right", "center", True, z=5)
    c.text(LBL_R, y + 2.8, sub, 7.4, MUTE, "right", "center", z=5)

# ---------------------------------------------------------------- 事务边界括线
tbound(70, 186, y1 + H + 2.6, "选课事务（学生 A）")
tbound(186, 292, y2 + H + 2.6, "选课事务（学生 B）")
tbound(94, 274, y3 + H + 2.6, "排考事务（教务）")

c.save(str(OUT))
