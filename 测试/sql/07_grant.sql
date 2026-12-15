-- =====================================================================
-- 授权模型：三角色账号与一个只读报表账号（设计说明书 6.3）
-- 落地手段只有三种：授予视图、授予过程执行权、不授予任何基表读写。
-- 账号与口令只用于本机测试，不是真实部署的账号规划。
-- 过程以 DEFINER 方式执行，业务账号因此只能"经过程写"，这是受控写入口成立的前提。
-- =====================================================================
SET NAMES utf8mb4;

DROP USER IF EXISTS 'edu_student'@'%';
DROP USER IF EXISTS 'edu_teacher'@'%';
DROP USER IF EXISTS 'edu_admin'@'%';
DROP USER IF EXISTS 'edu_report'@'%';

CREATE USER 'edu_student'@'%' IDENTIFIED BY 'Edu_T#2026';
CREATE USER 'edu_teacher'@'%' IDENTIFIED BY 'Edu_T#2026';
CREATE USER 'edu_admin'@'%'   IDENTIFIED BY 'Edu_T#2026';
CREATE USER 'edu_report'@'%'  IDENTIFIED BY 'Edu_T#2026';

-- ---------------------------------------------------------------------
-- 学生：本人成绩单、本人课表、考表；写操作只有选课与退选两个过程
-- ---------------------------------------------------------------------
GRANT SELECT ON v_student_transcript TO 'edu_student'@'%';
GRANT SELECT ON v_student_schedule   TO 'edu_student'@'%';
GRANT SELECT ON v_class_schedule     TO 'edu_student'@'%';
GRANT SELECT ON v_exam_roster        TO 'edu_student'@'%';
GRANT EXECUTE ON PROCEDURE sp_submit_review TO 'edu_student'@'%';
GRANT EXECUTE ON PROCEDURE sp_enroll   TO 'edu_student'@'%';
GRANT EXECUTE ON PROCEDURE sp_withdraw TO 'edu_student'@'%';

-- ---------------------------------------------------------------------
-- 教师：本人教学班名单、本人课表、成绩分布；写操作是登分提交与改分申请
-- ---------------------------------------------------------------------
GRANT SELECT ON v_teacher_roster       TO 'edu_teacher'@'%';
GRANT SELECT ON v_teacher_schedule     TO 'edu_teacher'@'%';
GRANT SELECT ON v_exam_roster          TO 'edu_teacher'@'%';
GRANT SELECT ON v_exam_students        TO 'edu_teacher'@'%';
GRANT SELECT ON v_review_indicators    TO 'edu_teacher'@'%';
GRANT SELECT ON v_review_course        TO 'edu_teacher'@'%';
GRANT SELECT ON v_room_schedule        TO 'edu_teacher'@'%';
GRANT SELECT ON v_grade_distribution   TO 'edu_teacher'@'%';
GRANT SELECT ON v_student_schedule     TO 'edu_teacher'@'%';
GRANT EXECUTE ON PROCEDURE sp_submit_grades TO 'edu_teacher'@'%';
GRANT EXECUTE ON PROCEDURE sp_apply_change  TO 'edu_teacher'@'%';
GRANT EXECUTE ON PROCEDURE sp_apply_item_change TO 'edu_teacher'@'%';
GRANT SELECT ON v_invigilation TO 'edu_teacher'@'%';
GRANT EXECUTE ON PROCEDURE sp_submit_exam_score TO 'edu_teacher'@'%';
GRANT EXECUTE ON PROCEDURE sp_apply_booking TO 'edu_teacher'@'%';
GRANT EXECUTE ON PROCEDURE sp_apply_session_change TO 'edu_teacher'@'%';
GRANT EXECUTE ON PROCEDURE sp_publish_exam TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_apply_session_change TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_confirm_topic TO 'edu_teacher'@'%';
-- 调课申请提交前先做时间片预检，只判能不能提交，不写占用
GRANT EXECUTE ON PROCEDURE sp_precheck_slot TO 'edu_teacher'@'%';

-- ---------------------------------------------------------------------
-- 教务管理员：院系岗与教务处岗共用一组视图，数据范围另行裁剪；
-- 写操作集中在排课、调课、排考、审批与毕业核算
-- ---------------------------------------------------------------------
GRANT SELECT ON v_dept_teaching_class TO 'edu_admin'@'%';
GRANT SELECT ON v_exam_roster          TO 'edu_admin'@'%';
GRANT SELECT ON v_exam_students        TO 'edu_admin'@'%';
GRANT SELECT ON v_review_indicators    TO 'edu_admin'@'%';
GRANT SELECT ON v_review_course        TO 'edu_admin'@'%';
GRANT SELECT ON v_pending_approval    TO 'edu_admin'@'%';
GRANT SELECT ON v_room_schedule       TO 'edu_admin'@'%';
GRANT SELECT ON v_grade_distribution  TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_schedule_class TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_reschedule     TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_apply_schedule TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_apply_schedule TO 'edu_teacher'@'%';
GRANT EXECUTE ON PROCEDURE sp_exam_arrange   TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_approve        TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_grad_audit     TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_effect_status TO 'edu_admin'@'%';
-- 发布成绩与时间片占用是教务员直接使用的入口：前者在两级审批通过后发布，
-- 后者支撑教室借用这类不经过排课封装的占用登记
GRANT EXECUTE ON PROCEDURE sp_publish_grades TO 'edu_admin'@'%';
GRANT EXECUTE ON PROCEDURE sp_occupy         TO 'edu_admin'@'%';
-- 维护类单表由服务层直接写，留痕经 sp_audit 补记；导出同样经它留痕（4.5）
GRANT EXECUTE ON PROCEDURE sp_audit          TO 'edu_admin'@'%';
-- 借用申请的预检与调课同一条路径，只判能不能提交
GRANT EXECUTE ON PROCEDURE sp_precheck_slot  TO 'edu_admin'@'%';

-- ---------------------------------------------------------------------
-- 报表与导出：只能查视图，既不能写也没有过程执行权
-- ---------------------------------------------------------------------
GRANT SELECT ON v_student_transcript   TO 'edu_report'@'%';
GRANT SELECT ON v_teacher_roster       TO 'edu_report'@'%';
GRANT SELECT ON v_dept_teaching_class  TO 'edu_report'@'%';
GRANT SELECT ON v_room_schedule        TO 'edu_report'@'%';
GRANT SELECT ON v_pending_approval     TO 'edu_report'@'%';
GRANT SELECT ON v_class_schedule       TO 'edu_report'@'%';
GRANT SELECT ON v_student_schedule     TO 'edu_report'@'%';
GRANT SELECT ON v_teacher_schedule     TO 'edu_report'@'%';
GRANT SELECT ON v_exam_roster          TO 'edu_report'@'%';
GRANT SELECT ON v_grade_distribution   TO 'edu_report'@'%';

FLUSH PRIVILEGES;
