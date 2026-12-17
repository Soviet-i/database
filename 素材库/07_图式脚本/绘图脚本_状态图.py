# -*- coding: utf-8 -*-
"""第 4 章状态迁移图统一绘制脚本（4.2 节各小节末尾的补充状态图）。

版式：蓝色圆角矩形＝状态，实心圆＝初态，同心圆＝终态，
      斜直线箭头＝迁移，浅黄折角框＝备注；图内不写标题。
"""
from pathlib import Path

from statelib import StateDiagram

OUT = Path(__file__).resolve().parent.parent / "03_状态图"


# ---------------------------------------------------------------------------
# 图 4-4　成绩状态迁移（UC-03-02／03）
# ---------------------------------------------------------------------------
def fig44():
    d = StateDiagram()
    d.state("I0", "", -1, 1, kind="initial")
    d.state("Empty", "未录\n尚无成绩明细", 0, 1)
    d.state("Saved", "已录\n成绩已保存", 1, 1)
    d.state("Submitted", "已提交\n待两级审批", 2, 1)
    d.state("Published", "已发布\n发布时间非空", 3, 1)

    d.edge("I0", "Empty", "建立成绩记录\n确认名单与计分方案")
    d.edge("Empty", "Saved", "保存或导入成绩明细")
    d.edge("Saved", "Submitted", "整班提交\n建成绩审核申请")
    d.edge("Submitted", "Published", "两级审批通过\n确认发布并写发布时间")
    d.edge("Submitted", "Saved", "任一级退回\n成绩回到已录",
           a_side="left", b_side="left", chan_dx=12, label_side="left")
    d.note("状态记在成绩记录上，\n"
           "审批环节由成绩审核申请推进；\n"
           "改分另起单，\n"
           "只改当前值与发布时间，\n不改状态。",
           3, 1, to="Published")
    return d


# ---------------------------------------------------------------------------
# 图 4-8　学籍状态迁移（UC-04-04／05）
# ---------------------------------------------------------------------------
def fig48():
    d = StateDiagram()
    d.state("I0", "", -1, 2, kind="initial")
    d.state("ZD", "在读", 0, 2)
    d.state("XX", "休学", 1, 0)
    d.state("BL", "保留学籍", 1, 1)
    d.state("YY", "肄业", 1, 2)
    d.state("BY", "毕业", 1, 4)
    d.state("TX", "退学", 2, 1)
    d.state("JY", "结业", 2, 3)
    d.state("F", "", 3, 2, kind="final")
    d.edge("I0", "ZD", "入学注册")
    d.edge("ZD", "XX", "T1 休学")
    d.edge("XX", "ZD", "T2 复学")
    d.edge("ZD", "BL", "T3 保留学籍")
    d.edge("BL", "ZD", "T4 恢复学籍")
    d.edge("ZD", "TX", "T5 退学\nT13 转学转出")
    d.edge("XX", "TX", "T5 退学")
    d.edge("ZD", "YY", "T6 肄业")
    d.edge("ZD", "BY", "T7 毕业")
    d.edge("ZD", "JY", "T8 结业")
    d.self_loop("ZD", "T9–T12 归属变更", side="left", dx=13, dy=7)
    # 四个终态统一收束到同一个终态符：正上 / 上偏右 / 左 / 右，四个方向各一
    d.edge("YY", "F", "", a_side="bottom", b_side="top", b_dx=-2.6,
           mid=lambda a, b: a["cy"] + a["h"] / 2 + 5.0)
    d.edge("JY", "F", "", a_side="bottom", b_side="top", b_dx=2.6,
           mid=lambda a, b: b["cy"] - b["h"] / 2 - 8.0)
    d.edge("TX", "F", "", a_side="bottom", b_side="left")
    d.edge("BY", "F", "", a_side="bottom", b_side="right")
    d.note("T1–T4、T9–T12 于下一学期（学年）生效，\nT5–T8、T13 于审批通过日或毕业审核时生效；\n"
           "逐条的原状态、异动类别与生效时点见 表 4-9。", 2, 4, to="BY")
    return d


# ---------------------------------------------------------------------------
# 图 4-8b　异动单状态迁移（图 4-8 的补充：单据层状态）
# ---------------------------------------------------------------------------
def fig48b():
    d = StateDiagram()
    d.state("I0", "", -1, 1, kind="initial")
    d.state("PENDING", "待生效\n已提交，可能仍在审批中", 0, 1)
    d.state("DONE", "已生效\n学籍已按目标值更新", 1, 0)
    d.state("VOID", "已作废\n未产生任何学籍变化", 1, 2)
    d.state("CONFLICT", "冲突待裁决\n快照不一致，冻结待人工", 2, 1)
    d.state("F", "", 3, 1, kind="final")

    d.edge("I0", "PENDING", "提交成功（生成单号＋快照）")
    d.edge("PENDING", "DONE", "生效执行成功")
    d.edge("PENDING", "VOID", "放弃／撤回")
    d.edge("PENDING", "CONFLICT", "快照≠当前学籍")
    d.edge("CONFLICT", "DONE", "裁决生效")
    d.edge("CONFLICT", "VOID", "裁决作废")
    d.edge("DONE", "F", "", a_side="bottom", b_side="left")
    d.edge("VOID", "F", "", a_side="bottom", b_side="right")
    d.note("跨实体守卫：能否「生效」还要求异动单\n审批状态＝通过，且 当前学期 ≥ 生效学期。",
           1, 2, to="VOID")
    d.note("进入「冲突待裁决」时学籍一点没动，\n必须先人工裁决，禁止自动重试覆盖。", 2, 1,
           to="CONFLICT")
    return d


