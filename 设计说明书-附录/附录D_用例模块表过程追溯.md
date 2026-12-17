---
tags:
  - 学校课程/大三上
  - 数据库课设
course: 数据库系统原理课程设计
teacher: 李晶、刁婷
---

# 附录 D　用例—模块—表—过程追溯

**附表 D-1　用例—模块—表—过程追溯**

| 用例 | 模块 | 主要表 | 过程或触发器 |
| --- | :-: | --- | --- |
| UC-00-01 身份校验与角色鉴权 | S1 | `student`、`teacher`、`admin` | 无（服务层入口 + 视图授权） |
| UC-00-02 时间资源与冲突校验 | S2 | `timeslot`、`class_session`、`exam_schedule`、`exam_room`、`exam_invigilator`、`room_booking`、`exam_assignment` | `sp_precheck_slot`、`sp_check_slot_conflict` |
| UC-00-03 名额占用 | S3 | `teaching_class`、`enrollment` | `sp_enroll` |
| UC-00-04 名额释放 | S3 | `teaching_class`、`enrollment` | `sp_withdraw` |
| UC-00-05 两级审批流转 | S4 | 各业务单、六张分域审批记录表、`v_approval` | `sp_approve`、六张审批记录表的不可变触发器 |
| UC-01-01 开课计划维护 | M1 | `plan`、`program`、`program_item` | 服务层直写 |
| UC-01-02 教学班维护 | M1 | `teaching_class`、`teaching_assignment`、`class_group`、`class_major` | 服务层直写 |
| UC-01-03 自动／手动排课 | M1 | `teaching_class`、`class_session`、`room`、`teacher`、`class_group` | `sp_schedule_class` |
| UC-01-04 学生选课 | M1 | `enrollment`、`teaching_class`、`class_session`、`exam_assignment` | `sp_enroll` |
| UC-01-05 学生退选 | M1 | `enrollment`、`teaching_class` | `sp_withdraw` |
| UC-01-06 调课申请 | M1 | `class_session`、`schedule_change` | `sp_apply_session_change`、`sp_apply_schedule` |
| UC-01-07 调课审批 | M1 | `class_session`、`schedule_change`、`course_approval_step`、`room`、`teacher` | `sp_approve`、`sp_reschedule` |
| UC-01-08 免听申请 | M1 | `exemption_apply`、`enrollment` | 服务层直写（申请后由 `sp_approve` 审批） |
| UC-01-09 免听审批 | M1 | `exemption_apply`、`course_approval_step`、`enrollment` | `sp_approve` |
| UC-02-01 考试安排 | M2 | `exam_schedule`、`exam_room`、`exam_invigilator`、`exam_assignment`、`exam_class` | `sp_publish_exam`、`sp_exam_arrange` |
| UC-02-02 考表发布与查询 | M2 | `exam_schedule`、`exam_room`、`exam_assignment`、`exam_class` | `v_exam_roster`、`v_exam_students`、`v_invigilation` |
| UC-02-03 缓考申请 | M2 | `exam_deferral`、`enrollment` | 申请登记事务 |
| UC-02-04 缓考审批 | M2 | `exam_deferral`、`exam_approval_step` | `sp_approve` |
| UC-03-01 生成成绩记录清单 | M3 | `enrollment`、`grading_scheme`、`grading_item` | 服务层直写（名单由选课记录导出） |
| UC-03-02 录入并提交课程成绩 | M3 | `grade_record`、`grade_item_score`、`grade_review` | `sp_submit_grades`、`sp_submit_exam_score` |
| UC-03-03 成绩审核与发布 | M3 | `grade_record`、`grade_review`、`grade_approval_step` | `sp_approve`、`sp_publish_grades` |
| UC-03-04 申请修改成绩 | M3 | `grade_change`、`grade_record`、`grade_approval_step` | `sp_apply_change`、`sp_apply_item_change`、`sp_approve` |
| UC-03-05 成绩查卷 | M3 | `grade_check`、`grade_record`、`grade_approval_step` | `sp_approve` |
| UC-03-06 成绩查询与统计 | M3 | `grade_record`、`grade_item_score`、`gpa_rule` | 视图 `v_student_transcript`、`v_best_grade`、`v_teacher_roster`、`v_grade_distribution` |
| UC-04-01 维护学生基本信息 | M4 | `student`、`student_status` | 服务层直写 |
| UC-04-02 提交学籍异动申请 | M4 | `status_change` | 服务层直写 |
| UC-04-03 审批学籍异动 | M4 | `status_change`、`status_approval_step` | `sp_approve` |
| UC-04-04 学籍异动生效 | M4 | `student_status`、`status_change` | `sp_effect_status` |
| UC-04-05 毕业资格审核 | M4 | `grad_audit`、`program_item`、`thesis_project`、`v_passed_course` | `sp_grad_audit` |
| UC-04-06 学籍查询 | M4 | `student_status`、`family`、`status_change` | 视图 |
| UC-05-01 教室资源维护 | M5 | `building`、`room_type`、`room` | 服务层直写 |
| UC-05-02 教室借用申请 | M5 | `room_booking` | `sp_apply_booking` |
| UC-05-03 借用审批 | M5 | `room_booking`、`resource_approval_step` | `sp_approve`、`sp_book_approved` |
| UC-05-04 教室使用统计 | M5 | `exam_schedule`、`exam_room`、`class_session`、`room_booking`、`room` | 视图 `v_room_schedule` |
| UC-06-01 维护教师基本信息 | M6 | `teacher` | 服务层直写 |
| UC-06-02 维护职称与授课资格 | M6 | `title_change`、`teaching_qualification` | 服务层直写 |
| UC-06-03 教师信息查询与统计 | M6 | `teacher`、`title_change` | 视图 |
| UC-07-01 发布与管理评价批次 | M7 | `review_batch`、`review_item` | 服务层直写 |
| UC-07-02 学生提交课程评价 | M7 | `review_result`、`enrollment` | `sp_submit_review` |
| UC-07-03 汇总发布与查询评教结果 | M7 | `review_batch`、`review_result` | `v_review_indicators`、`v_review_course` |
| UC-07-04 满意度网上调查 | M7 | `review_batch`、`review_item` | 调查提交与独立完成登记待实现 |
| UC-08-01 课题申报与审核发布 | M8 | `thesis_topic`、`thesis_approval_step` | `sp_approve` |
| UC-08-02 学生申请选题与查询结果 | M8 | `thesis_topic_apply`、`thesis_project` | 服务层直写 |
| UC-08-03 教师确认选题 | M8 | `thesis_project`、`thesis_topic_apply` | `sp_confirm_topic` |
| UC-08-04 任务书及过程材料提交审核 | M8 | `thesis_material`、`thesis_stage_req`、`thesis_approval_step` | `sp_approve` |
| UC-08-05 录入发布与查询毕设成绩 | M8 | `thesis_project`、`thesis_material` | 服务层直写（复核已通过阶段材料后发布） |
| UC-08-06 题目变更申请与审批 | M8 | `thesis_change`、`thesis_topic`、`thesis_approval_step` | `sp_approve` |
| UC-08-07 导师变更申请与审批 | M8 | `thesis_change`、`thesis_approval_step` | `sp_approve` |
