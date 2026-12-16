# -*- coding: utf-8 -*-
"""生成基础数据与业务测试数据：sql/10_seed.sql、sql/11_scenario.sql。

数据集锚定 2026-2027 学年第一学期为当前学期，2023 级为毕业年级，
覆盖成绩统计、不及格、选修学分、选课容量、时间冲突、评教排名等测试情形。
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "sql"

seed = ["-- 基础数据：组织、人员、课程、学期、教室、码表、规则", "SET NAMES utf8mb4;", ""]
biz = ["-- 业务数据：开课、教学班、排课、选课、成绩、考试、评教、毕设", "SET NAMES utf8mb4;", ""]


def q(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def ins(buf, table, cols, rows):
    if not rows:
        return
    if any(len(row) != len(cols) for row in rows):
        raise ValueError(f"{table} 的列数与数据不一致")
    buf.append(f"-- {table}: {len(rows)} 行")
    vals = ",\n  ".join("(" + ", ".join(q(v) for v in r) + ")" for r in rows)
    buf.append(f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n  {vals};")
    buf.append("")


def h(text):
    return hashlib.sha256(text.encode()).hexdigest()


TERM_META = {  # 学期 → (选课时间, 发布时间, 评教时间)
    "2025-2026-1": ("2025-06-05 09:00:00.000", "2026-01-20 10:00:00.000", "2026-01-16 10:00:00.000"),
    "2025-2026-2": ("2025-12-26 09:00:00.000", "2026-07-10 10:00:00.000", "2026-06-29 10:00:00.000"),
    "2026-2027-1": ("2026-09-08 09:00:00.000", None, None),
}
BATCH_OF = {"2025-2026-1": "RB2025B", "2025-2026-2": "RB2025A"}

# ---------------------------------------------------------------- ① 组织与人员
ins(seed, "college",
    ["college_code", "name", "type", "campus", "status", "short_name", "leader_no", "phone"],
    [("C01", "计算机学院", "1", "主校区", "1", "计算机", "T001", "0571-88001001"),
     ("C02", "数学学院", "1", "主校区", "1", "数学", "T008", "0571-88001002"),
     ("C03", "外国语学院", "1", "主校区", "1", "外语", "T009", "0571-88001003")])

ins(seed, "major",
    ["major_code", "name", "discipline", "duration_years", "degree_type", "national_code",
     "national_name", "direction", "status", "college_code"],
    [("M001", "计算机科学与技术", "工学", 4, "1", "080901", "计算机科学与技术", "人工智能方向", "1", "C01"),
     ("M002", "软件工程", "工学", 4, "1", "080902", "软件工程", "软件架构方向", "1", "C01"),
     ("M003", "信息安全", "工学", 4, "1", "080904", "信息安全", "网络空间安全方向", "1", "C01"),
     ("M004", "数学与应用数学", "理学", 4, "1", "070101", "数学与应用数学", "计算数学方向", "1", "C02")])

TEACHERS = [
    ("T001", "陈立群", "4", "1", "1", "1972-03-11", "3", "3", "数据库与数据工程", "1998-07-01", "C01", "C01"),
    ("T002", "王慧敏", "4", "1", "2", "1980-06-25", "3", "3", "数据库系统", "2006-09-01", "C01", "C01"),
    ("T003", "李国强", "2", "1", "1", "1985-11-02", "2", "2", "计算机网络", "2012-07-01", "C01", "C01"),
    ("T004", "赵敏", "3", "1", "2", "1979-01-19", "3", "3", "操作系统", "2005-09-01", "C01", "C01"),
    ("T005", "孙雅琴", "2", "1", "2", "1988-08-08", "2", "2", "大学语文", "2014-09-01", "C03", "C03"),
    ("T006", "周海涛", "3", "1", "1", "1982-04-30", "3", "3", "数据挖掘", "2009-07-01", "C01", "C01"),
    ("T007", "吴晓峰", "4", "1", "1", "1970-09-09", "3", "3", "软件工程", "1995-07-01", "C01", "C01"),
    ("T008", "郑丽华", "4", "1", "2", "1974-12-12", "3", "3", "应用数学", "1999-07-01", "C02", "C02"),
    ("T009", "何佳", "2", "1", "2", "1990-05-05", "2", "2", "英语教学", "2016-09-01", "C03", "C03"),
]
ins(seed, "teacher",
    ["teacher_no", "name", "title", "employ_status", "gender", "birth_date", "id_card_hash",
     "education", "degree", "research_field", "hire_date", "phone", "email",
     "college_code", "teaching_college_code"],
    [(t[0], t[1], t[2], t[3], t[4], t[5], h(t[0]), t[6], t[7], t[8], t[9],
      "138" + t[0][1:].zfill(8), t[0].lower() + "@edu.cn", t[10], t[11]) for t in TEACHERS])

ins(seed, "class", ["class_no", "name", "grade_year", "status", "major_code", "teacher_no"],
    [("K2301", "计科2301", 2023, "1", "M001", "T004"),
     ("K2302", "计科2302", 2023, "1", "M001", "T003"),
     ("K2401", "软工2401", 2024, "1", "M002", "T007")])

STUDENTS = [
    ("S2023001", "张伟", "1", "2005-02-14", "K2301", 2023),
    ("S2023002", "王芳", "2", "2005-07-03", "K2301", 2023),
    ("S2023003", "李娜", "2", "2005-09-21", "K2301", 2023),
    ("S2023004", "刘洋", "1", "2005-04-08", "K2301", 2023),
    ("S2023005", "陈静", "2", "2005-11-30", "K2302", 2023),
    ("S2023006", "杨帆", "1", "2005-01-16", "K2302", 2023),
    ("S2023007", "赵磊", "1", "2005-06-27", "K2302", 2023),
    ("S2023008", "周敏", "2", "2005-03-05", "K2302", 2023),
    ("S2024001", "孙浩", "1", "2006-05-12", "K2401", 2024),
    ("S2024002", "吴倩", "2", "2006-08-19", "K2401", 2024),
    ("S2024003", "郑爽", "2", "2006-10-23", "K2401", 2024),
    ("S2024004", "冯强", "1", "2006-02-01", "K2401", 2024),
]
ins(seed, "student",
    ["student_no", "name", "gender", "birth_date", "id_card_hash", "ethnic", "hometown",
     "duration_years", "enroll_year", "enroll_date", "enroll_major_code", "gaokao_no",
     "phone", "email"],
    [(s[0], s[1], s[2], s[3], h(s[0]), "汉族", "浙江杭州", 4, s[5], f"{s[5]}-09-01",
      "M001" if s[4].startswith("K23") else "M002", f"GK{s[0]}", "139" + s[0][-8:],
      s[0].lower() + "@stu.edu.cn") for s in STUDENTS])

MAJOR_OF = {"K2301": ("C01", "M001"), "K2302": ("C01", "M001"), "K2401": ("C01", "M002")}
ins(seed, "student_status",
    ["student_no", "current_grade", "status", "study_status", "effect_term",
     "expect_grad_date", "college_code", "major_code", "class_no"],
    [(s[0], 2026 - s[5] + 1, "1", "1", "2026-2027-1", f"{s[5] + 4}-06-30",
      MAJOR_OF[s[4]][0], MAJOR_OF[s[4]][1], s[4]) for s in STUDENTS])

ins(seed, "admin",
    ["staff_no", "name", "post", "data_scope", "phone", "employ_status", "college_code"],
    [("A001", "钱敏", "1", "2", "13700000001", "1", "C01"),
     ("A002", "朱元", "2", "1", "13700000002", "1", "C01"),
     ("A003", "蒋华", "1", "2", "13700000003", "1", "C02")])

ins(seed, "title_change", ["teacher_no", "effect_date", "title", "assess_date", "remark"],
    [("T002", "2018-09-01", "3", "2018-06-15", "晋升副教授"),
     ("T002", "2025-09-01", "4", "2025-06-20", "晋升教授"),
     ("T004", "2015-09-01", "3", "2015-06-18", "晋升副教授")])

QUAL = [("T001", "C0001"), ("T001", "C0002"), ("T001", "C1003"), ("T001", "C9001"),
        ("T002", "C0003"), ("T002", "C0006"), ("T002", "C1001"),
        ("T003", "C0005"), ("T004", "C0004"),
        ("T005", "C2001"), ("T005", "C2002"),
        ("T006", "C1002"), ("T006", "C1003"),
        ("T007", "C0002"), ("T007", "C0006")]

# ---------------------------------------------------------------- 学期与节次
ins(seed, "term", ["term_code", "academic_year", "term_no", "weeks", "current_flag",
                   "start_date", "end_date", "status"],
    [("2025-2026-1", "2025-2026", 1, 20, 0, "2025-09-01", "2026-01-16", "3"),
     ("2025-2026-2", "2025-2026", 2, 20, 0, "2026-02-23", "2026-07-10", "3"),
     ("2026-2027-1", "2026-2027", 1, 18, 1, "2026-09-07", "2027-01-10", "2")])

PERIODS = [("08:00", "08:45"), ("08:55", "09:40"), ("10:00", "10:45"), ("10:55", "11:40"),
           ("14:00", "14:45"), ("14:55", "15:40"), ("16:00", "16:45"), ("16:55", "17:40"),
           ("19:00", "19:45"), ("19:55", "20:40"), ("20:50", "21:35"), ("21:45", "22:30")]
sin = []
for term in ("2025-2026-1", "2025-2026-2", "2026-2027-1"):
    for i, (st, et) in enumerate(PERIODS, 1):
        sin.append((term, i, 45, 10, st, et, "1"))
ins(seed, "timeslot", ["term_code", "period_no", "period_minutes", "break_minutes",
                       "start_time", "end_time", "slot_type"], sin)

# ---------------------------------------------------------------- 教室资源
ins(seed, "building", ["building_code", "name", "campus", "floors", "status"],
    [("A", "第一教学楼", "1", 5, "1"), ("B", "实验楼", "1", 4, "1")])
ins(seed, "room_type", ["room_type_no", "name", "schedulable_flag"],
    [(1, "普通教室", 1), (2, "多媒体教室", 1), (3, "机房", 1), (4, "报告厅", 0)])
ins(seed, "room", ["building_code", "room_no", "name", "room_type_no", "capacity",
                   "function_area", "status"],
    [("A", "101", "A101多媒体教室", 2, 60, "公共教学", "1"),
     ("A", "102", "A102普通教室", 1, 50, "公共教学", "1"),
     ("A", "103", "A103多媒体教室", 2, 120, "公共教学", "1"),
     ("A", "104", "A104研讨室", 1, 5, "小班研讨", "1"),
     ("A", "105", "A105维修中教室", 1, 40, "公共教学", "2"),
     ("B", "201", "B201机房", 3, 40, "计算机实验", "1"),
     ("B", "202", "B202机房", 3, 40, "计算机实验", "1"),
     ("B", "301", "B301报告厅", 4, 200, "学术活动", "1")])

# ---------------------------------------------------------------- 码表与规则
ins(seed, "study_requirement", ["requirement_no", "name", "major_credit_flag", "sort_no"],
    [(1, "必修课", 1, 1), (2, "专业选修课", 1, 2), (3, "通识选修课", 0, 3), (4, "实践环节", 1, 4)])
ins(seed, "assessment_type", ["assessment_no", "name", "exam_flag", "compose_desc"],
    [(1, "考试", 1, "笔试"), (2, "考查", 0, "论文"), (3, "课程设计", 0, "设计报告")])

COURSES = [
    ("C0001", "程序设计基础", 4.0, 64, "1", "Introduction to Programming", 32, 32, "程序设计入门", "C01"),
    ("C0002", "数据结构", 4.0, 64, "1", "Data Structures", 48, 16, "数据结构与算法基础", "C01"),
    ("C0003", "数据库系统原理", 3.0, 48, "1", "Database Systems", 40, 8, "关系数据库原理", "C01"),
    ("C0004", "操作系统", 4.0, 64, "1", "Operating Systems", 48, 16, "操作系统原理", "C01"),
    ("C0005", "计算机网络", 3.0, 48, "1", "Computer Networks", 40, 8, "网络体系结构", "C01"),
    ("C0006", "软件工程", 3.0, 48, "1", "Software Engineering", 40, 8, "软件过程与建模", "C01"),
    ("C1001", "数据库课程设计", 2.0, 32, "2", "Database Course Project", 8, 24, "数据库综合实践", "C01"),
    ("C1002", "数据挖掘导论", 2.0, 32, "2", "Data Mining", 24, 8, "数据挖掘方法", "C01"),
    ("C1003", "人工智能导论", 2.0, 32, "2", "Artificial Intelligence", 24, 8, "人工智能基础", "C01"),
    ("C2001", "大学语文", 2.0, 32, "3", "College Chinese", 32, 0, "大学语文", "C03"),
    ("C2002", "心理健康教育", 1.0, 16, "3", "Mental Health", 16, 0, "心理健康", "C03"),
    ("C9001", "毕业设计", 8.0, 256, "4", "Graduation Project", 0, 256, "毕业设计", "C01"),
]
ins(seed, "course",
    ["course_no", "name", "credits", "total_hours", "type", "status", "en_name",
     "lecture_hours", "practice_hours", "intro", "college_code"],
    [(c[0], c[1], c[2], c[3], c[4], "1", c[5], c[6], c[7], c[8], c[9]) for c in COURSES])

ins(seed, "course_prerequisite", ["course_no", "prereq_course_no", "prereq_type", "min_score"],
    [("C0002", "C0001", "1", 60.0), ("C0003", "C0002", "1", 60.0)])

ins(seed, "teaching_qualification", ["teacher_no", "course_no", "valid_from"],
    [(t, c, "2020-09-01") for t, c in QUAL])

ins(seed, "program",
    ["program_no", "name", "grade_year", "version_no", "status", "duration_years",
     "total_credits", "total_hours", "req_major", "req_limited", "req_free", "effect_year"],
    [(1, "2023级计算机科学与技术培养方案", 2023, "V1.0", "2", 4, 160.0, 2600, 100.0, 40.0, 20.0, "2023"),
     (2, "2024级软件工程培养方案", 2024, "V1.0", "2", 4, 160.0, 2600, 100.0, 40.0, 20.0, "2024")])
ins(seed, "program_major", ["program_no", "major_code", "is_primary"],
    [(1, "M001", 1), (2, "M002", 1)])

REQ_BY_TYPE = {"1": 1, "2": 2, "3": 3, "4": 4}
ASSESS_BY_TYPE = {"1": 1, "2": 3, "3": 2, "4": 3}
pit, item_no = [], 1
for prog in (1, 2):
    for c in COURSES:
        pit.append((item_no, 1, 5, c[2], c[3], c[6], c[7], prog, c[0],
                    REQ_BY_TYPE[c[4]], ASSESS_BY_TYPE[c[4]], int(c[0]=="C9001")))
        item_no += 1
ins(seed, "program_item",
    ["item_no", "gpa_flag", "suggest_term", "credits", "total_hours", "lecture_hours",
     "practice_hours", "program_no", "course_no", "requirement_no", "assessment_no", "is_thesis"], pit)

ins(seed, "gpa_rule", ["gpa_rule_no", "gpa_ver_no", "effect_scope", "status"],
    [("G01", 1, "全校本科课程", "1")])
ins(seed, "gpa_rule_band",
    ["gpa_rule_no", "gpa_ver_no", "band_no", "band_name", "lower_bound", "upper_bound",
     "upper_included", "points"],
    [("G01", 1, 1, "不及格", 0.0, 59.9, 1, 0.0),
     ("G01", 1, 2, "及格", 60.0, 69.9, 1, 1.0),
     ("G01", 1, 3, "中", 70.0, 79.9, 1, 2.0),
     ("G01", 1, 4, "良", 80.0, 89.9, 1, 3.0),
     ("G01", 1, 5, "优", 90.0, 100.0, 1, 4.0)])

ins(seed, "change_type",
    ["type_code", "name", "category", "change_affil", "effect_rule", "is_final"],
    [("CT01", "休学", "1", 0, "1", 0), ("CT02", "复学", "1", 0, "1", 0),
     ("CT03", "退学", "1", 0, "1", 1), ("CT04", "转专业", "2", 1, "2", 0)])
ins(seed, "change_rule", ["type_code", "from_status", "to_status", "remark"],
    [("CT01", "1", "2", "在读可休学"), ("CT02", "2", "1", "休学可复学"),
     ("CT03", "1", "4", "在读可退学"), ("CT03", "2", "4", "休学可退学"),
     ("CT04", "1", "1", "在读可转专业")])

ins(seed, "family", ["student_no", "name", "relation", "id_type", "id_no", "phone", "working"],
    [("S2023001", "张建国", "1", "1", h("F1"), "13600000001", 1),
     ("S2023001", "李秀英", "2", "1", h("F2"), "13600000002", 1),
     ("S2023002", "王强", "1", "1", h("F3"), "13600000003", 1)])

ins(seed, "review_batch",
    ["batch_no", "type", "year", "term_code", "start_date", "end_date", "status",
     "min_sample", "pub_time"],
    [("RB2025B", "1", 2025, "2025-2026-1", "2026-01-01", "2026-01-20", "4", 3,
      "2026-01-25 10:00:00.000"),
     ("RB2025A", "1", 2026, "2025-2026-2", "2026-06-01", "2026-06-30", "4", 3,
      "2026-07-05 10:00:00.000")])

REVIEW_ITEMS = [("I01", "教学态度认真负责"), ("I02", "教学内容充实准确"),
                ("I03", "教学方法灵活有效"), ("I04", "教学效果显著"), ("I05", "总体评价")]
rows = []
for batch in ("RB2025B", "RB2025A"):
    for k, (code, title) in enumerate(REVIEW_ITEMS, 1):
        rows.append((f"{batch}-{code}", title, "1", "1", "1|2|3|4|5", "1-5", 20.0, k, batch))
ins(seed, "review_item",
    ["item_code", "item_title", "item_type", "required_flag", "options", "value_range",
     "weight", "sort_no", "batch_no"], rows)

STAGES = [(1, "1", 1, "1", "1", "1", "2026-10-01", "2026-11-15"),
          (2, "2", 2, "2", "1", "1", "2027-03-01", "2027-04-15"),
          (3, "3", 3, "3", "1", "1", "2027-05-01", "2027-05-20"),
          (4, "4", 4, "4", "1", "1", "2027-05-21", "2027-06-05")]
STAGE_NAMES = {1: "开题", 2: "中期检查", 3: "预答辩", 4: "答辩"}
ins(seed, "thesis_stage_req",
    ["req_no", "grad_year", "stage", "stage_name", "stage_order", "material_type", "submit_role",
     "required_flag", "pre_rule", "start_date", "end_date"],
    [(s[0], 2027, s[1], STAGE_NAMES[s[0]], s[2], s[3], s[4], s[5], "无前置要求", s[6], s[7]) for s in STAGES])

# ---------------------------------------------------------------- ② 课程与选课
ins(biz, "enrollment_window",
    ["window_no", "category", "grade_year", "status", "name", "open_time", "close_time", "term_code"],
    [(1, "1", 2023, "3", "2025-2026-1 正选", "2025-06-01", "2025-06-30", "2025-2026-1"),
     (2, "1", 2023, "3", "2025-2026-2 正选", "2025-12-01", "2026-01-10", "2025-2026-2"),
     (3, "1", 2023, "2", "2023 级正选", "2026-09-01", "2027-01-10", "2026-2027-1"),
     (4, "1", 2024, "2", "2024 级正选", "2026-09-01", "2027-01-10", "2026-2027-1"),
     (5, "3", 2023, "2", "2023 级退选", "2026-09-01", "2027-01-10", "2026-2027-1"),
     (6, "3", 2024, "2", "2024 级退选", "2026-09-01", "2027-01-10", "2026-2027-1")])

# (open_no, plan_no, 课程, 学期, 教师, 教室, 星期, 起节, 止节, 起周, 止周, 容量, 状态, 班级, 考核方式)
SPEC = [
    ("OP2510001", 1, "C0003", "2025-2026-1", "T002", ("A", "101"), 1, 1, 2, 1, 16, 60, "5", ["K2301"], 1),
    ("OP2510002", 2, "C0005", "2025-2026-1", "T003", ("A", "102"), 2, 3, 4, 1, 16, 50, "5", ["K2301"], 1),
    ("OP2510003", 3, "C1001", "2025-2026-1", "T002", ("B", "201"), 4, 5, 6, 1, 16, 40, "5", ["K2301"], 3),
    ("OP2510004", 4, "C2001", "2025-2026-1", "T005", ("A", "103"), 3, 1, 2, 1, 16, 120, "5", ["K2301", "K2302"], 2),
    ("OP2520001", 5, "C0004", "2025-2026-2", "T004", ("A", "101"), 1, 3, 4, 1, 16, 60, "5", ["K2301"], 1),
    ("OP2520002", 6, "C1002", "2025-2026-2", "T006", ("B", "202"), 5, 1, 2, 1, 16, 40, "5", ["K2301"], 2),
    ("OP2520003", 7, "C0006", "2025-2026-2", "T002", ("A", "102"), 2, 1, 2, 1, 16, 50, "5", ["K2301"], 1),
    ("OP2520004", 8, "C2002", "2025-2026-2", "T005", ("A", "103"), 4, 1, 2, 1, 16, 60, "5", ["K2301"], 2),
    ("OP2610001", 9, "C1003", "2026-2027-1", "T006", ("A", "101"), 3, 3, 4, 1, 16, 5, "3", ["K2301"], 2),
    ("OP2610002", 10, "C1003", "2026-2027-1", "T001", ("A", "102"), 3, 3, 4, 1, 16, 30, "3", ["K2401"], 2),
    ("OP2610003", 11, "C2002", "2026-2027-1", "T005", ("B", "201"), 4, 1, 2, 1, 16, 40, "3", ["K2301"], 2),
    ("OP2610004", 12, "C2001", "2026-2027-1", "T005", ("B", "202"), 3, 3, 4, 1, 16, 40, "3", ["K2302"], 2),
    ("OP2610005", 13, "C0005", "2026-2027-1", "T003", None, None, None, None, None, None, 50, "1", ["K2301"], 1),
    ("OP2610006", 14, "C0002", "2026-2027-1", "T001", None, None, None, None, None, None, 60, "1", ["K2302"], 1),
    ("OP2610007", 15, "C0001", "2026-2027-1", "T001", None, None, None, None, None, None, 60, "1", ["K2301"], 1),
]

course_info = {row[0]: row for row in COURSES}
plans, tclasses, assigns, cgroups, occ = [], [], [], [], []
for (ono, pno, course, term, teacher, room, wd, p1, p2, w1, w2, cap, status, classes, assess) in SPEC:
    info = course_info[course]
    plans.append((pno, "2", 0, info[2], info[3], info[6], info[7], 1, 1,
                  course, term, "C01", assess, "A001"))
    tclasses.append((ono, pno, course, term, f"{course}-{ono[-3:]}", cap, 0, None, status,
                     "1", 2, 1, 2))
    assigns.append((ono, teacher, "1", info[3]))
    for c in classes:
        cgroups.append((ono, c, 1 if c == classes[0] else 0))
    if room:
        rid = f"{room[0]}-{room[1]}"
        for rt, res in (("1", rid), ("2", teacher)):
            occ.append((rt, res, term, wd, p1, p2, w1, w2, "0", "1", ono, "1"))
        for c in classes:
            occ.append(("3", c, term, wd, p1, p2, w1, w2, "0", "1", ono, "1"))

ins(biz, "plan", ["plan_no", "status", "mismatch_flag", "credits", "total_hours",
                  "lecture_hours", "practice_hours", "planned_class_count", "confirm_flag",
                  "course_no", "term_code", "college_code", "assessment_no", "staff_no"], plans)
ins(biz, "teaching_class", ["open_no", "plan_no", "course_no", "term_code", "group_name",
                            "capacity", "selected_count", "scheduled_count", "status",
                            "teach_mode", "weekly_hours", "weekly_sessions",
                            "periods_per_session"], tclasses)
ins(biz, "teaching_assignment", ["open_no", "teacher_no", "teach_role", "assigned_hours"], assigns)
ins(biz, "class_group", ["open_no", "class_no", "is_primary"], cgroups)
sessions = [(row[1], row[0], row[4], *row[5], *row[6:11], "0", "1")
            for row in SPEC if row[5]]
ins(biz, "class_session", ["session_no", "open_no", "teacher_no", "building_code", "room_no",
                           "weekday", "start_period", "end_period", "start_week", "end_week",
                           "week_parity", "status"], sessions)
ins(biz, "timeslot_occupancy", ["resource_type", "resource_id", "term_code", "weekday",
                                "start_period", "end_period", "start_week", "end_week",
                                "week_parity", "source_type", "source_doc_no", "status"], occ)

GRADES = {
    "OP2510001": {"S2023001": 95.0, "S2023002": 88.0, "S2023003": 76.0, "S2023004": 92.0,
                  "S2023005": 65.0, "S2023006": 58.0, "S2023007": 83.0, "S2023008": 100.0},
    "OP2510002": {"S2023001": 55.0, "S2023002": 48.0, "S2023003": 72.0, "S2023004": 61.0,
                  "S2023005": 58.0, "S2023006": 85.0, "S2023007": 90.0, "S2023008": 67.0},
    "OP2510003": {"S2023001": 90.0, "S2023002": 82.0, "S2023003": 78.0, "S2023004": 95.0,
                  "S2023005": 88.0, "S2023006": 70.0, "S2023007": 76.0, "S2023008": 91.0},
    "OP2510004": {"S2023001": 86.0, "S2023002": 79.0, "S2023003": 92.0, "S2023004": 74.0,
                  "S2023005": 81.0, "S2023006": 68.0, "S2023007": 88.0, "S2023008": 95.0},
    "OP2520001": {"S2023001": 87.0, "S2023002": 59.0, "S2023003": 91.0, "S2023004": 78.0,
                  "S2023005": 62.0, "S2023006": 55.0, "S2023007": 84.0, "S2023008": 79.0},
    "OP2520002": {"S2023001": 82.0, "S2023002": 75.0, "S2023003": 90.0, "S2023004": 68.0,
                  "S2023005": 71.0, "S2023006": 64.0, "S2023007": 55.0, "S2023008": 88.0},
    "OP2520003": {"S2023001": 89.0, "S2023002": 76.0, "S2023003": 83.0, "S2023004": 70.0,
                  "S2023005": 66.0, "S2023006": 62.0, "S2023007": 80.0, "S2023008": 92.0},
    "OP2520004": {"S2023001": 90.0, "S2023002": 85.0, "S2023003": 78.0, "S2023004": 82.0,
                  "S2023005": 74.0, "S2023006": 88.0, "S2023007": 79.0, "S2023008": 95.0},
}
CURRENT = {"OP2610001": ["S2023001", "S2023002", "S2023003", "S2023004", "S2023005"],
           "OP2610002": ["S2024001"],
           "OP2610003": ["S2023006"],
           "OP2610007": ["S2023001", "S2023002", "S2023003", "S2023004", "S2023005", "S2023006"]}
REVIEWED = {"OP2510001": "2", "OP2510002": "1", "OP2510003": "2", "OP2510004": "2",
            "OP2520001": "2", "OP2520002": "2", "OP2520003": "2", "OP2520004": "2"}

GRADING = {}
for s in SPEC:
    GRADING[s[0]] = [("TOTAL", "总评", 10000)]
GRADING["OP2520004"] = [("PT", "平时成绩", 3000), ("EXAM", "期末成绩", 7000)]

WINDOW_OF = {"2025-2026-1": 1, "2025-2026-2": 2, "2026-2027-1": 3}

COURSE_OF = {s[0]: s[2] for s in SPEC}
TERM_OF = {s[0]: s[3] for s in SPEC}

scheme_rows, gi_rows = [], []
gi_seq = 1
item_start = {}
for ono, items in GRADING.items():
    scheme_rows.append((ono, "2", 10000, "1", 60.0, "G01", 1))
    item_start[ono] = gi_seq
    for code, name, weight in items:
        gi_rows.append((gi_seq, code, name, weight, 1, gi_seq, ono))
        gi_seq += 1

enrolls, grade_rows, gis_rows = [], [], []
enroll_no, gr_seq = 1, 1
ENROLL_OF = {}


def add_enrollment(student, ono, term, review):
    global enroll_no
    window = 4 if student.startswith("S2024") else WINDOW_OF[term]
    enrolls.append((enroll_no, student, ono, window, COURSE_OF[ono], term,
                    TERM_META[term][0], "1", "1", 0, review,
                    TERM_META[term][2] if review == "2" else None))
    ENROLL_OF[(ono, student)] = enroll_no
    enroll_no += 1
    return enroll_no - 1


UNPUBLISHED = {"OP2520003", "OP2520004"}  # 已录未提交，用于成绩提交与发布测试

for ono, per in GRADES.items():
    term = TERM_OF[ono]
    published = TERM_META[term][1] if ono not in UNPUBLISHED else None
    status = "3" if ono not in UNPUBLISHED else "2"
    for student, score in per.items():
        en = add_enrollment(student, ono, term, REVIEWED[ono])
        gr_no = f"GR{gr_seq:06d}"
        gr_seq += 1
        grade_rows.append((gr_no, en, "1", None, score, status, TERM_META[term][0], published))
        for i, (code, name, weight) in enumerate(GRADING[ono]):
            gis_rows.append((gr_no, item_start[ono] + i, score, "1"))

for ono, students in CURRENT.items():
    term = TERM_OF[ono]
    for student in students:
        add_enrollment(student, ono, term, "1")

ins(biz, "grading_scheme", ["open_no", "status", "weight_precision", "rounding_rule",
                            "pass_threshold", "gpa_rule_no", "gpa_ver_no"], scheme_rows)
ins(biz, "grading_item", ["item_no", "item_code", "name", "weight_point", "included",
                          "sort_no", "open_no"], gi_rows)
ins(biz, "enrollment", ["enroll_no", "student_no", "open_no", "window_no", "course_no",
                        "term_code", "enroll_time", "status", "study_nature", "exempt_flag",
                        "review_flag", "review_time"], enrolls)
ins(biz, "grade_record", ["grade_record_no", "enroll_no", "grade_mark", "mark_reason",
                          "total_score", "entry_status", "entry_time", "pub_time"], grade_rows)
ins(biz, "grade_item_score", ["grade_record_no", "item_no", "score", "entry_mode"], gis_rows)

biz.append("-- OP2520004 有一位学生缺期末明细，用于缺项禁止提交测试（C17）")
biz.append("UPDATE grade_item_score gis JOIN grade_record gr ON gr.grade_record_no = gis.grade_record_no "
           "JOIN enrollment e ON e.enroll_no = gr.enroll_no JOIN grading_item gi "
           "  ON gi.item_no = gis.item_no AND gi.item_code = 'EXAM' "
           "SET gis.score = NULL WHERE e.open_no = 'OP2520004' AND e.student_no = 'S2023008';")
biz.append("")

biz.append("-- 学生时间片占用按实际教室课次复制占用（与 sp_enroll 口径一致）")
biz.append("INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, "
           "start_period, end_period, start_week, end_week, week_parity, source_type, "
           "source_doc_no, status) "
           "SELECT DISTINCT '5', e.student_no, o.term_code, o.weekday, o.start_period, o.end_period, "
           "o.start_week, o.end_week, o.week_parity, '1', e.open_no, '1' "
           "FROM enrollment e JOIN timeslot_occupancy o "
           "  ON o.source_doc_no = e.open_no AND o.resource_type = '1' AND o.status = '1' "
           "WHERE e.status = '1' AND NOT EXISTS (SELECT 1 FROM timeslot_occupancy x "
           "  WHERE x.resource_type = '5' AND x.resource_id = e.student_no "
           "    AND x.term_code = o.term_code AND x.weekday = o.weekday "
           "    AND x.start_period = o.start_period);")
biz.append("")
biz.append("-- 已选人数与实际修读记录对齐")
biz.append("UPDATE teaching_class tc SET selected_count = (SELECT COUNT(*) FROM enrollment e "
           "WHERE e.open_no = tc.open_no AND e.status = '1');")
biz.append("")

biz.append("""
UPDATE timeslot_occupancy o JOIN class_session s ON s.open_no=o.source_doc_no
SET o.session_no=s.session_no WHERE o.source_type='1';
""")
# ---------------------------------------------------------------- ④ 考试
ins(biz, "exam_schedule", ["exam_no", "name", "type", "term_code", "exam_stage",
                           "exam_date", "start_period", "end_period", "status", "revision", "prev_exam_no",
                           "cancel_reason"],
    [("EX20260101", "数据库系统原理期末考试", "1", "2025-2026-1", "3", "2026-01-05", 1, 2, "2", 1, None, None),
     ("EX20260102", "计算机网络期末考试", "1", "2025-2026-1", "3", "2026-01-07", 3, 4, "2", 1, None, None),
     ("EX20260103", "操作系统期末考试", "1", "2025-2026-2", "3", "2026-06-25", 1, 2, "2", 1, None, None)])
ins(biz, "exam_class", ["exam_no", "open_no"],
    [("EX20260101", "OP2510001"), ("EX20260102", "OP2510002"), ("EX20260103", "OP2520001")])
ins(biz, "exam_room", ["exam_no", "room_seq_no", "capacity_snapshot", "assigned_count",
                       "alloc_time", "building_code", "room_no"],
    [("EX20260101", "1", 60, 8, "2025-12-01 10:00:00.000", "A", "101"),
     ("EX20260102", "1", 50, 8, "2025-12-01 10:00:00.000", "A", "102"),
     ("EX20260103", "1", 60, 8, "2026-05-20 10:00:00.000", "A", "101")])
ins(biz, "exam_invigilator", ["exam_no", "room_seq_no", "teacher_no", "invigilator_role"],
    [("EX20260101", "1", "T001", "1"), ("EX20260101", "1", "T004", "2"),
     ("EX20260102", "1", "T003", "1"), ("EX20260102", "1", "T007", "2"),
     ("EX20260103", "1", "T004", "1")])

# ---------------------------------------------------------------- ⑨ 审批与审计
ins(biz, "approval", ["approval_no", "biz_type", "current_step", "status", "applicant_type",
                      "applicant_no", "open_no", "enroll_no", "apply_time", "reason",
                      "confirm_no", "confirm_result", "confirm_time"],
    [("AP202601000001", "8", "2", "3", "1", "T001", None, None,
      "2026-12-01 09:00:00.000", "借用 A103 举办学术讲座", None, None, None),
     ("AP202601000002", "4", "2", "3", "2", "S2023002", None, None,
      "2026-01-02 09:00:00.000", "因病申请缓考", None, None, None),
     ("AP202601000003", "5", "1", "1", "1", "T002", None, 6,
      "2026-12-05 09:00:00.000", "登分笔误，申请更正总评", None, None, None),
     ("AP202601000004", "1", "1", "1", "1", "T004", "OP2520001", None,
      "2026-02-25 09:00:00.000", "实验室设备调试，申请调课", None, None, None),
     ("AP202601000005", "7", "1", "1", "2", "S2023007", None, None,
      "2026-11-20 09:00:00.000", "因病休学一年", None, None, None)])
ins(biz, "schedule_change",
    ["change_no", "open_no", "change_type", "applicant_no", "apply_time", "reason",
     "target_building_code", "target_room_no", "target_weekday", "target_start_period",
     "target_end_period", "target_start_week", "target_end_week", "target_week_parity", "approval_no", "session_no", "from_week", "through_week", "target_teacher_no"],
    [("SC2026010001", "OP2520001", "1", "T004", "2026-02-25 09:00:00.000", "实验室设备调试，申请调课",
      "A", "103", 4, 3, 4, 1, 16, "0", "AP202601000004", 5, 1, 16, "T004")])
ins(biz, "approval_step", ["approval_no", "step_ord", "step_name", "admin_no", "result",
                           "opinion", "approve_time"],
    [("AP202601000001", 1, "院系岗初审", "A001", "1", "同意借用", "2026-12-01 10:00:00.000"),
     ("AP202601000001", 2, "教务处岗终审", "A002", "1", "同意", "2026-12-02 10:00:00.000"),
     ("AP202601000002", 1, "院系岗初审", "A001", "1", "情况属实", "2026-01-03 10:00:00.000"),
     ("AP202601000002", 2, "教务处岗终审", "A002", "1", "同意缓考", "2026-01-04 10:00:00.000")])
ins(biz, "attachment", ["attachment_no", "doc_type", "material_type",
                        "storage_uri", "uploader_no", "upload_time", "approval_no"],
    [(1, "1", "1", "oss://attach/1.pdf", "T001", "2026-12-01 09:05:00", "AP202601000001"),
     (2, "2", "2", "oss://attach/2.pdf", "S2023002", "2026-01-02 09:10:00", "AP202601000002")])

ins(biz, "grade_change", ["grade_change_no", "grade_record_no", "item_no", "term_code",
                          "old_score", "new_score", "reason", "evidence_ref", "apply_time",
                          "effect_time", "approval_no", "prev_change_no", "grade_check_no"],
    [("GC202601000001", "GR000006", None, "2025-2026-1", 58.0, 62.0, "登分笔误，实际为 62 分",
      None, "2026-12-05 09:00:00.000", None, "AP202601000003", None, None)])

ins(biz, "exam_deferral", ["deferral_no", "reason", "material_ref", "apply_date", "enroll_no",
                           "exam_no", "approval_no", "prev_deferral_no"],
    [("DF2026001", "因病无法参加期末考试", "oss://attach/2.pdf", "2026-01-02", 2,
      "EX20260101", "AP202601000002", None)])

# 从已发布安排恢复实际占用，保留分配时人数快照，剔除已获准缓考的学生。
biz.append("""
INSERT INTO exam_assignment (exam_no,enroll_no,room_seq_no,alloc_time)
SELECT ec.exam_no,e.enroll_no,r.room_seq_no,r.alloc_time FROM exam_class ec
JOIN enrollment e ON e.open_no=ec.open_no AND e.status='1'
JOIN exam_room r ON r.exam_no=ec.exam_no;

