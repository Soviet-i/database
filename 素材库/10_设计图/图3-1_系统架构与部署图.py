# -*- coding: utf-8 -*-
"""图 3-1　系统架构与部署图。

画法（分层架构图的通行画法，与第 5、6 章其它图同一套配色）：
- 左侧一列深色层标，自上而下四层，底部一行部署节点；
- 层标右侧是层带，带内只放该层的构件，公共支撑用浅金强调；
- 层带右侧一列"接口适配"，再右侧一列外部系统，箭头只画一层含义：接口调用。
- 图内不写图题、不写图例、不加编号角标；每层的职责与部署归属写在图注里。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcanvas import (Canvas, INK, LINE, FILL, SOFT, HILINE, HIFILL, EDGE,
                     GREY, GREEN, GREENF, MUTE, FS, FS_S)

OUT = Path(__file__).resolve().parent / "图3-1_系统架构与部署图"

# ---------------------------------------------------------------- 尺寸
X_LBL, W_LBL = 0.0, 26.0
X0, W_BAND = 30.0, 176.0
X1 = X0 + W_BAND                 # 206
X_IF, W_IF = 210.0, 12.0         # 接口适配
X_EXT, W_EXT = 228.0, 36.0

BANDS = [                        # (y, h, 层名)
    (0.0, 17.0, "表示层"),
    (23.0, 56.0, "业务服务层"),
    (85.0, 17.0, "数据访问层"),
    (108.0, 17.0, "数据存储层"),
    (131.0, 20.0, "部署与运行"),
]

MODULES = [
    ("M1", "课程与选课"), ("M2", "考试"), ("M3", "成绩"), ("M4", "学籍"),
    ("M5", "教室"), ("M6", "教师"), ("M7", "评教"), ("M8", "毕业设计"),
]
SUPPORTS = [
    ("S1", "身份与鉴权"), ("S2", "时间安排与冲突"), ("S3", "名额占用与释放"),
    ("S4", "两级审批"), ("S5", "审计与日志"),
]
EXT = ["统一身份认证", "招生数据源", "财务缴费",
       "消息／邮件网关", "电子凭证签章", "人事系统"]
EXT_OUT = {3, 4}                 # 消息／邮件网关、电子凭证签章为出向调用，其余为入向

c = Canvas()

# ---------------------------------------------------------------- 层标与层带
for (y, h, name) in BANDS:
    deploy = name.startswith("部署")
    c.rect(X_LBL, y, W_LBL, h, "#EAF2FB" if deploy else LINE,
           LINE, 0.9 if deploy else 0, 0.0, None, 3)
    if name == "表示层":
        c.text(X_LBL + W_LBL / 2, y + h / 2 - 3.0, name, 9.6, "white",
               "center", "center", True, z=6)
        c.text(X_LBL + W_LBL / 2, y + h / 2 + 3.4, "待扩展", 7.6, "#C9D8E8",
               "center", "center", z=6)
    else:
        c.text(X_LBL + W_LBL / 2, y + h / 2, name, 9.6,
               LINE if deploy else "white", "center", "center", True, z=6)
    c.rect(X0, y, W_BAND, h, "#FBFCFE" if deploy else "#F7FAFD", LINE,
           0.7 if deploy else 0.8, 0, None, 2)

# ---------------------------------------------------------------- 表示层
# 本期列为待扩展：构件文字保留，整体用灰色弱化，与已实现的层区分开
c.box(X0 + 13, 3.0, 150, 11, "浏览器（PC／移动）· 学生、教师、教务管理员", 8.6,
      fill="#F7F8FA", edge=GREY, lw=0.7, color=MUTE, dash=(0, (3.0, 2.0)))

# ---------------------------------------------------------------- 业务服务层
# 业务模块
c.rect(X0 + 1, 26.0, 174, 24.0, "none", GREY, 0.7, 1.6, (0, (2.6, 1.8)), z=3)
c.text(X0 + 88, 29.4, "业务模块", 8.4, INK, "center", "center", True, z=6)
bx, bw, gap = X0 + 2.4, 19.6, 2.0
for i, (no, name) in enumerate(MODULES):
    x = bx + i * (bw + gap)
    c.box(x, 32.6, bw, 14.0, no, 9.0, fill="#FFFFFF", edge=LINE, lw=0.8,
          bold=True, sub=name, fs_sub=7.2, sub_color=INK)

# 公共支撑
c.rect(X0 + 1, 53.0, 174, 23.0, "none", GREY, 0.7, 1.6, (0, (2.6, 1.8)), z=3)
c.text(X0 + 88, 56.4, "公共支撑", 8.4, INK, "center", "center", True, z=6)
bx, bw, gap = X0 + 3.2, 31.6, 2.9
for i, (no, name) in enumerate(SUPPORTS):
    x = bx + i * (bw + gap)
    c.box(x, 59.6, bw, 13.6, no, 8.8, fill=HIFILL, edge=HILINE, lw=0.8,
          bold=True, sub=name, fs_sub=7.4, sub_color=INK)

# ---------------------------------------------------------------- 数据访问层
c.box(X0 + 1, 88.7, 56, 9.6, "视图", 8.8, fill="#FFFFFF", edge=LINE, lw=0.8,
      sub="按角色裁剪，读的入口", fs_sub=7.2)
c.box(X0 + 60, 88.7, 56, 9.6, "存储过程", 8.8, fill="#FFFFFF", edge=LINE, lw=0.8,
      sub="校验 · 加锁 · 写入，唯一写入口", fs_sub=7.2)
c.box(X0 + 119, 88.7, 56, 9.6, "触发器", 8.8, fill="#FFFFFF", edge=LINE, lw=0.8,
      sub="拒绝改写与删除", fs_sub=7.2)

# ---------------------------------------------------------------- 数据存储层
c.box(X0 + 1, 111.7, 85, 9.6, "InnoDB 表与索引", 8.8, fill=GREENF, edge=GREEN,
      lw=0.8, sub="全库 64 张表，承载全部写与强一致读", fs_sub=7.2)
c.box(X0 + 90, 111.7, 85, 9.6, "binlog 与快照", 8.8, fill=GREENF, edge=GREEN,
      lw=0.8, sub="归档与时间点恢复", fs_sub=7.2)

# ---------------------------------------------------------------- 部署与运行
NODES = [("访问入口", "反向代理 · 443"),
         ("应用节点 ×2", "应用实例 · 会话"),
         ("数据库主节点", "MySQL 8.0 · InnoDB"),
         ("只读从节点", "报表 · 导出"),
         ("备份存储", "全量 + binlog")]
bx, bw, gap = X0 + 1, 33.0, 2.4
for i, (name, duty) in enumerate(NODES):
    x = bx + i * (bw + gap)
    c.box(x, 135.0, bw, 12.0, name, 8.6, fill="#FFFFFF", edge=LINE, lw=0.8,
          sub=duty, fs_sub=7.0)

# ---------------------------------------------------------------- 接口适配与外部系统
c.line([(X1, 51.0), (X_IF, 51.0)], EDGE, 0.9, None, 2)
c.rect(X_IF, 23.0, W_IF, 56.0, "#FFFFFF", LINE, 0.8, 0.0, None, 3)
c.text(X_IF + W_IF / 2, 51.0, "接口适配", 8.2, INK, "center", "center", rot=90, z=6)

hy, hb, hgap = 27.0, 7.2, 1.4
for i, name in enumerate(EXT):
    y = hy + i * (hb + hgap)
    c.box(X_EXT, y, W_EXT, hb, name, 7.8, fill="#FFFFFF", edge=GREY, lw=0.7)
    if i in EXT_OUT:
        c.arrow([(X_IF + W_IF, y + hb / 2), (X_EXT, y + hb / 2)], "", color=EDGE, z=2)
    else:
        c.arrow([(X_EXT, y + hb / 2), (X_IF + W_IF, y + hb / 2)], "", color=EDGE, z=2)

c.text(X_EXT + W_EXT / 2, 22.0, "外部系统", 8.2, INK, "center", "center", True, z=6)

c.save(str(OUT))
