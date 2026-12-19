# -*- coding: utf-8 -*-
"""并发测试：多个会话在同一时刻发起同一业务，看库内是否只留一份结果。

SQL 用例文件是顺序执行的，造不出并发，所以这一组不在 用例/ 里，而由本文件驱动：
每个用例自建夹具，各会话按墙钟对齐到同一时刻发起动作，每条会话先把开始时刻与成败
写进 zz_conc，全部结束后由本文件统一判定并登记进 zz_case。

判定有两条共同前提：一是每个会话都必须留下登记（会话崩掉不能算"另一个成功"），
二是所有开始时刻的跨度要落在几百毫秒内（否则串行执行也能得出同样结论，测不到并发）。
这一组测的是并发下的正确性，不是高并发容量，吞吐与响应时间不在本套用例的能力范围内。
"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import case_log as cl
import mysql_exec as m

DB = m.DEFAULT_DB
SPREAD_MS = 500          # 各会话开始时刻允许的最大跨度
BURST = 20               # 抢座用例的并发会话数
BURST_SEATS = 5          # 抢座用例的容量

# 每轮只使用下列专用标识。遇到现有业务数据时停止，避免按前缀清除真实学生。
def fixture_keys():
    classes = ", ".join(f"'OPT9{i:06d}'" for i in range(1, 9))
    students = ", ".join(f"'{no}'" for no in burst_students())
    return classes, students


def check_fixtures():
    classes, students = fixture_keys()
    collisions = m.scalar(f"""
        SELECT EXISTS(SELECT 1 FROM teaching_class WHERE open_no IN ({classes}))
            OR EXISTS(SELECT 1 FROM student WHERE student_no IN ({students}))
            OR EXISTS(SELECT 1 FROM enrollment_window WHERE window_no IN (90001,90002))
            OR EXISTS(SELECT 1 FROM class_session WHERE open_no IN ({classes}))
    """, db=DB)
    if collisions != "0":
        raise RuntimeError("并发测试专用编号已被占用，请在独立的测试实例上重建夹具")


def clear_fixtures():
    classes, students = fixture_keys()
    m.execute(f"""
        START TRANSACTION;
        DELETE a FROM audit_log a JOIN class_session s
          ON a.obj_type='class_session' AND a.obj_id=CAST(s.session_no AS CHAR)
          WHERE s.open_no IN ({classes});
        DELETE a FROM audit_log a JOIN enrollment e ON a.obj_id=CAST(e.enroll_no AS CHAR)
          WHERE a.obj_type='enrollment' AND e.open_no IN ({classes});
        DELETE FROM class_session WHERE open_no IN ({classes});
        DELETE FROM enrollment WHERE open_no IN ({classes});
        DELETE FROM enrollment_window WHERE window_no IN (90001,90002);
        DELETE FROM teaching_assignment WHERE open_no IN ({classes});
        DELETE FROM class_group WHERE open_no IN ({classes});
        DELETE FROM teaching_class WHERE open_no IN ({classes});
        DELETE FROM student_status WHERE student_no IN ({students});
        DELETE FROM student WHERE student_no IN ({students});
        COMMIT;
    """, db=DB)

FIXTURE_BUILD = """
INSERT INTO enrollment_window (window_no, category, grade_year, status, name, open_time, close_time, term_code)
VALUES (90001,'1',2024,'2','并发正选',NOW()-INTERVAL 1 DAY,NOW()+INTERVAL 1 DAY,'2026-2027-1'),
       (90002,'3',2024,'2','并发退选',NOW()-INTERVAL 1 DAY,NOW()+INTERVAL 1 DAY,'2026-2027-1');
INSERT INTO teaching_class (open_no, plan_no, course_no, term_code, group_name,
                            capacity, selected_count, scheduled_count, status)
