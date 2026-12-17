# -*- coding: utf-8 -*-
"""建库脚本的补充定义。

物理模型给出表、列、主键、候选键、外键；模型之外还有四类信息由这里补：
值域与范围约束、索引设计、生成列、类型与默认值订正。
每条都指回设计说明书的依据，便于与文档逐条核对。
"""

CHARSET = "utf8mb4"
COLLATE = "utf8mb4_0900_ai_ci"

# ---------------------------------------------------------------- 九个域
# 与表 6-1、图 6-1 的域划分一致，建表脚本按此顺序分块输出，便于逐域核对。
DOMAINS = [
    ("① 组织与人员", ["college", "major", "class", "student", "teacher", "admin", "title_change", "teaching_qualification"]),
    ("② 课程与选课", ["term", "study_requirement", "assessment_type", "course", "course_prerequisite", "program",
                   "program_major", "program_item", "plan", "teaching_class", "teaching_assignment", "class_group",
                   "enrollment_window", "enrollment", "class_major", "class_session", "schedule_change",
                   "exemption_apply", "attachment"]),
    ("③ 成绩", ["gpa_rule", "gpa_rule_band", "grading_scheme", "grading_item", "grade_record", "grade_item_score",
              "grade_change", "grade_check", "grade_review", "paper_analysis"]),
    ("④ 考试", ["exam_schedule", "exam_class", "exam_room", "exam_invigilator", "exam_deferral", "exam_assignment"]),
    ("⑤ 学籍", ["student_status", "change_type", "change_rule", "status_change", "family", "grad_audit"]),
    ("⑥ 教室与时间资源", ["building", "room_type", "room", "timeslot", "room_booking"]),
    ("⑦ 毕业设计", ["thesis_topic", "thesis_topic_apply", "thesis_project", "thesis_stage_req", "thesis_material", "thesis_change"]),
    ("⑧ 评教", ["review_batch", "review_item", "review_result"]),
    ("⑨ 审批与审计", ["course_approval_step", "grade_approval_step", "exam_approval_step",
                  "status_approval_step", "resource_approval_step", "thesis_approval_step", "audit_log"]),
]

