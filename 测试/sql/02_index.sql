-- 索引设计（表 6-8）
-- 第 4、7 条由候选键生成唯一键，已随建表脚本建立，此处是其余 12 条
SET NAMES utf8mb4;

-- sp_occupy 冲突复验
CREATE INDEX `IDX_OCC_CONFLICT` ON `timeslot_occupancy` (resource_type, resource_id, term_code, weekday, start_period, status);

-- 学生／教师／教室课表
CREATE INDEX `IDX_OCC_TERM_RES` ON `timeslot_occupancy` (term_code, resource_type, resource_id, weekday);

-- 教学班选课名单
CREATE INDEX `IDX_ENROLL_OPEN_STATUS` ON `enrollment` (open_no, status);

-- 登分待办与待发布
CREATE INDEX `IDX_GRADE_ENTRY_PUB` ON `grade_record` (entry_status, pub_time);

-- 待办审批列表
CREATE INDEX `IDX_APPROVAL_TODO` ON `approval` (current_step, status, apply_time);

-- 缓考待安排
CREATE INDEX `IDX_DEFERRAL_EXAM` ON `exam_deferral` (exam_no, enroll_no);

-- 学籍卡片异动历史
CREATE INDEX `IDX_STATUSCHG_STUDENT` ON `status_change` (student_no, apply_time);

-- 评教准入判定
CREATE INDEX `IDX_ENROLL_STUDENT_OPEN` ON `enrollment` (student_no, open_no, review_flag);

-- 待审阶段提交
CREATE INDEX `IDX_MATERIAL_AUDIT` ON `thesis_material` (audit_result, submit_time);

-- 资源占用统计
CREATE INDEX `IDX_OCC_TERM_SOURCE` ON `timeslot_occupancy` (term_code, source_type);

-- 按对象查审计
CREATE INDEX `IDX_LOG_OBJ` ON `audit_log` (obj_type, obj_id, oper_time);

-- 评教结果归档汇总
CREATE INDEX `IDX_REVIEW_RESULT_BATCH` ON `review_result` (batch_no, teacher_no);