VALUES ('OPT9000001', 12, 'C2001', '2026-2027-1', '并发夹具一', 1, 0, 0, '3'),
       ('OPT9000002', 12, 'C2001', '2026-2027-1', '并发夹具二', 30, 0, 0, '3'),
       ('OPT9000003', 12, 'C2001', '2026-2027-1', '并发夹具三', 60, 0, 0, '1'),
       ('OPT9000004', 14, 'C0002', '2026-2027-1', '并发夹具四', 30, 0, 0, '1'),
       ('OPT9000005',  9, 'C1003', '2026-2027-1', '并发夹具五', 30, 0, 0, '3'),
       ('OPT9000006', 12, 'C2001', '2026-2027-1', '并发夹具六', 5, 0, 0, '3'),
       ('OPT9000007', 14, 'C0002', '2026-2027-1', '并发夹具七', 30, 0, 0, '1'),
       ('OPT9000008', 14, 'C0002', '2026-2027-1', '并发夹具八', 30, 0, 0, '1');

INSERT INTO teaching_assignment (open_no, teacher_no, teach_role, assigned_hours)
VALUES ('OPT9000003', 'T005', '1', 48),
       ('OPT9000004', 'T007', '1', 32),
       ('OPT9000007', 'T001', '1', 32),
       ('OPT9000008', 'T007', '1', 32);

INSERT INTO class_group (open_no, class_no, is_primary)
VALUES ('OPT9000003', 'K2301', 1),
       ('OPT9000004', 'K2302', 1),
       ('OPT9000007', 'K2301', 1),
       ('OPT9000008', 'K2302', 1);

INSERT INTO class_session (open_no, teacher_no, building_code, room_no, weekday,
                           start_period, end_period, start_week, end_week, week_parity, status)
VALUES ('OPT9000001', 'T001', 'A', '101', 7, 1, 2, 1, 16, '0', '1'),
       ('OPT9000002', 'T001', 'A', '102', 7, 3, 4, 1, 16, '0', '1'),
       ('OPT9000005', 'T001', 'A', '103', 7, 5, 6, 1, 16, '0', '1'),
       ('OPT9000006', 'T001', 'B', '201', 7, 7, 8, 1, 16, '0', '1');
