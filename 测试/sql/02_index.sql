-- 索引设计（表 6-8）
-- 第 4、7 条由候选键生成唯一键，已随建表脚本建立，此处是其余 16 条
SET NAMES utf8mb4;

-- 上课安排与四类课表
CREATE INDEX `IDX_SESSION_OPEN_STATUS` ON `class_session` (open_no, status);

-- 教室冲突复验与教室课表
CREATE INDEX `IDX_SESSION_ROOM_TIME` ON `class_session` (building_code, room_no, weekday, start_period, status);

-- 教师冲突复验与教师课表
CREATE INDEX `IDX_SESSION_TEACHER_TIME` ON `class_session` (teacher_no, weekday, start_period, status);

-- 已发布考试与考表查询
CREATE INDEX `IDX_EXAM_TERM_STATUS` ON `exam_schedule` (term_code, status, exam_date);

-- 考场教室冲突复验
CREATE INDEX `IDX_EXAM_ROOM_SLOT` ON `exam_room` (building_code, room_no, exam_no);

-- 监考教师冲突复验
CREATE INDEX `IDX_EXAM_INVIGILATOR_TEACHER` ON `exam_invigilator` (teacher_no, exam_no);

-- 教室借用冲突复验
CREATE INDEX `IDX_BOOKING_ROOM_TIME` ON `room_booking` (building_code, room_no, term_code, weekday, start_period);

-- 教学班选课名单
CREATE INDEX `IDX_ENROLL_OPEN_STATUS` ON `enrollment` (open_no, status);

-- 登分待办与待发布
CREATE INDEX `IDX_GRADE_ENTRY_PUB` ON `grade_record` (entry_status, pub_time);

-- 成绩审核待办列表
CREATE INDEX `IDX_GRADE_REVIEW_TODO` ON `grade_review` (approval_status, current_step, apply_time);

-- 缓考待安排
CREATE INDEX `IDX_DEFERRAL_EXAM` ON `exam_deferral` (exam_no, enroll_no);

-- 学籍卡片异动历史
CREATE INDEX `IDX_STATUSCHG_STUDENT` ON `status_change` (student_no, apply_time);

-- 评教准入判定
CREATE INDEX `IDX_ENROLL_STUDENT_OPEN` ON `enrollment` (student_no, open_no, review_flag);

-- 待审阶段提交
CREATE INDEX `IDX_MATERIAL_AUDIT` ON `thesis_material` (audit_result, submit_time);

-- 按对象查审计
CREATE INDEX `IDX_LOG_OBJ` ON `audit_log` (obj_type, obj_id, oper_time);

-- 评教结果归档汇总
CREATE INDEX `IDX_REVIEW_RESULT_BATCH` ON `review_result` (batch_no, teacher_no);
