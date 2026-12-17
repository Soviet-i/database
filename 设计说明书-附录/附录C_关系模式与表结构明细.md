---
tags:
  - 学校课程/大三上
  - 数据库课设
course: 数据库系统原理课程设计
teacher: 李晶、刁婷
---

# 附录 C　关系模式与表结构明细

正文只保留域级概览与核心表，字段级结构集中在此，便于建库与逐表核对。

## C.1　关系模式清单

**附表 C-1　关系模式清单**

| 序号 | 表名 | 中文名 | 主键 | 候选键（UK） | 外键 | 域 |
| :-: | --- | --- | --- | --- | --- | --- |
| 1 | `college` | 学院 | `college_code` | — | —（负责人工号逻辑引用 `teacher`） | 组织与人员 |
| 2 | `major` | 专业 | `major_code` | — | `college_code` → `college` | 组织与人员 |
| 3 | `class` | 班级 | `class_no` | — | `major_code` → `major`；`teacher_no` → `teacher`（辅导员，可空） | 组织与人员 |
| 4 | `student` | 学生 | `student_no` | `id_card_hash` | `enroll_major_code` → `major`（逻辑引用） | 组织与人员 |
| 5 | `teacher` | 教师 | `teacher_no` | `id_card_hash` | `college_code` → `college`（人事归属）；`teaching_college_code` → `college`（可空） | 组织与人员 |
| 6 | `admin` | 教务管理员 | `staff_no` | — | `college_code` → `college`（人员归属） | 组织与人员 |
| 7 | `term` | 学期 | `term_code` | — | — | 课程与选课 |
| 8 | `timeslot` | 节次基准 | (`term_code`,`period_no`) | — | `term_code` → `term` | 教室与时间资源 |
| 9 | `exemption_apply` | 免听申请 | `exempt_no` | `approval_no` | `enroll_no` → `enrollment`；`confirm_no` 逻辑引用 `teacher` | 课程与选课 |
| 10 | `grade_review` | 成绩审核申请 | `review_no` | `approval_no` | `open_no` → `teaching_class`；`enroll_no` → `enrollment`（可空）；`applicant_no` 逻辑引用 `teacher` | 成绩 |
| 11 | `audit_log` | 操作日志 | `log_no` | — | —（被审对象为逻辑引用） | 审批与审计 |
| 12 | `attachment` | 附件 | `attachment_no` | — | —（`doc_type` 与 `approval_no` 按单据类型逻辑引用业务单） | 课程与选课 |
| 13 | `course` | 课程 | `course_no` | — | `college_code` → `college`（归口） | 课程与选课 |
| 14 | `program` | 培养方案 | `program_no` | (`name`,`grade_year`,`version_no`) | — | 课程与选课 |
| 15 | `program_major` | 方案适用专业 | (`program_no`,`major_code`) | — | `program_no` → `program`；`major_code` → `major` | 课程与选课 |
| 16 | `program_item` | 培养方案条目 | `item_no` | (`program_no`,`course_no`) | `program_no` → `program`；`course_no` → `course`；`requirement_no` → `study_requirement`；`assessment_no` → `assessment_type` | 课程与选课 |
| 17 | `study_requirement` | 修读要求 | `requirement_no` | `name` | — | 课程与选课 |
| 18 | `assessment_type` | 考核方式 | `assessment_no` | `name` | — | 课程与选课 |
| 19 | `course_prerequisite` | 课程先修 | (`course_no`,`prereq_course_no`) | — | 两列均 → `course` | 课程与选课 |
| 20 | `plan` | 开课计划 | `plan_no` | — | `course_no` → `course`；`term_code` → `term`；`college_code` → `college`；`assessment_no` → `assessment_type`；`staff_no` → `admin`（编制人） | 课程与选课 |
| 21 | `teaching_class` | 教学班 | `open_no` | — | `plan_no` → `plan` | 课程与选课 |
| 22 | `teaching_assignment` | 教学班授课 | (`open_no`,`teacher_no`) | — | `open_no` → `teaching_class`；`teacher_no` → `teacher` | 课程与选课 |
| 23 | `class_group` | 教学班合班 | (`open_no`,`class_no`) | — | `open_no` → `teaching_class`；`class_no` → `class` | 课程与选课 |
| 24 | `enrollment_window` | 选课阶段 | `window_no` | — | `term_code` → `term` | 课程与选课 |
| 25 | `enrollment` | 选课记录 | `enroll_no` | (`student_no`,`course_no`,`term_code`,`active_flag`) | `student_no` → `student`；`open_no` → `teaching_class`；`window_no` → `enrollment_window` | 课程与选课 |
| 26 | `schedule_change` | 调课单 | `change_no` | `approval_no` | `open_no` → `teaching_class`；(`target_building_code`,`target_room_no`) → `room`（目标教室，可空）；`session_no` → `class_session`（可空）；`target_teacher_no` → `teacher`（可空） | 课程与选课 |
| 27 | `grade_record` | 成绩记录 | `grade_record_no` | (`enroll_no`,`grade_mark`) | `enroll_no` → `enrollment`；`exam_no` → `exam_schedule`（可空） | 成绩 |
| 28 | `grade_item_score` | 成绩明细 | (`grade_record_no`,`item_no`) | — | `grade_record_no` → `grade_record`；`item_no` → `grading_item` | 成绩 |
| 29 | `grading_scheme` | 计分方案 | `open_no` | — | `open_no` → `teaching_class`；(`gpa_rule_no`,`gpa_ver_no`) → `gpa_rule`（可空） | 成绩 |
| 30 | `grading_item` | 成绩项 | `item_no` | (`open_no`,`item_code`) | `open_no` → `grading_scheme` | 成绩 |
| 31 | `grade_change` | 改分申请 | `grade_change_no` | `approval_no` | `grade_record_no` → `grade_record`；`item_no` → `grading_item`（可空）；`prev_change_no` → `grade_change`（可空）；`grade_check_no` → `grade_check`（可空） | 成绩 |
| 32 | `grade_check` | 查卷申请 | `grade_check_no` | `approval_no` | `grade_record_no` → `grade_record`；`item_no` → `grading_item`（可空） | 成绩 |
| 33 | `paper_analysis` | 试卷分析 | `open_no` | — | `open_no` → `teaching_class`；`teacher_no` → `teacher` | 成绩 |
| 34 | `gpa_rule` | 绩点规则 | (`gpa_rule_no`,`gpa_ver_no`) | — | — | 成绩 |
| 35 | `gpa_rule_band` | 绩点档位 | (`gpa_rule_no`,`gpa_ver_no`,`band_no`) | — | (`gpa_rule_no`,`gpa_ver_no`) → `gpa_rule` | 成绩 |
| 36 | `exam_schedule` | 考试安排 | `exam_no` | — | `term_code` → `term`；`prev_exam_no` → `exam_schedule`（可空） | 考试 |
| 37 | `exam_class` | 考试覆盖教学班 | (`exam_no`,`open_no`) | — | `exam_no` → `exam_schedule`；`open_no` → `teaching_class` | 考试 |
| 38 | `exam_room` | 考场分配 | (`exam_no`,`room_seq_no`) | — | `exam_no` → `exam_schedule`；(`building_code`,`room_no`) → `room` | 考试 |
| 39 | `exam_invigilator` | 监考安排 | (`exam_no`,`room_seq_no`,`teacher_no`) | — | (`exam_no`,`room_seq_no`) → `exam_room`；`teacher_no` → `teacher` | 考试 |
| 40 | `exam_deferral` | 缓考申请 | `deferral_no` | `approval_no` | `enroll_no` → `enrollment`；`exam_no` → `exam_schedule`；`prev_deferral_no` → `exam_deferral`（可空） | 考试 |
| 41 | `student_status` | 学籍 | `student_no` | — | `student_no` → `student`；`college_code` → `college`；`major_code` → `major`；`class_no` → `class` | 学籍 |
| 42 | `status_change` | 学籍异动 | `change_no` | `approval_no` | `student_no` → `student`；`type_code` → `change_type` | 学籍 |
| 43 | `change_type` | 异动类别 | `type_code` | `name` | — | 学籍 |
| 44 | `change_rule` | 异动类别规则 | (`type_code`,`from_status`) | — | `type_code` → `change_type` | 学籍 |
| 45 | `family` | 家庭成员 | (`student_no`,`name`,`relation`) | — | `student_no` → `student` | 学籍 |
| 46 | `grad_audit` | 毕业资格审核 | (`student_no`,`batch_no`) | — | `student_no` → `student` | 学籍 |
| 47 | `building` | 教学楼 | `building_code` | — | — | 教室与时间资源 |
| 48 | `room_type` | 教室类型 | `room_type_no` | `name` | — | 教室与时间资源 |
| 49 | `room` | 教室 | (`building_code`,`room_no`) | — | `building_code` → `building`；`room_type_no` → `room_type` | 教室与时间资源 |
| 50 | `title_change` | 职称变更 | (`teacher_no`,`effect_date`) | — | `teacher_no` → `teacher` | 组织与人员 |
| 51 | `teaching_qualification` | 授课资格 | (`teacher_no`,`course_no`) | — | `teacher_no` → `teacher`；`course_no` → `course` | 组织与人员 |
| 52 | `review_batch` | 评价批次 | `batch_no` | — | `term_code` → `term` | 评教 |
| 53 | `review_item` | 问卷指标 | `item_code` | — | `batch_no` → `review_batch` | 评教 |
| 54 | `review_result` | 评教结果 | (`enroll_no`,`teacher_no`) | — | `enroll_no` → `enrollment`；`teacher_no` → `teacher`；`batch_no` → `review_batch` | 评教 |
| 55 | `thesis_topic` | 毕设课题 | `topic_no` | `approval_no` | `tutor_no` → `teacher`；`tutor_no2` → `teacher`（可空） | 毕业设计 |
| 56 | `thesis_topic_apply` | 选题申请 | `apply_no` | — | `student_no` → `student`；`topic_no` → `thesis_topic` | 毕业设计 |
| 57 | `thesis_project` | 毕设任务 | `project_no` | `apply_no` | `student_no` → `student`；`topic_no` → `thesis_topic`；`apply_no` → `thesis_topic_apply` | 毕业设计 |
| 58 | `thesis_stage_req` | 毕设阶段要求 | `req_no` | (`grad_year`,`stage`) | —（届别为值，不建外键） | 毕业设计 |
| 59 | `thesis_material` | 毕设阶段提交 | (`task_no`,`req_no`) | `approval_no` | `task_no` → `thesis_project`；`req_no` → `thesis_stage_req` | 毕业设计 |
| 60 | `thesis_change` | 毕设变更申请 | `change_no` | `approval_no` | `project_no` → `thesis_project` | 毕业设计 |
| 61 | `exam_assignment` | 应考分配 | (`exam_no`,`enroll_no`) | `deferral_no` | (`exam_no`,`room_seq_no`) → `exam_room`；`enroll_no` → `enrollment`；`deferral_no` → `exam_deferral`（可空） | 考试 |
| 62 | `class_session` | 上课安排 | `session_no` | — | `open_no` → `teaching_class`；`teacher_no` → `teacher`；(`building_code`,`room_no`) → `room` | 课程与选课 |
| 63 | `room_booking` | 教室借用单 | `approval_no` | — | `term_code` → `term`；(`building_code`,`room_no`) → `room` | 教室与时间资源 |
| 64 | `class_major` | 教学班限选专业 | (`open_no`,`major_code`) | — | `open_no` → `teaching_class`；`major_code` → `major` | 课程与选课 |
| 65 | `course_approval_step` | 课程审批记录 | `step_id` | (`approval_no`,`step_ord`) | `change_no` → `schedule_change`（可空）；`exempt_no` → `exemption_apply`（可空）；`admin_no` → `admin` | 审批与审计 |
| 66 | `grade_approval_step` | 成绩审批记录 | `step_id` | (`approval_no`,`step_ord`) | `grade_change_no` → `grade_change`（可空）；`grade_check_no` → `grade_check`（可空）；`review_no` → `grade_review`（可空）；`admin_no` → `admin` | 审批与审计 |
| 67 | `exam_approval_step` | 考试审批记录 | `step_id` | (`approval_no`,`step_ord`) | `deferral_no` → `exam_deferral`；`admin_no` → `admin` | 审批与审计 |
| 68 | `status_approval_step` | 学籍审批记录 | `step_id` | (`approval_no`,`step_ord`) | `change_no` → `status_change`；`admin_no` → `admin` | 审批与审计 |
| 69 | `resource_approval_step` | 教室审批记录 | `step_id` | (`approval_no`,`step_ord`) | `approval_no` → `room_booking`；`admin_no` → `admin` | 审批与审计 |
| 70 | `thesis_approval_step` | 毕设审批记录 | `step_id` | (`approval_no`,`step_ord`) | `topic_no` → `thesis_topic`（可空）；(`material_task_no`,`material_req_no`) → `thesis_material`（可空）；`change_no` → `thesis_change`（可空）；`admin_no` → `admin` | 审批与审计 |

