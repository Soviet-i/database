# -*- coding: utf-8 -*-
"""生成测试方法的三张图：决策表、边界值分析、场景法。

版式沿用仓库约定：黑白、无阴影、白底黑框，字体 Microsoft YaHei。
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

OUT = Path(__file__).resolve().parent.parent / "图"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

BLACK, GRAY, LIGHT = "#000000", "#666666", "#ededed"


# ---------------------------------------------------------------- 图 T-1 决策表
def decision_table():
    conds = [
        "C1　教师具备该课程的授课资格",
        "C2　教室可用，类型与设备满足排课要求",
        "C3　教室容量覆盖开放名额",
        "C4　教室在该时段空闲",
        "C5　授课教师在该时段空闲",
        "C6　学生班级在该时段空闲",
    ]
    acts = [
        "A1　排课成功（写入上课安排，教室、教师、班级课表同步可见）",
        "A2　拒绝：教师无授课资格",
        "A3　拒绝：教室不可用或类型不允许排课",
        "A4　拒绝：教室容量不足",
        "A5　拒绝：时间资源冲突（教室）",
        "A6　拒绝：时间资源冲突（教师）",
        "A7　拒绝：时间资源冲突（班级）",
    ]
    # 七条规则：每条只在"第一个不满足的条件"处分叉，其余为无关项
    # 顺序与 sp_schedule_class 的校验次序一致
    rules = [  # (六个条件项, 触发动作下标, 用例号)
        (["N", "-", "-", "-", "-", "-"], 1, "KC-24"),
        (["Y", "N", "-", "-", "-", "-"], 2, "KC-12"),
        (["Y", "Y", "N", "-", "-", "-"], 3, "KC-11"),
        (["Y", "Y", "Y", "N", "-", "-"], 4, "KC-08"),
        (["Y", "Y", "Y", "Y", "N", "-"], 5, "KC-09"),
        (["Y", "Y", "Y", "Y", "Y", "N"], 6, "KC-10"),
        (["Y", "Y", "Y", "Y", "Y", "Y"], 0, "KC-07"),
    ]

    gw, tw, cw = 0.62, 3.46, 1.13          # 桩名列 / 条件动作列 / 规则列
    n = len(rules)
    head, rh_c, rh_a, rh_case = 0.52, 0.46, 0.44, 0.46
    W = gw + tw + cw * n
    H = head + rh_c * len(conds) + rh_a * len(acts) + rh_case

    fig, ax = plt.subplots(figsize=(13.0, 13.0 * H / W), dpi=200)
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")

    def box(x, y, w, h, text="", size=10.5, weight="normal", fill="white", ha="left",
            va="center", pad=0.10):
        ax.add_patch(Rectangle((x, y), w, h, facecolor=fill, edgecolor=BLACK, lw=0.75, zorder=1))
        if text:
            ax.text(x + (pad if ha == "left" else w / 2), y + h / 2, text,
                    ha=ha, va=va, fontsize=size, weight=weight, zorder=2)

    # 表头：左上合并成一格，右侧只写规则序号
    box(0, H - head, gw + tw, head, fill="white")
    for j in range(n):
        box(gw + tw + cw * j, H - head, cw, head, str(j + 1), size=12,
            weight="bold", fill="white", ha="center")

    y = H - head
    cond_top = y
    for i, c in enumerate(conds):
        y -= rh_c
        box(gw, y, tw, rh_c, c)
        for j, (vals, _, _) in enumerate(rules):
            v = vals[i]
            box(gw + tw + cw * j, y, cw, rh_c, v, size=11, ha="center",
                weight="bold" if v != "-" else "normal")
    cond_bottom = y

    act_top = y
    for i, a in enumerate(acts):
        y -= rh_a
        box(gw, y, tw, rh_a, a)
        for j, (_, act_idx, _) in enumerate(rules):
            box(gw + tw + cw * j, y, cw, rh_a, "√" if act_idx == i else "", size=12, ha="center")
    act_bottom = y

    # 对应用例行：左侧桩名列与文字列合并成一格
    y -= rh_case
    box(0, y, gw + tw, rh_case, "对应测试用例", weight="bold")
    for j, (_, _, case) in enumerate(rules):
        box(gw + tw + cw * j, y, cw, rh_case, case, size=10.5, ha="center")

    # 左侧竖排桩名（跨行合并）
    for label, top, bottom in (("条件桩", cond_top, cond_bottom),
                               ("动作桩", act_top, act_bottom)):
        ax.add_patch(Rectangle((0, bottom), gw, top - bottom,
                               facecolor="white", edgecolor=BLACK, lw=0.75, zorder=1))
        ax.text(gw / 2, (top + bottom) / 2, "\n".join(label), ha="center", va="center",
                fontsize=10.5, weight="bold", linespacing=1.22, zorder=2)

    # 表格上下外框、表头分界、条件与动作两段分界、动作与用例行分界，一律用粗线
    for yy in (H, H - head, cond_bottom, act_bottom, 0):
        ax.plot([0, W], [yy, yy], color=BLACK, lw=2.4, solid_capstyle="butt",
                zorder=3, clip_on=False)

    fig.subplots_adjust(left=0.008, right=0.995, top=0.995, bottom=0.008)

    path = OUT / "图T-1_排课冲突决策表.png"
    fig.savefig(path, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.10)
    plt.close(fig)
    print("写出", path.name)


# ---------------------------------------------------------------- 图 T-2 边界值
def boundary():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.2, 5.6), dpi=200,
                                   gridspec_kw={"width_ratios": [1.18, 1]})

    # (a) 一维：成绩 0～100，断轴示意（相邻边界值在真实刻度上分不开）
    ax1.set_xlim(-1.0, 10.4)
    ax1.set_ylim(-0.72, 0.30)
    ax1.axis("off")

    xs = {"Min-": 0.0, "Min": 1.0, "Min+": 2.0, "Nom": 4.9, "Max-": 7.8, "Max": 8.8, "Max+": 9.8}
    vals = {"Min-": "-0.1", "Min": "0", "Min+": "0.1", "Nom": "60", "Max-": "99.9",
            "Max": "100", "Max+": "100.1"}
    bad = {"Min-", "Max+"}

    ax1.add_patch(Rectangle((xs["Min"], -0.15), xs["Max"] - xs["Min"], 0.30,
                            facecolor=LIGHT, edgecolor="none", zorder=1))
    ax1.plot([-0.55, 10.35], [0, 0], color=BLACK, lw=1.2, zorder=2)

    for bx in (3.35, 6.35):
        for dx in (-0.05, 0.05):
            ax1.plot([bx + dx - 0.07, bx + dx + 0.07], [-0.21, 0.21],
                     color=BLACK, lw=1.0, zorder=3)

    for name, x in xs.items():
        if name in bad:
            ax1.plot([x], [0], marker="X", markersize=12, color=BLACK, zorder=5)
        else:
            ax1.plot([x], [0], marker="o", markersize=10, markerfacecolor="white",
                     markeredgecolor=BLACK, markeredgewidth=1.5, zorder=5)
        ax1.text(x, -0.30, f"{name}\n{vals[name]}", ha="center", va="top",
                 fontsize=9.5, weight="bold", linespacing=1.5)

    ax1.set_title("")

    # (b) 二维：本周次 × 节次，单缺陷假设
    ax2.set_xlim(-1.6, 27.6)
    ax2.set_ylim(-1.7, 15.6)
    ax2.set_aspect("equal", adjustable="box")
    ax2.add_patch(Rectangle((1, 1), 25, 13, facecolor=LIGHT, edgecolor=BLACK, lw=1.1, zorder=1))
    ax2.text(13.5, 10.4, "有效输入域", ha="center", va="center",
             fontsize=11, weight="bold", zorder=3)

    for x, y in [(13, 1), (13, 2), (13, 7), (13, 13), (13, 14),
                 (1, 7), (2, 7), (25, 7), (26, 7)]:
        ax2.plot([x], [y], marker="o", markersize=8.5, markerfacecolor="white",
                 markeredgecolor=BLACK, markeredgewidth=1.3, zorder=4)
    for x, y in [(13, 0), (13, 15), (0, 7), (27, 7)]:
        ax2.plot([x], [y], marker="X", markersize=10, color=BLACK, zorder=4)

    ax2.set_xlabel("起始周（1–26）", fontsize=10.5)
    ax2.set_ylabel("起始节次（1–14）", fontsize=10.5)
    ax2.set_xticks([1, 13, 26])
    ax2.set_yticks([1, 7, 14])
    ax2.tick_params(labelsize=9.5)
    for s in ("top", "right"):
        ax2.spines[s].set_visible(False)
    ax2.set_title("")

    # 两个面板的标题放在同一高度，避免因纵横比不同而一高一低
    fig.subplots_adjust(left=0.048, right=0.99, top=0.885, bottom=0.10, wspace=0.15)
    fig.text(ax1.get_position().x0, 0.945,
             "（a）总评成绩的一维边界值（有效域 0–100，横轴断轴示意）",
             fontsize=11.5, weight="bold", va="center")
    fig.text(ax2.get_position().x0, 0.945,
             "（b）周次 × 节次的二维边界值（单缺陷假设；○ 有效点，× 越界点）",
             fontsize=11.5, weight="bold", va="center")

    path = OUT / "图T-2_边界值分析.png"
    fig.savefig(path, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.10)
    plt.close(fig)
    print("写出", path.name)


# ---------------------------------------------------------------- 图 T-3 场景法
def scenario():
    spine = [
        ("①", "教师录入成绩明细\nentry_status＝已录"),
        ("②", "整班提交\nsp_submit_grades"),
        ("③", "系统校验\n权重合计、缺项、总评非空"),
        ("④", "生成待审审批单\nbiz_type＝10"),
        ("⑤", "院系岗初审"),
        ("⑥", "教务处岗终审通过"),
        ("⑦", "发布成绩\n写 pub_time"),
        ("⑧", "学生成绩单可见\nv_student_transcript"),
    ]
    alts = [  # (源步骤下标, 备选流名, 场景号与用例号, 纵向位置)
        (2, "B1　存在缺项，提交被拒", "S2　CJ-18", 0.800),
        (2, "B2　权重合计≠10000，提交被拒", "S3　CJ-19", 0.720),
        (4, "B3　退回恢复已录，允许重提", "S4　CJ-22／CJ-23", 0.570),
        (4, "B4　单据已办结仍重复审批", "S5　CJ-16", 0.487),
        (6, "B5　未过审核就发布，被拒", "S6　CJ-21", 0.360),
        (6, "B6　已发布要改分，走申请审批", "S7　CJ-15／CJ-12", 0.277),
        (7, "B7　未完成评教，分数被遮蔽", "S8　CJ-02", 0.176),
    ]

    fig, ax = plt.subplots(figsize=(12.4, 7.6), dpi=200)
    ax.set_xlim(0, 1)
    ax.set_ylim(0.132, 0.968)
    ax.axis("off")

    top_y, step = 0.945, 0.104
    sx, sw = 0.035, 0.375
    ax_ = 0.535
    aw = 0.455
    bh = 0.074
    abh = 0.050

    ys = []
    for i, (num, text) in enumerate(spine):
        y = top_y - i * step
        ys.append(y)
        ax.add_patch(FancyBboxPatch((sx, y - bh), sw, bh, boxstyle="round,pad=0.004,rounding_size=0.012",
                                    facecolor="white", edgecolor=BLACK, lw=1.0, zorder=2))
        ax.text(sx + 0.020, y - bh / 2, num, ha="left", va="center", fontsize=10, weight="bold", zorder=3)
        ax.text(sx + 0.055, y - bh / 2, text, ha="left", va="center", fontsize=9.6,
                linespacing=1.3, zorder=3)
        if i:
            ax.add_patch(FancyArrowPatch((sx + sw / 2, ys[i - 1] - bh), (sx + sw / 2, y),
                                         arrowstyle="-|>", mutation_scale=11,
                                         color=BLACK, lw=1.1, zorder=2))

    for src, name, tail, ay in alts:
        ax.add_patch(FancyBboxPatch((ax_, ay - abh / 2), aw, abh,
                                    boxstyle="round,pad=0.004,rounding_size=0.010",
                                    facecolor="white", edgecolor=BLACK, lw=0.9,
                                    linestyle=(0, (4, 2)), zorder=2))
        ax.text(ax_ + 0.016, ay, name, ha="left", va="center", fontsize=9.3, zorder=3)
        ax.text(ax_ + aw - 0.014, ay, tail, ha="right", va="center",
                fontsize=9.0, weight="bold", zorder=3)
        ax.add_patch(FancyArrowPatch((sx + sw, ys[src] - bh / 2), (ax_, ay),
                                     arrowstyle="-|>", mutation_scale=10,
                                     color=BLACK, lw=0.8, linestyle=(0, (4, 2)),
                                     connectionstyle="arc3,rad=0.08", zorder=1))

    fig.subplots_adjust(left=0.018, right=0.995, top=0.995, bottom=0.010)

    path = OUT / "图T-3_成绩提交流程场景.png"
    fig.savefig(path, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.10)
    plt.close(fig)
    print("写出", path.name)


if __name__ == "__main__":
    decision_table()
    boundary()
    scenario()
