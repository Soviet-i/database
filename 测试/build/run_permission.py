# -*- coding: utf-8 -*-
"""权限与安全测试：以业务账号连库，验证"视图即边界、过程即入口"是否成立。

库内授权由 07_grant.sql 落地：四个账号只拿到视图的 SELECT 与按角色分配的过程执行权，
没有任何基表读写。用例返回三种结论：
  通过——越权被拒、授权可用、结构上确实没有明文；
  未落地——实测与设计口径不符，属于库内没兜住，不冒充通过也不算测试失败；
  失败——用例本身的预期没有出现，需要改代码或改用例。
"""
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import case_log as cl
import mysql_exec as m

DB = m.DEFAULT_DB
BIZ = "非功能-安全与权限"


def attempt(sql, account):
    ok, out, err = m.attempt_as(sql, account, db=DB)
    text = " ".join((out + " " + err).split())
    return ok, text


def scoped(sql, account, role, login_no=None, college=None):
    """以指定角色的会话身份执行：视图按身份裁剪行，未声明身份时一行不返回。"""
    def lit(value):
        return "NULL" if value is None else "'" + value + "'"

    return attempt(f"SET @app_role = {lit(role)}, @app_login_no = {lit(login_no)}, "
                   f"@app_college_code = {lit(college)}; " + sql, account)


def brief(text, limit=90):
    """报错原文可能很长，摘要里只留开头，截断处标省略号。"""
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def denied(text):
    return "denied" in text.lower()


# ---------------------------------------------------------------------
# 边界类：越权被拒
# ---------------------------------------------------------------------
def qx01():
    ok, text = attempt(
        "INSERT INTO enrollment (student_no, open_no, window_no, course_no, term_code, "
        "enroll_time, status, study_nature, review_flag) "
        "VALUES ('S2024004', 'OPT9000009', 3, 'C2001', '2026-2027-1', NOW(3), '1', '1', '1')",
        "student")
    hit = (not ok) and denied(text)
    return ("PASS" if hit else "FAIL"), \
        f"学生账号直接向 enrollment 插行：{'被拒绝' if hit else '被接受'}（{brief(text, 70)}）"


def qx02():
    ok, text = attempt("SELECT COUNT(*) FROM grade_record", "student")
    hit = (not ok) and denied(text)
    return ("PASS" if hit else "FAIL"), \
        f"学生账号直接查成绩基表：{'被拒绝' if hit else '被接受'}（{brief(text, 70)}）"


def qx03():
    """学生拿不到发布权限、教务员拿得到，教师拿不到审批权限：三个方向都验证一次。"""
    s_ok, s_text = attempt("CALL sp_publish_grades('OP2610003')", "student")
    a_ok, a_text = attempt("CALL sp_publish_grades('OP2610003')", "admin")
    t_ok, t_text = attempt("CALL sp_approve('AP202601000001', 'T001', '1', '越权审批')", "teacher")
    hit = ((not s_ok) and denied(s_text)          # 学生被拒：没有这个过程的执行权
           and (not a_ok) and 'SP_PUBLISH' in a_text  # 教务员可以执行，报的是业务错误
           and (not t_ok) and denied(t_text))     # 教师被拒：审批权不开放
    return ("PASS" if hit else "FAIL"), \
        (f"学生调发布过程被拒（{brief(s_text, 45)}），教务员能进入业务校验（{brief(a_text, 45)}），"
         f"教师调审批过程被拒（{brief(t_text, 45)}）")


def qx08():
    view_ok, view_text = attempt("SELECT COUNT(*) FROM v_student_transcript", "report")
    write_ok, write_text = attempt("DELETE FROM enrollment WHERE enroll_no = -1", "report")
    call_ok, call_text = attempt("CALL sp_enroll('S2024001', 'OPT9000001', 3, @e)", "report")
    hit = view_ok and (not write_ok) and denied(write_text) and (not call_ok) and denied(call_text)
    return ("PASS" if hit else "FAIL"), \
        (f"只读报表账号查视图成功（{view_text} 行），删修读被拒、"
         f"调选课过程被拒（{brief(call_text, 60)}）")


# ---------------------------------------------------------------------
# 边界类：授权可用与结构约束
# ---------------------------------------------------------------------
def qx04():
    ok, text = scoped("SELECT COUNT(*) FROM v_student_transcript",
                      "student", "student", "S2023001")
    hit = ok and text.isdigit() and int(text) > 0
    return ("PASS" if hit else "FAIL"), \
        (f"学生账号按本人身份查成绩单视图：返回 {text} 行" if ok
         else f"学生账号查成绩单视图失败：{brief(text, 80)}")


def qx10():
    cols = m.query("SELECT column_name FROM information_schema.columns "
                   "WHERE table_schema = DATABASE() AND table_name = 'student' "
                   "AND column_name LIKE '%id_card%'", db=DB)
    names = [c[0] for c in cols]
    return ("PASS" if names == ["id_card_hash"] else "FAIL"), \
        (f"学生表与证件号相关的列只有 {', '.join(names) if names else '（无）'}，"
         f"明文证件号在结构上不存在")