## C.2　核心表字段结构

本节收 20 张核心表的字段结构，按业务域先后排列。应考分配、上课安排、教室借用单、教学班限选专业四张业务表与六张分域审批记录表另收在 C.5，编号接在本节之后；两节合计 30 张，覆盖全部逐字段登记的表。

**附表 C-2　学生表 `student`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 学号 | `student_no` | CHAR(20) | 否 | PK | 入学分配，终身不变 |
| 2 | 姓名 | `name` | VARCHAR(50) | 否 | | |
| 3 | 性别 | `gender` | CHAR(1) | 是 | | 1 男 / 2 女 |
| 4 | 出生日期 | `birth_date` | DATE | 是 | | |
| 5 | 证件号哈希 | `id_card_hash` | CHAR(64) | 是 | UK | SHA-256 摘要，明文不落库（C02） |
| 6 | 民族 | `ethnic` | VARCHAR(20) | 是 | | |
| 7 | 生源地 | `hometown` | VARCHAR(60) | 是 | | |
| 8 | 学制 | `duration_years` | INT | 是 | | 年 |
| 9 | 入学级 | `enroll_year` | INT | 否 | | 入学年份，永不改 |
| 10 | 入学日期 | `enroll_date` | DATE | 否 | | |
| 11 | 入学专业代码 | `enroll_major_code` | CHAR(20) | 是 | | 逻辑引用 `major`，入学即固定 |
| 12 | 高考考生号 | `gaokao_no` | VARCHAR(20) | 是 | | |
| 13 | 联系电话 | `phone` | VARCHAR(20) | 是 | | |
| 14 | 电子邮箱 | `email` | VARCHAR(100) | 是 | | |

**附表 C-3　学籍表 `student_status`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 学号 | `student_no` | CHAR(20) | 否 | PK/FK | 与 `student` 同键，一人一条（C03） |
| 2 | 当前年级 | `current_grade` | INT | 是 | | 留级会变 |
| 3 | 学籍状态 | `status` | CHAR(1) | 否 | | 1 在读 / 2 休学 / 3 保留学籍 / 4 退学 / 5 肄业 / 6 毕业 / 7 结业 |
| 4 | 在校状态 | `study_status` | CHAR(1) | 否 | | 1 在校 / 2 离校 |
| 5 | 状态生效学期 | `effect_term` | VARCHAR(12) | 是 | | 逻辑引用 `term` |
| 6 | 预计毕业日期 | `expect_grad_date` | DATE | 是 | | |
| 7 | 当前学院代码 | `college_code` | CHAR(10) | 是 | FK | `college` |
| 8 | 当前专业代码 | `major_code` | CHAR(20) | 是 | FK | `major` |
| 9 | 当前班级编号 | `class_no` | CHAR(30) | 是 | FK | `class` |

