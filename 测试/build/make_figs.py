# -*- coding: utf-8 -*-
"""生成数据库测试文档的决策表、边界值分析和成绩提交场景图。"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle
from matplotlib.path import Path as PlotPath

OUT = Path(__file__).resolve().parent.parent / "图"
DPI = 220
BLACK, GRAY, LIGHT = "#000000", "#555555", "#efefef"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]


def save_figure(fig, filename):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / filename, dpi=DPI, facecolor="white")
    plt.close(fig)
    print("写出", filename)


def decision_table():
    # 校验顺序见 sp_check_classroom 和 sp_install_session。
    checks = [
        ("楼栋、教室均可用且教室类型允许排课", "教室不可排", "KC-12"),
        ("教室容量覆盖开放名额和排课人数", "容量不足", "KC-11\nFH-02"),
        ("教室满足本班的多媒体要求", "多媒体不符", "FH-03"),
        ("时段符合校历、周型和节次定义", "时段无效", "FH-06\n（时段预检）"),
        ("教师在职，首次上课当天授课资格有效", "资格不符", "KC-24\nFH-04"),
        ("教师已承担该教学班", "未承担本班", "未单独验证"),
        ("教室在该时段无冲突", "教室冲突", "KC-08"),
        ("任课教师在该时段无冲突", "教师冲突", "KC-09"),
        ("相关行政班在该时段无冲突", "行政班冲突", "KC-10"),
        ("已选学生在该时段无冲突", "学生冲突", "未单独验证"),
    ]
    # 每列对应第一个失败的条件，最后一列对应全部通过。
    rule_count = len(checks) + 1
    label_width, rule_width = 4.2, 1.0
    header_height, check_height, result_height, case_height = 0.57, 0.46, 0.82, 0.76
    width = label_width + rule_width * rule_count
    height = header_height + check_height * len(checks) + result_height + case_height

    fig, ax = plt.subplots(figsize=(13.8, 6.1), dpi=DPI)
    ax.set_xlim(0, width)
    ax.set_ylim(-0.55, height + 0.05)
    ax.axis("off")

    def cell(x, y, w, h, label, *, left=False, shaded=False, bold=False, size=11.5):
        fill = LIGHT if shaded else "white"
        ax.add_patch(Rectangle((x, y), w, h, facecolor=fill, edgecolor=BLACK, lw=0.65))
        ax.text(x + (0.16 if left else w / 2), y + h / 2, label,
                ha="left" if left else "center", va="center",
                fontsize=size, weight="bold" if bold else "normal", linespacing=1.22, zorder=3)

    y = height - header_height
    cell(0, y, label_width, header_height, "检查条件／规则", left=True, shaded=True, bold=True)
    for rule in range(rule_count):
        cell(label_width + rule * rule_width, y, rule_width, header_height,
             str(rule + 1), shaded=True, bold=True)

    for i, (condition, _, _) in enumerate(checks):
        y -= check_height
        cell(0, y, label_width, check_height, condition, left=True)
        for rule in range(rule_count):
            value = "Y" if i < rule else "N" if i == rule else "–"
            cell(label_width + rule * rule_width, y, rule_width, check_height, value, bold=value == "N")

    result_y = case_height
    cell(0, result_y, label_width, result_height, "排课结果", left=True, shaded=True, bold=True)
    cell(0, 0, label_width, case_height, "对应用例", left=True, shaded=True, bold=True)
    outcomes = [(f"拒绝\n{reason}", case) for _, reason, case in checks]
    outcomes.append(("成功\n写入安排", "KC-07"))
    for rule, (outcome, case) in enumerate(outcomes):
        x = label_width + rule * rule_width
        cell(x, result_y, rule_width, result_height, outcome, shaded=True, size=10.0)
        cell(x, 0, rule_width, case_height, case, size=9.8)

    ax.add_patch(Rectangle((0, 0), width, height, facecolor="none", edgecolor=BLACK,
                           lw=1.05, clip_on=False, zorder=4))
    ax.text(0, -0.31, "Y  满足条件     N  不满足条件     –  条件取值不影响本规则",
            ha="left", va="center", fontsize=10.5, color=GRAY)
    fig.subplots_adjust(left=0.025, right=0.975, top=0.975, bottom=0.025)
    save_figure(fig, "图T-1_排课冲突决策表.png")


def boundary():
    # 各行只标用例实际取到的边界值和紧邻的越界值。
    samples = [
        ("总评成绩", "CJ-24", ("−0.1", "0", "100", "100.1")),
        ("起始节次", "YS-14", ("0", "1", "14", "15")),
        ("周次区间", "YS-15", ("起始周 0", "起始周 1", "结束周 26", "结束周 27")),
    ]
    x_low_out, x_low, x_high, x_high_out = points = (4.30, 5.88, 9.12, 10.70)
    break_left, break_right = 7.32, 7.68
    valid_marker = dict(marker="o", markersize=8.5, markerfacecolor="white", markeredgewidth=1.4)
    invalid_marker = dict(marker="x", markersize=8.5, markeredgewidth=1.8)

    fig, ax = plt.subplots(figsize=(10.8, 5.25), dpi=DPI)
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 4.62)
    ax.axis("off")

    ax.plot(0.30, 4.24, color=BLACK, **valid_marker)
    ax.text(0.54, 4.24, "入库通过", va="center", fontsize=11)
    ax.plot(2.20, 4.24, color=BLACK, **invalid_marker)
    ax.text(2.44, 4.24, "越界被拒", va="center", fontsize=11)
    ax.text(11.49, 4.24, "横轴断轴示意", ha="right", va="center", color=GRAY, fontsize=10.5)

    for (field, case, labels), y in zip(samples, (3.43, 2.18, 0.95)):
        ax.text(0.30, y + 0.12, field, ha="left", va="center", weight="bold", fontsize=13)
        ax.text(0.30, y - 0.20, case, ha="left", va="center", color=GRAY, fontsize=11)

        for start, end in ((x_low, break_left), (break_right, x_high)):
            ax.add_patch(Rectangle((start, y - 0.19), end - start, 0.38, facecolor=LIGHT, edgecolor="none"))
        ax.hlines(y, x_low_out - 0.57, break_left, color=BLACK, lw=1.05)
        ax.hlines(y, break_right, x_high_out + 0.57, color=BLACK, lw=1.05)
        for x in (break_left, break_right):
            ax.plot([x - 0.055, x + 0.055], [y - 0.11, y + 0.11], color=BLACK, lw=1.05)

        ax.plot([x_low, x_high], [y, y], linestyle="none", color=BLACK, **valid_marker, zorder=4)
        ax.plot([x_low_out, x_high_out], [y, y], linestyle="none", color=BLACK, **invalid_marker, zorder=4)
        for x, label in zip(points, labels):
            ax.text(x, y - 0.33, label, ha="center", va="top", fontsize=11.5)

    ax.text(7.5, 0.13, "两个周次边界来自同一条有效区间",
            ha="center", va="center", color=GRAY, fontsize=10)
    fig.subplots_adjust(left=0.024, right=0.98, top=0.99, bottom=0.025)
    save_figure(fig, "图T-2_边界值分析.png")


def scenario():
    fig, ax = plt.subplots(figsize=(12.7, 11.1), dpi=DPI)
    ax.set_xlim(0, 15.55)
    ax.set_ylim(0, 19.15)
    ax.axis("off")

    main_x, side_x, retry_x = 6.30, 12.45, 1.83
    main_width, side_width, retry_width = 4.40, 5.66, 3.04
    box_h, diamond_h, diamond_w = 1.03, 1.19, 4.10
    main_left, main_right = main_x - main_width / 2, main_x + main_width / 2
    judge_left, judge_right = main_x - diamond_w / 2, main_x + diamond_w / 2
    side_left, retry_right = side_x - side_width / 2, retry_x + retry_width / 2

    def process(x, y, width, title, detail="", height=box_h):
        ax.add_patch(Rectangle((x - width / 2, y - height / 2), width, height,
                               facecolor="white", edgecolor=BLACK, lw=1.1, zorder=2))
        title_y = y + (0.18 * len(detail.splitlines()) if detail else 0)
        ax.text(x, title_y, title, ha="center", va="center", weight="bold", fontsize=11.8, zorder=3)
        if detail:
            ax.text(x, y - 0.19, detail, ha="center", va="center", fontsize=10.6,
                    linespacing=1.27, zorder=3)

    def decision(y, label):
        outline = [(main_x, y + diamond_h / 2), (judge_right, y),
                   (main_x, y - diamond_h / 2), (judge_left, y)]
        ax.add_patch(Polygon(outline, facecolor=LIGHT, edgecolor=BLACK, lw=1.1, zorder=2))
        ax.text(main_x, y, label, ha="center", va="center", fontsize=10.9, weight="bold",
                linespacing=1.05, zorder=3)

    def flow(points, label="", at=None, optional=False):
        ax.add_patch(FancyArrowPatch(path=PlotPath(points), arrowstyle="-|>", mutation_scale=11,
                                     color=BLACK, lw=1.12, linestyle="--" if optional else "-",
                                     zorder=1))
        if label:
            ax.text(*at, label, ha="center", va="center", fontsize=9.8, zorder=3)

    record_y, submit_y, check_y, review_y, dept_y, office_y = 18.35, 16.88, 15.35, 13.70, 12.08, 10.48
    gate_y, ready_y, publish_y, query_y, evaluation_y, visible_y = 8.82, 7.18, 5.62, 4.08, 2.43, 0.85

    process(main_x, record_y, main_width, "任课教师录入正考成绩明细", "登分状态为已录")
    process(main_x, submit_y, main_width, "任课教师整班提交")
    decision(check_y, "提交校验通过？")
    process(main_x, review_y, main_width, "计算总评并将成绩置为已提交", "创建待审的成绩审核申请")
    decision(dept_y, "院系岗初审同意？")
    decision(office_y, "教务处岗终审同意？")
    decision(gate_y, "整班成绩审核已通过？")
    decision(ready_y, "待发布成绩与\n有效修读名单相符？")
    process(main_x, publish_y, main_width, "整班发布并写入发布时间", "CJ-20")
    process(main_x, query_y, main_width, "学生查询本人成绩单")
    decision(evaluation_y, "本次修读的评教已完成？")
    process(main_x, visible_y, main_width, "显示已发布的分数与绩点", "CJ-01")

    steps = [
        (record_y, box_h, ""), (submit_y, box_h, ""), (check_y, diamond_h, "是"),
        (review_y, box_h, ""), (dept_y, diamond_h, "是"), (office_y, diamond_h, "是"),
        (gate_y, diamond_h, "是"), (ready_y, diamond_h, "是"), (publish_y, box_h, ""), (query_y, box_h, ""),
        (evaluation_y, diamond_h, "是"), (visible_y, box_h, ""),
    ]
    for (upper, upper_h, label), (lower, lower_h, _) in zip(steps, steps[1:]):
        start, end = upper - upper_h / 2, lower + lower_h / 2
        flow([(main_x, start), (main_x, end)], label, (main_x + 0.33, (start + end) / 2))

    process(side_x, check_y, side_width, "拒绝提交",
            "权重合计不等于 100%　CJ-19\n必录成绩明细缺项　CJ-18", height=1.43)
    flow([(judge_right, check_y), (side_left, check_y)], "否", (8.91, check_y + 0.20))

    returned_y, returned_h = (dept_y + office_y) / 2, 2.35
    process(retry_x, returned_y, retry_width, "退回本轮申请",
            "保留原审核申请\n整班正考成绩恢复已录", height=returned_h)
    for y in (dept_y, office_y):
        flow([(judge_left, y), (retry_right, y)], "退回", (3.91, y + 0.20))
    process(retry_x, check_y, retry_width, "教师核对或更正成绩", "重新提交　CJ-22")
    flow([(retry_x, returned_y + returned_h / 2), (retry_x, check_y - box_h / 2)])
    flow([(retry_x, check_y + box_h / 2), (retry_x, submit_y), (main_left, submit_y)])

    early_y = office_y + 0.07
    process(side_x, early_y, side_width, "未通过审核时尝试发布",
            "直接尝试　CJ-21\n终审退回后尝试　CJ-23", height=1.43)
    process(side_x, (gate_y + ready_y) / 2, side_width, "拒绝发布", height=2.22)
    approach_y = gate_y + 0.27
    approach_x = judge_right - diamond_w * (approach_y - gate_y) / diamond_h
    flow([(side_left, early_y), (8.88, early_y), (8.88, approach_y), (approach_x, approach_y)])
    for y in (gate_y, ready_y):
        flow([(judge_right, y), (side_left, y)], "否", (8.91, y - 0.22))

    change_h = 1.43
    process(side_x, publish_y, side_width, "教师另提改分申请",
            "两级审批，终审同意后生效\nCJ-15、FH-21", height=change_h)
    flow([(main_right, publish_y), (side_left, publish_y)], "需改分", (9.08, publish_y + 0.23),
         optional=True)
    repeat_y = query_y - 0.22
    process(side_x, repeat_y, side_width, "拒绝重复审批已办结的改分单", "CJ-16")
    change_end, repeat_start = publish_y - change_h / 2, repeat_y + box_h / 2
    flow([(side_x, change_end), (side_x, repeat_start)],
         "若再次终审", (side_x + 0.72, (change_end + repeat_start) / 2), optional=True)

    process(side_x, evaluation_y, side_width, "遮蔽分数与绩点", "CJ-02")
    flow([(judge_right, evaluation_y), (side_left, evaluation_y)], "否", (8.91, evaluation_y + 0.20))

    fig.subplots_adjust(left=0.022, right=0.978, top=0.987, bottom=0.017)
    save_figure(fig, "图T-3_成绩提交流程场景.png")


if __name__ == "__main__":
    decision_table()
    boundary()
    scenario()