"""


def burst_students():
    """抢座用例要的并发学生，学号用 S9 打头，与种子数据不冲突。"""
    return [f"S9{i:06d}" for i in range(1, BURST + 1)]


def burst_student_sql():
    rows = ",\n       ".join(
        f"('{no}', '并发测试生{no[-2:]}', 2024, '2024-09-01')" for no in burst_students())
    rows_status = ",\n       ".join(
        f"('{no}', '1', '1')" for no in burst_students())
    return (f"INSERT INTO student (student_no, name, enroll_year, enroll_date) VALUES\n       {rows};\n"
            f"INSERT INTO student_status (student_no, status, study_status) VALUES\n       {rows_status};\n")


# ---------------------------------------------------------------------
# 会话与断言工具
# ---------------------------------------------------------------------
def barrier(seconds=1.5):
    """让各会话对齐到同一墙钟时刻：目标时刻减去当前时刻，差多久睡多久。"""
    target = time.time() + seconds
    return f"DO SLEEP(GREATEST(0, {target:.3f} - UNIX_TIMESTAMP(SYSDATE(3))));\n"


def _spawn(script):
    tmp = tempfile.NamedTemporaryFile("wb", suffix=".sql", delete=False)
    tmp.write(script.encode("utf-8"))
    tmp.close()
    fh = open(tmp.name, "rb")
    args, env = m.cli(DB)
    proc = subprocess.Popen(args, stdin=fh,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    return proc, fh, Path(tmp.name)


def run_group(scripts):
    """同时启动一组会话，等全部结束后返回各自的 (退出码, 输出)。"""
    started = [_spawn(s) for s in scripts]
    results = []
    for proc, fh, path in started:
        out, err = proc.communicate()
        fh.close()
        path.unlink(missing_ok=True)
        results.append((proc.returncode, (out + err).decode("utf-8", "replace").strip()))
    return results


def run_pair(script_a, script_b):
    return run_group([script_a, script_b])


def logged(tag, sid, step="act"):
    """读一个会话登记的结论，返回 (是否成功, 报错或观测值)；没登记返回 (None, ...)。"""
    rows = m.query("SELECT CONCAT(ok, '|', msg) FROM zz_conc "
                   "WHERE tag = '%s' AND sid = '%s' AND step = '%s'" % (tag, sid, step), db=DB)
    if not rows:
        return None, "未登记（该会话没有跑完）"
    ok, _, msg = rows[0][0].partition("|")
    return ok == "1", msg


def starts(tag):
    """返回 (登记开始时刻的会话数, 开始时刻的最大跨度毫秒数)。"""
    row = m.query("SELECT COUNT(*), IFNULL(TIMESTAMPDIFF(MICROSECOND, MIN(ts), MAX(ts)) DIV 1000, -1) "
                  "FROM zz_conc WHERE tag = '%s' AND step = 'start'" % tag, db=DB)[0]
    return int(row[0]), int(row[1])


def both_logged(tag, expect):
    """所有会话都登记了开始时刻吗；返回 (是否齐全, 开始时刻跨度毫秒)。"""
    count, spread = starts(tag)
    return count == expect, spread


def _sids(n):
    """按顺序给出会话标识：A、B、C…；超过 26 个用 S1、S2…"""
    out = []
    for i in range(n):
        out.append(chr(ord("A") + i) if n <= 26 else f"S{i + 1}")
    return out


def reset(tag):
    m.execute(f"DELETE FROM zz_conc WHERE tag = '{tag}'", db=DB)


def brief(text, limit=70):
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def note_script(tag, sid, body):
    """给一段业务语句套上统一外壳：对齐墙钟、登记开始时刻、执行业务。"""
    return ("SET NAMES utf8mb4;\n" + barrier() +
            f"CALL hg_note('{tag}', '{sid}', 'start', '');\n" + body)


def case(case_id, title, expected):
    cl.register(case_id, "并发", title, expected)


def seq(tag, ids):
    """并发会话共用的前提：会话都跑完了，而且开始时刻确实重叠。"""
    complete, spread = both_logged(tag, len(ids))
    return complete and spread <= SPREAD_MS, spread


def all_logged(values):
    """会话崩掉时 logged() 返回 None，不能把它当成"另一个成功"。"""
    return all(v is not None for v in values)


# ---------------------------------------------------------------------
# HG-01 两人同抢最后一个名额
# ---------------------------------------------------------------------
def hg01():
    tag = "HG-01"
    reset(tag)
    a = note_script(tag, "A", f"CALL hg_txn('{tag}', 'A', 'act', "
                             "'CALL sp_enroll(''S2024003'', ''OPT9000001'', 90001, @e)');\n")
    b = note_script(tag, "B", f"CALL hg_txn('{tag}', 'B', 'act', "
                             "'CALL sp_enroll(''S2024004'', ''OPT9000001'', 90001, @e)');\n")
    run_pair(a, b)

    same_time, spread = seq(tag, ["A", "B"])
    oks = [logged(tag, sid)[0] for sid in ("A", "B")]
    wins = [x for x in oks if x is True]
    lost = logged(tag, "A")[1] if oks[0] is not True else logged(tag, "B")[1]
    selected = int(m.scalar("SELECT selected_count FROM teaching_class WHERE open_no = 'OPT9000001'", db=DB))
    rows = int(m.scalar("SELECT COUNT(*) FROM enrollment WHERE open_no = 'OPT9000001' AND status = '1'", db=DB))

    passed = same_time and all_logged(oks) and len(wins) == 1 and selected == 1 and rows == 1
    actual = (f"两侧开始时刻相差 {spread} 毫秒，成功 {len(wins)} 人，失败方提示「{brief(lost)}」；"
              f"已选人数 {selected}、有效修读 {rows}")
    return passed, actual


# ---------------------------------------------------------------------
# HG-02 名额判定在锁内：持锁方阻塞对手，超时不留痕，释放后重试成功
# ---------------------------------------------------------------------
def hg02():
    tag = "HG-02"
    reset(tag)
    a = note_script(tag, "A",
                    "START TRANSACTION;\n"
                    "SELECT open_no FROM teaching_class WHERE open_no = 'OPT9000002' FOR UPDATE;\n"
                    f"CALL hg_note('{tag}', 'A', 'lock', '已锁教学班行');\n"
                    "DO SLEEP(6.0);\n"
                    "ROLLBACK;\n"
                    f"CALL hg_note('{tag}', 'A', 'release', '已释放');\n")
    b = note_script(tag, "B",
                    "SET SESSION innodb_lock_wait_timeout = 2;\n"
                    f"CALL hg_wait('{tag}', 'A', 'lock', 'B');\n"
                    f"CALL hg_txn('{tag}', 'B', 'timeout', 'CALL sp_enroll(''S2024001'', ''OPT9000002'', 90001, @e)');\n"
                    f"CALL hg_value('{tag}', 'B', 'leftover', "
                    "'(SELECT COUNT(*) FROM enrollment WHERE student_no = ''S2024001'' AND open_no = ''OPT9000002'')');\n"
                    "DO SLEEP(5.0);\n"
                    f"CALL hg_txn('{tag}', 'B', 'retry', 'CALL sp_enroll(''S2024001'', ''OPT9000002'', 90001, @e)');\n")
    run_pair(a, b)

    same_time, spread = seq(tag, ["A", "B"])
    waited, wait_msg = logged(tag, "B", "wait")
    timeout_ok, timeout_msg = logged(tag, "B", "timeout")
    leftover = logged(tag, "B", "leftover")[1]
    retry_ok, _ = logged(tag, "B", "retry")
    rows = int(m.scalar("SELECT COUNT(*) FROM enrollment WHERE student_no = 'S2024001' "
                        "AND open_no = 'OPT9000002' AND status = '1'", db=DB))
    selected = int(m.scalar("SELECT selected_count FROM teaching_class WHERE open_no = 'OPT9000002'", db=DB))

    blocked = timeout_ok is False and "Lock wait timeout" in timeout_msg
    passed = (same_time and waited is True and blocked and leftover == "0"
              and retry_ok is True and rows == 1 and selected == 1)
    actual = (f"两侧开始时刻相差 {spread} 毫秒，{wait_msg}；对手持锁期间选课被阻塞并在 2 秒后超时"
              f"「{brief(timeout_msg, 50)}」，该生此时修读 {leftover} 条；"
              f"锁释放后重试成功，已选人数 {selected}")
    return passed, actual


# ---------------------------------------------------------------------
# HG-03 两个教学班同时抢同一教室同一格位
# ---------------------------------------------------------------------
def hg03():
    tag = "HG-03"
    reset(tag)
    a = note_script(tag, "A", f"CALL hg_txn('{tag}', 'A', 'act', "
                             "'CALL sp_schedule_class(''OPT9000003'', ''A'', ''101'', 3, 5, 6, 1, 16, ''0'', ''T005'')');\n")
    b = note_script(tag, "B", f"CALL hg_txn('{tag}', 'B', 'act', "
                             "'CALL sp_schedule_class(''OPT9000004'', ''A'', ''101'', 3, 5, 6, 1, 16, ''0'', ''T007'')');\n")
    run_pair(a, b)

    same_time, spread = seq(tag, ["A", "B"])
    oks = [logged(tag, sid)[0] for sid in ("A", "B")]
    wins = [x for x in oks if x is True]
    lost = logged(tag, "A")[1] if oks[0] is not True else logged(tag, "B")[1]
    occ = int(m.scalar("SELECT COUNT(*) FROM class_session s JOIN teaching_class tc ON tc.open_no=s.open_no "
                       "WHERE tc.term_code = '2026-2027-1' AND s.building_code = 'A' AND s.room_no = '101' "
                       "AND s.weekday = 3 AND s.start_period = 5 AND s.status = '1'", db=DB))
    done = int(m.scalar("SELECT COUNT(*) FROM teaching_class WHERE open_no IN ('OPT9000003','OPT9000004') "
                        "AND status = '2'", db=DB))

    passed = same_time and all_logged(oks) and len(wins) == 1 and occ == 1 and done == 1
    actual = (f"两侧开始时刻相差 {spread} 毫秒，成功 {len(wins)} 个，失败方提示「{brief(lost)}」；"
              f"该格位有效上课安排 {occ} 条，转为已排课的教学班 {done} 个")
    return passed, actual


# ---------------------------------------------------------------------
# HG-04 同一学生并发重复提交同一门课
# ---------------------------------------------------------------------
def hg04():
    tag = "HG-04"
    reset(tag)
    a = note_script(tag, "A", f"CALL hg_txn('{tag}', 'A', 'act', "
                             "'CALL sp_enroll(''S2024002'', ''OPT9000002'', 90001, @e)');\n")
    b = note_script(tag, "B", f"CALL hg_txn('{tag}', 'B', 'act', "
                             "'CALL sp_enroll(''S2024002'', ''OPT9000002'', 90001, @e)');\n")
    run_pair(a, b)

    same_time, spread = seq(tag, ["A", "B"])
    oks = [logged(tag, sid)[0] for sid in ("A", "B")]
    wins = [x for x in oks if x is True]
    lost = logged(tag, "A")[1] if oks[0] is not True else logged(tag, "B")[1]
    rows = int(m.scalar("SELECT COUNT(*) FROM enrollment WHERE student_no = 'S2024002' "
                        "AND open_no = 'OPT9000002' AND status = '1'", db=DB))

    passed = same_time and all_logged(oks) and len(wins) == 1 and rows == 1
    actual = (f"两侧开始时刻相差 {spread} 毫秒，成功 {len(wins)} 次，另一侧提示「{brief(lost)}」；"
              f"该生该教学班的有效修读 {rows} 条")
    return passed, actual


# ---------------------------------------------------------------------
# HG-05 同一修读记录被同时退选（夹具自建，不依赖其它用例）
# ---------------------------------------------------------------------
def hg05():
    tag = "HG-05"
    reset(tag)
    m.execute("START TRANSACTION; CALL sp_enroll('S2024003', 'OPT9000005', 90001, @e); COMMIT;", db=DB)
    row = m.query("SELECT enroll_no FROM enrollment WHERE student_no = 'S2024003' "
                  "AND open_no = 'OPT9000005' AND status = '1'", db=DB)
    if not row:
        return False, "夹具缺失：S2024003 没能选上 OPT9000005"
    enroll_no = row[0][0]
    before = int(m.scalar("SELECT selected_count FROM teaching_class WHERE open_no = 'OPT9000005'", db=DB))

    a = note_script(tag, "A", f"CALL hg_txn('{tag}', 'A', 'act', 'CALL sp_withdraw({enroll_no})');\n")
    b = note_script(tag, "B", f"CALL hg_txn('{tag}', 'B', 'act', 'CALL sp_withdraw({enroll_no})');\n")
    run_pair(a, b)

    same_time, spread = seq(tag, ["A", "B"])
    oks = [logged(tag, sid)[0] for sid in ("A", "B")]
    wins = [x for x in oks if x is True]
    lost = logged(tag, "A")[1] if oks[0] is not True else logged(tag, "B")[1]
    after = int(m.scalar("SELECT selected_count FROM teaching_class WHERE open_no = 'OPT9000005'", db=DB))
    status = m.scalar("SELECT status FROM enrollment WHERE enroll_no = %s" % enroll_no, db=DB)

    passed = same_time and all_logged(oks) and len(wins) == 1 and after == before - 1 and status == "2"
    actual = (f"两侧开始时刻相差 {spread} 毫秒，成功 {len(wins)} 次，另一侧提示「{brief(lost)}」；"
              f"已选人数 {before} → {after}，修读状态 {status}")
    return passed, actual


# ---------------------------------------------------------------------
# HG-06 同一教学班的退选与选课交错到达
# ---------------------------------------------------------------------
def hg06():
    tag = "HG-06"
    reset(tag)
    m.execute("START TRANSACTION; CALL sp_enroll('S2024002', 'OPT9000005', 90001, @e); COMMIT;", db=DB)
    row = m.query("SELECT enroll_no FROM enrollment WHERE student_no = 'S2024002' "
                  "AND open_no = 'OPT9000005' AND status = '1'", db=DB)
    if not row:
        return False, "夹具缺失：S2024002 没能选上 OPT9000005"
    enroll_no = row[0][0]

    a = note_script(tag, "A", f"CALL hg_txn('{tag}', 'A', 'act', 'CALL sp_withdraw({enroll_no})');\n")
    b = note_script(tag, "B", f"CALL hg_txn('{tag}', 'B', 'act', "
                             "'CALL sp_enroll(''S2024004'', ''OPT9000005'', 90001, @e)');\n")
    run_pair(a, b)

    same_time, spread = seq(tag, ["A", "B"])
    ok_a, msg_a = logged(tag, "A")
    ok_b, msg_b = logged(tag, "B")
    timed = [mm for mm in (msg_a, msg_b) if "Lock wait timeout" in mm or "Deadlock" in mm]
    selected = int(m.scalar("SELECT selected_count FROM teaching_class WHERE open_no = 'OPT9000005'", db=DB))
    rows = int(m.scalar("SELECT COUNT(*) FROM enrollment WHERE open_no = 'OPT9000005' AND status = '1'", db=DB))

    passed = same_time and ok_a is True and ok_b is True and not timed and selected == rows
    actual = (f"两侧开始时刻相差 {spread} 毫秒，退选{'成功' if ok_a else '失败'}、"
              f"选课{'成功' if ok_b else '失败'}，锁等待超时与死锁 {len(timed)} 次；"
              f"已选人数 {selected}、有效修读 {rows}")
    return passed, actual


# ---------------------------------------------------------------------
# HG-07 时段区间相交的两次排课安排
# 一侧先排入 1-2 节并保持事务不提交，另一侧随即排入 2-3 节：区间相交，
# 过程在写入前按锁内数据复验，第二次会等在锁上，等对方提交后读到已提交行并报冲突。
# ---------------------------------------------------------------------
def hg07():
    tag = "HG-07"
    reset(tag)
    a = note_script(tag, "A",
                    "START TRANSACTION;\n"
                    "CALL sp_schedule_class('OPT9000007', 'A', '103', 5, 1, 2, 1, 16, '0', 'T001');\n"
                    f"CALL hg_note('{tag}', 'A', 'held', '已排入 1-2 节且未提交');\n"
                    "DO SLEEP(3.0);\n"
                    "COMMIT;\n")
    b = note_script(tag, "B",
                    f"CALL hg_wait('{tag}', 'A', 'held', 'B');\n"
                    f"CALL hg_txn('{tag}', 'B', 'act', "
                    "'CALL sp_schedule_class(''OPT9000008'', ''A'', ''103'', 5, 2, 3, 1, 16, ''0'', ''T007'')');\n")
    run_pair(a, b)

    same_time, spread = seq(tag, ["A", "B"])
    waited, wait_msg = logged(tag, "B", "wait")
    held, held_msg = logged(tag, "A", "held")
    ok_b, msg_b = logged(tag, "B", "act")
    occ = int(m.scalar("SELECT COUNT(*) FROM class_session s JOIN teaching_class tc ON tc.open_no=s.open_no "
                       "WHERE tc.term_code = '2026-2027-1' AND s.building_code = 'A' AND s.room_no = '103' "
                       "AND s.weekday = 5 AND s.status = '1'", db=DB))

    if not (same_time and waited is True and held is True):
        return False, f"并发条件不成立：{wait_msg}，A 侧排课 {held_msg}"
    if occ <= 1:
        return ("PASS", f"两侧开始时刻相差 {spread} 毫秒；1-2 节安排尚未提交时，2-3 节被拦下"
                        f"（提示「{brief(msg_b, 50)}」），A-103 周五的有效上课安排 {occ} 条")
    return ("GAP", (f"两侧开始时刻相差 {spread} 毫秒；1-2 节安排尚未提交时，2-3 节仍排课成功："
                    f"两个区间相交的时段在 A-103 周五各留下一条有效上课安排（{occ} 条），"
                    f"过程没有在写入前按锁内数据复验"))


# ---------------------------------------------------------------------
# HG-08 二十个会话同抢五个名额
# ---------------------------------------------------------------------
def hg08():
    tag = "HG-08"
    reset(tag)
    students = burst_students()
    scripts = [note_script(tag, sid, f"CALL hg_txn('{tag}', '{sid}', 'act', "
                                     f"'CALL sp_enroll(''{no}'', ''OPT9000006'', 90001, @e)');\n")
               for sid, no in zip(_sids(len(students)), students)]
    run_group(scripts)

    same_time, spread = seq(tag, _sids(len(students)))
    oks = [logged(tag, sid)[0] for sid in _sids(len(students))]
    wins = [x for x in oks if x is True]
    failed = [x for x in oks if x is False]
    selected = int(m.scalar("SELECT selected_count FROM teaching_class WHERE open_no = 'OPT9000006'", db=DB))
    rows = int(m.scalar("SELECT COUNT(*) FROM enrollment WHERE open_no = 'OPT9000006' AND status = '1'", db=DB))

    passed = (same_time and len(wins) == BURST_SEATS and len(failed) == BURST - BURST_SEATS
              and selected == BURST_SEATS and rows == BURST_SEATS)
    actual = (f"{len(students)} 个会话在 {spread} 毫秒内同时抢 {BURST_SEATS} 个名额："
              f"成功 {len(wins)} 人、被拒 {len(failed)} 人；已选人数 {selected}、有效修读 {rows}")
    return passed, actual


CASES = [
    ("HG-01", "两个人同抢最后一个名额，只有一个能选中",
     "两侧同时发起，只一人成功，已选人数与有效修读均为 1", hg01),
    ("HG-02", "名额判定在锁内完成：持锁期间对手阻塞超时且不留痕",
     "对手锁等待超时后失败且无残留，锁释放后重试成功", hg02),
    ("HG-03", "两个教学班同时抢同一教室同一格位",
     "两侧同时发起，只有一条有效上课安排落库，只有一个教学班转为已排课", hg03),
    ("HG-04", "同一学生并发重复提交同一门课",
     "两侧同时发起，只有一条有效修读", hg04),
    ("HG-05", "同一修读记录被两个会话同时退选",
     "只退成功一次，已选人数只减一，不出现负数", hg05),
    ("HG-06", "同一教学班的退选与选课交错到达",
     "两侧都完成且无锁等待超时，人数与有效修读一致", hg06),
    ("HG-07", "时段区间相交的两次排课安排",
     "区间相交的第二次排课被拦下，教室里不留两条相交的有效上课安排", hg07),
    ("HG-08", "二十个会话同抢五个名额",
     "恰好五人成功、十五人被拒，已选人数与有效修读均为 5", hg08),
]


def main():
    print("[并发] 准备夹具")
    check_fixtures()
    m.execute("START TRANSACTION;\n" + FIXTURE_BUILD + burst_student_sql() + "COMMIT;", db=DB)
    try:
        for case_id, title, expected, fn in CASES:
            case(case_id, title, expected)
            try:
                outcome = fn()
            except Exception as exc:  # 夹具或会话异常也要留结论，不能带崩整轮
                outcome = (False, f"用例执行异常：{exc}")
            status, actual = outcome if isinstance(outcome[0], str) else \
                ("PASS" if outcome[0] else "FAIL", outcome[1])
            {"PASS": cl.ok, "GAP": cl.gap, "FAIL": cl.fail}[status](case_id, actual)
            print(f"[{status}] {case_id} {title}")
    finally:
        print("[并发] 清理夹具")
        clear_fixtures()
        check_fixtures()


if __name__ == "__main__":
    main()