**附表 C-4　学籍异动表 `status_change`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 异动单号 | `change_no` | CHAR(30) | 否 | PK | 只追加 |
| 2 | 学号 | `student_no` | CHAR(20) | 否 | FK | `student` |
| 3 | 异动类别 | `type_code` | CHAR(20) | 否 | FK | `change_type` |
| 4 | 申请人类型 | `applicant_type` | CHAR(1) | 否 |  | 1 教师代提 / 2 学生本人 |
| 5 | 申请人编号 | `applicant_no` | CHAR(20) | 否 |  | 教师工号或学号，逻辑引用 |
| 6 | 申请时间 | `apply_time` | DATETIME(3) | 否 |  |  |
| 7 | 生效学期 | `effect_term` | VARCHAR(12) | 是 |  | 逻辑引用 `term` |
| 8 | 原值快照 | `old_snapshot` | TEXT | 否 |  | 学院／专业／班级／年级／状态，生效前须等于当前学籍（C20） |
| 9 | 目标值 | `new_value` | TEXT | 是 |  | 空表示该项不变 |
| 10 | 异动原因 | `reason` | TEXT | 是 |  |  |
| 11 | 生效状态 | `effect_status` | CHAR(1) | 否 |  | 1 待生效 / 2 已生效 / 3 冲突待裁决 |
| 12 | 生效时间 | `effect_time` | DATETIME(3) | 是 |  |  |
| 13 | 生效人工号 | `effect_operator` | CHAR(20) | 是 |  |  |
| 14 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 一单一张，不建外键；审批记录按此号归集 |
| 15 | 当前环节 | `current_step` | CHAR(1) | 否 |  | 1 院系岗初审 / 2 教务处岗终审（C12） |
| 16 | 审批状态 | `approval_status` | CHAR(1) | 否 |  | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档（C12） |

**附表 C-5　教学班表 `teaching_class`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 开课编号 | `open_no` | CHAR(10) | 否 | PK | 前缀 OP＋学年后两位＋学期＋四位顺序号，由开课计划维护时发放 |
| 2 | 开课计划编号 | `plan_no` | INT | 否 | FK | `plan` |
| 3 | 课程号 | `course_no` | CHAR(8) | 否 | | 受控冗余，见 6.1.3 |
| 4 | 学年学期码 | `term_code` | VARCHAR(12) | 否 | | 受控冗余，见 6.1.3 |
| 5 | 分组名称 | `group_name` | VARCHAR(60) | 是 | | |
| 6 | 选课容量 | `capacity` | INT | 否 | | |
| 7 | 已选人数 | `selected_count` | INT | 否 | | 默认 0，只由选课与退选过程加减（C16） |
| 8 | 排课人数 | `scheduled_count` | INT | 是 | | |
| 9 | 状态 | `status` | CHAR(1) | 否 | | 1 待排课 / 2 已排课 / 3 可选 / 4 停课 / 5 已结课 / 6 已撤销（C10） |
| 10 | 上课方式 | `teach_mode` | CHAR(1) | 是 | | 1 常规授课，2 需多媒体教室 |
| 11 | 周学时 | `weekly_hours` | INT | 是 | | |
| 12 | 每周上课次数 | `weekly_sessions` | INT | 是 | | 可变参数 |
| 13 | 每次连排节数 | `periods_per_session` | INT | 是 | | 与上一列共同决定周学时 |

**附表 C-6　选课记录表 `enrollment`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 选课记录号 | `enroll_no` | INT | 否 | PK | 自增；重修另起一行 |
| 2 | 学号 | `student_no` | CHAR(20) | 否 | FK | `student` |
| 3 | 开课编号 | `open_no` | CHAR(10) | 否 | FK | `teaching_class` |
| 4 | 选课阶段编号 | `window_no` | INT | 是 | FK | `enrollment_window` |
| 5 | 课程号 | `course_no` | CHAR(8) | 否 | | 受控冗余，支撑 C18 |
| 6 | 学年学期码 | `term_code` | VARCHAR(12) | 否 | | 受控冗余，支撑 C18 |
| 7 | 选课时间 | `enroll_time` | DATETIME(3) | 否 | | |
| 8 | 状态 | `status` | CHAR(1) | 否 | | 1 已选 / 2 已退选（C11） |
| 9 | 修读性质 | `study_nature` | CHAR(1) | 否 | | 1 初修 / 2 重修 / 3 补修 |
| 10 | 免听标识 | `exempt_flag` | TINYINT(1) | 否 | | 与状态正交 |
| 11 | 退选时间 | `withdraw_time` | DATETIME(3) | 是 | | |
| 12 | 补重学期 | `makeup_term` | VARCHAR(12) | 是 | | |
| 13 | 评教状态 | `review_flag` | CHAR(1) | 否 | | 1 应评 / 2 已评，默认应评（C29） |
| 14 | 评教时间 | `review_time` | DATETIME(3) | 是 | | 完成评教时写入 |
| 15 | 有效标志 | `active_flag` | TINYINT | 是 | | 生成列：状态为已选取 1，否则取 NULL；与学号、课程号、学期码构成 UK（C18） |

**附表 C-7　免听申请表 `exemption_apply`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 免听申请号 | `exempt_no` | CHAR(30) | 否 | PK | 前缀＋年月＋随机后缀，写入时生成，不依赖计数 |
| 2 | 选课记录号 | `enroll_no` | INT | 否 | FK | `enrollment`；申请人由选课记录带出 |
| 3 | 申请事由 | `reason` | TEXT | 是 |  |  |
| 4 | 申请时间 | `apply_time` | DATETIME(3) | 否 |  |  |
| 5 | 教师确认人工号 | `confirm_no` | CHAR(20) | 是 |  | 免听的前置确认，逻辑引用 `teacher`，不计入审批环节 |
| 6 | 教师确认结果 | `confirm_result` | CHAR(1) | 是 |  | 1 同意 / 2 不同意 |
| 7 | 教师确认时间 | `confirm_time` | DATETIME(3) | 是 |  |  |
| 8 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 一单一张，不建外键；审批记录按此号归集 |
| 9 | 当前环节 | `current_step` | CHAR(1) | 否 |  | 1 院系岗初审 / 2 教务处岗终审（C12） |
| 10 | 审批状态 | `approval_status` | CHAR(1) | 否 |  | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档（C12） |

**附表 C-8　成绩审核申请表 `grade_review`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 成绩审核申请号 | `review_no` | CHAR(30) | 否 | PK | 前缀＋年月＋随机后缀，写入时生成，不依赖计数 |
| 2 | 开课编号 | `open_no` | CHAR(10) | 否 | FK | `teaching_class` |
| 3 | 选课记录号 | `enroll_no` | INT | 是 | FK | `enrollment`；为空表示整班提交，非空表示补缓考个人 |
| 4 | 申请人工号 | `applicant_no` | CHAR(20) | 否 |  | 教师工号，逻辑引用 |
| 5 | 申请事由 | `reason` | TEXT | 是 |  |  |
| 6 | 申请时间 | `apply_time` | DATETIME(3) | 否 |  |  |
| 7 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 一单一张，不建外键；审批记录按此号归集 |
| 8 | 当前环节 | `current_step` | CHAR(1) | 否 |  | 1 院系岗初审 / 2 教务处岗终审（C12） |
| 9 | 审批状态 | `approval_status` | CHAR(1) | 否 |  | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档（C12） |