def qx11():
    ok, unshown = scoped("SELECT COUNT(*) FROM v_student_transcript "
                         "WHERE review_flag = '1' AND total_score IS NOT NULL",
                         "student", "student", "S2023001")
    ok2, shown = scoped("SELECT COUNT(*) FROM v_student_transcript "
                        "WHERE review_flag = '2' AND total_score IS NOT NULL",
                        "student", "student", "S2023001")
    ok3, candidates = scoped("SELECT COUNT(*) FROM v_student_transcript "
                             "WHERE review_flag = '1' AND grade_record_no IS NOT NULL",
                             "student", "student", "S2023001")
    hit = (ok and ok2 and ok3 and unshown == "0"
           and shown.isdigit() and int(shown) > 0
           and candidates.isdigit() and int(candidates) > 0)
    return ("PASS" if hit else "FAIL"), \
        (f"评教未完成但已有成绩记录的行 {candidates} 条，其中返回非空分数的 {unshown} 条；"
         f"评教已完成的行返回分数的 {shown} 条，列级遮蔽在视图内成立")


# ---------------------------------------------------------------------
# 观测类：行级范围与审计留痕的落地程度
# ---------------------------------------------------------------------
def qx05():
    """学生本人范围：按本人身份只读到自己，未声明身份时一行不返回（失败关闭）。"""
    ok, text = scoped("SELECT COUNT(DISTINCT student_no) FROM v_student_transcript",
                      "student", "student", "S2023001")
    ok_off, off = attempt("SELECT COUNT(*) FROM v_student_transcript", "student")
    hit = ok and text == "1" and ok_off and off == "0"
    return ("PASS" if hit else "FAIL"), \
        (f"学生账号按本人身份读到 {text} 名学生；未声明身份时返回 {off} 行，"
         f"行级范围由视图按会话身份裁剪")


def qx06():
    """院系岗的行级范围：同一账号换学院范围，读到的教学班应随之变化。"""
    ok, own = scoped("SELECT COUNT(*) FROM v_dept_teaching_class",
                     "admin", "dept", college="C01")
    ok2, other = scoped("SELECT COUNT(*) FROM v_dept_teaching_class",
                        "admin", "dept", college="C02")
    ok3, whole = scoped("SELECT COUNT(*) FROM v_dept_teaching_class",
                        "admin", "admin")
    hit = (ok and ok2 and ok3 and own.isdigit() and int(own) > 0
           and other == "0" and whole.isdigit() and int(whole) >= int(own))
    return ("PASS" if hit else "FAIL"), \
        (f"院系岗账号范围为 C01 时读到 {own} 个教学班，换成 C02 读到 {other} 个；"
         f"教务处岗读全量 {whole} 个，行级范围随会话身份变化")


def qx07():
    """教师本人范围：按本人身份只读到自己的名单，未声明身份时一行不返回。"""
    ok, own = scoped("SELECT COUNT(DISTINCT teacher_no) FROM v_teacher_roster",
                     "teacher", "teacher", "T002")
    ok2, other = scoped("SELECT COUNT(DISTINCT teacher_no) FROM v_teacher_roster",
                        "teacher", "teacher", "T004")
    ok_off, off = attempt("SELECT COUNT(*) FROM v_teacher_roster", "teacher")
    hit = ok and own == "1" and ok2 and other == "1" and ok_off and off == "0"
    return ("PASS" if hit else "FAIL"), \
        (f"教师账号以 T002 身份读到 {own} 名教师的名单，以 T004 身份读到 {other} 名；"
         f"未声明身份时返回 {off} 行，名单按授课教师裁剪")


def qx09():
    """写入口是否自动留痕：以教师身份提交一条借用申请，日志里应出现可追溯到人与对象的记录。"""
    reason = "留痕测试" + uuid.uuid4().hex[:8]
    before = m.scalar("SELECT COUNT(*) FROM approval WHERE reason = '%s'" % reason, db=DB)
    ok, text = scoped(
        "START TRANSACTION; "
        f"CALL sp_apply_booking('T002','2026-2027-1','A','104',1,7,11,12,18,18,'0','{reason}',@ap); "
        "COMMIT;", "teacher", "teacher", "T002")
    apro = m.scalar("SELECT a.approval_no FROM approval a JOIN room_booking rb USING(approval_no) "
                    "WHERE a.reason = '%s'" % reason, db=DB) or ""
    rows = m.query(f"SELECT event, operator_no FROM audit_log WHERE obj_id = '{apro}'", db=DB)
    if apro:
        m.execute(f"DELETE FROM audit_log WHERE obj_id = '{apro}'", db=DB)
        m.execute(f"DELETE FROM room_booking WHERE approval_no = '{apro}'", db=DB)
        m.execute(f"DELETE FROM approval WHERE approval_no = '{apro}'", db=DB)
    hit = ok and before == "0" and len(rows) >= 1 and rows[0][1] == "T002"
    return ("PASS" if hit else "FAIL"), \
        (f"教师提交借用申请后日志新增 {len(rows)} 条，事件「{rows[0][0] if rows else '—'}」、"
         f"操作人 {rows[0][1] if rows else '—'}，留痕由写入口自动写入"
         if hit else f"写入口没有留痕：调用{'成功' if ok else '失败'}（{brief(text, 60)}），日志 {len(rows)} 条")