INSERT INTO timeslot_occupancy
    (resource_type, resource_id, term_code, weekday, start_period, end_period,
     start_week, end_week, week_parity, source_type, source_doc_no, status)
WITH resources AS (
    SELECT exam_no, '1' AS kind, CONCAT(building_code, '-', room_no) AS id FROM exam_room
    UNION ALL
    SELECT exam_no, '2', teacher_no FROM exam_invigilator
    UNION ALL
    SELECT DISTINCT ec.exam_no, '5', e.student_no
    FROM exam_class ec JOIN enrollment e ON e.open_no=ec.open_no AND e.status='1'
    WHERE NOT EXISTS (
        SELECT 1 FROM exam_deferral d JOIN approval a ON a.approval_no=d.approval_no
        WHERE d.enroll_no=e.enroll_no AND d.exam_no=ec.exam_no AND a.status='3'
    )
)
SELECT r.kind, r.id, x.term_code, WEEKDAY(x.exam_date)+1, x.start_period, x.end_period,
       1 + DATEDIFF(x.exam_date, t.start_date) DIV 7, 1 + DATEDIFF(x.exam_date, t.start_date) DIV 7,
       '0', '2', x.exam_no, '1'
FROM resources r JOIN exam_schedule x USING (exam_no) JOIN term t USING (term_code)
WHERE x.status='2';
""")

ins(biz, "status_change", ["change_no", "student_no", "type_code", "apply_time",
                           "effect_term", "old_snapshot", "new_value", "reason",
                           "effect_status", "effect_time", "effect_operator", "approval_no"],
    [("SC2026001", "S2023007", "CT01", "2026-11-20 09:00:00.000", "2026-2027-1",
      "学院=C01;专业=M001;班级=K2302;年级=4;状态=1", "状态=2", "因病休学一年", "1", None, None,
      "AP202601000005")])

ins(biz, "audit_log", ["log_no", "obj_type", "obj_id", "operator_no", "event", "oper_time",
                       "source_ip"],
    [("LG202601000001", "enrollment", "1", "S2023001", "选课", "2025-09-05 09:00:00", "10.0.0.11"),
     ("LG202601000002", "grade_record", "GR000001", "T002", "登分", "2025-12-20 10:00:00", "10.0.0.12"),
     ("LG202601000003", "approval", "AP202601000001", "A001", "审批", "2026-12-01 10:00:00", "10.0.0.13")])

# ---------------------------------------------------------------- ⑦ 毕业设计
TOPICS = [("TP2027001", "教务管理系统数据库设计与实现", "T001"),
          ("TP2027002", "基于关系模型的成绩分析平台", "T002"),
          ("TP2027003", "高并发选课系统的存储设计", "T003"),
          ("TP2027004", "教务数据仓库与报表体系", "T004"),
          ("TP2027005", "面向移动端的教务服务设计", "T005"),
          ("TP2027006", "毕业设计过程管理系统", "T006")]
ins(biz, "thesis_topic", ["topic_no", "grad_year", "title_cn", "title_en", "abstract",
                          "tutor_outside", "capacity", "pub_status", "source", "type",
                          "research_dir", "apply_limit", "scope", "tutor_no", "tutor_no2",
                          "approval_no"],
    [(t[0], 2027, t[1], "Teaching Administration System", "围绕教务业务完成数据库设计与实现",
      "", 2, "3", "1", "1", "数据库", 1.0, "计算机学院", t[2], None, None) for t in TOPICS])

ins(biz, "thesis_topic_apply", ["apply_no", "status", "opinion", "withdraw_reason",
                                "apply_time", "handle_time", "student_no", "topic_no"],
    [("TA2027001", "2", "教师已确认", "", "2026-10-10 09:00:00.000", "2026-10-12", "S2023001", "TP2027001"),
     ("TA2027002", "2", "教师已确认", "", "2026-10-10 09:00:00.000", "2026-10-12", "S2023002", "TP2027002"),
     ("TA2027003", "2", "教师已确认", "", "2026-10-10 09:00:00.000", "2026-10-12", "S2023003", "TP2027003"),
     ("TA2027004", "2", "教师已确认", "", "2026-10-10 09:00:00.000", "2026-10-12", "S2023004", "TP2027004"),
     ("TA2027005", "2", "教师已确认", "", "2026-10-10 09:00:00.000", "2026-10-12", "S2023005", "TP2027005"),
     ("TA2027006", "3", "题目已满", "", "2026-10-11 09:00:00.000", "2026-10-12", "S2023006", "TP2027006")])

ins(biz, "thesis_project", ["project_no", "student_no", "topic_no", "apply_no", "status",
                            "confirm_date", "total_score", "grade_level", "score_time",
                            "pub_time", "correct_reason"],
    [("PJ2027001", "S2023001", "TP2027001", "TA2027001", "2", "2026-10-15", 92.0, "优",
      "2027-06-10 10:00:00.000", "2027-06-15 10:00:00.000", None),
     ("PJ2027002", "S2023002", "TP2027002", "TA2027002", "2", "2026-10-15", 88.0, "良",
      "2027-06-10 10:00:00.000", "2027-06-15 10:00:00.000", None),
     ("PJ2027003", "S2023003", "TP2027003", "TA2027003", "2", "2026-10-15", 95.0, "优",
      "2027-06-10 10:00:00.000", "2027-06-15 10:00:00.000", None),
     ("PJ2027004", "S2023004", "TP2027004", "TA2027004", "2", "2026-10-15", 78.0, "中",
      "2027-06-10 10:00:00.000", "2027-06-15 10:00:00.000", None),
     ("PJ2027005", "S2023005", "TP2027005", "TA2027005", "2", "2026-10-15", 85.0, "良",
      "2027-06-10 10:00:00.000", "2027-06-15 10:00:00.000", None)])

ins(biz, "thesis_material", ["task_no", "req_no", "submit_time", "audit_result",
                             "audit_opinion", "auditor_no", "storage_uri",
                             "audit_time", "approval_no"],
    [("PJ2027001", 1, "2026-11-01 09:00:00.000", "2", "同意开题", "T001",
      "oss://thesis/PJ2027001/1.pdf", "2026-11-05 10:00:00", None),
     ("PJ2027002", 1, "2026-11-02 09:00:00.000", "2", "同意开题", "T002",
      "oss://thesis/PJ2027002/1.pdf", "2026-11-06 10:00:00", None),
     ("PJ2027003", 1, "2026-11-03 09:00:00.000", "1", "待审", "T003",
      "oss://thesis/PJ2027003/1.pdf", None, None)])

ins(biz, "thesis_change", ["change_no", "type", "effect_time", "old_value", "new_value",
                           "reason", "project_no", "approval_no"], [])

# ---------------------------------------------------------------- ⑧ 评教结果
TEACHER_SCORE = {"OP2510001": 4.8, "OP2510002": 4.2, "OP2510003": 4.6, "OP2510004": 4.0,
                 "OP2520001": 3.6, "OP2520002": 3.2, "OP2520003": 4.4, "OP2520004": 4.1}
results = []
teacher_of = {row[0]: row[4] for row in SPEC}
for ono, per in GRADES.items():
    term = TERM_OF[ono]
    batch = BATCH_OF[term]
    if REVIEWED.get(ono) != "2":
        continue
    for student_index, student in enumerate(per):
        items = []
        for k, (code, _) in enumerate(REVIEW_ITEMS):
            # 每题正负扰动各四次，题目间的均值有差异，便于核对逐题统计。
            delta = (0.1 if student_index % 2 else -0.1) + (k - 2) * 0.1
            score = max(1.0, min(5.0, round(TEACHER_SCORE.get(ono, 4.0) + delta, 1)))
            items.append({"item_code": f"{batch}-{code}", "num_score": score,
                          "opt_answer": None, "text_answer": None})
        total = round(sum(x["num_score"] for x in items) / len(items), 1)
        results.append((ENROLL_OF[(ono, student)], teacher_of[ono], batch,
                        TERM_META[term][2][:10], json.dumps(items, ensure_ascii=False), total))
ins(biz, "review_result",
    ["enroll_no", "teacher_no", "batch_no", "submit_time", "answers", "total_score"], results)

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "10_seed.sql").write_text("\n".join(seed), encoding="utf-8")
(OUT / "11_scenario.sql").write_text("\n".join(biz), encoding="utf-8")
print(f"10_seed.sql：{sum(1 for x in seed if x.startswith('INSERT'))} 条 INSERT")
print(f"11_scenario.sql：{sum(1 for x in biz if x.startswith('INSERT'))} 条 INSERT")
print(f"选课 {len(enrolls)}、成绩 {len(grade_rows)}、明细 {len(gis_rows)}、评教结果 {len(results)}")
