-- 高校教务管理系统 建库脚本
-- 由 build/gen_ddl.py 从物理模型（教务系统物理模型.pdm）与补充定义生成，请勿手工修改
-- 共 70 张表、603 个模型列，另加 created_at 与 updated_at
-- 目标 MySQL 8.0，utf8mb4 / utf8mb4_0900_ai_ci，全部 InnoDB

SET NAMES utf8mb4;
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION';
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `timeslot_occupancy`;
DROP TABLE IF EXISTS `thesis_approval_step`;
DROP TABLE IF EXISTS `resource_approval_step`;
DROP TABLE IF EXISTS `status_approval_step`;
DROP TABLE IF EXISTS `exam_approval_step`;
DROP TABLE IF EXISTS `grade_approval_step`;
DROP TABLE IF EXISTS `course_approval_step`;
DROP TABLE IF EXISTS `class_major`;
DROP TABLE IF EXISTS `room_booking`;
DROP TABLE IF EXISTS `class_session`;
DROP TABLE IF EXISTS `exam_assignment`;
DROP TABLE IF EXISTS `thesis_change`;
DROP TABLE IF EXISTS `thesis_material`;
DROP TABLE IF EXISTS `thesis_stage_req`;
DROP TABLE IF EXISTS `thesis_project`;
DROP TABLE IF EXISTS `thesis_topic_apply`;
DROP TABLE IF EXISTS `thesis_topic`;
DROP TABLE IF EXISTS `review_result`;
DROP TABLE IF EXISTS `review_item`;
DROP TABLE IF EXISTS `review_batch`;
DROP TABLE IF EXISTS `teaching_qualification`;
DROP TABLE IF EXISTS `title_change`;
DROP TABLE IF EXISTS `room`;
DROP TABLE IF EXISTS `room_type`;
DROP TABLE IF EXISTS `building`;
DROP TABLE IF EXISTS `grad_audit`;
DROP TABLE IF EXISTS `family`;
DROP TABLE IF EXISTS `change_rule`;
DROP TABLE IF EXISTS `change_type`;
DROP TABLE IF EXISTS `status_change`;
DROP TABLE IF EXISTS `student_status`;
DROP TABLE IF EXISTS `exam_deferral`;
DROP TABLE IF EXISTS `exam_invigilator`;
DROP TABLE IF EXISTS `exam_room`;
DROP TABLE IF EXISTS `exam_class`;
DROP TABLE IF EXISTS `exam_schedule`;
DROP TABLE IF EXISTS `gpa_rule_band`;
DROP TABLE IF EXISTS `gpa_rule`;
DROP TABLE IF EXISTS `paper_analysis`;
DROP TABLE IF EXISTS `grade_check`;
DROP TABLE IF EXISTS `grade_change`;
DROP TABLE IF EXISTS `grading_item`;
DROP TABLE IF EXISTS `grading_scheme`;
DROP TABLE IF EXISTS `grade_item_score`;
DROP TABLE IF EXISTS `grade_record`;
DROP TABLE IF EXISTS `schedule_change`;
DROP TABLE IF EXISTS `enrollment`;
DROP TABLE IF EXISTS `enrollment_window`;
DROP TABLE IF EXISTS `class_group`;
DROP TABLE IF EXISTS `teaching_assignment`;
DROP TABLE IF EXISTS `teaching_class`;
DROP TABLE IF EXISTS `plan`;
DROP TABLE IF EXISTS `course_prerequisite`;
DROP TABLE IF EXISTS `assessment_type`;
DROP TABLE IF EXISTS `study_requirement`;
DROP TABLE IF EXISTS `program_item`;
DROP TABLE IF EXISTS `program_major`;
DROP TABLE IF EXISTS `program`;
DROP TABLE IF EXISTS `course`;
DROP TABLE IF EXISTS `attachment`;
DROP TABLE IF EXISTS `audit_log`;
DROP TABLE IF EXISTS `grade_review`;
DROP TABLE IF EXISTS `exemption_apply`;
DROP TABLE IF EXISTS `timeslot`;
DROP TABLE IF EXISTS `term`;
DROP TABLE IF EXISTS `admin`;
DROP TABLE IF EXISTS `teacher`;
DROP TABLE IF EXISTS `student`;
DROP TABLE IF EXISTS `class`;
DROP TABLE IF EXISTS `major`;
DROP TABLE IF EXISTS `college`;

-- 建表：按九个域分块，共 70 张

-- ============================================================================
-- ① 组织与人员（8 张）
-- ============================================================================