**附表 C-9　成绩记录表 `grade_record`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 成绩记录号 | `grade_record_no` | CHAR(30) | 否 | PK | 一条选课记录可有多条，靠成绩标记区分 |
| 2 | 选课记录号 | `enroll_no` | INT | 否 | FK/UK | `enrollment`；与成绩标记构成 UK（C05） |
| 3 | 成绩标记 | `grade_mark` | CHAR(1) | 否 | UK | 1 正考 / 2 补考 / 3 重修 / 4 缓考 / 5 缺考 / 6 作弊 / 7 免修 |
| 4 | 标记依据 | `mark_reason` | TEXT | 是 | | 缓考、缺考、作弊等特殊标记必须有依据（C17） |
| 5 | 总评成绩 | `total_score` | DECIMAL(5,1) | 是 | | 0–100，未录为空 |
| 6 | 登分状态 | `entry_status` | CHAR(1) | 否 | | 1 未录 / 2 已录 / 3 已提交（C14） |
| 7 | 录入时间 | `entry_time` | DATETIME(3) | 是 | | |
| 8 | 发布时间 | `pub_time` | DATETIME(3) | 是 | | 为空即未发布；发布只写本列（C14） |
| 9 | 考试编号 | `exam_no` | CHAR(30) | 是 | FK | 补缓考成绩引用实际考试，原修读和考试类型须匹配 |

**附表 C-10　成绩明细表 `grade_item_score`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 成绩记录号 | `grade_record_no` | CHAR(30) | 否 | PK/FK | `grade_record` |
| 2 | 成绩项号 | `item_no` | INT | 否 | PK/FK | `grading_item` |
| 3 | 得分 | `score` | DECIMAL(5,1) | 是 | | 0–100，未录为空；缺项禁止提交（C17） |
| 4 | 录入方式 | `entry_mode` | CHAR(1) | 是 | | 单录／导入 |

**附表 C-11　改分申请表 `grade_change`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 改分申请号 | `grade_change_no` | CHAR(30) | 否 | PK | 只追加，不覆盖旧单 |
| 2 | 成绩记录号 | `grade_record_no` | CHAR(30) | 否 | FK | `grade_record` |
| 3 | 成绩项号 | `item_no` | INT | 是 | FK | `grading_item`；改总评时为空 |
| 4 | 申请学期码 | `term_code` | VARCHAR(12) | 是 |  |  |
| 5 | 原成绩 | `old_score` | DECIMAL(5,1) | 是 |  | 申请时该总评或成绩项的值 |
| 6 | 新成绩 | `new_score` | DECIMAL(5,1) | 是 |  | 审批通过后写入成绩记录的值 |
| 7 | 变更原因 | `reason` | TEXT | 是 |  |  |
| 8 | 凭据引用 | `evidence_ref` | VARCHAR(200) | 是 |  | 查卷结论或材料引用 |
| 9 | 申请人工号 | `applicant_no` | CHAR(20) | 否 |  | 教师工号，逻辑引用 |
| 10 | 申请时间 | `apply_time` | DATETIME(3) | 否 |  |  |
| 11 | 生效时间 | `effect_time` | DATETIME(3) | 是 |  | 审批通过并写入成绩记录的时间 |
| 12 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 一单一张，不建外键；审批记录按此号归集 |
| 13 | 当前环节 | `current_step` | CHAR(1) | 否 |  | 1 院系岗初审 / 2 教务处岗终审（C12） |
| 14 | 审批状态 | `approval_status` | CHAR(1) | 否 |  | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档（C12） |
| 15 | 重提前序单号 | `prev_change_no` | CHAR(30) | 是 | FK | 自引用，退回后新单可指旧单 |
| 16 | 查卷申请号 | `grade_check_no` | CHAR(30) | 是 | FK | `grade_check`，可作为改分依据 |

**附表 C-12　查卷申请表 `grade_check`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 查卷申请号 | `grade_check_no` | CHAR(30) | 否 | PK |  |
| 2 | 成绩记录号 | `grade_record_no` | CHAR(30) | 否 | FK | `grade_record`，固定申请时的成绩 |
| 3 | 成绩项号 | `item_no` | INT | 是 | FK | `grading_item`；查总评时为空 |
| 4 | 申请原因 | `reason` | TEXT | 是 |  |  |
| 5 | 目标类别 | `target_type` | CHAR(1) | 否 |  | 1 总评 / 2 成绩项 |
| 6 | 查卷结论 | `check_conclusion` | VARCHAR(200) | 是 |  |  |
| 7 | 申请时间 | `apply_time` | DATETIME(3) | 否 |  |  |
| 8 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 一单一张，不建外键；审批记录按此号归集 |
| 9 | 当前环节 | `current_step` | CHAR(1) | 否 |  | 1 院系岗初审 / 2 教务处岗终审（C12） |
| 10 | 审批状态 | `approval_status` | CHAR(1) | 否 |  | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档（C12） |

**附表 C-13　计分方案表 `grading_scheme`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 开课编号 | `open_no` | CHAR(10) | 否 | PK/FK | `teaching_class`，一个教学班一套方案 |
| 2 | 方案状态 | `status` | CHAR(1) | 否 | | 1 草稿 / 2 已确认 / 3 停用 |
| 3 | 权重精度 | `weight_precision` | INT | 是 | | 权重按基点计，合计 10000 |
| 4 | 舍入方式 | `rounding_rule` | CHAR(1) | 是 | | 1 四舍五入／2 进位／3 截断，总评只舍入一次 |
| 5 | 及格线 | `pass_threshold` | DECIMAL(5,1) | 是 | | 0–100，随方案冻结 |
| 6 | 绩点规则编号 | `gpa_rule_no` | CHAR(20) | 是 | FK | `gpa_rule`，方案冻结所引的规则版本 |
| 7 | 绩点规则版本 | `gpa_ver_no` | INT | 是 | FK | 与上一列共同指向规则版本，换版不追溯 |

**附表 C-14　绩点规则表 `gpa_rule`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 规则编号 | `gpa_rule_no` | CHAR(20) | 否 | PK | 一套分段绩点一个编号 |
| 2 | 版本号 | `gpa_ver_no` | INT | 否 | PK | 换版新增一组行，不改旧行 |
| 3 | 生效范围 | `effect_scope` | VARCHAR(60) | 是 | | |
| 4 | 状态 | `status` | CHAR(1) | 否 | | 1 启用 / 2 停用 |

**附表 C-15　绩点档位表 `gpa_rule_band`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 规则编号 | `gpa_rule_no` | CHAR(20) | 否 | PK/FK | `gpa_rule`，一个版本一组档位 |
| 2 | 版本号 | `gpa_ver_no` | INT | 否 | PK/FK | 与规则编号共同指向规则版本 |
| 3 | 档位序号 | `band_no` | INT | 否 | PK | 一个档位一行 |
| 4 | 档位名称 | `band_name` | VARCHAR(10) | 否 | | 优／良／中／及格，或 A／B／C |
| 5 | 起始分 | `lower_bound` | DECIMAL(5,1) | 否 | | |
| 6 | 结束分 | `upper_bound` | DECIMAL(5,1) | 否 | | |
| 7 | 边界归属 | `upper_included` | TINYINT(1) | 是 | | 1 含上界，0 不含上界 |
| 8 | 绩点 | `points` | DECIMAL(3,1) | 否 | | 0–5 |

**附表 C-16　考试安排表 `exam_schedule`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 考试编号 | `exam_no` | CHAR(30) | 否 | PK | |
| 2 | 活动名称 | `name` | VARCHAR(50) | 是 | | |
| 3 | 考试类别 | `type` | CHAR(1) | 否 | | 1 正考 / 2 补考 / 3 缓考 |
| 4 | 学年学期码 | `term_code` | VARCHAR(12) | 否 | FK | `term` |
| 5 | 考试学期类别 | `exam_stage` | CHAR(1) | 是 | | 期初／期中／期末 |
| 6 | 考试日期 | `exam_date` | DATE | 否 | | |
| 7 | 起始节 | `start_period` | TINYINT | 否 | | 1–14 |
| 8 | 结束节 | `end_period` | TINYINT | 否 | | 不小于起始节 |
| 9 | 状态 | `status` | CHAR(1) | 否 | | 1 草稿 / 2 已发布 / 3 已替换 / 4 已撤销 |
| 10 | 修订号 | `revision` | INT | 是 | | 改期新增修订，不覆盖旧行 |
| 11 | 前序考试编号 | `prev_exam_no` | CHAR(30) | 是 | FK | 自引用，替换关系 |
| 12 | 撤销原因 | `cancel_reason` | TEXT | 是 | | |