# ---------------------------------------------------------------------------
# 图 4-12　教学班状态迁移（UC-01-02／03／06）
# ---------------------------------------------------------------------------
def fig412():
    d = StateDiagram()
    d.state("I0", "", -1, 0, kind="initial")
    d.state("A", "待排课", 0, 0)
    d.state("B", "已排课", 1, 0)
    d.state("V", "已撤销", 1, 1)
    d.state("C", "可选", 2, 0)
    d.state("D", "停课", 3, 0)
    d.state("E", "已结课", 4, 0)
    d.state("F", "", 5, 0, kind="final")

    d.edge("I0", "A", "由开课计划派生")
    d.edge("A", "B", "排课成功（登记上课安排）")
    d.edge("B", "A", "撤销排课",
           a_side="left", b_side="left", chan_dx=10)
    d.edge("B", "C", "课表发布")
    d.edge("A", "V", "撤销开课", a_side="right", b_side="top")
    d.edge("B", "V", "撤班", a_side="right", b_side="left")
    d.edge("C", "D", "停课审批通过")
    d.edge("D", "C", "复课", a_side="right", b_side="right", chan_dx=10)
    d.edge("C", "E", "学期结束", a_side="left", b_side="left", chan_dx=22)
    d.edge("D", "E", "学期结束")
    d.edge("E", "F", "")
    d.edge("V", "F", "", a_side="bottom", b_side="right")
    d.note("只有「可选」状态才允许学生选课（UC-01-04 前置条件）。\n"
           "停课不删除上课安排，改为将对应安排置「停用」，\n以保留调停课痕迹。", 2, 1, to="C")
    return d


# ---------------------------------------------------------------------------
# 图 4-13　选课记录状态迁移（UC-01-04／05／07）
# ---------------------------------------------------------------------------
def fig413():
    d = StateDiagram()
    d.state("I0", "", -1, 0, kind="initial")
    d.state("S", "已选", 0, 0)
    d.state("Q", "已退选", 1, 0)
    d.state("F", "", 2, 0, kind="final")

    d.edge("I0", "S", "选课通过（名额扣减成功）")
    d.edge("S", "Q", "退选（退选时段内）")
    d.edge("Q", "F", "")
    d.edge("S", "F", "学期归档／系统", a_side="right", b_side="right", chan_dx=12)
    d.note("免听标识与状态正交：免听通过只置「免听标识＝是」，\n"
           "状态仍是「已选」（免听不免考）。重修另起一条记录，\n不覆盖原记录（假设 A1）。", 0, 0, to="S")
    return d


# ---------------------------------------------------------------------------
# 图 4-14　业务单审批状态迁移（调课／免听／借用／缓考／改分／异动等共用）
# ---------------------------------------------------------------------------
def fig414():
    d = StateDiagram()
    d.state("I0", "", -1, 0, kind="initial")
    d.state("DRAFT", "草稿", 0, 0)
    d.state("ABANDON", "", 0, 1, kind="final")
    d.state("SUBMIT", "待审\n当前环节＝院系岗初审", 1, 0)
    d.state("RETURN", "退回", 1, 1)
    d.state("REVIEW", "审核中\n当前环节＝教务处岗终审", 2, 0)
    d.state("PASS", "通过", 3, 0)
    d.state("ARCH", "归档", 4, 0)
    d.state("F", "", 5, 0, kind="final")

    d.edge("I0", "DRAFT", "受理申请")
    d.edge("DRAFT", "SUBMIT", "提交／申请人", a_side="bottom", b_side="top")
    d.edge("DRAFT", "ABANDON", "放弃申请", a_side="right", b_side="left")
    d.edge("SUBMIT", "REVIEW", "院系岗初审受理", a_side="bottom", b_side="top")
    d.edge("SUBMIT", "RETURN", "初审不通过", a_side="right", b_side="left", label_side="below")
    d.edge("REVIEW", "PASS", "教务处岗终审通过", a_side="bottom", b_side="top")
    d.edge("REVIEW", "RETURN", "终审不通过", a_side="right", b_side="bottom", label_side="below")
    d.edge("PASS", "ARCH", "到期归档／系统", a_side="bottom", b_side="top")
    d.edge("ARCH", "F", "")
    d.state("RF", "", 1, 2, kind="final")
    d.edge("RETURN", "RF", "退回即止", a_side="right", b_side="left")
    d.note("状态值域只有六个：草稿／待审／审核中／退回／通过／归档，\n"
           "不得另造「已审核」「已批准」。每个审批环节在业务域对应的\n"
           "审批记录表新增一条，业务单只存当前环节与审批状态；\n"
           "退回后重提新建业务单并生成新审批单号，不沿本单回流。", 3, 1, to="PASS")
    return d


FIGURES = {
    "图5-2_成绩状态迁移": fig44,
    "图5-8_学籍状态迁移": fig48,
    "图5-8b_异动单状态迁移": fig48b,
    "图5-12_教学班状态": fig412,
    "图5-13_选课记录状态": fig413,
    "图5-14_业务单审批状态": fig414,
}


def main(only=""):
    for stem, fn in FIGURES.items():
        if only and only not in stem:
            continue
        d = fn()
        w, h = d.draw(str(OUT / stem))
        print("%-26s %6.1f x %6.1f mm" % (stem, w, h))


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "")