CREATE TABLE `college` (
  `college_code` char(10) NOT NULL,
  `name` varchar(50) NOT NULL,
  `type` char(1) NOT NULL,
  `campus` varchar(20) NOT NULL,
  `status` char(1) NOT NULL,
  `short_name` varchar(20),
  `leader_no` char(20),
  `phone` varchar(20),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_COLLEGE` PRIMARY KEY (`college_code`)
  , CONSTRAINT `CK_COLLEGE_STATUS` CHECK (`status` IN ('1', '2'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学院';

CREATE TABLE `major` (
  `major_code` char(20) NOT NULL,
  `name` varchar(50) NOT NULL,
  `discipline` varchar(20) NOT NULL,
  `duration_years` int NOT NULL,
  `degree_type` char(1) NOT NULL,
  `national_code` varchar(20),
  `national_name` varchar(80),
  `direction` varchar(200),
  `status` char(1) NOT NULL,
  `college_code` char(10) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_MAJOR` PRIMARY KEY (`major_code`)
  , CONSTRAINT `CK_MAJOR_STATUS` CHECK (`status` IN ('1', '2'))
  , CONSTRAINT `CK_MAJOR_DURATION_YEARS` CHECK (`duration_years` BETWEEN 2 AND 8)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='专业';

CREATE TABLE `class` (
  `class_no` char(30) NOT NULL,
  `name` varchar(50) NOT NULL,
  `grade_year` int NOT NULL,
  `status` char(1) NOT NULL,
  `major_code` char(20) NOT NULL,
  `teacher_no` char(20),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_CLASS` PRIMARY KEY (`class_no`)
  , CONSTRAINT `CK_CLASS_STATUS` CHECK (`status` IN ('1', '2', '3'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级';

CREATE TABLE `student` (
  `student_no` char(20) NOT NULL COMMENT '学号',
  `name` varchar(50) NOT NULL COMMENT '姓名',
  `gender` char(1) COMMENT '性别',
  `birth_date` date COMMENT '出生日期',
  `id_card_hash` char(64) COMMENT '证件号哈希',
  `ethnic` varchar(20) COMMENT '民族',
  `hometown` varchar(60) COMMENT '生源地',
  `duration_years` int COMMENT '学制',
  `enroll_year` int NOT NULL COMMENT '入学级',
  `enroll_date` date NOT NULL COMMENT '入学日期',
  `enroll_major_code` char(20) COMMENT '入学专业代码',
  `gaokao_no` varchar(20) COMMENT '高考考生号',
  `phone` varchar(20) COMMENT '联系电话',
  `email` varchar(100) COMMENT '电子邮箱',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_STUDENT` PRIMARY KEY (`student_no`)
  , CONSTRAINT `STUDENT_UK1` UNIQUE (`id_card_hash`)
  , CONSTRAINT `CK_STUDENT_GENDER` CHECK (`gender` IN ('1', '2'))
  , CONSTRAINT `CK_STUDENT_ENROLL_YEAR` CHECK (`enroll_year` BETWEEN 1950 AND 2100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生';

CREATE TABLE `teacher` (
  `teacher_no` char(20) NOT NULL,
  `name` varchar(50) NOT NULL,
  `title` char(1) NOT NULL,
  `employ_status` char(1) NOT NULL,
  `gender` char(1),
  `birth_date` date,
  `id_card_hash` char(64),
  `education` char(1),
  `degree` char(1),
  `research_field` varchar(200),
  `hire_date` date,
  `phone` varchar(20),
  `email` varchar(100),
  `college_code` char(10) NOT NULL,
  `teaching_college_code` char(10),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_TEACHER` PRIMARY KEY (`teacher_no`)
  , CONSTRAINT `TEACHER_UK1` UNIQUE (`id_card_hash`)
  , CONSTRAINT `CK_TEACHER_GENDER` CHECK (`gender` IN ('1', '2'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教师';

CREATE TABLE `admin` (
  `staff_no` char(20) NOT NULL,
  `name` varchar(50) NOT NULL,
  `post` char(1) NOT NULL,
  `data_scope` char(1) NOT NULL,
  `phone` varchar(20),
  `employ_status` char(1) NOT NULL,
  `college_code` char(10) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_ADMIN` PRIMARY KEY (`staff_no`)
  , CONSTRAINT `CK_ADMIN_DATA_SCOPE` CHECK (`data_scope` IN ('1', '2'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教务管理员';

CREATE TABLE `title_change` (
  `teacher_no` char(20) NOT NULL,
  `effect_date` date NOT NULL,
  `title` char(1) NOT NULL,
  `assess_date` date NOT NULL,
  `remark` varchar(200),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_TITLE_CHANGE` PRIMARY KEY (`teacher_no`, `effect_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='职称变更';

CREATE TABLE `teaching_qualification` (
  `teacher_no` char(20) NOT NULL,
  `course_no` char(8) NOT NULL,
  `valid_from` date NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_TEACHING_QUALIFICATION` PRIMARY KEY (`teacher_no`, `course_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='授课资格';

-- ============================================================================
-- ② 课程与选课（19 张）
-- ============================================================================

CREATE TABLE `term` (
  `term_code` varchar(12) NOT NULL,
  `academic_year` char(9) NOT NULL,
  `term_no` int NOT NULL,
  `weeks` int NOT NULL,
  `current_flag` tinyint(1) NOT NULL DEFAULT 0,
  `start_date` date NOT NULL,
  `end_date` date NOT NULL,
  `status` char(1),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_TERM` PRIMARY KEY (`term_code`)
  , CONSTRAINT `CK_TERM_STATUS` CHECK (`status` IN ('1', '2', '3'))
  , CONSTRAINT `CK_TERM_TERM_NO` CHECK (`term_no` BETWEEN 1 AND 3)
  , CONSTRAINT `CK_TERM_WEEKS` CHECK (`weeks` BETWEEN 1 AND 26)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学期';

CREATE TABLE `study_requirement` (
  `requirement_no` int NOT NULL AUTO_INCREMENT,
  `name` varchar(50) NOT NULL,
  `major_credit_flag` tinyint(1) NOT NULL,
  `sort_no` int NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_STUDY_REQUIREMENT` PRIMARY KEY (`requirement_no`)
  , CONSTRAINT `STUDY_REQUIREMENT_UK1` UNIQUE (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='修读要求';

CREATE TABLE `assessment_type` (
  `assessment_no` int NOT NULL AUTO_INCREMENT,
  `name` varchar(50) NOT NULL,
  `exam_flag` tinyint(1) NOT NULL,
  `compose_desc` varchar(60) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_ASSESSMENT_TYPE` PRIMARY KEY (`assessment_no`)
  , CONSTRAINT `ASSESSMENT_TYPE_UK1` UNIQUE (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='考核方式';

CREATE TABLE `course` (
  `course_no` char(8) NOT NULL,
  `name` varchar(50) NOT NULL,
  `credits` decimal(3,1) NOT NULL,
  `total_hours` int NOT NULL,
  `type` char(1) NOT NULL,
  `status` char(1) NOT NULL,
  `en_name` varchar(60),
  `lecture_hours` int,
  `practice_hours` int,
  `intro` text,
  `college_code` char(10) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_COURSE` PRIMARY KEY (`course_no`)
  , CONSTRAINT `CK_COURSE_STATUS` CHECK (`status` IN ('1', '2'))
  , CONSTRAINT `CK_COURSE_CREDITS` CHECK (`credits` BETWEEN 0.5 AND 20 AND MOD(`credits`, 0.5) = 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程';

CREATE TABLE `course_prerequisite` (
  `course_no` char(8) NOT NULL,
  `prereq_course_no` char(8) NOT NULL,
  `prereq_type` char(1) NOT NULL,
  `min_score` decimal(5,1) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_COURSE_PREREQUISITE` PRIMARY KEY (`course_no`, `prereq_course_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程先修';

CREATE TABLE `program` (
  `program_no` int NOT NULL AUTO_INCREMENT,
  `name` varchar(50) NOT NULL,
  `grade_year` int NOT NULL,
  `version_no` char(10) NOT NULL,
  `status` char(1) NOT NULL,
  `duration_years` int NOT NULL,
  `total_credits` decimal(5,1) NOT NULL,
  `total_hours` int,
  `req_major` decimal(5,1) NOT NULL,
  `req_limited` decimal(5,1) NOT NULL,
  `req_free` decimal(5,1) NOT NULL,
  `effect_year` int,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_PROGRAM` PRIMARY KEY (`program_no`)
  , CONSTRAINT `PROGRAM_UK1` UNIQUE (`name`, `grade_year`, `version_no`)
  , CONSTRAINT `CK_PROGRAM_STATUS` CHECK (`status` IN ('1', '2', '3'))
  , CONSTRAINT `CK_PROGRAM_TOTAL_CREDITS` CHECK (`total_credits` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='培养方案';

CREATE TABLE `program_major` (
  `program_no` int NOT NULL,
  `major_code` char(20) NOT NULL,
  `is_primary` tinyint(1) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_PROGRAM_MAJOR` PRIMARY KEY (`program_no`, `major_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='方案适用专业';

CREATE TABLE `program_item` (
  `item_no` int NOT NULL AUTO_INCREMENT,
  `gpa_flag` tinyint(1) NOT NULL,
  `is_thesis` tinyint(1) NOT NULL DEFAULT 0,
  `suggest_term` int NOT NULL,
  `credits` decimal(3,1) NOT NULL,
  `total_hours` int NOT NULL,
  `lecture_hours` int,
  `practice_hours` int,
  `program_no` int NOT NULL,
  `course_no` char(8) NOT NULL,
  `requirement_no` int NOT NULL,
  `assessment_no` int NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_PROGRAM_ITEM` PRIMARY KEY (`item_no`)
  , CONSTRAINT `PROGRAM_ITEM_UK1` UNIQUE (`program_no`, `course_no`)
  , CONSTRAINT `CK_PROGRAM_ITEM_IS_THESIS` CHECK (`is_thesis` IN (0,1))
  , CONSTRAINT `CK_PROGRAM_ITEM_CREDITS` CHECK (`credits` BETWEEN 0.5 AND 20 AND MOD(`credits`, 0.5) = 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='培养方案条目';

CREATE TABLE `plan` (
  `plan_no` int NOT NULL AUTO_INCREMENT,
  `status` char(1) NOT NULL,
  `mismatch_flag` tinyint(1) NOT NULL,
  `credits` decimal(3,1) NOT NULL,
  `total_hours` int NOT NULL,
  `lecture_hours` int,
  `practice_hours` int,
  `planned_class_count` int,
  `confirm_flag` tinyint(1),
  `course_no` char(8) NOT NULL,
  `term_code` varchar(12) NOT NULL,
  `college_code` char(10) NOT NULL,
  `assessment_no` int NOT NULL,
  `staff_no` char(20) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_PLAN` PRIMARY KEY (`plan_no`)
  , CONSTRAINT `CK_PLAN_STATUS` CHECK (`status` IN ('1', '2', '3', '4'))
  , CONSTRAINT `CK_PLAN_CREDITS` CHECK (`credits` BETWEEN 0.5 AND 20 AND MOD(`credits`, 0.5) = 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='开课计划';

CREATE TABLE `teaching_class` (
  `open_no` char(10) NOT NULL COMMENT '开课编号',
  `plan_no` int NOT NULL COMMENT '开课计划编号',
  `course_no` char(8) NOT NULL COMMENT '课程号',
  `term_code` varchar(12) NOT NULL COMMENT '学年学期码',
  `group_name` varchar(60) COMMENT '分组名称',
  `capacity` int NOT NULL COMMENT '选课容量',
  `selected_count` int NOT NULL DEFAULT 0 COMMENT '已选人数',
  `scheduled_count` int COMMENT '排课人数',
  `status` char(1) NOT NULL DEFAULT '1' COMMENT '状态',
  `teach_mode` char(1) COMMENT '上课方式',
  `weekly_hours` int COMMENT '周学时',
  `weekly_sessions` int COMMENT '每周上课次数',
  `periods_per_session` int COMMENT '每次连排节数',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_TEACHING_CLASS` PRIMARY KEY (`open_no`)
  , CONSTRAINT `CK_TEACHING_CLASS_TEACH_MODE` CHECK (`teach_mode` IN ('1', '2'))
  , CONSTRAINT `CK_TEACHING_CLASS_STATUS` CHECK (`status` IN ('1', '2', '3', '4', '5', '6'))
  , CONSTRAINT `CK_TEACHING_CLASS_CAPACITY` CHECK (`capacity` BETWEEN 1 AND 500)
  , CONSTRAINT `CK_TEACHING_CLASS_SELECTED_COUNT` CHECK (`selected_count` BETWEEN 0 AND `capacity`)
  , CONSTRAINT `CK_TEACHING_CLASS_WEEKLY_HOURS` CHECK (`weekly_hours` > 0 AND `weekly_sessions` > 0 AND `periods_per_session` > 0 AND `weekly_hours` = `weekly_sessions` * `periods_per_session`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教学班';

CREATE TABLE `teaching_assignment` (
  `open_no` char(10) NOT NULL,
  `teacher_no` char(20) NOT NULL,
  `teach_role` char(1) NOT NULL,
  `assigned_hours` int NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_TEACHING_ASSIGNMENT` PRIMARY KEY (`open_no`, `teacher_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教学班授课';

CREATE TABLE `class_group` (
  `open_no` char(10) NOT NULL,
  `class_no` char(30) NOT NULL,
  `is_primary` tinyint(1) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_CLASS_GROUP` PRIMARY KEY (`open_no`, `class_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教学班合班';

CREATE TABLE `enrollment_window` (
  `window_no` int NOT NULL AUTO_INCREMENT,
  `category` char(1) NOT NULL,
  `grade_year` int NOT NULL,
  `status` char(1) NOT NULL,
  `name` varchar(50) NOT NULL,
  `open_time` datetime(3) NOT NULL,
  `close_time` datetime(3) NOT NULL,
  `term_code` varchar(12) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_ENROLLMENT_WINDOW` PRIMARY KEY (`window_no`)
  , CONSTRAINT `CK_ENROLLMENT_WINDOW_CATEGORY` CHECK (`category` IN ('1', '2', '3', '4', '5'))
  , CONSTRAINT `CK_ENROLLMENT_WINDOW_STATUS` CHECK (`status` IN ('1', '2', '3'))
  , CONSTRAINT `CK_ENROLLMENT_WINDOW_CLOSE_TIME` CHECK (`close_time` > `open_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='选课阶段';

CREATE TABLE `enrollment` (
  `enroll_no` int NOT NULL AUTO_INCREMENT COMMENT '选课记录号',
  `student_no` char(20) NOT NULL COMMENT '学号',
  `open_no` char(10) NOT NULL COMMENT '开课编号',
  `window_no` int COMMENT '选课阶段编号',
  `course_no` char(8) NOT NULL COMMENT '课程号',
  `term_code` varchar(12) NOT NULL COMMENT '学年学期码',
  `enroll_time` datetime(3) NOT NULL COMMENT '选课时间',
  `status` char(1) NOT NULL DEFAULT '1' COMMENT '状态',
  `study_nature` char(1) NOT NULL COMMENT '修读性质',
  `exempt_flag` tinyint(1) NOT NULL DEFAULT 0 COMMENT '免听标识',
  `withdraw_time` datetime(3) COMMENT '退选时间',
  `makeup_term` varchar(12) COMMENT '补重学期',
  `review_flag` char(1) NOT NULL DEFAULT '1' COMMENT '评教状态',
  `review_time` datetime(3) COMMENT '评教时间',
  `active_flag` tinyint GENERATED ALWAYS AS (CASE WHEN `status` = '1' THEN 1 ELSE NULL END) STORED COMMENT '有效标志',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_ENROLLMENT` PRIMARY KEY (`enroll_no`)
  , CONSTRAINT `ENROLLMENT_UK1` UNIQUE (`student_no`, `course_no`, `term_code`, `active_flag`)
  , CONSTRAINT `CK_ENROLLMENT_STATUS` CHECK (`status` IN ('1', '2'))
  , CONSTRAINT `CK_ENROLLMENT_STUDY_NATURE` CHECK (`study_nature` IN ('1', '2', '3'))
  , CONSTRAINT `CK_ENROLLMENT_REVIEW_FLAG` CHECK (`review_flag` IN ('1', '2'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='选课记录';

CREATE TABLE `class_major` (
  `open_no` char(10) NOT NULL COMMENT '开课编号',
  `major_code` char(20) NOT NULL COMMENT '专业代码',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_CLASS_MAJOR` PRIMARY KEY (`open_no`, `major_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教学班限选专业';

CREATE TABLE `class_session` (
  `session_no` int NOT NULL AUTO_INCREMENT COMMENT '安排号',
  `open_no` char(10) NOT NULL COMMENT '开课编号',
  `teacher_no` char(20) NOT NULL COMMENT '任课工号',
  `building_code` char(8) NOT NULL COMMENT '教学楼号',
  `room_no` char(10) NOT NULL COMMENT '教室号',
  `weekday` tinyint NOT NULL COMMENT '星期',
  `start_period` tinyint NOT NULL COMMENT '起始节',
  `end_period` tinyint NOT NULL COMMENT '结束节',
  `start_week` tinyint NOT NULL COMMENT '起始周',
  `end_week` tinyint NOT NULL COMMENT '结束周',
  `week_parity` char(1) NOT NULL COMMENT '周型',
  `status` char(1) NOT NULL DEFAULT '1' COMMENT '状态',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_CLASS_SESSION` PRIMARY KEY (`session_no`)
  , CONSTRAINT `CK_CLASS_SESSION_STATUS` CHECK (`status` IN ('1', '0'))
  , CONSTRAINT `CK_CLASS_SESSION_WEEK_PARITY` CHECK (`week_parity` IN ('0', '1', '2'))
  , CONSTRAINT `CK_CLASS_SESSION_WEEKDAY` CHECK (`weekday` BETWEEN 1 AND 7)
  , CONSTRAINT `CK_CLASS_SESSION_END_PERIOD` CHECK (`start_period` BETWEEN 1 AND 14 AND `end_period` BETWEEN `start_period` AND 14)
  , CONSTRAINT `CK_CLASS_SESSION_END_WEEK` CHECK (`start_week` BETWEEN 1 AND 26 AND `end_week` BETWEEN `start_week` AND 26)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='上课安排';

CREATE TABLE `schedule_change` (
  `change_no` char(30) NOT NULL COMMENT '调课单号',
  `open_no` char(10) NOT NULL COMMENT '开课编号',
  `change_type` char(1) NOT NULL COMMENT '变更类型',
  `applicant_no` char(20) NOT NULL COMMENT '申请人工号',
  `apply_time` datetime(3) NOT NULL COMMENT '申请时间',
  `reason` text COMMENT '申请事由',
  `target_building_code` char(8) COMMENT '目标教学楼号',
  `target_room_no` char(10) COMMENT '目标教室号',
  `target_weekday` tinyint COMMENT '目标星期',
  `target_start_period` tinyint COMMENT '目标起始节',
  `target_end_period` tinyint COMMENT '目标结束节',
  `target_start_week` tinyint COMMENT '目标起始周',
  `target_end_week` tinyint COMMENT '目标结束周',
  `target_week_parity` char(1) COMMENT '目标单双周',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `session_no` int COMMENT '原安排号',
  `from_week` tinyint COMMENT '原起始周',
  `through_week` tinyint COMMENT '原结束周',
  `target_teacher_no` char(20) COMMENT '目标任课工号',
  `effect_time` datetime(3) COMMENT '生效时间',
  `current_step` char(1) NOT NULL DEFAULT '1' COMMENT '当前环节',
  `approval_status` char(1) NOT NULL DEFAULT '1' COMMENT '审批状态',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_SCHEDULE_CHANGE` PRIMARY KEY (`change_no`)
  , CONSTRAINT `SCHEDULE_CHANGE_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_SCHEDULE_CHANGE_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_SCHEDULE_CHANGE_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
  , CONSTRAINT `CK_SCHEDULE_CHANGE_CHANGE_TYPE` CHECK (`change_type` IN ('1', '2'))
  , CONSTRAINT `CK_SCHEDULE_CHANGE_TARGET_WEEK_PARITY` CHECK (`target_week_parity` IN ('0', '1', '2'))
  , CONSTRAINT `CK_SCHEDULE_CHANGE_TARGET_WEEKDAY` CHECK (`target_weekday` BETWEEN 1 AND 7)
  , CONSTRAINT `CK_SCHEDULE_CHANGE_TARGET_START_PERIOD` CHECK (`target_start_period` BETWEEN 1 AND 14)
  , CONSTRAINT `CK_SCHEDULE_CHANGE_TARGET_END_PERIOD` CHECK (`target_end_period` BETWEEN 1 AND 14 AND `target_end_period` >= `target_start_period`)
  , CONSTRAINT `CK_SCHEDULE_CHANGE_TARGET_START_WEEK` CHECK (`target_start_week` BETWEEN 1 AND 26)
  , CONSTRAINT `CK_SCHEDULE_CHANGE_TARGET_END_WEEK` CHECK (`target_end_week` BETWEEN 1 AND 26 AND `target_end_week` >= `target_start_week`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='调课单';

CREATE TABLE `exemption_apply` (
  `exempt_no` char(30) NOT NULL COMMENT '免听申请号',
  `enroll_no` int NOT NULL COMMENT '选课记录号',
  `reason` text COMMENT '申请事由',
  `apply_time` datetime(3) NOT NULL COMMENT '申请时间',
  `confirm_no` char(20) COMMENT '教师确认人工号',
  `confirm_result` char(1) COMMENT '教师确认结果',
  `confirm_time` datetime(3) COMMENT '教师确认时间',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `current_step` char(1) NOT NULL DEFAULT '1' COMMENT '当前环节',
  `approval_status` char(1) NOT NULL DEFAULT '1' COMMENT '审批状态',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_EXEMPTION_APPLY` PRIMARY KEY (`exempt_no`)
  , CONSTRAINT `EXEMPTION_APPLY_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_EXEMPTION_APPLY_CONFIRM_RESULT` CHECK (`confirm_result` IN ('1', '2'))
  , CONSTRAINT `CK_EXEMPTION_APPLY_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_EXEMPTION_APPLY_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='免听申请';

CREATE TABLE `attachment` (
  `attachment_no` int NOT NULL AUTO_INCREMENT,
  `doc_type` char(2) NOT NULL,
  `material_type` char(1) NOT NULL,
  `storage_uri` varchar(200) NOT NULL,
  `approval_no` char(30) NOT NULL,
  `uploader_no` char(20),
  `upload_time` datetime(3) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_ATTACHMENT` PRIMARY KEY (`attachment_no`)
  , CONSTRAINT `CK_ATTACHMENT_DOC_TYPE` CHECK (`doc_type` IN ('1', '2', '3', '4', '5', '6', '7', '8', '9', '10'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='附件';

-- ============================================================================
-- ③ 成绩（10 张）
-- ============================================================================

CREATE TABLE `gpa_rule` (
  `gpa_rule_no` char(20) NOT NULL COMMENT '规则编号',
  `gpa_ver_no` int NOT NULL COMMENT '版本号',
  `effect_scope` varchar(60) COMMENT '生效范围',
  `status` char(1) NOT NULL COMMENT '状态',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GPA_RULE` PRIMARY KEY (`gpa_rule_no`, `gpa_ver_no`)
  , CONSTRAINT `CK_GPA_RULE_STATUS` CHECK (`status` IN ('1', '2'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='绩点规则';

CREATE TABLE `gpa_rule_band` (
  `gpa_rule_no` char(20) NOT NULL COMMENT '规则编号',
  `gpa_ver_no` int NOT NULL COMMENT '版本号',
  `band_no` int NOT NULL COMMENT '档位序号',
  `band_name` varchar(10) NOT NULL COMMENT '档位名称',
  `lower_bound` decimal(5,1) NOT NULL COMMENT '起始分',
  `upper_bound` decimal(5,1) NOT NULL COMMENT '结束分',
  `upper_included` tinyint(1) DEFAULT 1 COMMENT '边界归属',
  `points` decimal(3,1) NOT NULL COMMENT '绩点',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GPA_RULE_BAND` PRIMARY KEY (`gpa_rule_no`, `gpa_ver_no`, `band_no`)
  , CONSTRAINT `CK_GPA_RULE_BAND_POINTS` CHECK (`points` BETWEEN 0 AND 5)
  , CONSTRAINT `CK_GPA_RULE_BAND_LOWER_BOUND` CHECK (`lower_bound` BETWEEN 0 AND 100)
  , CONSTRAINT `CK_GPA_RULE_BAND_UPPER_BOUND` CHECK (`upper_bound` BETWEEN 0 AND 100 AND `upper_bound` >= `lower_bound`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='绩点档位';

CREATE TABLE `grading_scheme` (
  `open_no` char(10) NOT NULL COMMENT '开课编号',
  `status` char(1) NOT NULL COMMENT '方案状态',
  `weight_precision` int COMMENT '权重精度',
  `rounding_rule` char(1) COMMENT '舍入方式',
  `pass_threshold` decimal(5,1) COMMENT '及格线',
  `gpa_rule_no` char(20) COMMENT '绩点规则编号',
  `gpa_ver_no` int COMMENT '绩点规则版本',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GRADING_SCHEME` PRIMARY KEY (`open_no`)
  , CONSTRAINT `CK_GRADING_SCHEME_ROUNDING_RULE` CHECK (`rounding_rule` IN ('1', '2', '3'))
  , CONSTRAINT `CK_GRADING_SCHEME_STATUS` CHECK (`status` IN ('1', '2', '3'))
  , CONSTRAINT `CK_GRADING_SCHEME_PASS_THRESHOLD` CHECK (`pass_threshold` BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='计分方案';

CREATE TABLE `grading_item` (
  `item_no` int NOT NULL AUTO_INCREMENT,
  `item_code` char(20) NOT NULL,
  `name` varchar(50) NOT NULL,
  `weight_point` decimal(5,0) NOT NULL,
  `included` tinyint(1) NOT NULL DEFAULT 1,
  `sort_no` int NOT NULL,
  `open_no` char(10) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GRADING_ITEM` PRIMARY KEY (`item_no`)
  , CONSTRAINT `GRADING_ITEM_UK1` UNIQUE (`open_no`, `item_code`)
  , CONSTRAINT `CK_GRADING_ITEM_WEIGHT_POINT` CHECK (`weight_point` BETWEEN 0 AND 10000)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='成绩项';

CREATE TABLE `grade_record` (
  `grade_record_no` char(30) NOT NULL COMMENT '成绩记录号',
  `enroll_no` int NOT NULL COMMENT '选课记录号',
  `grade_mark` char(1) NOT NULL COMMENT '成绩标记',
  `mark_reason` text COMMENT '标记依据',
  `total_score` decimal(5,1) COMMENT '总评成绩',
  `entry_status` char(1) NOT NULL DEFAULT '1' COMMENT '登分状态',
  `entry_time` datetime(3) COMMENT '录入时间',
  `pub_time` datetime(3) COMMENT '发布时间',
  `exam_no` char(30) COMMENT '考试编号',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GRADE_RECORD` PRIMARY KEY (`grade_record_no`)
  , CONSTRAINT `GRADE_RECORD_UK1` UNIQUE (`enroll_no`, `grade_mark`)
  , CONSTRAINT `CK_GRADE_RECORD_GRADE_MARK` CHECK (`grade_mark` IN ('1', '2', '3', '4', '5', '6', '7'))
  , CONSTRAINT `CK_GRADE_RECORD_ENTRY_STATUS` CHECK (`entry_status` IN ('1', '2', '3'))
  , CONSTRAINT `CK_GRADE_RECORD_TOTAL_SCORE` CHECK (`total_score` BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='成绩记录';

CREATE TABLE `grade_item_score` (
  `grade_record_no` char(30) NOT NULL COMMENT '成绩记录号',
  `item_no` int NOT NULL COMMENT '成绩项号',
  `score` decimal(5,1) COMMENT '得分',
  `entry_mode` char(1) COMMENT '录入方式',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GRADE_ITEM_SCORE` PRIMARY KEY (`grade_record_no`, `item_no`)
  , CONSTRAINT `CK_GRADE_ITEM_SCORE_SCORE` CHECK (`score` BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='成绩明细';

CREATE TABLE `grade_change` (
  `grade_change_no` char(30) NOT NULL COMMENT '改分申请号',
  `grade_record_no` char(30) NOT NULL COMMENT '成绩记录号',
  `item_no` int COMMENT '成绩项号',
  `term_code` varchar(12) COMMENT '申请学期码',
  `old_score` decimal(5,1) COMMENT '原成绩',
  `new_score` decimal(5,1) COMMENT '新成绩',
  `reason` text COMMENT '变更原因',
  `evidence_ref` varchar(200) COMMENT '凭据引用',
  `applicant_no` char(20) NOT NULL COMMENT '申请人工号',
  `apply_time` datetime(3) NOT NULL COMMENT '申请时间',
  `effect_time` datetime(3) COMMENT '生效时间',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `current_step` char(1) NOT NULL DEFAULT '1' COMMENT '当前环节',
  `approval_status` char(1) NOT NULL DEFAULT '1' COMMENT '审批状态',
  `prev_change_no` char(30) COMMENT '重提前序单号',
  `grade_check_no` char(30) COMMENT '查卷申请号',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GRADE_CHANGE` PRIMARY KEY (`grade_change_no`)
  , CONSTRAINT `GRADE_CHANGE_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_GRADE_CHANGE_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_GRADE_CHANGE_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
  , CONSTRAINT `CK_GRADE_CHANGE_OLD_SCORE` CHECK (`old_score` BETWEEN 0 AND 100)
  , CONSTRAINT `CK_GRADE_CHANGE_NEW_SCORE` CHECK (`new_score` BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='改分申请';

CREATE TABLE `grade_check` (
  `grade_check_no` char(30) NOT NULL COMMENT '查卷申请号',
  `grade_record_no` char(30) NOT NULL COMMENT '成绩记录号',
  `item_no` int COMMENT '成绩项号',
  `reason` text COMMENT '申请原因',
  `target_type` char(1) NOT NULL COMMENT '目标类别',
  `check_conclusion` varchar(200) COMMENT '查卷结论',
  `apply_time` datetime(3) NOT NULL COMMENT '申请时间',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `current_step` char(1) NOT NULL DEFAULT '1' COMMENT '当前环节',
  `approval_status` char(1) NOT NULL DEFAULT '1' COMMENT '审批状态',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GRADE_CHECK` PRIMARY KEY (`grade_check_no`)
  , CONSTRAINT `GRADE_CHECK_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_GRADE_CHECK_TARGET_TYPE` CHECK (`target_type` IN ('1', '2'))
  , CONSTRAINT `CK_GRADE_CHECK_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_GRADE_CHECK_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='查卷申请';

CREATE TABLE `grade_review` (
  `review_no` char(30) NOT NULL COMMENT '成绩审核申请号',
  `open_no` char(10) NOT NULL COMMENT '开课编号',
  `enroll_no` int COMMENT '选课记录号',
  `applicant_no` char(20) NOT NULL COMMENT '申请人工号',
  `reason` text COMMENT '申请事由',
  `apply_time` datetime(3) NOT NULL COMMENT '申请时间',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `current_step` char(1) NOT NULL DEFAULT '1' COMMENT '当前环节',
  `approval_status` char(1) NOT NULL DEFAULT '1' COMMENT '审批状态',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GRADE_REVIEW` PRIMARY KEY (`review_no`)
  , CONSTRAINT `GRADE_REVIEW_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_GRADE_REVIEW_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_GRADE_REVIEW_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='成绩审核申请';

CREATE TABLE `paper_analysis` (
  `open_no` char(10) NOT NULL,
  `body` text NOT NULL,
  `record_time` datetime(3) NOT NULL,
  `teacher_no` char(20) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_PAPER_ANALYSIS` PRIMARY KEY (`open_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='试卷分析';

-- ============================================================================
-- ④ 考试（6 张）
-- ============================================================================

CREATE TABLE `exam_schedule` (
  `exam_no` char(30) NOT NULL COMMENT '考试编号',
  `name` varchar(50) COMMENT '活动名称',
  `type` char(1) NOT NULL COMMENT '考试类别',
  `term_code` varchar(12) NOT NULL COMMENT '学年学期码',
  `exam_stage` char(1) COMMENT '考试学期类别',
  `exam_date` date NOT NULL COMMENT '考试日期',
  `start_period` tinyint NOT NULL COMMENT '起始节',
  `end_period` tinyint NOT NULL COMMENT '结束节',
  `status` char(1) NOT NULL COMMENT '状态',
  `revision` int COMMENT '修订号',
  `prev_exam_no` char(30) COMMENT '前序考试编号',
  `cancel_reason` text COMMENT '撤销原因',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_EXAM_SCHEDULE` PRIMARY KEY (`exam_no`)
  , CONSTRAINT `CK_EXAM_SCHEDULE_TYPE` CHECK (`type` IN ('1', '2', '3'))
  , CONSTRAINT `CK_EXAM_SCHEDULE_STATUS` CHECK (`status` IN ('1', '2', '3', '4'))
  , CONSTRAINT `CK_EXAM_SCHEDULE_EXAM_STAGE` CHECK (`exam_stage` IN ('1', '2', '3'))
  , CONSTRAINT `CK_EXAM_SCHEDULE_START_PERIOD` CHECK (`start_period` BETWEEN 1 AND 14)
  , CONSTRAINT `CK_EXAM_SCHEDULE_END_PERIOD` CHECK (`end_period` BETWEEN `start_period` AND 14)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='考试安排';

CREATE TABLE `exam_class` (
  `exam_no` char(30) NOT NULL,
  `open_no` char(10) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_EXAM_CLASS` PRIMARY KEY (`exam_no`, `open_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='考试覆盖教学班';

CREATE TABLE `exam_room` (
  `exam_no` char(30) NOT NULL,
  `room_seq_no` tinyint NOT NULL,
  `capacity_snapshot` int NOT NULL,
  `assigned_count` int NOT NULL,
  `alloc_time` datetime(3) NOT NULL,
  `building_code` char(8) NOT NULL,
  `room_no` char(10) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_EXAM_ROOM` PRIMARY KEY (`exam_no`, `room_seq_no`)
  , CONSTRAINT `CK_EXAM_ROOM_ASSIGNED_COUNT` CHECK (`assigned_count` BETWEEN 0 AND `capacity_snapshot`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='考场分配';

CREATE TABLE `exam_invigilator` (
  `exam_no` char(30) NOT NULL,
  `room_seq_no` tinyint NOT NULL,
  `teacher_no` char(20) NOT NULL,
  `invigilator_role` char(1) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_EXAM_INVIGILATOR` PRIMARY KEY (`exam_no`, `room_seq_no`, `teacher_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='监考安排';

CREATE TABLE `exam_deferral` (
  `deferral_no` char(30) NOT NULL,
  `reason` text NOT NULL,
  `material_ref` varchar(200) NOT NULL,
  `approval_no` char(30) NOT NULL,
  `current_step` char(1) NOT NULL DEFAULT '1',
  `approval_status` char(1) NOT NULL DEFAULT '1',
  `apply_date` date NOT NULL,
  `enroll_no` int NOT NULL,
  `exam_no` char(30) NOT NULL,
  `prev_deferral_no` char(30),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_EXAM_DEFERRAL` PRIMARY KEY (`deferral_no`)
  , CONSTRAINT `EXAM_DEFERRAL_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_EXAM_DEFERRAL_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_EXAM_DEFERRAL_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='缓考申请';

CREATE TABLE `exam_assignment` (
  `exam_no` char(30) NOT NULL COMMENT '考试编号',
  `enroll_no` int NOT NULL COMMENT '选课记录号',
  `room_seq_no` tinyint NOT NULL COMMENT '考场序号',
  `deferral_no` char(30) COMMENT '缓考申请号',
  `alloc_time` datetime(3) NOT NULL COMMENT '分配时间',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_EXAM_ASSIGNMENT` PRIMARY KEY (`exam_no`, `enroll_no`)
  , CONSTRAINT `EXAM_ASSIGNMENT_UK1` UNIQUE (`deferral_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='应考分配';

-- ============================================================================
-- ⑤ 学籍（6 张）
-- ============================================================================

CREATE TABLE `student_status` (
  `student_no` char(20) NOT NULL COMMENT '学号',
  `current_grade` int COMMENT '当前年级',
  `status` char(1) NOT NULL COMMENT '学籍状态',
  `study_status` char(1) NOT NULL COMMENT '在校状态',
  `effect_term` varchar(12) COMMENT '状态生效学期',
  `expect_grad_date` date COMMENT '预计毕业日期',
  `college_code` char(10) COMMENT '当前学院代码',
  `major_code` char(20) COMMENT '当前专业代码',
  `class_no` char(30) COMMENT '当前班级编号',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_STUDENT_STATUS` PRIMARY KEY (`student_no`)
  , CONSTRAINT `CK_STUDENT_STATUS_STATUS` CHECK (`status` IN ('1', '2', '3', '4', '5', '6', '7'))
  , CONSTRAINT `CK_STUDENT_STATUS_STUDY_STATUS` CHECK (`study_status` IN ('1', '2'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学籍';

CREATE TABLE `change_type` (
  `type_code` char(20) NOT NULL,
  `name` varchar(50) NOT NULL,
  `category` char(1) NOT NULL,
  `change_affil` tinyint(1) NOT NULL,
  `effect_rule` char(1) NOT NULL,
  `is_final` tinyint(1) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_CHANGE_TYPE` PRIMARY KEY (`type_code`)
  , CONSTRAINT `CHANGE_TYPE_UK1` UNIQUE (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='异动类别';

CREATE TABLE `change_rule` (
  `type_code` char(20) NOT NULL,
  `from_status` char(1) NOT NULL,
  `to_status` char(1) NOT NULL,
  `remark` varchar(200) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_CHANGE_RULE` PRIMARY KEY (`type_code`, `from_status`)
  , CONSTRAINT `CK_CHANGE_RULE_FROM_STATUS` CHECK (`from_status` IN ('1', '2', '3', '4', '5', '6', '7'))
  , CONSTRAINT `CK_CHANGE_RULE_TO_STATUS` CHECK (`to_status` IN ('1', '2', '3', '4', '5', '6', '7'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='异动类别规则';

CREATE TABLE `status_change` (
  `change_no` char(30) NOT NULL COMMENT '异动单号',
  `student_no` char(20) NOT NULL COMMENT '学号',
  `type_code` char(20) NOT NULL COMMENT '异动类别',
  `applicant_type` char(1) NOT NULL DEFAULT '2' COMMENT '申请人类型',
  `applicant_no` char(20) NOT NULL COMMENT '申请人编号',
  `apply_time` datetime(3) NOT NULL COMMENT '申请时间',
  `effect_term` varchar(12) COMMENT '生效学期',
  `old_snapshot` text NOT NULL COMMENT '原值快照',
  `new_value` text COMMENT '目标值',
  `reason` text COMMENT '异动原因',
  `effect_status` char(1) NOT NULL COMMENT '生效状态',
  `effect_time` datetime(3) COMMENT '生效时间',
  `effect_operator` char(20) COMMENT '生效人工号',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `current_step` char(1) NOT NULL DEFAULT '1' COMMENT '当前环节',
  `approval_status` char(1) NOT NULL DEFAULT '1' COMMENT '审批状态',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_STATUS_CHANGE` PRIMARY KEY (`change_no`)
  , CONSTRAINT `STATUS_CHANGE_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_STATUS_CHANGE_EFFECT_STATUS` CHECK (`effect_status` IN ('1', '2', '3'))
  , CONSTRAINT `CK_STATUS_CHANGE_APPLICANT_TYPE` CHECK (`applicant_type` IN ('1', '2'))
  , CONSTRAINT `CK_STATUS_CHANGE_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_STATUS_CHANGE_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学籍异动';

CREATE TABLE `family` (
  `student_no` char(20) NOT NULL,
  `name` varchar(50) NOT NULL,
  `relation` char(1) NOT NULL,
  `id_type` char(1) NOT NULL,
  `id_no` char(64) NOT NULL,
  `phone` varchar(20) NOT NULL,
  `working` tinyint(1) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_FAMILY` PRIMARY KEY (`student_no`, `name`, `relation`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='家庭成员';

CREATE TABLE `grad_audit` (
  `student_no` char(20) NOT NULL,
  `batch_no` char(30) NOT NULL,
  `required_credits` decimal(5,1) NOT NULL,
  `earned_credits` decimal(5,1) NOT NULL,
  `audit_conclusion` varchar(10) NOT NULL,
  `auditor_no` char(20) NOT NULL,
  `audit_time` datetime(3),
  `remark` varchar(200),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GRAD_AUDIT` PRIMARY KEY (`student_no`, `batch_no`)
  , CONSTRAINT `CK_GRAD_AUDIT_AUDIT_CONCLUSION` CHECK (`audit_conclusion` IN ('毕业', '不毕业'))
  , CONSTRAINT `CK_GRAD_AUDIT_EARNED_CREDITS` CHECK (`required_credits` > 0 AND `earned_credits` >= 0 AND (`audit_conclusion` <> '毕业' OR `earned_credits` >= `required_credits`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='毕业资格审核';

-- ============================================================================
-- ⑥ 教室与时间资源（5 张）
-- ============================================================================

CREATE TABLE `building` (
  `building_code` char(8) NOT NULL,
  `name` varchar(50) NOT NULL,
  `campus` varchar(20) NOT NULL,
  `floors` int NOT NULL,
  `status` char(1) NOT NULL DEFAULT '1',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_BUILDING` PRIMARY KEY (`building_code`)
  , CONSTRAINT `CK_BUILDING_STATUS` CHECK (`status` IN ('1', '2'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教学楼';

CREATE TABLE `room_type` (
  `room_type_no` int NOT NULL AUTO_INCREMENT,
  `name` varchar(50) NOT NULL,
  `schedulable_flag` tinyint(1) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_ROOM_TYPE` PRIMARY KEY (`room_type_no`)
  , CONSTRAINT `ROOM_TYPE_UK1` UNIQUE (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教室类型';

CREATE TABLE `room` (
  `building_code` char(8) NOT NULL COMMENT '教学楼号',
  `room_no` char(10) NOT NULL COMMENT '教室号',
  `name` varchar(50) COMMENT '教室名称',
  `room_type_no` int NOT NULL COMMENT '教室类型编号',
  `capacity` int NOT NULL COMMENT '容量',
  `function_area` varchar(60) COMMENT '教学功能区',
  `status` char(1) NOT NULL DEFAULT '1' COMMENT '状态',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_ROOM` PRIMARY KEY (`building_code`, `room_no`)
  , CONSTRAINT `CK_ROOM_STATUS` CHECK (`status` IN ('1', '2', '3', '4'))
  , CONSTRAINT `CK_ROOM_CAPACITY` CHECK (`capacity` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教室';

CREATE TABLE `timeslot` (
  `term_code` varchar(12) NOT NULL,
  `period_no` tinyint NOT NULL,
  `period_minutes` int NOT NULL,
  `break_minutes` int NOT NULL,
  `start_time` time,
  `end_time` time,
  `slot_type` char(1),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_TIMESLOT` PRIMARY KEY (`term_code`, `period_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='节次基准';

CREATE TABLE `room_booking` (
  `approval_no` char(30) NOT NULL COMMENT '借用单号',
  `term_code` varchar(12) NOT NULL COMMENT '学年学期码',
  `building_code` char(8) NOT NULL COMMENT '教学楼号',
  `room_no` char(10) NOT NULL COMMENT '教室号',
  `applicant_no` char(20) NOT NULL COMMENT '申请人工号',
  `apply_time` datetime(3) NOT NULL COMMENT '申请时间',
  `reason` text COMMENT '申请事由',
  `people_count` int NOT NULL COMMENT '使用人数',
  `weekday` tinyint NOT NULL COMMENT '星期',
  `start_period` tinyint NOT NULL COMMENT '起始节',
  `end_period` tinyint NOT NULL COMMENT '结束节',
  `start_week` tinyint NOT NULL COMMENT '起始周',
  `end_week` tinyint NOT NULL COMMENT '结束周',
  `week_parity` char(1) NOT NULL COMMENT '周型',
  `current_step` char(1) NOT NULL DEFAULT '1' COMMENT '当前环节',
  `approval_status` char(1) NOT NULL DEFAULT '1' COMMENT '审批状态',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_ROOM_BOOKING` PRIMARY KEY (`approval_no`)
  , CONSTRAINT `CK_ROOM_BOOKING_WEEK_PARITY` CHECK (`week_parity` IN ('0', '1', '2'))
  , CONSTRAINT `CK_ROOM_BOOKING_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_ROOM_BOOKING_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
  , CONSTRAINT `CK_ROOM_BOOKING_PEOPLE_COUNT` CHECK (`people_count` > 0)
  , CONSTRAINT `CK_ROOM_BOOKING_WEEKDAY` CHECK (`weekday` BETWEEN 1 AND 7)
  , CONSTRAINT `CK_ROOM_BOOKING_END_PERIOD` CHECK (`start_period` BETWEEN 1 AND 14 AND `end_period` BETWEEN `start_period` AND 14)
  , CONSTRAINT `CK_ROOM_BOOKING_END_WEEK` CHECK (`start_week` BETWEEN 1 AND 26 AND `end_week` BETWEEN `start_week` AND 26)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教室借用单';

-- ============================================================================
-- ⑦ 毕业设计（6 张）
-- ============================================================================

CREATE TABLE `thesis_topic` (
  `topic_no` char(30) NOT NULL,
  `grad_year` int NOT NULL,
  `title_cn` varchar(100) NOT NULL,
  `title_en` varchar(100) NOT NULL,
  `abstract` text NOT NULL,
  `tutor_outside` varchar(60) NOT NULL,
  `capacity` int NOT NULL,
  `pub_status` char(1) NOT NULL DEFAULT '1',
  `apply_time` datetime(3),
  `approval_no` char(30),
  `current_step` char(1),
  `approval_status` char(1),
  `source` char(1),
  `type` char(1),
  `research_dir` varchar(60),
  `apply_limit` int,
  `scope` text,
  `tutor_no` char(20) NOT NULL,
  `tutor_no2` char(20),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_THESIS_TOPIC` PRIMARY KEY (`topic_no`)
  , CONSTRAINT `THESIS_TOPIC_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_THESIS_TOPIC_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_THESIS_TOPIC_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
  , CONSTRAINT `CK_THESIS_TOPIC_PUB_STATUS` CHECK (`pub_status` IN ('1', '2', '3'))
  , CONSTRAINT `CK_THESIS_TOPIC_CAPACITY` CHECK (`capacity` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='毕设课题';

CREATE TABLE `thesis_topic_apply` (
  `apply_no` char(30) NOT NULL,
  `status` char(1) NOT NULL,
  `opinion` text NOT NULL,
  `withdraw_reason` text NOT NULL,
  `apply_time` datetime(3) NOT NULL,
  `handle_time` date,
  `student_no` char(20) NOT NULL,
  `topic_no` char(30) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_THESIS_TOPIC_APPLY` PRIMARY KEY (`apply_no`)
  , CONSTRAINT `CK_THESIS_TOPIC_APPLY_STATUS` CHECK (`status` IN ('1', '2', '3', '4', '5'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='选题申请';

CREATE TABLE `thesis_project` (
  `project_no` char(30) NOT NULL COMMENT '任务号',
  `student_no` char(20) NOT NULL COMMENT '学号',
  `topic_no` char(30) NOT NULL COMMENT '课题编号',
  `apply_no` char(30) NOT NULL COMMENT '选题申请号',
  `status` char(1) NOT NULL COMMENT '任务状态',
  `confirm_date` date COMMENT '确认日期',
  `total_score` decimal(5,1) COMMENT '总评成绩',
  `grade_level` varchar(10) COMMENT '等级',
  `score_time` datetime(3) COMMENT '成绩录入时间',
  `pub_time` datetime(3) COMMENT '成绩发布时间',
  `correct_reason` text COMMENT '更正原因',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_THESIS_PROJECT` PRIMARY KEY (`project_no`)
  , CONSTRAINT `THESIS_PROJECT_UK1` UNIQUE (`apply_no`)
  , CONSTRAINT `CK_THESIS_PROJECT_STATUS` CHECK (`status` IN ('1', '2', '3'))
  , CONSTRAINT `CK_THESIS_PROJECT_TOTAL_SCORE` CHECK (`total_score` BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='毕设任务';

CREATE TABLE `thesis_stage_req` (
  `req_no` int NOT NULL AUTO_INCREMENT,
  `grad_year` int NOT NULL,
  `stage` char(1) NOT NULL,
  `stage_name` varchar(20) NOT NULL,
  `stage_order` int NOT NULL,
  `material_type` char(1) NOT NULL,
  `submit_role` char(1) NOT NULL,
  `required_flag` char(1) NOT NULL,
  `pre_rule` text NOT NULL,
  `start_date` date,
  `end_date` date,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_THESIS_STAGE_REQ` PRIMARY KEY (`req_no`)
  , CONSTRAINT `THESIS_STAGE_REQ_UK1` UNIQUE (`grad_year`, `stage`)
  , CONSTRAINT `CK_THESIS_STAGE_REQ_SUBMIT_ROLE` CHECK (`submit_role` IN ('1', '2'))
  , CONSTRAINT `CK_THESIS_STAGE_REQ_REQUIRED_FLAG` CHECK (`required_flag` IN ('1', '0'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='毕设阶段要求';

CREATE TABLE `thesis_material` (
  `task_no` char(30) NOT NULL,
  `req_no` int NOT NULL,
  `storage_uri` varchar(200) NOT NULL,
  `submit_time` datetime(3) NOT NULL,
  `audit_result` char(1) NOT NULL,
  `audit_opinion` text NOT NULL,
  `auditor_no` char(20) NOT NULL,
  `approval_no` char(30),
  `current_step` char(1),
  `approval_status` char(1),
  `audit_time` datetime(3),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_THESIS_MATERIAL` PRIMARY KEY (`task_no`, `req_no`)
  , CONSTRAINT `THESIS_MATERIAL_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_THESIS_MATERIAL_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_THESIS_MATERIAL_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
  , CONSTRAINT `CK_THESIS_MATERIAL_AUDIT_RESULT` CHECK (`audit_result` IN ('1', '2', '3'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='毕设阶段提交';

CREATE TABLE `thesis_change` (
  `change_no` char(30) NOT NULL,
  `type` char(1) NOT NULL,
  `apply_time` datetime(3) NOT NULL,
  `effect_time` datetime(3) NOT NULL,
  `approval_no` char(30) NOT NULL,
  `current_step` char(1) NOT NULL DEFAULT '1',
  `approval_status` char(1) NOT NULL DEFAULT '1',
  `old_value` text,
  `new_value` text,
  `reason` text,
  `project_no` char(30) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_THESIS_CHANGE` PRIMARY KEY (`change_no`)
  , CONSTRAINT `THESIS_CHANGE_UK1` UNIQUE (`approval_no`)
  , CONSTRAINT `CK_THESIS_CHANGE_CURRENT_STEP` CHECK (`current_step` IN ('1', '2'))
  , CONSTRAINT `CK_THESIS_CHANGE_APPROVAL_STATUS` CHECK (`approval_status` IN ('0', '1', '2', '3', '4', '5'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='毕设变更申请';

-- ============================================================================
-- ⑧ 评教（3 张）
-- ============================================================================

CREATE TABLE `review_batch` (
  `batch_no` char(30) NOT NULL COMMENT '批次号',
  `type` char(1) NOT NULL COMMENT '评价类别',
  `year` int COMMENT '年度',
  `term_code` varchar(12) COMMENT '学期码',
  `start_date` date NOT NULL COMMENT '开始日期',
  `end_date` date NOT NULL COMMENT '截止日期',
  `status` char(1) NOT NULL COMMENT '状态',
  `min_sample` int COMMENT '最小样本阈值',
  `pub_time` datetime(3) COMMENT '结果发布时间',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_REVIEW_BATCH` PRIMARY KEY (`batch_no`)
  , CONSTRAINT `CK_REVIEW_BATCH_STATUS` CHECK (`status` IN ('1', '2', '3', '4'))
  , CONSTRAINT `CK_REVIEW_BATCH_END_DATE` CHECK (`end_date` >= `start_date`)
  , CONSTRAINT `CK_REVIEW_BATCH_MIN_SAMPLE` CHECK (`min_sample` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='评价批次';

CREATE TABLE `review_item` (
  `item_code` char(20) NOT NULL,
  `item_title` varchar(200) NOT NULL,
  `item_type` char(1) NOT NULL,
  `required_flag` char(1) NOT NULL,
  `options` text NOT NULL,
  `value_range` varchar(10) NOT NULL,
  `weight` decimal(4,1) NOT NULL,
  `sort_no` int NOT NULL,
  `batch_no` char(30) NOT NULL,
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_REVIEW_ITEM` PRIMARY KEY (`item_code`)
  , CONSTRAINT `CK_REVIEW_ITEM_REQUIRED_FLAG` CHECK (`required_flag` IN ('1', '0'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='问卷指标';

CREATE TABLE `review_result` (
  `enroll_no` int NOT NULL COMMENT '选课记录号',
  `teacher_no` char(20) NOT NULL COMMENT '被评教师工号',
  `batch_no` char(30) NOT NULL COMMENT '批次号',
  `submit_time` datetime(3) NOT NULL COMMENT '提交时间',
  `answers` json NOT NULL COMMENT '问卷答案',
  `total_score` decimal(5,1) COMMENT '总评分',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_REVIEW_RESULT` PRIMARY KEY (`enroll_no`, `teacher_no`)
  , CONSTRAINT `CK_REVIEW_RESULT_TOTAL_SCORE` CHECK (`total_score` BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='评教结果';

-- ============================================================================
-- ⑨ 审批与审计（7 张）
-- ============================================================================

CREATE TABLE `course_approval_step` (
  `step_id` int NOT NULL AUTO_INCREMENT COMMENT '记录号',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `step_ord` tinyint NOT NULL COMMENT '环节序号',
  `step_name` varchar(20) NOT NULL COMMENT '环节名',
  `admin_no` char(20) NOT NULL COMMENT '审批人工号',
  `result` char(1) NOT NULL COMMENT '审批结果',
  `opinion` text COMMENT '审批意见',
  `approve_time` datetime(3) NOT NULL COMMENT '审批时间',
  `change_no` char(30) COMMENT '调课单号',
  `exempt_no` char(30) COMMENT '免听申请号',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_COURSE_APPROVAL_STEP` PRIMARY KEY (`step_id`)
  , CONSTRAINT `COURSE_APPROVAL_STEP_UK1` UNIQUE (`approval_no`, `step_ord`)
  , CONSTRAINT `CK_COURSE_APPROVAL_STEP_RESULT` CHECK (`result` IN ('1', '2'))
  , CONSTRAINT `CK_COURSE_APPROVAL_STEP_STEP_ORD` CHECK (`step_ord` BETWEEN 1 AND 2)
  , CONSTRAINT `CK_COURSE_APPROVAL_STEP_PARENT` CHECK ((`change_no` IS NOT NULL) + (`exempt_no` IS NOT NULL) = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程审批记录';

CREATE TABLE `grade_approval_step` (
  `step_id` int NOT NULL AUTO_INCREMENT COMMENT '记录号',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `step_ord` tinyint NOT NULL COMMENT '环节序号',
  `step_name` varchar(20) NOT NULL COMMENT '环节名',
  `admin_no` char(20) NOT NULL COMMENT '审批人工号',
  `result` char(1) NOT NULL COMMENT '审批结果',
  `opinion` text COMMENT '审批意见',
  `approve_time` datetime(3) NOT NULL COMMENT '审批时间',
  `grade_change_no` char(30) COMMENT '改分申请号',
  `grade_check_no` char(30) COMMENT '查卷申请号',
  `review_no` char(30) COMMENT '成绩审核申请号',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_GRADE_APPROVAL_STEP` PRIMARY KEY (`step_id`)
  , CONSTRAINT `GRADE_APPROVAL_STEP_UK1` UNIQUE (`approval_no`, `step_ord`)
  , CONSTRAINT `CK_GRADE_APPROVAL_STEP_RESULT` CHECK (`result` IN ('1', '2'))
  , CONSTRAINT `CK_GRADE_APPROVAL_STEP_STEP_ORD` CHECK (`step_ord` BETWEEN 1 AND 2)
  , CONSTRAINT `CK_GRADE_APPROVAL_STEP_PARENT` CHECK ((`grade_change_no` IS NOT NULL) + (`grade_check_no` IS NOT NULL) + (`review_no` IS NOT NULL) = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='成绩审批记录';

CREATE TABLE `exam_approval_step` (
  `step_id` int NOT NULL AUTO_INCREMENT COMMENT '记录号',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `step_ord` tinyint NOT NULL COMMENT '环节序号',
  `step_name` varchar(20) NOT NULL COMMENT '环节名',
  `admin_no` char(20) NOT NULL COMMENT '审批人工号',
  `result` char(1) NOT NULL COMMENT '审批结果',
  `opinion` text COMMENT '审批意见',
  `approve_time` datetime(3) NOT NULL COMMENT '审批时间',
  `deferral_no` char(30) NOT NULL COMMENT '缓考申请号',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_EXAM_APPROVAL_STEP` PRIMARY KEY (`step_id`)
  , CONSTRAINT `EXAM_APPROVAL_STEP_UK1` UNIQUE (`approval_no`, `step_ord`)
  , CONSTRAINT `CK_EXAM_APPROVAL_STEP_RESULT` CHECK (`result` IN ('1', '2'))
  , CONSTRAINT `CK_EXAM_APPROVAL_STEP_STEP_ORD` CHECK (`step_ord` BETWEEN 1 AND 2)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='考试审批记录';

CREATE TABLE `status_approval_step` (
  `step_id` int NOT NULL AUTO_INCREMENT COMMENT '记录号',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `step_ord` tinyint NOT NULL COMMENT '环节序号',
  `step_name` varchar(20) NOT NULL COMMENT '环节名',
  `admin_no` char(20) NOT NULL COMMENT '审批人工号',
  `result` char(1) NOT NULL COMMENT '审批结果',
  `opinion` text COMMENT '审批意见',
  `approve_time` datetime(3) NOT NULL COMMENT '审批时间',
  `change_no` char(30) NOT NULL COMMENT '异动单号',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_STATUS_APPROVAL_STEP` PRIMARY KEY (`step_id`)
  , CONSTRAINT `STATUS_APPROVAL_STEP_UK1` UNIQUE (`approval_no`, `step_ord`)
  , CONSTRAINT `CK_STATUS_APPROVAL_STEP_RESULT` CHECK (`result` IN ('1', '2'))
  , CONSTRAINT `CK_STATUS_APPROVAL_STEP_STEP_ORD` CHECK (`step_ord` BETWEEN 1 AND 2)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学籍审批记录';

CREATE TABLE `resource_approval_step` (
  `step_id` int NOT NULL AUTO_INCREMENT COMMENT '记录号',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `step_ord` tinyint NOT NULL COMMENT '环节序号',
  `step_name` varchar(20) NOT NULL COMMENT '环节名',
  `admin_no` char(20) NOT NULL COMMENT '审批人工号',
  `result` char(1) NOT NULL COMMENT '审批结果',
  `opinion` text COMMENT '审批意见',
  `approve_time` datetime(3) NOT NULL COMMENT '审批时间',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_RESOURCE_APPROVAL_STEP` PRIMARY KEY (`step_id`)
  , CONSTRAINT `RESOURCE_APPROVAL_STEP_UK1` UNIQUE (`approval_no`, `step_ord`)
  , CONSTRAINT `CK_RESOURCE_APPROVAL_STEP_RESULT` CHECK (`result` IN ('1', '2'))
  , CONSTRAINT `CK_RESOURCE_APPROVAL_STEP_STEP_ORD` CHECK (`step_ord` BETWEEN 1 AND 2)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教室审批记录';

CREATE TABLE `thesis_approval_step` (
  `step_id` int NOT NULL AUTO_INCREMENT COMMENT '记录号',
  `approval_no` char(30) NOT NULL COMMENT '审批单号',
  `step_ord` tinyint NOT NULL COMMENT '环节序号',
  `step_name` varchar(20) NOT NULL COMMENT '环节名',
  `admin_no` char(20) NOT NULL COMMENT '审批人工号',
  `result` char(1) NOT NULL COMMENT '审批结果',
  `opinion` text COMMENT '审批意见',
  `approve_time` datetime(3) NOT NULL COMMENT '审批时间',
  `topic_no` char(30) COMMENT '课题编号',
  `material_task_no` char(30) COMMENT '提交任务号',
  `material_req_no` int COMMENT '提交阶段号',
  `change_no` char(30) COMMENT '变更申请号',
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_THESIS_APPROVAL_STEP` PRIMARY KEY (`step_id`)
  , CONSTRAINT `THESIS_APPROVAL_STEP_UK1` UNIQUE (`approval_no`, `step_ord`)
  , CONSTRAINT `CK_THESIS_APPROVAL_STEP_RESULT` CHECK (`result` IN ('1', '2'))
  , CONSTRAINT `CK_THESIS_APPROVAL_STEP_STEP_ORD` CHECK (`step_ord` BETWEEN 1 AND 2)
  , CONSTRAINT `CK_THESIS_APPROVAL_STEP_PARENT` CHECK (((`material_task_no` IS NULL AND `material_req_no` IS NULL) OR (`material_task_no` IS NOT NULL AND `material_req_no` IS NOT NULL)) AND ((`topic_no` IS NOT NULL) + (`change_no` IS NOT NULL) + (`material_task_no` IS NOT NULL) = 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='毕设审批记录';

CREATE TABLE `audit_log` (
  `log_no` char(30) NOT NULL,
  `obj_type` char(20) NOT NULL,
  `obj_id` char(40) NOT NULL,
  `operator_no` char(20) NOT NULL,
  `event` char(20) NOT NULL,
  `oper_time` datetime(3) NOT NULL,
  `source_ip` varchar(45),
  `created_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` datetime(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间'
  , CONSTRAINT `PK_AUDIT_LOG` PRIMARY KEY (`log_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='操作日志';

-- ============================================================================
-- 外键约束（120 条引用）
-- ============================================================================

ALTER TABLE `major` ADD CONSTRAINT `FK_MAJOR_COLLEGE` FOREIGN KEY (`college_code`) REFERENCES `college` (`college_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `class` ADD CONSTRAINT `FK_CLASS_MAJOR` FOREIGN KEY (`major_code`) REFERENCES `major` (`major_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `class` ADD CONSTRAINT `FK_CLASS_TEACHER` FOREIGN KEY (`teacher_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `teacher` ADD CONSTRAINT `FK_TEACHER_COLLEGE` FOREIGN KEY (`college_code`) REFERENCES `college` (`college_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `teacher` ADD CONSTRAINT `FK_TEACHER_COLLEGE_2` FOREIGN KEY (`teaching_college_code`) REFERENCES `college` (`college_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `admin` ADD CONSTRAINT `FK_ADMIN_COLLEGE` FOREIGN KEY (`college_code`) REFERENCES `college` (`college_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `timeslot` ADD CONSTRAINT `FK_TIMESLOT_TERM` FOREIGN KEY (`term_code`) REFERENCES `term` (`term_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exemption_apply` ADD CONSTRAINT `FK_EXEMPTION_APPLY_ENROLLMENT` FOREIGN KEY (`enroll_no`) REFERENCES `enrollment` (`enroll_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_review` ADD CONSTRAINT `FK_GRADE_REVIEW_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_review` ADD CONSTRAINT `FK_GRADE_REVIEW_ENROLLMENT` FOREIGN KEY (`enroll_no`) REFERENCES `enrollment` (`enroll_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `course` ADD CONSTRAINT `FK_COURSE_COLLEGE` FOREIGN KEY (`college_code`) REFERENCES `college` (`college_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `program_major` ADD CONSTRAINT `FK_PROGRAM_MAJOR_PROGRAM` FOREIGN KEY (`program_no`) REFERENCES `program` (`program_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `program_major` ADD CONSTRAINT `FK_PROGRAM_MAJOR_MAJOR` FOREIGN KEY (`major_code`) REFERENCES `major` (`major_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `program_item` ADD CONSTRAINT `FK_PROGRAM_ITEM_PROGRAM` FOREIGN KEY (`program_no`) REFERENCES `program` (`program_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `program_item` ADD CONSTRAINT `FK_PROGRAM_ITEM_COURSE` FOREIGN KEY (`course_no`) REFERENCES `course` (`course_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `program_item` ADD CONSTRAINT `FK_PROGRAM_ITEM_STUDY_REQUIREMENT` FOREIGN KEY (`requirement_no`) REFERENCES `study_requirement` (`requirement_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `program_item` ADD CONSTRAINT `FK_PROGRAM_ITEM_ASSESSMENT_TYPE` FOREIGN KEY (`assessment_no`) REFERENCES `assessment_type` (`assessment_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `course_prerequisite` ADD CONSTRAINT `FK_COURSE_PREREQUISITE_COURSE` FOREIGN KEY (`course_no`) REFERENCES `course` (`course_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `course_prerequisite` ADD CONSTRAINT `FK_COURSE_PREREQUISITE_COURSE_2` FOREIGN KEY (`prereq_course_no`) REFERENCES `course` (`course_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `plan` ADD CONSTRAINT `FK_PLAN_COURSE` FOREIGN KEY (`course_no`) REFERENCES `course` (`course_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `plan` ADD CONSTRAINT `FK_PLAN_TERM` FOREIGN KEY (`term_code`) REFERENCES `term` (`term_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `plan` ADD CONSTRAINT `FK_PLAN_COLLEGE` FOREIGN KEY (`college_code`) REFERENCES `college` (`college_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `plan` ADD CONSTRAINT `FK_PLAN_ASSESSMENT_TYPE` FOREIGN KEY (`assessment_no`) REFERENCES `assessment_type` (`assessment_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `plan` ADD CONSTRAINT `FK_PLAN_ADMIN` FOREIGN KEY (`staff_no`) REFERENCES `admin` (`staff_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `teaching_class` ADD CONSTRAINT `FK_TEACHING_CLASS_PLAN` FOREIGN KEY (`plan_no`) REFERENCES `plan` (`plan_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `teaching_assignment` ADD CONSTRAINT `FK_TEACHING_ASSIGNMENT_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `teaching_assignment` ADD CONSTRAINT `FK_TEACHING_ASSIGNMENT_TEACHER` FOREIGN KEY (`teacher_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `class_group` ADD CONSTRAINT `FK_CLASS_GROUP_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `class_group` ADD CONSTRAINT `FK_CLASS_GROUP_CLASS` FOREIGN KEY (`class_no`) REFERENCES `class` (`class_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `enrollment_window` ADD CONSTRAINT `FK_ENROLLMENT_WINDOW_TERM` FOREIGN KEY (`term_code`) REFERENCES `term` (`term_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `enrollment` ADD CONSTRAINT `FK_ENROLLMENT_STUDENT` FOREIGN KEY (`student_no`) REFERENCES `student` (`student_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `enrollment` ADD CONSTRAINT `FK_ENROLLMENT_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `enrollment` ADD CONSTRAINT `FK_ENROLLMENT_ENROLLMENT_WINDOW` FOREIGN KEY (`window_no`) REFERENCES `enrollment_window` (`window_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `schedule_change` ADD CONSTRAINT `FK_SCHEDULE_CHANGE_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `schedule_change` ADD CONSTRAINT `FK_SCHEDULE_CHANGE_ROOM` FOREIGN KEY (`target_building_code`, `target_room_no`) REFERENCES `room` (`building_code`, `room_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `schedule_change` ADD CONSTRAINT `FK_SCHEDULE_CHANGE_CLASS_SESSION` FOREIGN KEY (`session_no`) REFERENCES `class_session` (`session_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `schedule_change` ADD CONSTRAINT `FK_SCHEDULE_CHANGE_TEACHER` FOREIGN KEY (`target_teacher_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_record` ADD CONSTRAINT `FK_GRADE_RECORD_ENROLLMENT` FOREIGN KEY (`enroll_no`) REFERENCES `enrollment` (`enroll_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_record` ADD CONSTRAINT `FK_GRADE_RECORD_EXAM_SCHEDULE` FOREIGN KEY (`exam_no`) REFERENCES `exam_schedule` (`exam_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_item_score` ADD CONSTRAINT `FK_GRADE_ITEM_SCORE_GRADE_RECORD` FOREIGN KEY (`grade_record_no`) REFERENCES `grade_record` (`grade_record_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_item_score` ADD CONSTRAINT `FK_GRADE_ITEM_SCORE_GRADING_ITEM` FOREIGN KEY (`item_no`) REFERENCES `grading_item` (`item_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grading_scheme` ADD CONSTRAINT `FK_GRADING_SCHEME_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grading_scheme` ADD CONSTRAINT `FK_GRADING_SCHEME_GPA_RULE` FOREIGN KEY (`gpa_rule_no`, `gpa_ver_no`) REFERENCES `gpa_rule` (`gpa_rule_no`, `gpa_ver_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grading_item` ADD CONSTRAINT `FK_GRADING_ITEM_GRADING_SCHEME` FOREIGN KEY (`open_no`) REFERENCES `grading_scheme` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_change` ADD CONSTRAINT `FK_GRADE_CHANGE_GRADE_RECORD` FOREIGN KEY (`grade_record_no`) REFERENCES `grade_record` (`grade_record_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_change` ADD CONSTRAINT `FK_GRADE_CHANGE_GRADING_ITEM` FOREIGN KEY (`item_no`) REFERENCES `grading_item` (`item_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_change` ADD CONSTRAINT `FK_GRADE_CHANGE_GRADE_CHANGE` FOREIGN KEY (`prev_change_no`) REFERENCES `grade_change` (`grade_change_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_change` ADD CONSTRAINT `FK_GRADE_CHANGE_GRADE_CHECK` FOREIGN KEY (`grade_check_no`) REFERENCES `grade_check` (`grade_check_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_check` ADD CONSTRAINT `FK_GRADE_CHECK_GRADE_RECORD` FOREIGN KEY (`grade_record_no`) REFERENCES `grade_record` (`grade_record_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_check` ADD CONSTRAINT `FK_GRADE_CHECK_GRADING_ITEM` FOREIGN KEY (`item_no`) REFERENCES `grading_item` (`item_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `paper_analysis` ADD CONSTRAINT `FK_PAPER_ANALYSIS_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `paper_analysis` ADD CONSTRAINT `FK_PAPER_ANALYSIS_TEACHER` FOREIGN KEY (`teacher_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `gpa_rule_band` ADD CONSTRAINT `FK_GPA_RULE_BAND_GPA_RULE` FOREIGN KEY (`gpa_rule_no`, `gpa_ver_no`) REFERENCES `gpa_rule` (`gpa_rule_no`, `gpa_ver_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_schedule` ADD CONSTRAINT `FK_EXAM_SCHEDULE_TERM` FOREIGN KEY (`term_code`) REFERENCES `term` (`term_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_schedule` ADD CONSTRAINT `FK_EXAM_SCHEDULE_EXAM_SCHEDULE` FOREIGN KEY (`prev_exam_no`) REFERENCES `exam_schedule` (`exam_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_class` ADD CONSTRAINT `FK_EXAM_CLASS_EXAM_SCHEDULE` FOREIGN KEY (`exam_no`) REFERENCES `exam_schedule` (`exam_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_class` ADD CONSTRAINT `FK_EXAM_CLASS_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_room` ADD CONSTRAINT `FK_EXAM_ROOM_EXAM_SCHEDULE` FOREIGN KEY (`exam_no`) REFERENCES `exam_schedule` (`exam_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_room` ADD CONSTRAINT `FK_EXAM_ROOM_ROOM` FOREIGN KEY (`building_code`, `room_no`) REFERENCES `room` (`building_code`, `room_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_invigilator` ADD CONSTRAINT `FK_EXAM_INVIGILATOR_EXAM_ROOM` FOREIGN KEY (`exam_no`, `room_seq_no`) REFERENCES `exam_room` (`exam_no`, `room_seq_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_invigilator` ADD CONSTRAINT `FK_EXAM_INVIGILATOR_TEACHER` FOREIGN KEY (`teacher_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_deferral` ADD CONSTRAINT `FK_EXAM_DEFERRAL_ENROLLMENT` FOREIGN KEY (`enroll_no`) REFERENCES `enrollment` (`enroll_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_deferral` ADD CONSTRAINT `FK_EXAM_DEFERRAL_EXAM_SCHEDULE` FOREIGN KEY (`exam_no`) REFERENCES `exam_schedule` (`exam_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_deferral` ADD CONSTRAINT `FK_EXAM_DEFERRAL_EXAM_DEFERRAL` FOREIGN KEY (`prev_deferral_no`) REFERENCES `exam_deferral` (`deferral_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `student_status` ADD CONSTRAINT `FK_STUDENT_STATUS_STUDENT` FOREIGN KEY (`student_no`) REFERENCES `student` (`student_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `student_status` ADD CONSTRAINT `FK_STUDENT_STATUS_COLLEGE` FOREIGN KEY (`college_code`) REFERENCES `college` (`college_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `student_status` ADD CONSTRAINT `FK_STUDENT_STATUS_MAJOR` FOREIGN KEY (`major_code`) REFERENCES `major` (`major_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `student_status` ADD CONSTRAINT `FK_STUDENT_STATUS_CLASS` FOREIGN KEY (`class_no`) REFERENCES `class` (`class_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `status_change` ADD CONSTRAINT `FK_STATUS_CHANGE_STUDENT` FOREIGN KEY (`student_no`) REFERENCES `student` (`student_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `status_change` ADD CONSTRAINT `FK_STATUS_CHANGE_CHANGE_TYPE` FOREIGN KEY (`type_code`) REFERENCES `change_type` (`type_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `change_rule` ADD CONSTRAINT `FK_CHANGE_RULE_CHANGE_TYPE` FOREIGN KEY (`type_code`) REFERENCES `change_type` (`type_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `family` ADD CONSTRAINT `FK_FAMILY_STUDENT` FOREIGN KEY (`student_no`) REFERENCES `student` (`student_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grad_audit` ADD CONSTRAINT `FK_GRAD_AUDIT_STUDENT` FOREIGN KEY (`student_no`) REFERENCES `student` (`student_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `room` ADD CONSTRAINT `FK_ROOM_BUILDING` FOREIGN KEY (`building_code`) REFERENCES `building` (`building_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `room` ADD CONSTRAINT `FK_ROOM_ROOM_TYPE` FOREIGN KEY (`room_type_no`) REFERENCES `room_type` (`room_type_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `title_change` ADD CONSTRAINT `FK_TITLE_CHANGE_TEACHER` FOREIGN KEY (`teacher_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `teaching_qualification` ADD CONSTRAINT `FK_TEACHING_QUALIFICATION_TEACHER` FOREIGN KEY (`teacher_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `teaching_qualification` ADD CONSTRAINT `FK_TEACHING_QUALIFICATION_COURSE` FOREIGN KEY (`course_no`) REFERENCES `course` (`course_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `review_batch` ADD CONSTRAINT `FK_REVIEW_BATCH_TERM` FOREIGN KEY (`term_code`) REFERENCES `term` (`term_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `review_item` ADD CONSTRAINT `FK_REVIEW_ITEM_REVIEW_BATCH` FOREIGN KEY (`batch_no`) REFERENCES `review_batch` (`batch_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `review_result` ADD CONSTRAINT `FK_REVIEW_RESULT_ENROLLMENT` FOREIGN KEY (`enroll_no`) REFERENCES `enrollment` (`enroll_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `review_result` ADD CONSTRAINT `FK_REVIEW_RESULT_TEACHER` FOREIGN KEY (`teacher_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `review_result` ADD CONSTRAINT `FK_REVIEW_RESULT_REVIEW_BATCH` FOREIGN KEY (`batch_no`) REFERENCES `review_batch` (`batch_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_topic` ADD CONSTRAINT `FK_THESIS_TOPIC_TEACHER` FOREIGN KEY (`tutor_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_topic` ADD CONSTRAINT `FK_THESIS_TOPIC_TEACHER_2` FOREIGN KEY (`tutor_no2`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_topic_apply` ADD CONSTRAINT `FK_THESIS_TOPIC_APPLY_STUDENT` FOREIGN KEY (`student_no`) REFERENCES `student` (`student_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_topic_apply` ADD CONSTRAINT `FK_THESIS_TOPIC_APPLY_THESIS_TOPIC` FOREIGN KEY (`topic_no`) REFERENCES `thesis_topic` (`topic_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_project` ADD CONSTRAINT `FK_THESIS_PROJECT_STUDENT` FOREIGN KEY (`student_no`) REFERENCES `student` (`student_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_project` ADD CONSTRAINT `FK_THESIS_PROJECT_THESIS_TOPIC` FOREIGN KEY (`topic_no`) REFERENCES `thesis_topic` (`topic_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_project` ADD CONSTRAINT `FK_THESIS_PROJECT_THESIS_TOPIC_APPLY` FOREIGN KEY (`apply_no`) REFERENCES `thesis_topic_apply` (`apply_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_material` ADD CONSTRAINT `FK_THESIS_MATERIAL_THESIS_PROJECT` FOREIGN KEY (`task_no`) REFERENCES `thesis_project` (`project_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_material` ADD CONSTRAINT `FK_THESIS_MATERIAL_THESIS_STAGE_REQ` FOREIGN KEY (`req_no`) REFERENCES `thesis_stage_req` (`req_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_change` ADD CONSTRAINT `FK_THESIS_CHANGE_THESIS_PROJECT` FOREIGN KEY (`project_no`) REFERENCES `thesis_project` (`project_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_assignment` ADD CONSTRAINT `FK_EXAM_ASSIGNMENT_EXAM_ROOM` FOREIGN KEY (`exam_no`, `room_seq_no`) REFERENCES `exam_room` (`exam_no`, `room_seq_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_assignment` ADD CONSTRAINT `FK_EXAM_ASSIGNMENT_ENROLLMENT` FOREIGN KEY (`enroll_no`) REFERENCES `enrollment` (`enroll_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_assignment` ADD CONSTRAINT `FK_EXAM_ASSIGNMENT_EXAM_DEFERRAL` FOREIGN KEY (`deferral_no`) REFERENCES `exam_deferral` (`deferral_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `class_session` ADD CONSTRAINT `FK_CLASS_SESSION_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `class_session` ADD CONSTRAINT `FK_CLASS_SESSION_TEACHER` FOREIGN KEY (`teacher_no`) REFERENCES `teacher` (`teacher_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `class_session` ADD CONSTRAINT `FK_CLASS_SESSION_ROOM` FOREIGN KEY (`building_code`, `room_no`) REFERENCES `room` (`building_code`, `room_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `room_booking` ADD CONSTRAINT `FK_ROOM_BOOKING_TERM` FOREIGN KEY (`term_code`) REFERENCES `term` (`term_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `room_booking` ADD CONSTRAINT `FK_ROOM_BOOKING_ROOM` FOREIGN KEY (`building_code`, `room_no`) REFERENCES `room` (`building_code`, `room_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `class_major` ADD CONSTRAINT `FK_CLASS_MAJOR_TEACHING_CLASS` FOREIGN KEY (`open_no`) REFERENCES `teaching_class` (`open_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `class_major` ADD CONSTRAINT `FK_CLASS_MAJOR_MAJOR` FOREIGN KEY (`major_code`) REFERENCES `major` (`major_code`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `course_approval_step` ADD CONSTRAINT `FK_COURSE_APPROVAL_STEP_SCHEDULE_CHANGE` FOREIGN KEY (`change_no`) REFERENCES `schedule_change` (`change_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `course_approval_step` ADD CONSTRAINT `FK_COURSE_APPROVAL_STEP_EXEMPTION_APPLY` FOREIGN KEY (`exempt_no`) REFERENCES `exemption_apply` (`exempt_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `course_approval_step` ADD CONSTRAINT `FK_COURSE_APPROVAL_STEP_ADMIN` FOREIGN KEY (`admin_no`) REFERENCES `admin` (`staff_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_approval_step` ADD CONSTRAINT `FK_GRADE_APPROVAL_STEP_GRADE_CHANGE` FOREIGN KEY (`grade_change_no`) REFERENCES `grade_change` (`grade_change_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_approval_step` ADD CONSTRAINT `FK_GRADE_APPROVAL_STEP_GRADE_CHECK` FOREIGN KEY (`grade_check_no`) REFERENCES `grade_check` (`grade_check_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_approval_step` ADD CONSTRAINT `FK_GRADE_APPROVAL_STEP_GRADE_REVIEW` FOREIGN KEY (`review_no`) REFERENCES `grade_review` (`review_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `grade_approval_step` ADD CONSTRAINT `FK_GRADE_APPROVAL_STEP_ADMIN` FOREIGN KEY (`admin_no`) REFERENCES `admin` (`staff_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_approval_step` ADD CONSTRAINT `FK_EXAM_APPROVAL_STEP_EXAM_DEFERRAL` FOREIGN KEY (`deferral_no`) REFERENCES `exam_deferral` (`deferral_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `exam_approval_step` ADD CONSTRAINT `FK_EXAM_APPROVAL_STEP_ADMIN` FOREIGN KEY (`admin_no`) REFERENCES `admin` (`staff_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `status_approval_step` ADD CONSTRAINT `FK_STATUS_APPROVAL_STEP_STATUS_CHANGE` FOREIGN KEY (`change_no`) REFERENCES `status_change` (`change_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `status_approval_step` ADD CONSTRAINT `FK_STATUS_APPROVAL_STEP_ADMIN` FOREIGN KEY (`admin_no`) REFERENCES `admin` (`staff_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `resource_approval_step` ADD CONSTRAINT `FK_RESOURCE_APPROVAL_STEP_ROOM_BOOKING` FOREIGN KEY (`approval_no`) REFERENCES `room_booking` (`approval_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `resource_approval_step` ADD CONSTRAINT `FK_RESOURCE_APPROVAL_STEP_ADMIN` FOREIGN KEY (`admin_no`) REFERENCES `admin` (`staff_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_approval_step` ADD CONSTRAINT `FK_THESIS_APPROVAL_STEP_THESIS_TOPIC` FOREIGN KEY (`topic_no`) REFERENCES `thesis_topic` (`topic_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_approval_step` ADD CONSTRAINT `FK_THESIS_APPROVAL_STEP_THESIS_MATERIAL` FOREIGN KEY (`material_task_no`, `material_req_no`) REFERENCES `thesis_material` (`task_no`, `req_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_approval_step` ADD CONSTRAINT `FK_THESIS_APPROVAL_STEP_THESIS_CHANGE` FOREIGN KEY (`change_no`) REFERENCES `thesis_change` (`change_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `thesis_approval_step` ADD CONSTRAINT `FK_THESIS_APPROVAL_STEP_ADMIN` FOREIGN KEY (`admin_no`) REFERENCES `admin` (`staff_no`) ON DELETE RESTRICT ON UPDATE RESTRICT;

SET FOREIGN_KEY_CHECKS = 1;