**附表 C-17　教室表 `room`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 教学楼号 | `building_code` | CHAR(8) | 否 | PK/FK | `building` |
| 2 | 教室号 | `room_no` | CHAR(10) | 否 | PK | 楼内唯一 |
| 3 | 教室名称 | `name` | VARCHAR(50) | 是 | | |
| 4 | 教室类型编号 | `room_type_no` | INT | 否 | FK | `room_type` |
| 5 | 容量 | `capacity` | INT | 否 | | 考场容量快照的来源 |
| 6 | 教学功能区 | `function_area` | VARCHAR(60) | 是 | | |
| 7 | 状态 | `status` | CHAR(1) | 否 | | 1 可用 / 2 维修 / 3 停用 / 4 锁定 |

**附表 C-18　评价批次表 `review_batch`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 批次号 | `batch_no` | CHAR(30) | 否 | PK | |
| 2 | 评价类别 | `type` | CHAR(1) | 否 | | 课程评价／满意度调查 |
| 3 | 年度 | `year` | INT | 是 | | |
| 4 | 学期码 | `term_code` | VARCHAR(12) | 是 | FK | `term` |
| 5 | 开始日期 | `start_date` | DATE | 否 | | |
| 6 | 截止日期 | `end_date` | DATE | 否 | | |
| 7 | 状态 | `status` | CHAR(1) | 否 | | 1 草拟 / 2 开放 / 3 关闭 / 4 结果已发布 |
| 8 | 最小样本阈值 | `min_sample` | INT | 是 | | 低于则抑制结果 |
| 9 | 结果发布时间 | `pub_time` | DATETIME(3) | 是 | | 为空即结果不可见 |

**附表 C-19　评教结果表 `review_result`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 选课记录号 | `enroll_no` | INT | 否 | PK/FK | `enrollment`，选了课才有评教资格 |
| 2 | 被评教师工号 | `teacher_no` | CHAR(20) | 否 | PK/FK | `teacher`，一次修读对一位教师一行 |
| 3 | 批次号 | `batch_no` | CHAR(30) | 否 | FK | `review_batch` |
| 4 | 提交时间 | `submit_time` | DATETIME(3) | 否 | | 落库时刻，按日核验评价窗口 |
| 5 | 问卷答案 | `answers` | JSON | 否 | | 按题存 `item_code`、`num_score`、`opt_answer`、`text_answer`，题目须属本批次问卷（C22） |
| 6 | 总评分 | `total_score` | DECIMAL(5,1) | 是 | | 数值题按指标权重加权，无分值题为空 |

评教结果以选课记录与教师工号为复合主键，一师一行；教学班与学期由选课记录带出。学生提交时按授课关系逐师写入结果，全部成功后才更新选课记录上的完成状态。

**附表 C-20　毕设任务表 `thesis_project`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 任务号 | `project_no` | CHAR(30) | 否 | PK | |
| 2 | 学号 | `student_no` | CHAR(20) | 否 | FK | `student` |
| 3 | 课题编号 | `topic_no` | CHAR(30) | 否 | FK | `thesis_topic` |
| 4 | 选题申请号 | `apply_no` | CHAR(30) | 否 | FK/UK | `thesis_topic_apply`，一个申请至多形成一个任务 |
| 5 | 任务状态 | `status` | CHAR(1) | 否 | | 1 进行中 / 2 已完成 / 3 已终止 |
| 6 | 确认日期 | `confirm_date` | DATE | 是 | | |
| 7 | 总评成绩 | `total_score` | DECIMAL(5,1) | 是 | | 0–100，未录入为空 |
| 8 | 等级 | `grade_level` | VARCHAR(10) | 是 | | 优／良／中／及格／不及格 |
| 9 | 成绩录入时间 | `score_time` | DATETIME(3) | 是 | | |
| 10 | 成绩发布时间 | `pub_time` | DATETIME(3) | 是 | | 为空即未发布 |
| 11 | 更正原因 | `correct_reason` | TEXT | 是 | | |

**附表 C-21　调课单表 `schedule_change`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 调课单号 | `change_no` | CHAR(30) | 否 | PK | 前缀＋日期＋随机后缀，写入时生成 |
| 2 | 开课编号 | `open_no` | CHAR(10) | 否 | FK | `teaching_class`，指向要调整的教学班 |
| 3 | 变更类型 | `change_type` | CHAR(1) | 否 |  | 1 调课 / 2 停课 |
| 4 | 申请人工号 | `applicant_no` | CHAR(20) | 否 |  | 教师工号，逻辑引用 |
| 5 | 申请时间 | `apply_time` | DATETIME(3) | 否 |  |  |
| 6 | 申请事由 | `reason` | TEXT | 是 |  |  |
| 7 | 目标教学楼号 | `target_building_code` | CHAR(8) | 是 | FK | `room`；停课与不换教室时为空 |
| 8 | 目标教室号 | `target_room_no` | CHAR(10) | 是 | FK | 与上一列共同指向目标教室 |
| 9 | 目标星期 | `target_weekday` | TINYINT | 是 |  | 1–7；停课为空 |
| 10 | 目标起始节 | `target_start_period` | TINYINT | 是 |  | 1–14 |
| 11 | 目标结束节 | `target_end_period` | TINYINT | 是 |  | 不小于目标起始节 |
| 12 | 目标起始周 | `target_start_week` | TINYINT | 是 |  | 1–26 |
| 13 | 目标结束周 | `target_end_week` | TINYINT | 是 |  | 1–26，不小于目标起始周 |
| 14 | 目标单双周 | `target_week_parity` | CHAR(1) | 是 |  | 0 全周 / 1 单周 / 2 双周 |
| 15 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 一单一张，不建外键；审批记录按此号归集 |
| 16 | 原安排号 | `session_no` | INT | 是 | FK | 原时间、教师与地点由原安排保留，整班停课时可空 |
| 17 | 原起始周 | `from_week` | TINYINT | 是 |  | 调整范围起点 |
| 18 | 原结束周 | `through_week` | TINYINT | 是 |  | 调整范围终点 |
| 19 | 目标任课工号 | `target_teacher_no` | CHAR(20) | 是 | FK | 调课后承担该段课次的教师 |
| 20 | 生效时间 | `effect_time` | DATETIME(3) | 是 |  | 防止重复办理 |
| 21 | 当前环节 | `current_step` | CHAR(1) | 否 |  | 1 院系岗初审 / 2 教务处岗终审（C12） |
| 22 | 审批状态 | `approval_status` | CHAR(1) | 否 |  | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档（C12） |

## C.3　其余表关键字段

**附表 C-22　① 组织与人员其余表**

| 序号 | 表名 | 中文名 | 主键 | 关键字段 | 设计要点 |
| :-: | --- | --- | --- | --- | --- |
| 1 | `college` | 学院 | `college_code` | `name`、`type`、`campus`、`status` | 组织与人事归属的唯一落点 |
| 2 | `major` | 专业 | `major_code` | `name`、`discipline`、`duration_years`、`degree_type`、`college_code` | 班级不存学院，学院经本表传递（C08） |
| 3 | `class` | 班级 | `class_no` | `name`、`grade_year`、`teacher_no`、`status` | 辅导员是可空的单值外键，不做角色化关联 |
| 4 | `teacher` | 教师 | `teacher_no` | `name`、`title`、`college_code`、`teaching_college_code`、`employ_status` | 人事学院与本科教学学院分两列，后者可空 |
| 5 | `admin` | 教务管理员 | `staff_no` | `name`、`post`、`data_scope`、`college_code` | 院系岗填所辖学院，教务处岗同填本院，全校范围由数据范围标出 |
| 6 | `title_change` | 职称变更 | (`teacher_no`,`effect_date`) | `title`、`assess_date` | 只追加，同一时刻一条有效 |
| 7 | `teaching_qualification` | 授课资格 | (`teacher_no`,`course_no`) | `valid_from` | 工号和课程号共同标识授课资格。资格自起始日长期有效，排课与调课时按首次实际授课日核验 |

