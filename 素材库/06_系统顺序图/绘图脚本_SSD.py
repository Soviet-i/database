# -*- coding: utf-8 -*-
"""
教务管理系统 —— 系统顺序图（SSD）绘制脚本

绘图风格完全沿用 L06 机票预定系统作业的示例脚本
（绘图脚本_SSD.py 与 绘图脚本_SSD_alt示例.py）：
  1. 系统作为黑箱，只画参与者与系统之间的跨系统边界事件；
  2. 实线箭头＝系统事件（每个事件 1:1 对应一个系统操作，见操作契约）；
  3. 虚线箭头＝返回／响应，只写参与者看得到的结果与提示（清单、编号、提示语、
     可见状态），不写实例、字段增减与内部状态枚举，这些留给操作契约；
  4. 图内标题只写编号与用例名，不标注场景限定——同一张图可能同时含 alt 分支；
  5. 组合片段用五边形标号：alt（互斥分支，操作数间虚线分隔，写 else [guard]）、
     loop（循环）、opt（可选）；alt 的事件箭头只画一次，返回按操作数逐行画，
     事件自带的 ret 不渲染，单据号一类信息写进对应的成功分支；
  6. 与示例的唯一区别：不画左侧"用例文本（场景节选）"面板——用例文本与
     操作契约已经写在正文与附录里，图上不再重复。

输出：每张图一份 300 dpi 的 PNG 与一份 SVG，文件名与正文、附录中的图片引用一致。
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle

# ---------------------------------------------------------------------------
# 基本参数（单位：mm）
# ---------------------------------------------------------------------------
MM = 1.0 / 25.4

CN_FONT = "Microsoft YaHei"
MONO_FONT = "Consolas"
LABEL_FONTS = [MONO_FONT, CN_FONT]   # ASCII 用等宽，中文自动回落到雅黑

plt.rcParams["font.sans-serif"] = [CN_FONT, "SimHei"]
plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["axes.unicode_minus"] = False

OUT = Path(__file__).resolve().parent

SYSTEM_X = 312.0
SYS_LABEL = ": 教务管理系统"

# 纵向节距：整体压扁，同时保证"标签—箭头—上一行返回"不互相压字
TITLE_FS = 14.5
ACTOR_TOP_DY = 20.0    # 参与者头顶距画布上沿（裁边后无实际影响）
SYS_TOP_DY = 24.0
BAND_GAP = 8.5         # 参与者名字底边与第一条消息之间的空隙

PLAIN_PITCH = 15.0
ALT_UNIT = 12.5
ALT_HEAD = 6.0
ALT_PAD = 7.0
ALT_TAIL = 5.0
FRAME_GAP = 8.0
FRAME_PITCH = 40.0

# 画完按内容裁边：去掉示例里给用例文本预留的左侧空白，内容自动居中
PAD_X, PAD_Y = 6.0, 5.0
FINAL_W = 322.0        # 成图统一宽度（mm），保证 43 张图同宽、字号一致

# ---------------------------------------------------------------------------
# 参与者
# ---------------------------------------------------------------------------
ACTORS = {
    "S": ": 学生",
    "T": ": 授课教师",
    "TE": ": 教师",
    "G": ": 教务管理员",
    "D": ": 教务管理员\n（院系岗）",
    "U": ": 教务管理员\n（教务处岗）",
    "AG": ": 授权教务管理员",
}

_AX = None
_FIG = None
TRUNCATED = []       # 记录被压到放不下、只能截断的文字，便于回头手工缩短


# ---------------------------------------------------------------------------
# 数据构造
# ---------------------------------------------------------------------------
def E(label, ret, alts=None, actor=0):
    """系统事件；alts 为 [(guard, 返回内容), ...]，给出时该事件用 alt 片段表达分支。"""
    return dict(kind="event", label=label, ret=ret, alts=alts, actor=actor)


def OPT(label, ret, guard="可选操作", actor=0):
    return dict(kind="opt", label=label, ret=ret, guard=guard, actor=actor)


def LOOP(label, ret, guard="批量处理", actor=0):
    return dict(kind="loop", label=label, ret=ret, guard=guard, actor=actor)


def S(no, name, actors, messages, file=None):
    return dict(no=no, name=name, actors=actors, messages=messages,
                file=file or f"SSD-{no}_{name}")


# ---------------------------------------------------------------------------
# 绘图辅助
# ---------------------------------------------------------------------------
def actor_positions(n):
    """参与者一律排在系统左侧；横向铺开，避免图右侧拥挤、左侧发空。"""
    table = {
        1: [96.0],
        2: [86.0, 138.0],
        3: [76.0, 124.0, 172.0],
        4: [70.0, 112.0, 154.0, 196.0],
    }
    if n in table:
        return table[n]
    span = 126.0
    return [70.0 + span * i / max(n - 1, 1) for i in range(n)]


ACTOR_K = 0.85        # 参与者简笔画缩放（比示例略小，省纵向空间）


def actor_block_height(lines=1):
    """参与者从头顶到名字底边所占的纵向高度。"""
    k = ACTOR_K
    return 2 * 3.8 * k + 11.0 * k + 14.0 * k + 4.2 * lines


def _width_mm(text_artist):
    renderer = _FIG.canvas.get_renderer()
    bb = text_artist.get_window_extent(renderer=renderer)
    return bb.width * 25.4 / _FIG.dpi


def fit_text(x, y, s, max_w, base_fs, ha="center", va="bottom",
             weight="normal", style="normal", color="#111",
             box=True, zorder=4, min_fs=6.3):
    """画文字并把字号压到 max_w 以内；仍放不下则截断加省略号。"""
    kw = dict(ha=ha, va=va, fontsize=base_fs, fontfamily=LABEL_FONTS,
              fontweight=weight, fontstyle=style, color=color, zorder=zorder)
    if box:
        kw["bbox"] = dict(boxstyle="square,pad=0.15", fc="white", ec="none")
    t = _AX.text(x, y, s, **kw)
    fs = base_fs
    while _width_mm(t) > max_w and fs > min_fs:
        fs -= 0.25
        t.set_fontsize(fs)
    cur = s
    while _width_mm(t) > max_w and len(cur) > 6:
        cur = cur[:-1]
        t.set_text(cur + "…")
    if cur != s:
        TRUNCATED.append(s)
    return t


def draw_actor(x, top_y, label):
    k = ACTOR_K
    head_r = 3.8 * k
    head_cy = top_y - head_r
    _AX.add_patch(Circle((x, head_cy), head_r, fill=False, lw=1.15, ec="#222"))
    body_top = head_cy - head_r
    body_bot = body_top - 11.0 * k
    _AX.plot([x, x], [body_top, body_bot], color="#222", lw=1.15)
    _AX.plot([x - 7.0 * k, x + 7.0 * k],
             [body_top - 3.5 * k, body_top - 3.5 * k], color="#222", lw=1.15)
    _AX.plot([x, x - 6.0 * k], [body_bot, body_bot - 9.0 * k],
             color="#222", lw=1.15)
    _AX.plot([x, x + 6.0 * k], [body_bot, body_bot - 9.0 * k],
             color="#222", lw=1.15)
    _AX.text(x, body_bot - 14.0 * k, label, ha="center", va="top",
             fontsize=9.6, fontfamily=[CN_FONT, MONO_FONT],
             color="#111", linespacing=1.25)
    return body_bot - 14.0 * k


def draw_system_box(x, top_y, label):
    box_w, box_h = 82.0, 11.0
    _AX.add_patch(Rectangle((x - box_w / 2, top_y - box_h), box_w, box_h,
                            facecolor="white", edgecolor="#222", lw=1.1,
                            zorder=3))
    _AX.text(x, top_y - box_h / 2, label, ha="center", va="center",
             fontsize=10.2, fontfamily=[CN_FONT, MONO_FONT], zorder=4)
    return top_y - box_h


def draw_lifeline(x, y_top, y_bot):
    _AX.plot([x, x], [y_top, y_bot], color="#555", lw=0.9,
             linestyle=(0, (3.5, 2.5)), zorder=1)


def draw_event(x_from, y, label):
    _AX.annotate("", xy=(SYSTEM_X, y), xytext=(x_from, y),
                 arrowprops=dict(arrowstyle="-|>", color="#111", lw=1.25,
                                 shrinkA=0, shrinkB=0, mutation_scale=13),
                 zorder=3)
    cx = (x_from + SYSTEM_X) / 2.0
    fit_text(cx, y + 2.0, label, SYSTEM_X - x_from - 6.0, 9.2,
             ha="center", va="bottom")


def draw_return(x_to, y, label, label_cx=None, label_max_w=None):
    _AX.annotate("", xy=(x_to, y), xytext=(SYSTEM_X, y),
                 arrowprops=dict(arrowstyle="->", color="#111", lw=0.95,
                                 linestyle=(0, (4, 2.2)), shrinkA=0, shrinkB=0,
                                 mutation_scale=11),
                 zorder=3)
    if label_cx is None:
        label_cx = (x_to + SYSTEM_X) / 2.0
        label_max_w = SYSTEM_X - x_to - 6.0
    fit_text(label_cx, y + 2.0, label, label_max_w, 8.8,
             ha="center", va="bottom")


def draw_frame_box(x0, y_top, y_bot, tag):
    x1 = SYSTEM_X + 18.0
    _AX.add_patch(Rectangle((x0, y_bot), x1 - x0, y_top - y_bot,
                            fill=False, edgecolor="#333", lw=0.9, zorder=2))
    tag_w, tag_h, notch = 19.0, 8.0, 4.5
    if len(tag) > 4:
        tag_w = 22.0
    pts = [(x0, y_top), (x0 + tag_w, y_top),
           (x0 + tag_w + notch, y_top - tag_h / 2),
           (x0 + tag_w, y_top - tag_h), (x0, y_top - tag_h)]
    _AX.add_patch(Polygon(pts, closed=True, facecolor="white",
                          edgecolor="#333", lw=0.9, zorder=3))
    _AX.text(x0 + tag_w / 2, y_top - tag_h / 2, tag, ha="center", va="center",
             fontsize=8.0, fontfamily=LABEL_FONTS, zorder=4)
    return tag_w, tag_h, notch


def draw_fragment(tag, label, y_top, y_bot, x0):
    tag_w, tag_h, notch = draw_frame_box(x0, y_top, y_bot, tag)
    if label:
        left = x0 + tag_w + notch + 4.0
        fit_text(left, y_top - tag_h / 2, label, SYSTEM_X + 18.0 - left - 6.0,
                 8.6, ha="left", va="center", style="italic")


def draw_alt_block(x_actor, y_event, label, alts):
    """alt 片段：系统事件只发送一次，框内每个操作数一行返回。"""
    draw_event(x_actor, y_event, label)
    x0 = x_actor - 26.0
    frame_top = y_event - ALT_HEAD
    rets = [frame_top - ALT_PAD - ALT_UNIT * i for i in range(len(alts))]
    frame_bot = rets[-1] - ALT_TAIL
    tag_w, tag_h, notch = draw_frame_box(x0, frame_top, frame_bot, "alt")
    x1 = SYSTEM_X + 18.0

    for i, (guard, ret) in enumerate(alts):
        if i == 0:
            gx = x0 + tag_w + notch + 4.0
            g = fit_text(gx, rets[i] + 2.0, guard, x1 - gx - 8.0, 8.6,
                         ha="left", va="bottom", style="italic")
        else:
            gx = x0 + 4.0
            dy = rets[i] + ALT_UNIT / 2.0
            _AX.plot([x0, x1], [dy, dy], color="#555", lw=0.9,
                     linestyle=(0, (5, 3)), zorder=2)
            g = fit_text(gx, rets[i] + 2.0, f"else {guard}", x1 - gx - 8.0,
                         8.6, ha="left", va="bottom", style="italic")
        # 返回内容居中排在监护条件右侧，长框里也不会挤在一角
        left = gx + _width_mm(g) + 5.0
        right = x1 - 5.0
        draw_return(x_actor, rets[i], ret,
                    label_cx=(left + right) / 2.0,
                    label_max_w=max(right - left, 20.0))


# ---------------------------------------------------------------------------
# 版面计算与渲染
# ---------------------------------------------------------------------------
def pitch_of(msg):
    if msg["kind"] == "event" and msg["alts"]:
        return (ALT_HEAD + ALT_PAD + ALT_UNIT * (len(msg["alts"]) - 1)
                + ALT_TAIL + FRAME_GAP)
    if msg["kind"] == "event":
        return PLAIN_PITCH
    return FRAME_PITCH


def _tight_bbox(ax, fig):
    """所有已绘元素在数据坐标下的包围盒（用于裁掉四周空白）。"""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    skip = {id(ax.patch)} | {id(s) for s in ax.spines.values()}
    xs0 = ys0 = float("inf")
    xs1 = ys1 = float("-inf")
    for art in ax.get_children():
        if id(art) in skip or not art.get_visible():
            continue
        try:
            bb = art.get_window_extent(renderer=renderer)
        except Exception:
            continue
        if bb is None or bb.width <= 0 or bb.height <= 0:
            continue
        (ax0, ay0) = inv.transform((bb.x0, bb.y0))
        (ax1, ay1) = inv.transform((bb.x1, bb.y1))
        xs0, ys0 = min(xs0, ax0), min(ys0, ay0)
        xs1, ys1 = max(xs1, ax1), max(ys1, ay1)
    return xs0, ys0, xs1, ys1


def render(meta):
    global _AX, _FIG

    pitches = [pitch_of(m) for m in meta["messages"]]
    band_h = sum(pitches)

    lines = max(ACTORS[k].count("\n") + 1 for k in meta["actors"])
    band_top = ACTOR_TOP_DY + actor_block_height(lines) + BAND_GAP

    H = band_top + band_h + 10.0
    W = 380.0                    # 绘制用画布，画完按内容裁边

    fig = plt.figure(figsize=(W * MM, H * MM), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor("white")
    _AX, _FIG = ax, fig

    n = len(meta["actors"])
    xs = actor_positions(n)
    bottoms = []
    for key, x in zip(meta["actors"], xs):
        bottoms.append(draw_actor(x, H - ACTOR_TOP_DY, ACTORS[key]))
    sys_bottom = draw_system_box(SYSTEM_X, H - SYS_TOP_DY, SYS_LABEL)

    y = H - band_top
    lowest = y

    for msg, pitch in zip(meta["messages"], pitches):
        ax_actor = xs[msg["actor"]]
        kind = msg["kind"]

        if kind == "event" and not msg["alts"]:
            draw_event(ax_actor, y, msg["label"])
            draw_return(ax_actor, y - 8.0, msg["ret"])
            lowest = y - 8.0
            y -= pitch
            continue

        if kind == "event":            # alt：事件只发一次，返回按监护条件分支
            draw_alt_block(ax_actor, y, msg["label"], msg["alts"])
            lowest = y - (ALT_HEAD + ALT_PAD + ALT_UNIT * (len(msg["alts"]) - 1))
            y -= pitch
            continue

        # loop / opt：片段内含一次事件与一次返回
        frame_top = y - 6.0
        draw_event(ax_actor, y - 20.0, msg["label"])
        draw_return(ax_actor, y - 28.0, msg["ret"])
        draw_fragment(kind, msg["guard"], frame_top, y - 33.0, ax_actor - 26.0)
        lowest = y - 28.0
        y -= pitch

    bottom_y = lowest - 5.0
    for x, b in zip(xs, bottoms):
        draw_lifeline(x, b, bottom_y)
    draw_lifeline(SYSTEM_X, sys_bottom, bottom_y)

    # ---- 裁边 + 居中：去掉左侧空白，四周留白相等 ----
    bx0, by0, bx1, by1 = _tight_bbox(ax, fig)
    X0, X1 = bx0 - PAD_X, bx1 + PAD_X
    # 统一画幅宽度，使 43 张图在 Markdown 里同宽显示、字号一致
    if X1 - X0 < FINAL_W:
        cx = (X0 + X1) / 2.0
        X0, X1 = cx - FINAL_W / 2.0, cx + FINAL_W / 2.0
    Y0 = by0 - PAD_Y
    title_h = 9.0
    Y1 = by1 + title_h + PAD_Y
    ax.set_xlim(X0, X1)
    ax.set_ylim(Y0, Y1)
    ax.set_aspect("auto")
    fig.set_size_inches((X1 - X0) * MM, (Y1 - Y0) * MM)

    # 标题按最终画面居中
    ax.text((X0 + X1) / 2.0, Y1 - PAD_Y,
            f"SSD-{meta['no']}  {meta['name']}",
            ha="center", va="top", fontsize=TITLE_FS, fontfamily=CN_FONT,
            fontweight="bold", color="#111", zorder=5)

    for ext in ("png", "svg"):
        out = OUT / f"{meta['file']}.{ext}"
        fig.savefig(out, format=ext, dpi=300, facecolor="white",
                    bbox_inches=None)
    plt.close(fig)
    return meta["file"], (X1 - X0), (Y1 - Y0)


# ---------------------------------------------------------------------------
# SSD 数据（43 个业务用例，事件名与操作契约一一对应）
# ---------------------------------------------------------------------------
SSDS = [
    # ---------------- M1 课程管理 ----------------
    S("01-01", "开课计划维护", ["D"], [
        E("开始开课计划维护(学年学期)", "待开课课程清单"),
        E("设置开课属性(课程号[], 学分, 总学时, 考核方式)", "保存结果与校验提示",
          alts=[("[学分／学时相符]", "保存成功，进入待建班清单"),
                ("[与培养方案不符]", "未保存，提示学时学分与培养方案不符，待二次确认")]),
        E("确认开课(已确认标志)", "确认成功，转入待建教学班"),
    ]),
    S("01-02", "教学班维护", ["D"], [
        E("生成教学班(开课计划id)", "教学班清单、开课编号"),
        E("指定授课教师(开课编号, 工号[], 授课角色)", "授课教师名单",
          alts=[("[教师时段空闲]", "保存成功，显示授课角色与承担学时"),
                ("[时段已占用]", "未保存，提示该教师此时段已有课")]),
        E("指定上课班级(开课编号, 班级编号[], 选课容量)", "合班班级与选课容量",
          alts=[("[容量≥合班人数]", "保存成功，显示合班班级与选课容量"),
                ("[容量过小]", "未保存，提示容量小于合班人数")]),
    ]),
    S("01-03", "自动手动排课", ["D"], [
        E("自动排课(开课编号[])", "候选时间与教室组合、冲突明细"),
        E("确认排课(候选id)", "排课成功，课表已生成"),
        E("手动排课(开课编号, 周次, 星期, 起始节, 教室)", "排课结果与更新后的课表",
          alts=[("[无冲突]", "排课成功，课表已更新"),
                ("[存在冲突]", "未排课，提示与已有安排冲突，列出教室／教师／班级")]),
    ]),
    S("01-04", "学生选课", ["S"], [
        E("查询可选教学班(学年学期)", "教学班列表、剩余名额"),
        E("选课(开课编号)", "选课结果与提示",
          alts=[("[资格、时间与名额均通过]", "选课成功，课表与剩余名额已更新"),
                ("[先修未修或专业限选不符]", "选课失败，提示未满足先修条件"),
                ("[与已选课程时间冲突]", "选课失败，提示与已选课程时间冲突"),
                ("[名额已满]", "选课失败，提示名额已满，可改选其他教学班")]),
    ]),
    S("01-05", "学生退选", ["S"], [
        E("查询已选课程(学年学期)", "已选课程、上课时间、免听标识"),
        E("退选(选课记录号)", "退选结果",
          alts=[("[退选期内]", "退选成功，剩余名额已恢复"),
                ("[已过截止时间]", "退选失败，提示退选已关闭")]),
    ]),
    S("01-06", "调课申请", ["TE"], [
        E("申请调课(原安排号, 调整周段, 目标周次及单双周, 节次, 教室, 教师, 事由)",
          "申请号已生成，待院系岗初审", actor=0,
          alts=[("[时间与教室无冲突]", "受理成功，调课单号已生成，待院系岗初审"),
                ("[存在冲突]", "未受理，列出冲突的时段或教室")]),
    ]),
    S("01-07", "调课审批", ["D", "U"], [
        E("院系岗初审(单据号, 结论, 意见)", "初审结果", actor=0,
          alts=[("[通过]", "初审通过，转教务处岗终审"),
                ("[退回]", "已退回申请人，课表不变")]),
        E("教务处岗终审(单据号, 结论, 意见)", "终审结果", actor=1,
          alts=[("[复验通过]", "仅调整指定课次，保留其余安排"),
                ("[退回]", "已退回申请人，课表不变")]),
    ]),
    S("01-08", "免听申请", ["S", "TE"], [
        E("提交免听申请(选课记录号, 证明材料)", "申请号已生成，待院系岗初审", actor=0),
        E("教师确认(单据号, 结论, 意见)", "确认结果", actor=1,
          alts=[("[同意]", "已确认免听，进度已更新"),
                ("[不同意]", "已退回申请人")]),
    ]),
    S("01-09", "免听审批", ["D", "U"], [
        E("院系岗初审(单据号, 结论, 意见)", "初审结果", actor=0,
          alts=[("[通过]", "初审通过，转教务处岗终审"),
                ("[退回]", "已退回申请人")]),
        E("教务处岗终审(单据号, 结论, 意见)", "终审结果", actor=1,
          alts=[("[通过]", "免听已批准，该课程不再要求到课"),
                ("[退回]", "已退回申请人")]),
    ]),

    # ---------------- M2 考试管理 ----------------
    S("02-01", "考试安排", ["G"], [
        E("试排考试(教学班集合, 类别, 时间, 各室人数与监考)",
          "逐室名单、容量与时间冲突提示"),
        E("保存考试草稿(考试与分配方案, 预期修订号)", "草稿编号与待修项目",
          alts=[("[结构有效]", "草稿已保存，显示草稿编号与待修问题"),
                ("[冲突或版本不符]", "未保存，提示冲突或数据已变化")]),
        OPT("撤销考试草稿(考试编号, 预期修订号, 撤销原因)", "草稿已撤销",
            guard="草稿仍有效时撤销"),
    ]),
    S("02-02", "考表发布与查询", ["G", "S", "TE"], [
        E("发布或替换考表(草稿编号, 预期修订号, 幂等请求号)",
          "发布结果与考表版本", actor=0,
          alts=[("[草稿完整有效]", "各室名单及个人考场已发布"),
                ("[冲突或版本不符]", "未发布，保留旧考表")]),
        OPT("撤销已发布考表(考试编号, 原因, 请求号)", "考表已撤销",
            guard="考试未开始且无缓考引用", actor=0),
        E("查询考表、考试学生名单与缓考(学期, 查询类型, 筛选)",
          "按角色裁剪的考表与名单", actor=1,
          alts=[("[学生本人应考]", "个人场次、考场与应考状态"),
                ("[教师授课范围]", "本班学生及其考场"),
                ("[教务授权范围]", "全量考表与教务名单")]),
    ]),
    S("02-03", "缓考申请", ["S"], [
        E("查询本人缓考申请(学期, 考试筛选条件)", "可申请场次与历史结果"),
        E("提交缓考申请(选课记录号, 原考试号, 原因, 证明引用)", "申请号已生成，待院系岗初审",
          alts=[("[资格成立]", "受理成功，缓考申请号已生成，待院系岗初审"),
                ("[重复或失效]", "未受理，提示已有在办申请")]),
        OPT("撤回缓考申请(申请号, 原因, 请求号)", "撤回成功",
            guard="审批尚未开始"),
    ]),
    S("02-04", "缓考审批", ["D", "U"], [
        E("查询缓考待办(学期, 审批环节, 授权筛选)", "待办单据与授权详情", actor=0),
        E("记录缓考决定(申请号, 环节, 决定, 意见, 预期版本)", "审批结果", actor=0,
          alts=[("[终审通过]", "获准缓考，等待安排后续场次"),
                ("[退回]", "已退回申请人")]),
        E("查询待安排缓考(学期, 教学班, 考试活动)", "待安排名单", actor=1),
    ]),

    # ---------------- M3 成绩管理 ----------------
    S("03-01", "生成成绩记录清单", ["AG", "T"], [
        E("确认计分方案(教学班, 计分项目, 权重, 及格线, 绩点方案版本)",
          "计分方案与生效提示", actor=0,
          alts=[("[权重与区间有效]", "方案已生效，可开始登分"),
                ("[值域不符]", "未生效，提示权重或区间不合法")]),
        E("查询可登分教学班(学期, 授权筛选)", "可登分教学班与准备状态", actor=1),
        E("生成登分册(开课编号, 方案版本, 名单版本, 请求号)", "登分册号与学生名单",
          actor=1,
          alts=[("[方案与名单已确认]", "登分册已建立，显示名单规模"),
                ("[版本已变化]", "未生成，提示名单已变化")]),
        OPT("更正登分名册(登分册号, 上游更正凭据, 请求号)", "更正摘要与学生名单",
            guard="批次尚未提交", actor=0),
    ]),
    S("03-02", "录入并提交成绩", ["T"], [
        E("读取登分册(开课编号, 查询条件)", "学生名单、成绩项与录入状态"),
        E("暂存成绩或导入(登分册号, 成绩项及得分, 预期版本, 请求号)",
          "保存结果或逐行问题",
          alts=[("[全部合法]", "保存成功，显示保存时间"),
                ("[存在非法行]", "整批未保存，列出问题行")]),
        E("提交教学班成绩(登分册号, 预期轮次及版本, 提交请求号)",
          "提交结果与待审提示",
          alts=[("[名单与值域一致]", "提交成功，成绩待初审"),
                ("[名单不一致]", "提交失败，成绩仍可编辑")]),
        OPT("提交补考或缓考成绩(场次, 修读号, 实分)", "保留考次来源，单独送审",
            guard="本人承担且学生已分配至该场"),
    ]),
    S("03-03", "成绩审核与发布", ["D", "U"], [
        E("查看成绩审核批次(批次号或学期, 待审筛选)", "批次摘要、明细与环节",
          actor=0),
        E("初审成绩(批次号, 环节, 决定, 意见, 预期版本)", "审批结果",
          actor=0,
          alts=[("[初审通过]", "转交教务处岗终审"),
                ("[退回]", "已退回教师更正")]),
        E("终审成绩(审批单号, 决定, 意见)", "终审结果", actor=1,
          alts=[("[补缓考通过]", "复核应考资格，发布本次实分"),
                ("[正考通过]", "整班待发布"),
                ("[退回]", "保留分数，退回本单")]),
        OPT("发布正考成绩(开课编号, 请求号)", "整班统一发布", guard="正考终审通过", actor=1),
    ]),
    S("03-04", "申请修改成绩", ["T", "D", "U"], [
        E("查看可更正的发布成绩(教学班, 修读记录, 查卷单号)", "当前成绩与可更正项目",
          actor=0),
        E("提交改分申请(修读记录, 基准版本, 成绩项及拟值, 原因, 请求号)",
          "改分申请号已生成，待审批", actor=0,
          alts=[("[基准版本相符]", "受理成功，改分申请号已生成，待审批"),
                ("[基准过期或字段不符]", "未受理，提示成绩已变更")]),
        E("记录改分决定(申请号, 环节, 决定, 意见, 预期版本)", "改分结果",
          actor=1,
          alts=[("[终审通过]", "改分生效，学生可查新成绩"),
                ("[驳回或基准过期]", "驳回，成绩保持原值")]),
    ]),
    S("03-05", "成绩查卷", ["S", "T", "AG"], [
        E("查询查卷资格和记录(学期, 本人修读, 申请号)", "可申请项、状态或遮蔽提示",
          actor=0),
        E("提交查卷申请(修读记录, 当前发布版本, 原因, 请求号)", "申请号与待审提示",
          actor=0,
          alts=[("[在时限且准入通过]", "受理成功，查卷申请号已生成，待核查"),
                ("[重复或门槛不满足]", "未受理，提示原单号或门槛说明")]),
        E("记录查卷审核意见(申请号, 环节, 核查意见, 结果, 预期版本)",
          "审核意见与结论", actor=1),
    ]),
    S("03-06", "成绩查询与统计", ["S", "T", "G"], [
        E("查询本人课程成绩(开课学期, 筛选, 分页)", "成绩与个人汇总", actor=0,
          alts=[("[评教准入通过]", "显示各次实分、来源、计入标记与绩点"),
                ("[准入未满足]", "暂不显示成绩，提示先完成评教")]),
        E("查询或导出授权成绩统计(学期, 统计类型, 范围, 导出选项)",
          "授权范围内的统计与导出结果", actor=1,
          alts=[("[教师本人教学班]", "本班分布与审核记录"),
                ("[教务机构授权]", "院系／全校统计与导出")]),
        OPT("保存试卷分析(开课编号, 分析正文, 上次分析时间)", "分析已保存",
            guard="批次已提交且未退回", actor=1),
    ]),

    # ---------------- M4 学籍管理 ----------------
    S("04-01", "维护学生基本信息", ["G"], [
        E("检索学生(检索条件, 操作人)", "权限范围内的学生清单"),
        E("修改学生基本信息(学号, 字段集合, 新值集合)", "修改结果",
          alts=[("[字段在可改范围]", "保存成功，显示变更记录"),
                ("[含事实字段]", "未保存，提示字段不可改")]),
    ]),
    S("04-02", "提交学籍异动申请", ["S"], [
        E("查询可选异动类别(学号, 操作人)", "可选类别与所需材料"),
        E("提交异动申请(类别, 原因, 附件, 生效学期, 目标归属)", "异动单号已生成，待院系岗初审",
          alts=[("[无同类未办结单]", "受理成功，异动单号已生成，待院系岗初审"),
                ("[存在同类未办结单]", "未受理，提示在办单号")]),
    ]),
    S("04-03", "审批学籍异动", ["D", "U"], [
        E("查询待办异动(环节, 操作人)", "本环节待审单据", actor=0),
        E("审批异动(异动单号, 环节, 结果, 意见)", "审批结果", actor=0,
          alts=[("[终审通过]", "通过，等待生效"),
                ("[驳回]", "驳回，申请人可修改重提")]),
    ]),
    S("04-04", "学籍异动生效", ["U"], [
        E("查询待生效异动(学期, 学院范围)", "待生效单据（按学院、类别分组）"),
        LOOP("生效异动(异动单号)", "学籍已更新，异动单生效",
             guard="按单据逐条生效"),
    ]),
    S("04-05", "毕业资格审核", ["U"], [
        E("建立审核批次(届别, 学院范围, 操作人)", "批次号与审核进度"),
        E("毕业资格审核(届别, 学院范围, 审核批次)", "审核结论清单",
          alts=[("[缺方案或未发布]", "列入待核清单"),
                ("[学分及所需毕设达标]", "保存毕业结论与已获学分"),
                ("[资料齐全但未达标]", "保存不毕业结论与依据")]),
        OPT("重审(新批次号)", "保留原审核结果", guard="资料更正后重审"),
    ]),
    S("04-06", "学籍查询与证明", ["S"], [
        E("查询学籍卡片(学号, 操作人)", "学籍卡片"),
        OPT("生成学籍证明(学号, 证明类型, 接收邮箱)", "证明编号与发送结果",
            guard="需要纸质证明时"),
    ]),

    # ---------------- M5 教室管理 ----------------
    S("05-01", "教室资源维护", ["D"], [
        E("查询教室(校区, 教学楼号)", "教室清单、容量、类型与状态"),
        E("新增教室(教学楼号, 教室号, 容量, 教室类型id, 教学功能区)",
          "保存结果与列表刷新",
          alts=[("[教室号未重复]", "保存成功，列表已更新"),
                ("[教室号重复]", "未保存，提示该楼已有此教室号")]),
        E("修改教室状态(教室号, 状态)", "状态已更新，已排课程照常"),
    ]),
    S("05-02", "教室借用申请", ["TE"], [
        E("查询空闲教室(学年学期, 教学楼, 周次, 星期, 节次, 使用人数)",
          "占用／空闲矩阵"),
        E("提交借用申请(教室号, 周次区间, 节次区间, 事由, 使用人数)",
          "借用单号已生成，待院系岗初审",
          alts=[("[区间无有效占用]", "受理成功，借用单号已生成，待院系岗初审"),
                ("[区间冲突]", "未受理，列出冲突时段")]),
    ]),
    S("05-03", "借用审批", ["D", "U", "TE"], [
        E("查询待审借用单(学年学期)", "待审单据", actor=0),
        E("院系岗初审(单据号, 结论, 意见)", "初审结果", actor=0,
          alts=[("[通过]", "初审通过，转教务处岗终审"),
                ("[退回]", "已退回申请人")]),
        E("教务处岗终审(单据号, 结论, 意见)", "终审结果", actor=1,
          alts=[("[通过且无并发冲突]", "借用生效，课表已更新"),
                ("[并发冲突]", "未生效，提示该时段已被占用")]),
    ]),
    S("05-04", "教室使用统计", ["D"], [
        E("统计教室使用(学年学期, 维度, 周次区间)", "使用学时与利用率"),
    ]),

    # ---------------- M6 教师管理 ----------------
    S("06-01", "维护教师基本信息", ["G"], [
        E("检索教师(检索条件, 操作人)", "权限范围内的教师清单"),
        E("修改教师基本信息(工号, 字段集合, 新值集合)", "修改结果",
          alts=[("[字段在可改范围]", "保存成功，显示变更记录"),
                ("[含工号或职称]", "未保存，提示字段不可改")]),
    ]),
    S("06-02", "维护职称与授课资格", ["U"], [
        E("登记职称变更(工号, 新职称, 评定日期, 生效日期)", "职称变更结果",
          alts=[("[生效日期晚于上一条]", "保存成功，当前职称已更新"),
                ("[日期早于上一条]", "未保存，提示日期须晚于上一条")]),
        E("维护授课资格(工号, 课程号, 有效期起)",
          "授课资格清单"),
    ]),
    S("06-03", "教师信息查询与统计", ["TE", "G"], [
        E("查询教师统计(统计口径, 范围, 操作人)", "统计结果", actor=0),
        OPT("导出统计结果(统计口径, 范围, 格式, 操作人)", "导出文件，或提示稍后下载",
            guard="行数超阈值转后台", actor=0),
    ]),

    # ---------------- M7 评教管理 ----------------
    S("07-01", "发布评价批次", ["G"], [
        E("保存批次配置(批次标识, 学期, 评价类别, 开放区间, 指标版本)",
          "批次已保存为草稿"),
        E("发布批次(批次标识, 预期版本, 请求号)", "发布结果与批次状态",
          alts=[("[配置完整且为草拟]", "发布成功，学生可评"),
                ("[值域不符]", "未发布，提示配置不完整")]),
        OPT("关闭批次(批次标识, 预期版本, 请求号)", "已关闭，停止接收",
            guard="批次处于开放状态"),
    ]),
    S("07-02", "学生提交课程评价", ["S"], [
        E("查询本人任务(学期, 批次标识, 分页)", "待评教学班、全部任课教师及题目"),
        E("提交课程评价(修读号, 批次, 逐师答案, 请求号)",
          "提交结果与完成状态",
          alts=[("[各教师必答题齐全]", "逐师记录评教结果，本课已评"),
                ("[漏评或越界]", "整次退回，显示问题项"),
                ("[重复提交]", "未提交，提示该教学班已评价")]),
    ]),
    S("07-03", "汇总发布评教结果", ["G", "TE"], [
        E("生成评教汇总(批次标识, 范围, 汇总规则)", "汇总结果与样本数", actor=0),
        E("发布结果(批次标识, 批准依据, 预期版本, 请求号)", "发布结果", actor=0,
          alts=[("[汇总已生成且未发布]", "发布成功，教师可查汇总"),
                ("[并发发布]", "已发布，以首次发布为准")]),
        E("查询授权汇总(学期, 批次标识, 教师或教学班, 分页)",
          "授权范围内的汇总（小样本已隐藏）", actor=1),
    ]),
    S("07-04", "满意度网上调查", ["S"], [
        E("查询本人可参加的调查(学生身份, 调查年度)", "问卷与本人完成状态"),
        E("提交满意度调查(资格标识, 题目答案, 预期版本, 请求号)", "提交结果",
          alts=[("[窗口内且未提交]", "提交成功，显示已完成"),
                ("[重复提交]", "未提交，提示已提交过")]),
    ]),

    # ---------------- M8 毕业设计管理 ----------------
    S("08-01", "课题申报与审核", ["TE", "G"], [
        E("保存课题草稿(届别, 中英文题目, 简介, 容量, 导师角色)", "草稿编号",
          actor=0),
        E("提交课题审核(课题标识, 版本号, 请求号)", "审批单号已生成，待教务审核", actor=0),
        E("审核并发布课题(审批单号, 环节, 结论, 意见, 预期版本)", "审批结果",
          actor=1,
          alts=[("[终审通过]", "课题已发布，学生可选"),
                ("[退回]", "已退回，保留历史版本")]),
    ]),
    S("08-02", "学生申请选题", ["S"], [
        E("查询可选课题(届别, 筛选条件, 分页)", "已发布课题、导师与容量"),
        E("提交选题申请(课题标识, 版本号, 预期版本, 请求号)", "申请号已生成，待教师确认",
          alts=[("[资格与容量有效]", "受理成功，选题申请号已生成，待教师确认"),
                ("[重复或超上限]", "未受理，提示重复或超上限")]),
        E("查询本人选题结果(届别, 学期)", "申请状态与选题结果"),
        OPT("撤回待处理申请(申请号, 预期版本, 请求号)", "撤回成功",
            guard="申请仍为待处理"),
    ]),
    S("08-03", "教师确认选题", ["TE", "G"], [
        E("查询课题选题申请(课题标识, 状态, 分页)", "申请资料与状态", actor=0),
        E("确认选题结果(申请号, 结论, 意见, 预期版本, 请求号)", "确认结果",
          actor=0,
          alts=[("[接收且容量有余]", "接收成功，其他申请不再受理"),
                ("[不接收]", "已记录不接收，其他申请不变")]),
        OPT("查询与统计毕设进度(届别, 筛选条件)", "进度统计",
            guard="教务侧独立统计请求", actor=1),
    ]),
    S("08-04", "过程材料提交审核", ["G", "TE", "S"], [
        E("配置毕设阶段要求(届别, 材料类型, 前置条件, 窗口)", "阶段要求已保存", actor=0),
        E("发布任务书(指导项目标识, 任务书内容, 预期版本)", "任务书已发布", actor=1),
        E("查询项目材料和历史(指导项目标识, 材料类型)", "阶段要求、材料与审核意见",
          actor=2),
        E("提交过程材料(指导项目标识, 材料类型, 文件定位信息)", "提交结果",
          actor=2,
          alts=[("[窗口内且前置满足]", "提交成功，待审核"),
                ("[前置未满足或窗口关闭]", "未受理，提示窗口关闭或前置未完成")]),
        E("审核材料版本(材料版本号, 环节, 结论, 意见)", "审核结论", actor=1,
          alts=[("[通过]", "通过，该阶段完成"),
                ("[不通过]", "已退回，要求重新提交")]),
    ]),
    S("08-05", "毕设成绩录入发布", ["TE", "G", "S"], [
        E("提交毕设成绩(指导项目标识, 分项成绩, 总评, 请求号)", "提交结果", actor=0,
          alts=[("[材料齐备且窗口内]", "提交成功，待教务管理员核验（学生暂不可见）"),
                ("[分项或比例不合法]", "未受理，提示分值或比例不合法")]),
        E("发布毕设成绩(指导项目标识, 预期版本)", "发布结果", actor=1,
          alts=[("[成绩已提交且版本相符]", "发布成功，学生可查成绩"),
                ("[版本过期]", "未发布，成绩仍不可见")]),
        E("查询本人毕设成绩(届别, 学期)", "已发布成绩", actor=2),
    ]),
    S("08-06", "题目变更申请与审批", ["S", "TE", "G"], [
        E("申请题目变更(指导项目标识, 原题目版本, 拟题目, 原因)", "变更单号",
          actor=0,
          alts=[("[题名修订且无挂起变更]", "受理成功，变更单号已生成，原题目仍有效"),
                ("[拟值越界或已有挂起]", "未受理，提示越界或已有挂起")]),
        E("记录导师题目变更意见(变更单号, 结论, 意见)", "审批进度", actor=1),
        E("裁决并生效题目变更(变更单号, 结论, 意见)", "生效结果", actor=2,
          alts=[("[通过且原版本匹配]", "变更生效，题目已更新"),
                ("[版本不匹配]", "未生效，提示题目已变更")]),
    ]),
    S("08-07", "导师变更申请与审批", ["S", "TE", "G"], [
        E("申请导师变更(指导项目标识, 原导师, 拟导师, 拟课题, 原因)", "变更单号",
          actor=0,
          alts=[("[资格与容量成立]", "受理成功，变更单号已生成，原导师仍有效"),
                ("[已有挂起变更]", "未受理，提示已有挂起变更")]),
        E("记录原导师或接收导师意见(变更单号, 结论, 意见)", "审批进度", actor=1),
        E("裁决并生效导师变更(变更单号, 结论, 意见)", "生效结果", actor=2,
          alts=[("[通过且资格容量有效]", "变更生效，导师已更换"),
                ("[不通过]", "未通过，原导师不变")]),
    ]),
]


def main():
    done = []
    for meta in SSDS:
        name, w, h = render(meta)
        done.append((name, w, h))
    print(f"已生成 {len(done)} 组 SSD（PNG + SVG）：", OUT)
    for name, w, h in done:
        print(f"   {name}   {w:.0f}×{h:.0f} mm  比例 {w / h:.2f}")
    if TRUNCATED:
        print("提示：以下文字被压窄，建议手工缩短：")
        for s in TRUNCATED:
            print("   ", s)


if __name__ == "__main__":
    main()
