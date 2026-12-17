# -*- coding: utf-8 -*-
"""图 5-3　成绩录入、审核与发布流程（带事务边界的泳道流程图）。

画法：
- 竖向泳道（教师 / 业务服务层 / 教务管理员 / 数据访问层），动作直角矩形、判定菱形，正交连线；
- 两个审批岗位（院系岗初审、教务处岗终审）都落在「教务管理员」泳道的框里，不另拆泳道；
- 事务边界用 BPMN 事务子流程的记号：虚线圆角框 + 框内右上角事务名，框住该次提交的全部写动作，
  框内步骤整笔成功或整笔回滚；任一级退回即结束本次提交，教师改完另行重新提交；
- 图内只画两个事务框，不写说明文字、不加编号角标，回滚后果写在正文。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "07_图式脚本"))
from flowlib import Flow

OUT = Path(__file__).resolve().parent / "图5-3_成绩录入审核与发布流程"

LANES = ["教师", "业务服务层", "教务管理员", "数据访问层"]

A_CHECK = "整表校验：名单一致性\n完整性、值域\n特殊标记依据"
A_SUBMIT = "成绩记录置为已提交\n建成绩审核申请"
A_RET = "审核申请置为退回（4）\n整班成绩回到已录（2）"
A_APPROVE = "教务处岗发布\n审核申请置为通过"
A_PUB = "整班一次写入发布时间"

BODY = [
    ("start",),
    ("act", "按登分册与计分方案\n录入或导入成绩", 0),
    ("act", A_CHECK, 1),
    ("if", "校验通过？", [
        ("是", []),
        ("否", [("act", "提示逐项问题\n已录内容保留", 1), ("end",)]),
    ], 1),
    ("act", A_SUBMIT, 1),
    ("act", "院系岗初审\n写成绩审批记录", 2),
    ("if", "初审通过？", [
        ("是", []),
        ("否", [("act", A_RET, 2), ("end",)]),
    ], 2),
    ("act", "教务处岗终审\n写成绩审批记录", 2),
    ("if", "终审通过？", [
        ("是", []),
        ("否", [("act", A_RET, 2), ("end",)]),
    ], 2),
    ("act", A_APPROVE, 2),
    ("act", A_PUB, 3),
    ("end",),
]

TXNS = [
    dict(label="提交事务", start=A_SUBMIT, end=A_SUBMIT, fill="#EAF2FB"),
    dict(label="发布事务", start=A_APPROVE, end=A_PUB, fill="#F3F7FC"),
]

if __name__ == "__main__":
    f = Flow(LANES, BODY, txns=TXNS)
    w, h = f.draw(str(OUT))
    print("图5-3  %.1f x %.1f mm" % (w, h))
