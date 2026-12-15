# -*- coding: utf-8 -*-
"""图 6-4　访问权限模型图。

画法（RBAC / 访问控制模型的标准画法）：
- 左列三类业务主体，人员在哪张表里就是哪类角色（student／teacher／admin），
  不另建角色表，也不另建授权表；
- 主体之后直接收窄到数据范围：学生、教师按本人收窄；教务管理员先落岗位
  （院系岗／教务处岗），再由岗位定范围（本院系／全校），两级分支；
- 范围到右侧是一条总线：每个数据范围决定这一侧可用的视图组（行级裁剪）、
  过程组（写入口与列级投影）与表级授权组（只授予视图与过程），三支各一个箭头；
- 受控表不获授权，用阻断连线标出；审计与表级授权同级并列；
- 图内不写说明段落、不写通栏口号，口径差异写在正文。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcanvas import (Canvas, INK, LINE, FILL, SOFT, HILINE, HIFILL, EDGE, LBL,
                     MUTE, GREY, GREEN, GREENF, text_w, text_h)

OUT = Path(__file__).resolve().parent / "图6-4_访问权限模型图"

# ---------------------------------------------------------------- 列
X_A, W_A = 0.0, 54.0            # 主体（人员表）
X_C, W_C = 64.0, 38.0           # 岗位
X_D, W_D = 116.0, 44.0          # 数据范围
X_P, W_P = 174.0, 64.0          # 落地手段
X_DR = X_D + W_D                 # 范围列右缘
X_PR = X_P + W_P                 # 落地列右缘

Y_STU, Y_TEA, Y_ADM = 25.0, 80.0, 114.0
Y_DEPT, Y_REG = 100.0, 128.0     # 院系岗 / 教务处岗

H_NODE = 18.0                    # 主体／范围框高
H_POST = 20.0                    # 岗位框高

Y_V_TOP, Y_V_BOT = 10.0, 88.0    # 视图组
Y_V0, RH = 22.0, 11.0            # 视图行区
def vrow(i):
    return Y_V0 + RH * (i - 1) + RH / 2.0

LANE_STU, LANE_TEA, LANE_DEPT, LANE_REG = 159.0, 162.0, 165.0, 168.0

Y_PROC0, Y_PROC1 = 94.0, 166.0   # 过程组
Y_SEC0, Y_SEC1 = 172.0, 212.0    # 表级授权 / 审计
Y_BAND = 218.0                   # 底部通栏

c = Canvas()

# ---------------------------------------------------------------- 列头
for x, t in ((X_A + W_A / 2, "主体（人员表定角色）"), (X_C + W_C / 2, "岗位"),
             (X_D + W_D / 2, "数据范围"),
             (X_P + W_P / 2, "落地手段")):
    c.text(x, 4.0, t, 8.4, LINE, "center", "center", True)

# ---------------------------------------------------------------- 主体（人员表）
SUBJ = [
    (Y_STU, "学生", "student 表（角色：学生）"),
    (Y_TEA, "教师", "teacher 表（角色：教师）"),
    (Y_ADM, "教务管理员", "admin 表（角色：管理员）"),
]
for yc, name, tbl in SUBJ:
    y = yc - H_NODE / 2
    c.rect(X_A, y, W_A, H_NODE, FILL, LINE, 0.95, 1.4, z=3)
    c.text(X_A + W_A / 2, y + 7.0, name, 9.6, INK, "center", "center", True, z=5)
    c.text(X_A + W_A / 2, y + 12.6, tbl, 7.4, MUTE, "center", "center", z=5)

# 学生、教师：直接落到本人范围，不经过岗位
for yc in (Y_STU, Y_TEA):
    c.line([(X_A + W_A, yc), (X_D, yc)], EDGE, 0.9, None, 2, arrow=True)

# 教务管理员：人员表之后分两岗
c.line([(X_A + W_A, Y_ADM), (60.0, Y_ADM), (60.0, Y_DEPT), (X_C, Y_DEPT)],
       EDGE, 0.9, None, 2, arrow=True)
c.line([(X_A + W_A, Y_ADM), (60.0, Y_ADM), (60.0, Y_REG), (X_C, Y_REG)],
       EDGE, 0.9, None, 2, arrow=True)

# ---------------------------------------------------------------- 岗位（仅教务管理员）
def post_box(yc, title, sub1, sub2):
    y = yc - H_POST / 2
    c.rect(X_C, y, W_C, H_POST, "#FFFFFF", EDGE, 0.85, 1.2, z=3)
    c.text(X_C + W_C / 2, y + 6.0, title, 9.0, INK, "center", "center", True, z=5)
    c.text(X_C + W_C / 2, y + 11.0, sub1, 6.8, MUTE, "center", "center", z=5)
    c.text(X_C + W_C / 2, y + 15.0, sub2, 6.8, MUTE, "center", "center", z=5)

post_box(Y_DEPT, "院系岗", "post＝院系岗", "college_code 限本院系")
post_box(Y_REG, "教务处岗", "post＝教务处岗", "college_code 为空")

# ---------------------------------------------------------------- 数据范围
def scope_box(yc, title, sub):
    y = yc - H_NODE / 2
    c.rect(X_D, y, W_D, H_NODE, "#FFFFFF", EDGE, 0.85, 1.2, z=3)
    c.text(X_D + W_D / 2, y + 6.6, title, 9.2, INK, "center", "center", True, z=5)
    c.text(X_D + W_D / 2, y + 11.8, sub, 7.0, MUTE, "center", "center", z=5)

scope_box(Y_STU, "本人", "学号＝会话身份")
scope_box(Y_TEA, "本人授课", "教学班归属＝会话身份")
scope_box(Y_DEPT, "本院系", "college_code 条件")
scope_box(Y_REG, "全校", "无院系条件＝全校")

# 岗位 → 范围
for yc in (Y_DEPT, Y_REG):
    c.line([(X_C + W_C, yc), (X_D, yc)], EDGE, 0.9, None, 2, arrow=True)

# ---------------------------------------------------------------- 视图组
VIEWS = [
    ("v_student_transcript", "本人 · 评教遮蔽"),
    ("v_class_schedule", "本人班级 · 教师 · 教务"),
    ("v_teacher_roster", "本人授课"),
    ("v_dept_teaching_class", "本院系 · 院系岗"),
    ("v_pending_approval", "院系岗 · 教务处岗"),
    ("v_room_schedule", "教务管理员 · 教师只读"),
]
c.rect(X_P, Y_V_TOP, W_P, Y_V_BOT - Y_V_TOP, GREENF, GREEN, 0.95, 0, z=2)
c.rect(X_P, Y_V_TOP, W_P, 12.0, GREEN, GREEN, 0, 0, z=3)
c.text(X_P + W_P / 2, Y_V_TOP + 5.0, "视图", 9.4, "white", "center", "center", True, z=5)
c.text(X_P + W_P / 2, Y_V_TOP + 9.6, "行级裁剪在视图内完成，读到的是被裁过的行",
       6.6, "#C9E4D6", "center", "center", z=5)
for i, (name, rng) in enumerate(VIEWS, start=1):
    yy = vrow(i)
    if i > 1:
        c.line([(X_P + 1.6, Y_V0 + RH * (i - 1)), (X_PR - 1.6, Y_V0 + RH * (i - 1))],
               "#C9DFD2", 0.5, None, 3)
    c.text(X_P + 3.4, yy - 1.9, name, 7.6, INK, "left", "center", mono=True, z=5)
    c.text(X_PR - 3.4, yy + 2.3, rng, 7.4, MUTE, "right", "center", z=5)

# ---------------------------------------------------------------- 范围 → 三类手段（总线）
# 一个数据范围决定这一侧能用的视图、过程与表级授权，所以画成一条总线分三支，
# 不逐条连视图，避免"过程组一条线都没有"。
X_BUS = 166.0
SCOPES = [(Y_STU, "本人"), (Y_TEA, "本人授课"), (Y_DEPT, "本院系"), (Y_REG, "全校")]
for yc, _ in SCOPES:
    c.line([(X_DR, yc), (X_BUS, yc)], EDGE, 0.9, None, 2)
c.line([(X_BUS, Y_STU), (X_BUS, Y_SEC0 + 19.0)], EDGE, 0.9, None, 2)
for yc in ((Y_V_TOP + Y_V_BOT) / 2, (Y_PROC0 + Y_PROC1) / 2, Y_SEC0 + 19.0):
    c.line([(X_BUS, yc), (X_P, yc)], EDGE, 0.9, None, 2, arrow=True)

# ---------------------------------------------------------------- 过程组
PROCS = [
    ("sp_enroll", "选课：判资格与容量"),
    ("sp_withdraw", "退选：作废占用"),
    ("sp_occupy", "占用登记与作废（调课、停课生效）"),
    ("sp_submit_grades", "整表校验、置已提交"),
    ("sp_publish_grades", "整班发布、写发布时间"),
    ("sp_apply_change", "改分与异动生效"),
    ("sp_approve", "审批推进、联动状态"),
    ("sp_grad_audit", "毕业资格核算"),
]
c.rect(X_P, Y_PROC0, W_P, Y_PROC1 - Y_PROC0, GREENF, GREEN, 0.95, 0, z=2)
c.rect(X_P, Y_PROC0, W_P, 12.0, GREEN, GREEN, 0, 0, z=3)
c.text(X_P + W_P / 2, Y_PROC0 + 5.0, "存储过程", 9.4, "white", "center", "center",
       True, z=5)
c.text(X_P + W_P / 2, Y_PROC0 + 9.6, "业务账号只执行过程，写不直接落表",
       6.6, "#C9E4D6", "center", "center", z=5)
COLX = (X_P + 3.0, X_P + 33.0)
for i, (name, use) in enumerate(PROCS):
    cx = COLX[i % 2]
    cy = Y_PROC0 + 12.0 + 12.5 * (i // 2)
    c.text(cx, cy + 5.4, name, 7.6, INK, "left", "center", mono=True, z=5)
    c.text(cx, cy + 9.6, use, 7.4, MUTE, "left", "center", z=5)
c.line([(X_P + 1.6, 156.0), (X_PR - 1.6, 156.0)], "#C9DFD2", 0.5, None, 3)
_w = text_w("trg_*_immutable", 7.0, mono=True)
c.text(X_P + 3.0, 159.4, "trg_*_immutable", 7.0, INK, "left", "center", mono=True, z=5)
c.text(X_P + 3.0 + _w, 159.4, "（触发器）", 7.0, MUTE, "left", "center", z=5)
c.text(X_P + 3.0, 163.0, "拒绝更新或删除审批记录、已发布成绩", 7.0, MUTE, "left",
       "center", z=5)

# ---------------------------------------------------------------- 表级授权组 / 审计
X_SEC, W_SEC = X_P, 28.0
c.rect(X_SEC, Y_SEC0, W_SEC, Y_SEC1 - Y_SEC0, GREENF, GREEN, 0.9, 1.2, z=2)
c.text(X_SEC + 2.8, Y_SEC0 + 9.0, "表级授权", 9.0, INK, "left", "center", True, z=5)
SEC = ["只授予视图与过程", "视图：读权限", "过程：执行权限"]
for i, s in enumerate(SEC):
    c.text(X_SEC + 2.8, Y_SEC0 + 17.4 + 6.8 * i, s, 7.2, MUTE if i == 0 else INK,
           "left", "center", z=5)

X_AU, W_AU = X_P + 32.0, X_PR - (X_P + 32.0)
c.rect(X_AU, Y_SEC0, W_AU, Y_SEC1 - Y_SEC0, "#FFFFFF", GREEN, 0.9, 1.2, z=2)
c.text(X_AU + 2.8, Y_SEC0 + 10.0, "审计", 9.0, INK, "left", "center", True, z=5)
AU = ["audit_log 业务事件", "只追加 · 导出留痕", "日志脱敏"]
for i, s in enumerate(AU):
    c.text(X_AU + 2.8, Y_SEC0 + 16.6 + 6.4 * i, s, 7.2, INK, "left", "center", z=5)

# 审计与三组并列：留痕由业务写入过程承担，不画连线，避免长出线外的浮线

# ---------------------------------------------------------------- 受控表（不获授权）
c.rect(0.0, 176.0, 126.0, 22.0, "#FFFFFF", GREY, 0.8, 1.2, z=2)
c.text(4.0, 182.4, "受控表（不授予业务账号）", 9.0, INK, "left", "center", True, z=5)
c.text(4.0, 189.6, "修读 · 成绩 · 审批 · 占用 · 日志等参与跨表一致或并发判定的核心表",
       7.4, MUTE, "left", "center", z=5)
c.line([(126.0, 188.4), (X_SEC, 188.4)], GREY, 0.9, (0, (2.6, 1.8)), 2)
c.cross_marker(150.0, 188.4, 2.0, GREY, 6)
c.text(150.0, 194.2, "不授予业务账号", 7.0, "#8A5A00", "center", "center", halo=True, z=7)

c.save(str(OUT), pad=2.6)
