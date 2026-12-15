# -*- coding: utf-8 -*-
"""把并发与权限用例的结论登记进 zz_case，与 SQL 用例共用一份结论表和同一份报告。

SQL 用例在库内用 t_case/t_ok/t_fail 自登记；这里的用例由 Python 运行器判定，
登记方式保持一致：先登记再用同一个断言入口写结论。
"""
import mysql_exec as m

TITLE_MAX = 200
TEXT_MAX = 300


def q(text, limit=TEXT_MAX):
    """转义单引号并截断，避免长报错把登记语句本身写崩。"""
    text = (text or "").replace("\\", "\\\\").replace("'", "''")
    text = " ".join(text.split())
    return text[:limit]


def register(case_id, module, title, expected="", biz="", ck=""):
    m.execute(
        f"CALL t_case('{q(case_id, 20)}', '{q(module, 20)}', '{q(ck, 40)}', "
        f"'{q(biz, 80)}', '{q(title, TITLE_MAX)}', '{q(expected)}')"
    )


def ok(case_id, actual):
    m.execute(f"CALL t_ok('{q(case_id, 20)}', '{q(actual)}')")


def fail(case_id, actual):
    m.execute(f"CALL t_fail('{q(case_id, 20)}', '{q(actual)}')")


def gap(case_id, actual):
    """实测与设计口径不符、属于库内未落地的现状：单独记一类，不冒充通过。"""
    m.execute(
        f"UPDATE zz_case SET verdict = 'GAP', actual = '{q(actual)}', run_time = NOW() "
        f"WHERE case_id = '{q(case_id, 20)}'"
    )


def judge(case_id, passed, actual):
    (ok if passed else fail)(case_id, actual)