# ---------------------------------------------------------------- 值域约束
# 格式：键 (表, 列)，值取设计说明书附录 C 的备注口径，"1 在读/2 休学" 这类写法
# 既生成 CHECK，也生成报告里的值域字典。
VALUES_DOC = {
    ("class_session", "status"): "1 有效/0 已替换",
    ("class_session", "week_parity"): "0 全周/1 单周/2 双周",
    ("room_booking", "week_parity"): "0 全周/1 单周/2 双周",
    ("teaching_class", "teach_mode"): "1 常规/2 多媒体",
    ("grading_scheme", "rounding_rule"): "1 四舍五入/2 进位/3 截断",
    ("student", "gender"): "1 男/2 女",
    ("student_status", "status"): "1 在读/2 休学/3 保留学籍/4 退学/5 肄业/6 毕业/7 结业",
    ("student_status", "study_status"): "1 在校/2 离校",
    ("status_change", "effect_status"): "1 待生效/2 已生效/3 冲突待裁决",
    ("teaching_class", "status"): "1 待排课/2 已排课/3 可选/4 停课/5 已结课/6 已撤销",
    ("enrollment", "status"): "1 已选/2 已退选",
    ("enrollment", "study_nature"): "1 初修/2 重修/3 补修",
    ("enrollment", "review_flag"): "1 应评/2 已评",
    ("status_change", "applicant_type"): "1 教师代提/2 学生本人",
    ("exemption_apply", "confirm_result"): "1 同意/2 不同意",
    ("attachment", "doc_type"): "1 调课/2 停课/3 免听/4 缓考/5 改分/6 查卷/7 学籍异动/8 借用/9 毕设/10 成绩审核",
    ("grade_record", "grade_mark"): "1 正考/2 补考/3 重修/4 缓考/5 缺考/6 作弊/7 免修",
    ("grade_record", "entry_status"): "1 未录/2 已录/3 已提交",
    ("grading_scheme", "status"): "1 草稿/2 已确认/3 停用",
    ("gpa_rule", "status"): "1 启用/2 停用",
    ("exam_schedule", "type"): "1 正考/2 补考/3 缓考",
    ("exam_schedule", "status"): "1 草稿/2 已发布/3 已替换/4 已撤销",
    ("exam_schedule", "exam_stage"): "1 期初/2 期中/3 期末",
    ("room", "status"): "1 可用/2 维修/3 停用/4 锁定",
    ("review_batch", "status"): "1 草拟/2 开放/3 关闭/4 结果已发布",
    ("thesis_project", "status"): "1 进行中/2 已完成/3 已终止",
    ("grade_check", "target_type"): "1 总评/2 成绩项",
    ("college", "status"): "1 在用/2 停用",
    ("major", "status"): "1 在用/2 停用",
    ("class", "status"): "1 在用/2 已毕业/3 已撤",
    ("teacher", "gender"): "1 男/2 女",
    ("admin", "data_scope"): "1 全校/2 本院系",
    ("term", "status"): "1 未开始/2 进行中/3 已结束",
    ("course", "status"): "1 在用/2 停用",
    ("program", "status"): "1 草拟/2 启用/3 停用",
    ("plan", "status"): "1 待建班/2 待排课/3 已发布/4 已撤销",
    ("enrollment_window", "category"): "1 正选/2 补选/3 退选/4 重修/5 免听",
    ("enrollment_window", "status"): "1 未开始/2 开放/3 已关闭",
    ("building", "status"): "1 在用/2 停用",
    ("change_rule", "from_status"): "1 在读/2 休学/3 保留学籍/4 退学/5 肄业/6 毕业/7 结业",
    ("change_rule", "to_status"): "1 在读/2 休学/3 保留学籍/4 退学/5 肄业/6 毕业/7 结业",
    ("schedule_change", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("schedule_change", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("exemption_apply", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("exemption_apply", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("grade_review", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("grade_review", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("grade_change", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("grade_change", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("grade_check", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("grade_check", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("exam_deferral", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("exam_deferral", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("status_change", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("status_change", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("room_booking", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("room_booking", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("thesis_topic", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("thesis_topic", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("thesis_material", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("thesis_material", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("thesis_change", "current_step"): "1 院系岗初审/2 教务处岗终审",
    ("thesis_change", "approval_status"): "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档",
    ("course_approval_step", "result"): "1 同意/2 退回",
    ("grade_approval_step", "result"): "1 同意/2 退回",
    ("exam_approval_step", "result"): "1 同意/2 退回",
    ("status_approval_step", "result"): "1 同意/2 退回",
    ("resource_approval_step", "result"): "1 同意/2 退回",
    ("thesis_approval_step", "result"): "1 同意/2 退回",
    ("review_item", "required_flag"): "1 必答/0 选答",
    ("thesis_topic", "pub_status"): "1 草拟/2 待审/3 已发布",
    ("thesis_topic_apply", "status"): "1 待处理/2 选中/3 未选中/4 已撤回/5 已失效",
    ("thesis_stage_req", "submit_role"): "1 学生/2 教师",
    ("thesis_stage_req", "required_flag"): "1 必需/0 可选",
    ("thesis_material", "audit_result"): "1 已提交/2 通过/3 退回",
    ("schedule_change", "change_type"): "1 调课/2 停课",
    ("schedule_change", "target_week_parity"): "0 全周/1 单周/2 双周",
}

# 文字型值域：直接给允许值，不按"1 在读/2 休学"的编码口径拆
VALUES_TEXT = {
    ("grad_audit", "audit_conclusion"): ["毕业", "不毕业"],
}

# 取值随外部配置而变、由触发器校验的列，不在建表时写死 CHECK
TRIGGER_CHECKED = {
    ("review_result", "answers"),
}

# ---------------------------------------------------------------- 范围约束
# 键 (表, 列)，值是完整的 CHECK 表达式，直接取文档写明的区间。
RANGES_DOC = {
    ("program_item", "is_thesis"): "`is_thesis` IN (0,1)",
    ("room_booking", "people_count"): "`people_count` > 0",
    **{(table, col): expr
       for table in ("class_session", "room_booking")
       for col, expr in (
           ("weekday", "`weekday` BETWEEN 1 AND 7"),
           ("end_period", "`start_period` BETWEEN 1 AND 14 AND `end_period` BETWEEN `start_period` AND 14"),
           ("end_week", "`start_week` BETWEEN 1 AND 26 AND `end_week` BETWEEN `start_week` AND 26"),
       )},
    ("student", "enroll_year"): "`enroll_year` BETWEEN 1950 AND 2100",
    ("term", "term_no"): "`term_no` BETWEEN 1 AND 3",
    ("term", "weeks"): "`weeks` BETWEEN 1 AND 26",
    ("enrollment_window", "close_time"): "`close_time` > `open_time`",
    **{(table, "credits"): "`credits` BETWEEN 0.5 AND 20 AND MOD(`credits`, 0.5) = 0"
       for table in ("course", "plan", "program_item")},
    ("major", "duration_years"): "`duration_years` BETWEEN 2 AND 8",
    ("teaching_class", "capacity"): "`capacity` BETWEEN 1 AND 500",
    ("teaching_class", "selected_count"): "`selected_count` BETWEEN 0 AND `capacity`",
    ("teaching_class", "weekly_hours"): (
        "`weekly_hours` > 0 AND `weekly_sessions` > 0 AND `periods_per_session` > 0 "
        "AND `weekly_hours` = `weekly_sessions` * `periods_per_session`"
    ),
    ("exam_schedule", "start_period"): "`start_period` BETWEEN 1 AND 14",
    ("exam_schedule", "end_period"): "`end_period` BETWEEN `start_period` AND 14",
    ("exam_room", "assigned_count"): "`assigned_count` BETWEEN 0 AND `capacity_snapshot`",
    ("review_batch", "end_date"): "`end_date` >= `start_date`",
    ("grad_audit", "earned_credits"): (
        "`required_credits` > 0 AND `earned_credits` >= 0 "
        "AND (`audit_conclusion` <> '毕业' OR `earned_credits` >= `required_credits`)"
    ),
    **{(table, "step_ord"): "`step_ord` BETWEEN 1 AND 2"
       for table in ("course_approval_step", "grade_approval_step", "exam_approval_step",
                     "status_approval_step", "resource_approval_step", "thesis_approval_step")},
    ("grade_record", "total_score"): "`total_score` BETWEEN 0 AND 100",
    ("grade_item_score", "score"): "`score` BETWEEN 0 AND 100",
    ("grade_change", "old_score"): "`old_score` BETWEEN 0 AND 100",
    ("grade_change", "new_score"): "`new_score` BETWEEN 0 AND 100",
    ("grading_scheme", "pass_threshold"): "`pass_threshold` BETWEEN 0 AND 100",
    ("grading_item", "weight_point"): "`weight_point` BETWEEN 0 AND 10000",
    ("gpa_rule_band", "points"): "`points` BETWEEN 0 AND 5",
    ("gpa_rule_band", "lower_bound"): "`lower_bound` BETWEEN 0 AND 100",
    ("gpa_rule_band", "upper_bound"): "`upper_bound` BETWEEN 0 AND 100 AND `upper_bound` >= `lower_bound`",
    ("room", "capacity"): "`capacity` > 0",
    ("review_batch", "min_sample"): "`min_sample` >= 0",
    ("review_result", "total_score"): "`total_score` BETWEEN 0 AND 100",
    ("thesis_project", "total_score"): "`total_score` BETWEEN 0 AND 100",
    ("thesis_topic", "capacity"): "`capacity` > 0",
    ("program", "total_credits"): "`total_credits` > 0",
    ("schedule_change", "target_weekday"): "`target_weekday` BETWEEN 1 AND 7",
    ("schedule_change", "target_start_period"): "`target_start_period` BETWEEN 1 AND 14",
    ("schedule_change", "target_end_period"): "`target_end_period` BETWEEN 1 AND 14 AND `target_end_period` >= `target_start_period`",
    ("schedule_change", "target_start_week"): "`target_start_week` BETWEEN 1 AND 26",
    ("schedule_change", "target_end_week"): "`target_end_week` BETWEEN 1 AND 26 AND `target_end_week` >= `target_start_week`",
}

# ---------------------------------------------------------------- 表级检查
# 多父单据的审批记录必须恰有一个父栏非空；毕设审批的提交材料两列必须成对。
TABLE_CHECKS = [
    ("course_approval_step", "CK_COURSE_APPROVAL_STEP_PARENT",
     "(`change_no` IS NOT NULL) + (`exempt_no` IS NOT NULL) = 1"),
    ("grade_approval_step", "CK_GRADE_APPROVAL_STEP_PARENT",
     "(`grade_change_no` IS NOT NULL) + (`grade_check_no` IS NOT NULL) + (`review_no` IS NOT NULL) = 1"),
    ("thesis_approval_step", "CK_THESIS_APPROVAL_STEP_PARENT",
     "((`material_task_no` IS NULL AND `material_req_no` IS NULL) "
     "OR (`material_task_no` IS NOT NULL AND `material_req_no` IS NOT NULL)) "
     "AND ((`topic_no` IS NOT NULL) + (`change_no` IS NOT NULL) + (`material_task_no` IS NOT NULL) = 1)"),
]

# ---------------------------------------------------------------- 默认值
DEFAULTS = {
    ("program_item", "is_thesis"): "0",
    ("class_session", "status"): "'1'",
    ("term", "current_flag"): "0",
    ("teaching_class", "selected_count"): "0",
    ("teaching_class", "status"): "'1'",
    ("enrollment", "status"): "'1'",
    ("enrollment", "exempt_flag"): "0",
    ("enrollment", "review_flag"): "'1'",
    ("grade_record", "entry_status"): "'1'",
    ("grading_item", "included"): "1",
    ("gpa_rule_band", "upper_included"): "1",
    ("room", "status"): "'1'",
    ("building", "status"): "'1'",
    ("thesis_topic", "pub_status"): "'1'",
    **{(table, col): "'1'"
       for table in ("schedule_change", "exemption_apply", "grade_review", "grade_change", "grade_check",
                     "exam_deferral", "status_change", "room_booking", "thesis_change")
       for col in ("current_step", "approval_status")},
    ("status_change", "applicant_type"): "'2'",
}

# ---------------------------------------------------------------- 生成列
# C18 的条件唯一：状态为已选时 active_flag 取 1，退选行取 NULL，
# MySQL 唯一索引允许多个 NULL，于是历史退选不参与唯一性判定。
GENERATED = {
    ("enrollment", "active_flag"): "CASE WHEN `status` = '1' THEN 1 ELSE NULL END",
}

# ---------------------------------------------------------------- 类型订正
# 键 (表, 列)，值 (目标类型, 依据)。模型与文档不一致而必须改的才写在这里。
TYPE_OVERRIDES = {
}

# ---------------------------------------------------------------- 审计列
# 6.2.1 规定每张表统一带创建时间与更新时间，模型中未逐表画出，建表时补。
AUDIT_COLUMNS = [
    ("created_at", "datetime(3)", "NOT NULL DEFAULT CURRENT_TIMESTAMP(3)", "创建时间"),
    ("updated_at", "datetime(3)", "NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)", "更新时间"),
]

# ---------------------------------------------------------------- 索引设计
# 表 6-8 的 18 条索引中，第 4、7 条由候选键生成唯一键，这里只列其余 16 条。
# (表, 索引名, 列, 是否唯一, 对应查询)
INDEXES = [
    ("class_session", "IDX_SESSION_OPEN_STATUS", "open_no, status", False, "上课安排与四类课表"),
    ("class_session", "IDX_SESSION_ROOM_TIME", "building_code, room_no, weekday, start_period, status", False, "教室冲突复验与教室课表"),
    ("class_session", "IDX_SESSION_TEACHER_TIME", "teacher_no, weekday, start_period, status", False, "教师冲突复验与教师课表"),
    ("exam_schedule", "IDX_EXAM_TERM_STATUS", "term_code, status, exam_date", False, "已发布考试与考表查询"),
    ("exam_room", "IDX_EXAM_ROOM_SLOT", "building_code, room_no, exam_no", False, "考场教室冲突复验"),
    ("exam_invigilator", "IDX_EXAM_INVIGILATOR_TEACHER", "teacher_no, exam_no", False, "监考教师冲突复验"),
    ("room_booking", "IDX_BOOKING_ROOM_TIME", "building_code, room_no, term_code, weekday, start_period", False, "教室借用冲突复验"),
    ("enrollment", "IDX_ENROLL_OPEN_STATUS", "open_no, status", False, "教学班选课名单"),
    ("grade_record", "IDX_GRADE_ENTRY_PUB", "entry_status, pub_time", False, "登分待办与待发布"),
    ("grade_review", "IDX_GRADE_REVIEW_TODO", "approval_status, current_step, apply_time", False, "成绩审核待办列表"),
    ("exam_deferral", "IDX_DEFERRAL_EXAM", "exam_no, enroll_no", False, "缓考待安排"),
    ("status_change", "IDX_STATUSCHG_STUDENT", "student_no, apply_time", False, "学籍卡片异动历史"),
    ("enrollment", "IDX_ENROLL_STUDENT_OPEN", "student_no, open_no, review_flag", False, "评教准入判定"),
    ("thesis_material", "IDX_MATERIAL_AUDIT", "audit_result, submit_time", False, "待审阶段提交"),
    ("audit_log", "IDX_LOG_OBJ", "obj_type, obj_id, oper_time", False, "按对象查审计"),
    ("review_result", "IDX_REVIEW_RESULT_BATCH", "batch_no, teacher_no", False, "评教结果归档汇总"),
]