**附表 C-23　② 课程与选课其余表**

| 序号 | 表名 | 中文名 | 主键 | 关键字段 | 设计要点 |
| :-: | --- | --- | --- | --- | --- |
| 1 | `course` | 课程 | `course_no` | `name`、`credits`、`total_hours`、`type`、`college_code`、`status` | 学分学时是开课计划与培养方案条目的比对基准 |
| 2 | `program` | 培养方案 | `program_no` | `name`、`grade_year`、`version_no`、三档学分要求、`status` | 一版启用后条目不再改 |
| 3 | `program_item` | 培养方案条目 | `item_no` | `program_no`、`course_no`、建议学期、学分、学时、`gpa_flag`、`is_thesis` | 毕设条目标记为 1，学分从本届已发布任务认定，每版至多一项 |
| 4 | `study_requirement` | 修读要求 | `requirement_no` | `name`、`major_credit_flag`、`sort_no` | 码表，四值 |
| 5 | `assessment_type` | 考核方式 | `assessment_no` | `name`、`exam_flag`、`compose_desc` | 是否安排考试决定是否进排考 |
| 6 | `program_major` | 方案适用专业 | (`program_no`,`major_code`) | `is_primary` | M:N 关系表，大类培养时一方案适用多专业 |
| 7 | `course_prerequisite` | 课程先修 | (`course_no`,`prereq_course_no`) | `prereq_type`、`min_score` | 自反 M:N，选课时据此判先修 |
| 8 | `plan` | 开课计划 | `plan_no` | `course_no`、`term_code`、`college_code`、`assessment_no`、`status`、`mismatch_flag` | 学分学时与方案条目不符时置标志、二次确认 |
| 9 | `teaching_assignment` | 教学班授课 | (`open_no`,`teacher_no`) | `teach_role`、`assigned_hours` | 主讲与合讲用同一张表，不横向加列 |
| 10 | `class_group` | 教学班合班 | (`open_no`,`class_no`) | `is_primary` | 一个教学班对多个行政班 |
| 11 | `term` | 学期 | `term_code` | `academic_year`、`term_no`、起止日期、`weeks`、`current_flag` | 全库统一学年学期码，时间口径仅此一处 |
| 12 | `enrollment_window` | 选课阶段 | `window_no` | `term_code`、`category`、起止时间、`grade_year`、`status` | 入学级适用，阶段为 1 正选、2 补选、3 退选、4 重修、5 免听，起始含、截止不含 |
| 13 | `attachment` | 附件 | `attachment_no` | `doc_type`、`material_type`、`storage_uri`、`approval_no` | 只存位置引用，文件不入库；`doc_type` 取单据业务类型 1～10，与 `approval_no` 一起逻辑引用业务单 |

**附表 C-24　③ 成绩、④ 考试其余表**

| 序号 | 表名 | 中文名 | 主键 | 关键字段 | 设计要点 |
| :-: | --- | --- | --- | --- | --- |
| 1 | `grading_item` | 成绩项 | `item_no` | `open_no`、`item_code`、`name`、`weight_point`、`included`、`sort_no` | 同一计分方案内项目编号唯一，权重合计由提交过程校验为 100%（C17） |
| 2 | `paper_analysis` | 试卷分析 | `open_no` | `teacher_no`、`body`、`record_time` | 一个教学班一份，以开课编号为主键并入教学班侧 |
| 3 | `exam_room` | 考场分配 | (`exam_no`,`room_seq_no`) | (`building_code`,`room_no`)、`capacity_snapshot`、`assigned_count`、`alloc_time` | 发布时逐人分配并核对本室人数，作为容量结论的时点快照 |
| 4 | `exam_class` | 考试覆盖教学班 | (`exam_no`,`open_no`) | — | M:N 关系表，发布至少覆盖一个教学班 |
| 5 | `exam_invigilator` | 监考安排 | (`exam_no`,`room_seq_no`,`teacher_no`) | `invigilator_role` | 主／副监考同表，同一场地不得重复配角色 |
| 6 | `exam_deferral` | 缓考申请 | `deferral_no` | `enroll_no`、`exam_no`、`reason`、`material_ref`、`approval_no`、`current_step`、`approval_status`、`prev_deferral_no` | 直接挂一条修读与一场考试；审批状态记在本单，审批环节另存考试审批记录；获准后另建替代场次，至多一条有效后续安排 |

**附表 C-25　⑤ 学籍、⑥ 教室与时间资源、⑦ 毕业设计其余表**

| 序号 | 表名 | 中文名 | 主键 | 关键字段 | 设计要点 |
| :-: | --- | --- | --- | --- | --- |
| 1 | `change_type` | 异动类别 | `type_code` | `name`、`category`、`change_affil`、`effect_rule`、`is_final` | 13 类，类别决定生效规则 |
| 2 | `change_rule` | 异动类别规则 | (`type_code`,`from_status`) | `to_status`、`remark` | 状态机用数据表达，新增类别不改代码（C13） |
| 3 | `family` | 家庭成员 | (`student_no`,`name`,`relation`) | `id_type`、`id_no`、`phone`、`working` | 证件号按 C02 存哈希 |
| 4 | `grad_audit` | 毕业资格审核 | (`student_no`,`batch_no`) | `required_credits`、`earned_credits`、`audit_conclusion`、`auditor_no` | 结论只有毕业与不毕业两值，重审另起批次（C23） |
| 5 | `building` | 教学楼 | `building_code` | `name`、`campus`、`floors`、`status` | 教室是它的弱实体 |
| 6 | `room_type` | 教室类型 | `room_type_no` | `name`、`schedulable_flag` | 不可排课类型只能借用 |
| 7 | `timeslot` | 节次基准 | (`term_code`,`period_no`) | 起止时刻、`period_minutes`、`break_minutes` | 每节时长与课间时长为可变参数，默认 45／10 分钟 |
| 8 | `thesis_topic` | 毕设课题 | `topic_no` | `grad_year`、`title_cn`、`title_en`、`abstract`、`tutor_no`、`tutor_no2`、`tutor_outside`、`capacity`、`pub_status`、`apply_time`、`approval_no`、`current_step`、`approval_status` | 题目与三列导师直接存本表，不再分版本；`pub_status` 与审批状态各记各的发布与审核进度 |
| 9 | `thesis_topic_apply` | 选题申请 | `apply_no` | `student_no`、`topic_no`、`status`、`opinion`、`withdraw_reason` | 一名学生可多次申请，撤回不过删 |
| 10 | `thesis_stage_req` | 毕设阶段要求 | `req_no` | `grad_year`、`stage`、`stage_name`、`stage_order`、`material_type`、`submit_role`、起止时间、`required_flag`、`pre_rule` | 阶段的个数、顺序与名称由本表决定，三阶段的学校就只配三行；（届别，阶段）唯一 |
| 11 | `thesis_material` | 毕设阶段提交 | (`task_no`,`req_no`) | `storage_uri`、`submit_time`、`audit_result`、`audit_opinion`、`auditor_no`、`approval_no`、`current_step`、`approval_status` | 一个任务一个阶段要求只留最终版，审核通过后文件不得覆盖（C21）；审批状态在提交行上，环节记录另存毕设审批记录 |
| 12 | `thesis_change` | 毕设变更申请 | `change_no` | `project_no`、`type`、原值与拟值快照、`apply_time`、`effect_time`、`approval_no`、`current_step`、`approval_status` | 审批通过后一并生效；审批状态记在本单，环节记录另存毕设审批记录 |