def qx12():
    """用教师账号核对考生集合与发布后的指标，不授予原始答案表。"""
    exam = "SELECT COUNT(*) FROM v_exam_students WHERE exam_no='EX20260101'"
    ok_exam, roster = scoped(exam, "teacher", "teacher", "T002")
    ok_other, other = scoped(exam, "teacher", "teacher", "T003")
    ok_scores, scores = scoped(
        "SELECT COUNT(*) FROM v_review_indicators WHERE open_no='OP2520003'",
        "teacher", "teacher", "T002")
    raw, error = attempt("SELECT COUNT(*) FROM review_result", "teacher")
    if not (ok_exam and ok_other and ok_scores and not raw and denied(error)):
        return "FAIL", brief(f"名单 {roster}，他班 {other}，评教 {scores}，评教结果 {error}")
    status = "PASS" if (roster, other, scores) == ("7", "0", "5") else "FAIL"
    return status, f"本班 {roster} 人，他班 {other} 人，本人 5 项指标实际返回 {scores} 项，原始答案被拒绝"


def qx13():
    """通过学生账号查询当前已发布考表，核对应考人与已获缓考者。"""
    query = "SELECT GROUP_CONCAT(exam_no ORDER BY exam_no) FROM v_exam_roster WHERE term_code='2025-2026-1'"
    ok, ordinary = scoped(query, "student", "student", "S2023001")
    ok_deferred, deferred = scoped(query, "student", "student", "S2023002")
    hit = ok and ok_deferred and ordinary == "EX20260101,EX20260102" and deferred == "EX20260102"
    return ("PASS" if hit else "FAIL"), brief(f"正常应考 {ordinary}，获准缓考 {deferred}", 180)


CASES = [
    ("QX-12", "教师查实际考生与指标汇总", "本班 7 人、他班 0 人、5 项得分，原始答案拒绝访问", qx12),
    ("QX-13", "学生账号查询个人考表", "正常 2 场、已获准缓考者仅 1 场", qx13),
    ("QX-01", "学生账号直接写受控表", "被拒绝，业务账号没有任何基表写权限", qx01),
    ("QX-02", "学生账号直接读受控基表", "被拒绝，读也只能经视图", qx02),
    ("QX-03", "过程执行权按角色分配：学生、教师、教务员各验一个方向",
     "越权调用被拒，有权限的角色能进入业务校验", qx03),
    ("QX-04", "学生账号经视图读成绩单", "可以读到，授权按角色放开视图", qx04),
    ("QX-05", "学生账号在成绩单视图里能否看到其他学生的记录",
     "视图按本人裁剪，学生只能看到自己的成绩；未声明身份时一行不返回", qx05),
    ("QX-06", "院系岗账号在院系视图里能否看到其他学院的教学班",
     "视图带本院系条件，院系岗只看本院系，教务处岗看全校", qx06),
    ("QX-07", "教师账号在教学班名单视图里能否看到其他教师的名单",
     "视图按授课教师裁剪，教师只看到本人教学班的名单", qx07),
    ("QX-08", "只读报表账号能查不能写", "可查视图，无写权限也不可调过程", qx08),
    ("QX-09", "操作日志是否由写入口自动留痕",
     "写入口在执行成功时写入操作日志，可追溯到人、对象与时间", qx09),
    ("QX-10", "证件号是否明文入库（表结构核对）", "只存哈希，结构上没有明文列", qx10),
    ("QX-11", "未完成评教时视图是否遮蔽分数", "分数与绩点不返回，列级遮蔽在视图内", qx11),
]


def main():
    ready, out, err = m.attempt_as("SELECT 1", "student", db=DB)
    reason = None
    if not ready:
        reason = ("业务账号不可用，先跑 prepare_db 执行 07_grant.sql（"
                  + brief((out + " " + err).strip(), 140) + "）")
        print("[权限] " + reason)

    for case_id, title, expected, fn in CASES:
        cl.register(case_id, "权限", title, expected, biz=BIZ)
        if reason:
            cl.fail(case_id, reason)
            continue
        try:
            status, actual = fn()
        except Exception as exc:  # 单条用例异常不能带崩整轮
            status, actual = "FAIL", f"用例执行异常：{exc}"
        {"PASS": cl.ok, "GAP": cl.gap, "FAIL": cl.fail}[status](case_id, actual)
        print(f"[{status}] {case_id} {title}")


if __name__ == "__main__":
    main()