**附表 C-26　⑧ 评教、⑨ 审批与审计其余表**

| 序号 | 表名 | 中文名 | 主键 | 关键字段 | 设计要点 |
| :-: | --- | --- | --- | --- | --- |
| 1 | `review_item` | 问卷指标 | `item_code` | `batch_no`、`item_title`、`item_type`、`required_flag`、`options`、`value_range`、`weight`、`sort_no` | 一个批次一套问卷，换题目另起批次 |
| 2 | `audit_log` | 操作日志 | `log_no` | `obj_type`、`obj_id`、`operator_no`、`event`、`oper_time` | 被审对象为逻辑引用，不建外键 |

## C.4　编码列与结论列的取值口径

C.2 和 C.5 列出核心表的字段类型、空值和取值要求。其余表见 C.3，各项受控编码及结论值见下表。评教选项按所选问卷校验。

**附表 C-27　编码列与结论列的取值口径**

| 表 | 列 | 取值范围 |
| --- | --- | --- |
| `college` | `status` | 1 在用 / 2 停用 |
| `major` | `status` | 1 在用 / 2 停用 |
| `class` | `status` | 1 在用 / 2 已毕业 / 3 已撤 |
| `teacher` | `gender` | 1 男 / 2 女 |
| `admin` | `data_scope` | 1 全校 / 2 本院系 |
| `term` | `status` | 1 未开始 / 2 进行中 / 3 已结束 |
| `course` | `status` | 1 在用 / 2 停用 |
| `program` | `status` | 1 草拟 / 2 启用 / 3 停用 |
| `plan` | `status` | 1 待建班 / 2 待排课 / 3 已发布 / 4 已撤销 |
| `enrollment_window` | `status` | 1 未开始 / 2 开放 / 3 已关闭 |
| `building` | `status` | 1 在用 / 2 停用 |
| `change_rule` | `from_status`、`to_status` | 1～7，与学籍状态的七个取值同口径 |
| `exemption_apply` | `confirm_result` | 1 同意 / 2 不同意 |
| `status_change` | `applicant_type` | 1 教师代提 / 2 学生本人 |
| `schedule_change` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `schedule_change` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `exemption_apply` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `exemption_apply` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `grade_review` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `grade_review` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `grade_change` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `grade_change` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `grade_check` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `grade_check` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `exam_deferral` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `exam_deferral` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `status_change` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `status_change` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `room_booking` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `room_booking` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `thesis_topic` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `thesis_topic` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `thesis_material` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `thesis_material` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `thesis_change` | `current_step` | 1 院系岗初审 / 2 教务处岗终审 |
| `thesis_change` | `approval_status` | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档 |
| `attachment` | `doc_type` | 1 调课 / 2 停课 / 3 免听 / 4 缓考 / 5 改分 / 6 查卷 / 7 学籍异动 / 8 借用 / 9 毕设 / 10 成绩审核 |
| `course_approval_step` | `result` | 1 同意 / 2 退回 |
| `grade_approval_step` | `result` | 1 同意 / 2 退回 |
| `exam_approval_step` | `result` | 1 同意 / 2 退回 |
| `status_approval_step` | `result` | 1 同意 / 2 退回 |
| `resource_approval_step` | `result` | 1 同意 / 2 退回 |
| `thesis_approval_step` | `result` | 1 同意 / 2 退回 |
| `review_item` | `required_flag` | 1 必答 / 0 选答 |
| `review_result` | `answers` | 每项含 `item_code` 与一种答案值；题目须属本批次问卷，选项按 `review_item.options` 校验，数值落在 `review_item.value_range` 内 |
| `thesis_topic` | `pub_status` | 1 草拟 / 2 待审 / 3 已发布 |
| `thesis_topic_apply` | `status` | 1 待处理 / 2 选中 / 3 未选中 / 4 已撤回 / 5 已失效 |
| `thesis_stage_req` | `submit_role` | 1 学生 / 2 教师 |
| `thesis_stage_req` | `required_flag` | 1 必需 / 0 可选 |
| `thesis_material` | `audit_result` | 1 已提交 / 2 通过 / 3 退回 |
| `grad_audit` | `audit_conclusion` | 毕业 / 不毕业 |

## C.5　应考、课次和借用

**附表 C-28　应考分配表 `exam_assignment`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 考试编号 | `exam_no` | CHAR(30) | 否 | PK/FK | 与考场序号共同定位考场 |
| 2 | 选课记录号 | `enroll_no` | INT | 否 | PK/FK | 每场每条修读只有一个考场 |
| 3 | 考场序号 | `room_seq_no` | TINYINT | 否 | FK | 同场内序号 |
| 4 | 缓考申请号 | `deferral_no` | CHAR(30) | 是 | UK/FK | 后续缓考场次指向获准申请 |
| 5 | 分配时间 | `alloc_time` | DATETIME(3) | 否 | | 发布时刻 |

**附表 C-29　上课安排表 `class_session`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 安排号 | `session_no` | INT | 否 | PK | 一段相同时间、教师、地点的课次 |
| 2 | 开课编号 | `open_no` | CHAR(10) | 否 | FK | 由教学班确定学期 |
| 3 | 任课工号 | `teacher_no` | CHAR(20) | 否 | FK | 实际上课教师 |
| 4 | 教学楼号 | `building_code` | CHAR(8) | 否 | FK | 与教室号共同引用教室 |
| 5 | 教室号 | `room_no` | CHAR(10) | 否 | FK | 楼内编号 |
| 6 | 星期 | `weekday` | TINYINT | 否 | | 1～7 |
| 7 | 起始节 | `start_period` | TINYINT | 否 | | 按学期作息 |
| 8 | 结束节 | `end_period` | TINYINT | 否 | | 含结束节 |
| 9 | 起始周 | `start_week` | TINYINT | 否 | | 按校历 |
| 10 | 结束周 | `end_week` | TINYINT | 否 | | 含结束周 |
| 11 | 周型 | `week_parity` | CHAR(1) | 否 | | 0 全周，1 单周，2 双周 |
| 12 | 状态 | `status` | CHAR(1) | 否 | | 1 有效，0 已替换或停课 |

**附表 C-30　教室借用单表 `room_booking`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 借用单号 | `approval_no` | CHAR(30) | 否 | PK | 与审批单号同值，一单一张 |
| 2 | 学年学期码 | `term_code` | VARCHAR(12) | 否 | FK | 校历 |
| 3 | 教学楼号 | `building_code` | CHAR(8) | 否 | FK | 与教室号共同定位 |
| 4 | 教室号 | `room_no` | CHAR(10) | 否 | FK | 目标教室 |
| 5 | 申请人工号 | `applicant_no` | CHAR(20) | 否 |  | 教师工号，逻辑引用 |
| 6 | 申请时间 | `apply_time` | DATETIME(3) | 否 |  |  |
| 7 | 申请事由 | `reason` | TEXT | 是 |  |  |
| 8 | 使用人数 | `people_count` | INT | 否 |  | 1 至教室容量 |
| 9 | 星期 | `weekday` | TINYINT | 否 |  | 1～7 |
| 10 | 起始节 | `start_period` | TINYINT | 否 |  | 按学期作息 |
| 11 | 结束节 | `end_period` | TINYINT | 否 |  | 含结束节 |
| 12 | 起始周 | `start_week` | TINYINT | 否 |  | 按校历 |
| 13 | 结束周 | `end_week` | TINYINT | 否 |  | 含结束周 |
| 14 | 周型 | `week_parity` | CHAR(1) | 否 |  | 0 全周，1 单周，2 双周 |
| 15 | 当前环节 | `current_step` | CHAR(1) | 否 |  | 1 院系岗初审 / 2 教务处岗终审（C12） |
| 16 | 审批状态 | `approval_status` | CHAR(1) | 否 |  | 0 草稿 / 1 待审 / 2 审核中 / 3 通过 / 4 退回 / 5 归档（C12） |

**附表 C-31　教学班限选专业表 `class_major`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 开课编号 | `open_no` | CHAR(10) | 否 | PK/FK | 无限制行表示开放给全部专业 |
| 2 | 专业代码 | `major_code` | CHAR(20) | 否 | PK/FK | 按当前学籍专业核验 |

**附表 C-32　课程审批记录表 `course_approval_step`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 记录号 | `step_id` | INT | 否 | PK | 自增 |
| 2 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 与环节序号构成 UK；审批记录按此号归集 |
| 3 | 环节序号 | `step_ord` | TINYINT | 否 | UK | 1、2 两环 |
| 4 | 环节名 | `step_name` | VARCHAR(20) | 否 |  | 院系岗初审 / 教务处岗终审 |
| 5 | 审批人工号 | `admin_no` | CHAR(20) | 否 | FK | `admin`；不得等于申请人（C20） |
| 6 | 审批结果 | `result` | CHAR(1) | 否 |  | 1 同意 / 2 退回 |
| 7 | 审批意见 | `opinion` | TEXT | 是 |  |  |
| 8 | 审批时间 | `approve_time` | DATETIME(3) | 否 |  | 只追加，触发器拒绝改删（C20） |
| 9 | 调课单号 | `change_no` | CHAR(30) | 是 | FK | `schedule_change`；与免听申请号恰有一个非空 |
| 10 | 免听申请号 | `exempt_no` | CHAR(30) | 是 | FK | `exemption_apply`；与调课单号恰有一个非空 |

**附表 C-33　成绩审批记录表 `grade_approval_step`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 记录号 | `step_id` | INT | 否 | PK | 自增 |
| 2 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 与环节序号构成 UK；审批记录按此号归集 |
| 3 | 环节序号 | `step_ord` | TINYINT | 否 | UK | 1、2 两环 |
| 4 | 环节名 | `step_name` | VARCHAR(20) | 否 |  | 院系岗初审 / 教务处岗终审 |
| 5 | 审批人工号 | `admin_no` | CHAR(20) | 否 | FK | `admin`；不得等于申请人（C20） |
| 6 | 审批结果 | `result` | CHAR(1) | 否 |  | 1 同意 / 2 退回 |
| 7 | 审批意见 | `opinion` | TEXT | 是 |  |  |
| 8 | 审批时间 | `approve_time` | DATETIME(3) | 否 |  | 只追加，触发器拒绝改删（C20） |
| 9 | 改分申请号 | `grade_change_no` | CHAR(30) | 是 | FK | `grade_change` |
| 10 | 查卷申请号 | `grade_check_no` | CHAR(30) | 是 | FK | `grade_check` |
| 11 | 成绩审核申请号 | `review_no` | CHAR(30) | 是 | FK | `grade_review`；三类申请恰有一个非空 |

**附表 C-34　考试审批记录表 `exam_approval_step`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 记录号 | `step_id` | INT | 否 | PK | 自增 |
| 2 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 与环节序号构成 UK；审批记录按此号归集 |
| 3 | 环节序号 | `step_ord` | TINYINT | 否 | UK | 1、2 两环 |
| 4 | 环节名 | `step_name` | VARCHAR(20) | 否 |  | 院系岗初审 / 教务处岗终审 |
| 5 | 审批人工号 | `admin_no` | CHAR(20) | 否 | FK | `admin`；不得等于申请人（C20） |
| 6 | 审批结果 | `result` | CHAR(1) | 否 |  | 1 同意 / 2 退回 |
| 7 | 审批意见 | `opinion` | TEXT | 是 |  |  |
| 8 | 审批时间 | `approve_time` | DATETIME(3) | 否 |  | 只追加，触发器拒绝改删（C20） |
| 9 | 缓考申请号 | `deferral_no` | CHAR(30) | 否 | FK | `exam_deferral` |

**附表 C-35　学籍审批记录表 `status_approval_step`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 记录号 | `step_id` | INT | 否 | PK | 自增 |
| 2 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 与环节序号构成 UK；审批记录按此号归集 |
| 3 | 环节序号 | `step_ord` | TINYINT | 否 | UK | 1、2 两环 |
| 4 | 环节名 | `step_name` | VARCHAR(20) | 否 |  | 院系岗初审 / 教务处岗终审 |
| 5 | 审批人工号 | `admin_no` | CHAR(20) | 否 | FK | `admin`；不得等于申请人（C20） |
| 6 | 审批结果 | `result` | CHAR(1) | 否 |  | 1 同意 / 2 退回 |
| 7 | 审批意见 | `opinion` | TEXT | 是 |  |  |
| 8 | 审批时间 | `approve_time` | DATETIME(3) | 否 |  | 只追加，触发器拒绝改删（C20） |
| 9 | 异动单号 | `change_no` | CHAR(30) | 否 | FK | `status_change` |

**附表 C-36　教室审批记录表 `resource_approval_step`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 记录号 | `step_id` | INT | 否 | PK | 自增 |
| 2 | 审批单号 | `approval_no` | CHAR(30) | 否 | FK/UK | `room_booking`；与环节序号构成 UK |
| 3 | 环节序号 | `step_ord` | TINYINT | 否 | UK | 1、2 两环 |
| 4 | 环节名 | `step_name` | VARCHAR(20) | 否 |  | 院系岗初审 / 教务处岗终审 |
| 5 | 审批人工号 | `admin_no` | CHAR(20) | 否 | FK | `admin`；不得等于申请人（C20） |
| 6 | 审批结果 | `result` | CHAR(1) | 否 |  | 1 同意 / 2 退回 |
| 7 | 审批意见 | `opinion` | TEXT | 是 |  |  |
| 8 | 审批时间 | `approve_time` | DATETIME(3) | 否 |  | 只追加，触发器拒绝改删（C20） |

**附表 C-37　毕设审批记录表 `thesis_approval_step`**

| 序号 | 字段名称 | 字段代码 | 字段类型 | 可否为空 | 键 | 备注 |
| :-: | --- | --- | --- | :-: | --- | --- |
| 1 | 记录号 | `step_id` | INT | 否 | PK | 自增 |
| 2 | 审批单号 | `approval_no` | CHAR(30) | 否 | UK | 与环节序号构成 UK；审批记录按此号归集 |
| 3 | 环节序号 | `step_ord` | TINYINT | 否 | UK | 1、2 两环 |
| 4 | 环节名 | `step_name` | VARCHAR(20) | 否 |  | 院系岗初审 / 教务处岗终审 |
| 5 | 审批人工号 | `admin_no` | CHAR(20) | 否 | FK | `admin`；不得等于申请人（C20） |
| 6 | 审批结果 | `result` | CHAR(1) | 否 |  | 1 同意 / 2 退回 |
| 7 | 审批意见 | `opinion` | TEXT | 是 |  |  |
| 8 | 审批时间 | `approve_time` | DATETIME(3) | 否 |  | 只追加，触发器拒绝改删（C20） |
| 9 | 课题编号 | `topic_no` | CHAR(30) | 是 | FK | `thesis_topic` |
| 10 | 提交任务号 | `material_task_no` | CHAR(30) | 是 | FK | `thesis_material`；与提交阶段号同时为空或同时非空 |
| 11 | 提交阶段号 | `material_req_no` | INT | 是 | FK | `thesis_material`；与提交任务号同时为空或同时非空 |
| 12 | 变更申请号 | `change_no` | CHAR(30) | 是 | FK | `thesis_change`；三类申请恰有一组非空 |
