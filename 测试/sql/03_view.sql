-- =====================================================================
-- 视图：把多表连接的读模型固化成权限边界（设计说明书 6.1.5、表 6-4）
-- 基础视图仅供过程与授权视图复用，面向账号的入口见授权脚本
-- 行级裁剪由视图完成：视图按会话身份过滤行，身份未声明时一行不返回
-- =====================================================================
SET NAMES utf8mb4;
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION';

-- ---------------------------------------------------------------------
-- 会话身份：服务层在每次连接上声明角色、登录号与院系范围（6.3）
--   @app_role          student／teacher／dept／admin／report
--   @app_login_no      学号或工号，本人范围的比对键
--   @app_college_code  院系岗的学院代码，本院系范围的比对键
-- 视图定义里不能直接写变量，因此把判定收进函数，由视图调用。
-- ---------------------------------------------------------------------
DROP FUNCTION IF EXISTS f_role_allowed;
DROP FUNCTION IF EXISTS f_scope_self;
DROP FUNCTION IF EXISTS f_scope_college;
DROP FUNCTION IF EXISTS f_class_visible;
DROP FUNCTION IF EXISTS f_exam_visible;
DROP FUNCTION IF EXISTS f_approval_visible;
DROP FUNCTION IF EXISTS f_open_visible;

DELIMITER $$

-- 角色在其一之列才放行：用于"这个视图只对某几类角色开放"的判定
CREATE FUNCTION f_role_allowed(p_roles VARCHAR(60)) RETURNS TINYINT
    NOT DETERMINISTIC READS SQL DATA
BEGIN
    RETURN IF(FIND_IN_SET(IFNULL(@app_role, ''), p_roles) > 0, 1, 0);
END$$

-- 本人范围：教务处岗与报表岗看全量，其余角色只看登录号等于本人键的行
CREATE FUNCTION f_scope_self(p_kind VARCHAR(10), p_key VARCHAR(40)) RETURNS TINYINT
    NOT DETERMINISTIC READS SQL DATA
BEGIN
    RETURN CASE
        WHEN IFNULL(@app_role, '') IN ('admin', 'report') THEN 1
        WHEN IFNULL(@app_role, '') = p_kind AND IFNULL(@app_login_no, '') = p_key THEN 1
        ELSE 0 END;
END$$

-- 本院系范围：教务处岗与报表岗看全量，院系岗只看学院代码等于会话范围的学院
CREATE FUNCTION f_scope_college(p_college VARCHAR(10)) RETURNS TINYINT
    NOT DETERMINISTIC READS SQL DATA
BEGIN
    RETURN CASE
        WHEN IFNULL(@app_role, '') IN ('admin', 'report') THEN 1
        WHEN IFNULL(@app_role, '') = 'dept' AND IFNULL(@app_college_code, '') = IFNULL(p_college, '') THEN 1
        ELSE 0 END;
END$$

-- 班级课表范围：学生只看本班，教师只看本人授课教学班，教务岗看全量
CREATE FUNCTION f_class_visible(p_class_no VARCHAR(30), p_open_no VARCHAR(10)) RETURNS TINYINT
    NOT DETERMINISTIC READS SQL DATA
BEGIN
    RETURN CASE
        WHEN IFNULL(@app_role, '') IN ('admin', 'report', 'dept') THEN 1
        WHEN IFNULL(@app_role, '') = 'student'
             AND p_class_no = (SELECT ss.class_no FROM student_status ss
                                WHERE ss.student_no = IFNULL(@app_login_no, '')) THEN 1
        WHEN IFNULL(@app_role, '') = 'teacher'
             AND EXISTS (SELECT 1 FROM teaching_assignment ta
                          WHERE ta.open_no = p_open_no
                            AND ta.teacher_no = IFNULL(@app_login_no, '')) THEN 1
        ELSE 0 END;
END$$

-- 考表范围：学生看本人选课的教学班，教师看本人授课的教学班，院系岗看本院系，教务与报表岗看全量
CREATE FUNCTION f_exam_visible(p_open_no VARCHAR(10)) RETURNS TINYINT
    NOT DETERMINISTIC READS SQL DATA
BEGIN
    RETURN CASE
        WHEN IFNULL(@app_role, '') IN ('admin', 'report') THEN 1
        WHEN IFNULL(@app_role, '') = 'dept'
             AND IFNULL(@app_college_code, '') <> ''
             AND (SELECT p.college_code FROM teaching_class tc
                    JOIN plan p ON p.plan_no = tc.plan_no
                   WHERE tc.open_no = p_open_no) = @app_college_code THEN 1
        WHEN IFNULL(@app_role, '') = 'teacher'
             AND EXISTS (SELECT 1 FROM teaching_assignment ta
                          WHERE ta.open_no = p_open_no
                            AND ta.teacher_no = IFNULL(@app_login_no, '')) THEN 1
        WHEN IFNULL(@app_role, '') = 'student'
             AND EXISTS (SELECT 1 FROM enrollment e
                          WHERE e.open_no = p_open_no
                            AND e.student_no = IFNULL(@app_login_no, '')
                            AND e.status = '1') THEN 1
        ELSE 0 END;
END$$

-- 待办审批范围：院系岗看初审环节、教务处岗看终审环节，并按归属学院收窄；
-- 归属取不到的单据（借用这类不挂教学班也不挂修读的）按岗位放行，否则初审无法发起
CREATE FUNCTION f_approval_visible(p_open_no VARCHAR(10), p_enroll_no INT, p_step CHAR(1),
                                  p_kind CHAR(1), p_applicant CHAR(20), p_college VARCHAR(10))
    RETURNS TINYINT
    NOT DETERMINISTIC READS SQL DATA
BEGIN
    DECLARE v_college VARCHAR(10);

    IF IFNULL(@app_role, '') = 'report' THEN
        RETURN 1;
    END IF;

    IF IFNULL(@app_role, '') = 'dept' THEN
        IF IFNULL(p_step, '') <> '1' THEN
            RETURN 0;
        END IF;
        SET v_college = COALESCE(
            p_college,
            (SELECT p.college_code FROM teaching_class tc
               JOIN plan p ON p.plan_no = tc.plan_no
              WHERE tc.open_no = p_open_no),
            (SELECT ss.college_code FROM enrollment e
               JOIN student_status ss ON ss.student_no = e.student_no
              WHERE e.enroll_no = p_enroll_no),
            (SELECT college_code FROM student_status WHERE p_kind='2' AND student_no=p_applicant),
            (SELECT college_code FROM teacher WHERE p_kind='1' AND teacher_no=p_applicant));
        IF v_college IS NULL THEN
            RETURN 1;
        END IF;
        RETURN IF(v_college = IFNULL(@app_college_code, ''), 1, 0);
    END IF;

    IF IFNULL(@app_role, '') = 'admin' THEN
        RETURN IF(IFNULL(p_step, '') = '2', 1, 0);
    END IF;

    RETURN 0;
END$$

-- 教学班范围：教师看本人授课，学生看本人选课，院系岗看本院系，教务处与报表岗看全量
CREATE FUNCTION f_open_visible(p_open_no VARCHAR(10)) RETURNS TINYINT
    NOT DETERMINISTIC READS SQL DATA
BEGIN
    RETURN CASE
        WHEN IFNULL(@app_role, '') IN ('admin', 'report') THEN 1
        WHEN IFNULL(@app_role, '') = 'dept'
             AND IFNULL(@app_college_code, '') <> ''
             AND (SELECT p.college_code FROM teaching_class tc
                    JOIN plan p ON p.plan_no = tc.plan_no
                   WHERE tc.open_no = p_open_no) = @app_college_code THEN 1
        WHEN IFNULL(@app_role, '') = 'teacher'
             AND EXISTS (SELECT 1 FROM teaching_assignment ta
                          WHERE ta.open_no = p_open_no
                            AND ta.teacher_no = IFNULL(@app_login_no, '')) THEN 1
        WHEN IFNULL(@app_role, '') = 'student'
             AND EXISTS (SELECT 1 FROM enrollment e
                          WHERE e.open_no = p_open_no
                            AND e.student_no = IFNULL(@app_login_no, '')
                            AND e.status = '1') THEN 1
        ELSE 0 END;
END$$

DELIMITER ;

-- 有效成绩按修读与课程分别排名。达标依照该次修读的计分方案单独判断。
CREATE OR REPLACE VIEW v_ranked_grade AS
SELECT e.student_no,e.course_no,e.open_no,e.enroll_no,g.grade_record_no,g.grade_mark,
       g.total_score,gs.pass_threshold,
       ROW_NUMBER() OVER (PARTITION BY e.enroll_no
                          ORDER BY g.total_score DESC,g.pub_time,g.grade_record_no) AS enrollment_rank,
       ROW_NUMBER() OVER (PARTITION BY e.student_no,e.course_no
                          ORDER BY g.total_score DESC,g.pub_time,g.grade_record_no) AS course_rank
FROM enrollment e JOIN grade_record g USING(enroll_no)
JOIN grading_scheme gs ON gs.open_no=e.open_no
WHERE e.status='1' AND g.pub_time<=NOW(3) AND g.total_score IS NOT NULL
  AND g.grade_mark IN ('1','2','3','4');

CREATE OR REPLACE VIEW v_best_grade AS
SELECT student_no,course_no,open_no,enroll_no,grade_record_no,grade_mark,total_score,pass_threshold
FROM v_ranked_grade WHERE course_rank=1;

CREATE OR REPLACE VIEW v_passed_course AS
SELECT DISTINCT student_no,course_no FROM v_ranked_grade WHERE total_score>=pass_threshold;

-- 1. 学生本人成绩单：未完成评教时遮蔽分数与绩点（C29）
CREATE OR REPLACE VIEW v_student_transcript AS
SELECT e.student_no,
       e.term_code,
       e.open_no,
       co.course_no,
       co.name                                        AS course_name,
       co.credits,
       e.study_nature,
       e.review_flag,
       gr.grade_record_no,
       gr.grade_mark,
       CASE gr.grade_mark WHEN '1' THEN IF(e.study_nature='2','重修','正考') WHEN '2' THEN '补考'
            WHEN '3' THEN '重修' WHEN '4' THEN '缓考' WHEN '5' THEN '缺考'
            WHEN '6' THEN '作弊' WHEN '7' THEN '免修' END AS grade_source,
       CASE WHEN e.review_flag='2' AND gr.grade_record_no IS NOT NULL
            THEN best.grade_record_no IS NOT NULL END AS counted,
       gr.entry_status,
       gr.pub_time,
       CASE WHEN e.review_flag = '2' THEN gr.total_score END AS total_score,
       CASE WHEN e.review_flag = '2' THEN (
           SELECT b.points
           FROM gpa_rule_band b
           JOIN grading_scheme gs ON gs.gpa_rule_no = b.gpa_rule_no AND gs.gpa_ver_no = b.gpa_ver_no
           WHERE gs.open_no = e.open_no
             AND gr.total_score >= b.lower_bound
             AND (gr.total_score < b.upper_bound
                  OR (b.upper_included = 1 AND gr.total_score <= b.upper_bound))
           ORDER BY b.band_no DESC LIMIT 1
       ) END                                          AS gpa_point
FROM enrollment e
JOIN teaching_class tc ON tc.open_no = e.open_no
JOIN course co ON co.course_no = e.course_no
LEFT JOIN grade_record gr
       ON gr.enroll_no = e.enroll_no AND gr.pub_time <= NOW(3)
LEFT JOIN v_best_grade best ON best.grade_record_no=gr.grade_record_no
WHERE e.status = '1'
  AND f_scope_self('student', e.student_no) = 1;

-- 2. 教师本人教学班的选课名单与登分状态
CREATE OR REPLACE VIEW v_teacher_roster AS
SELECT ta.teacher_no,
       tc.open_no,
       tc.course_no,
       co.name        AS course_name,
       tc.term_code,
       e.enroll_no,
       e.student_no,
       s.name         AS student_name,
       k.class_no,
       k.name         AS class_name,
       e.status       AS enroll_status,
       e.study_nature,
       gr.grade_record_no,
       gr.entry_status,
       gr.total_score,
       gr.pub_time,
       gr.grade_mark,
       CASE gr.grade_mark WHEN '1' THEN IF(e.study_nature='2','重修','正考')
            WHEN '2' THEN '补考' WHEN '3' THEN '重修' WHEN '4' THEN '缓考' END AS grade_source
FROM teaching_assignment ta
JOIN teaching_class tc ON tc.open_no = ta.open_no
JOIN course co ON co.course_no = tc.course_no
LEFT JOIN enrollment e ON e.open_no = tc.open_no AND e.status = '1'
LEFT JOIN student s ON s.student_no = e.student_no
LEFT JOIN student_status ss ON ss.student_no = e.student_no
LEFT JOIN class k ON k.class_no = ss.class_no
LEFT JOIN v_ranked_grade ranked ON ranked.enroll_no=e.enroll_no AND ranked.enrollment_rank=1
LEFT JOIN grade_record gr ON gr.enroll_no=e.enroll_no AND gr.grade_mark=COALESCE(ranked.grade_mark,'1')
WHERE f_scope_self('teacher', ta.teacher_no) = 1;

-- 3. 院系岗视角的教学班与排课情况
CREATE OR REPLACE VIEW v_dept_teaching_class AS
SELECT tc.open_no,
       tc.course_no,
       co.name        AS course_name,
       tc.term_code,
       tc.group_name,
       tc.capacity,
       tc.selected_count,
       tc.status,
       p.college_code,
       cl.name        AS college_name,
       (SELECT COUNT(*) FROM class_group cg WHERE cg.open_no = tc.open_no) AS class_count,
       (SELECT COUNT(*) FROM class_session s
         WHERE s.open_no = tc.open_no AND s.status = '1') AS session_count
FROM teaching_class tc
JOIN plan p ON p.plan_no = tc.plan_no
JOIN course co ON co.course_no = tc.course_no
JOIN college cl ON cl.college_code = p.college_code
WHERE f_scope_college(p.college_code) = 1;

-- 4. 教室 × 节次的安排网格：由上课安排、已发布考试与获批借用联合得到
CREATE OR REPLACE VIEW v_room_schedule AS
SELECT *
FROM (
    SELECT tc.term_code,
           CONCAT(s.building_code, '-', s.room_no) AS room_id,
           r.name                                  AS room_name,
           r.capacity,
           rt.name                                 AS room_type_name,
           s.weekday,
           s.start_period,
           s.end_period,
           s.start_week,
           s.end_week,
           s.week_parity,
           '1'                                     AS source_type,
           s.open_no                               AS source_doc_no,
           '1'                                     AS status
    FROM class_session s
    JOIN teaching_class tc ON tc.open_no = s.open_no
    JOIN room r ON r.building_code = s.building_code AND r.room_no = s.room_no
    JOIN room_type rt ON rt.room_type_no = r.room_type_no
    WHERE s.status = '1'
    UNION ALL
    SELECT x.term_code,
           CONCAT(er.building_code, '-', er.room_no),
           r.name,
           r.capacity,
           rt.name,
           WEEKDAY(x.exam_date) + 1,
           x.start_period,
           x.end_period,
           1 + FLOOR(DATEDIFF(x.exam_date, t.start_date) / 7),
           1 + FLOOR(DATEDIFF(x.exam_date, t.start_date) / 7),
           '0',
           '2',
           x.exam_no,
           '1'
    FROM exam_schedule x
    JOIN term t ON t.term_code = x.term_code
    JOIN exam_room er ON er.exam_no = x.exam_no
    JOIN room r ON r.building_code = er.building_code AND r.room_no = er.room_no
    JOIN room_type rt ON rt.room_type_no = r.room_type_no
    WHERE x.status = '2'
    UNION ALL
    SELECT rb.term_code,
           CONCAT(rb.building_code, '-', rb.room_no),
           r.name,
           r.capacity,
           rt.name,
           rb.weekday,
           rb.start_period,
           rb.end_period,
           rb.start_week,
           rb.end_week,
           rb.week_parity,
           '3',
           rb.approval_no,
           '1'
    FROM room_booking rb
    JOIN room r ON r.building_code = rb.building_code AND r.room_no = rb.room_no
    JOIN room_type rt ON rt.room_type_no = r.room_type_no
    WHERE rb.approval_status = '3'
) AS room_usage
WHERE f_role_allowed('admin,dept,teacher,report') = 1;

-- 5. 十类业务单据的审批投影：把各业务单上的审批状态拼成统一的只读视图
--    审批状态记在业务单上，审批环节落在各域审批记录表；本视图不落表
CREATE OR REPLACE VIEW v_approval AS
SELECT sc.approval_no,
       CAST(sc.change_type AS CHAR(2)) AS biz_type,
       sc.current_step,
       sc.approval_status,
       '1' AS applicant_type,
       sc.applicant_no,
       sc.open_no,
       CAST(NULL AS SIGNED) AS enroll_no,
       sc.apply_time,
       sc.reason,
       CAST(NULL AS CHAR(20)) AS confirm_no,
       CAST(NULL AS CHAR(1)) AS confirm_result,
       CAST(NULL AS DATETIME(3)) AS confirm_time,
       'schedule_change' AS source_table,
       p.college_code
FROM schedule_change sc
JOIN teaching_class tc ON tc.open_no = sc.open_no
JOIN plan p ON p.plan_no = tc.plan_no
UNION ALL
SELECT x.approval_no,
       '3',
       x.current_step,
       x.approval_status,
       '2',
       ss.student_no,
       tc.open_no,
       x.enroll_no,
       x.apply_time,
       x.reason,
       x.confirm_no,
       x.confirm_result,
       x.confirm_time,
       'exemption_apply',
       ss.college_code
FROM exemption_apply x
JOIN enrollment e ON e.enroll_no = x.enroll_no
JOIN student_status ss ON ss.student_no = e.student_no
JOIN teaching_class tc ON tc.open_no = e.open_no
UNION ALL
SELECT d.approval_no,
       '4',
       d.current_step,
       d.approval_status,
       '2',
       ss.student_no,
       tc.open_no,
       d.enroll_no,
       d.apply_date,
       d.reason,
       CAST(NULL AS CHAR(20)),
       CAST(NULL AS CHAR(1)),
       CAST(NULL AS DATETIME(3)),
       'exam_deferral',
       ss.college_code
FROM exam_deferral d
JOIN enrollment e ON e.enroll_no = d.enroll_no
JOIN student_status ss ON ss.student_no = e.student_no
JOIN teaching_class tc ON tc.open_no = e.open_no
UNION ALL
SELECT c.approval_no,
       '5',
       c.current_step,
       c.approval_status,
       '1',
       c.applicant_no,
       tc.open_no,
       gr.enroll_no,
       c.apply_time,
       c.reason,
       CAST(NULL AS CHAR(20)),
       CAST(NULL AS CHAR(1)),
       CAST(NULL AS DATETIME(3)),
       'grade_change',
       ss.college_code
FROM grade_change c
JOIN grade_record gr ON gr.grade_record_no = c.grade_record_no
JOIN enrollment e ON e.enroll_no = gr.enroll_no
JOIN student_status ss ON ss.student_no = e.student_no
JOIN teaching_class tc ON tc.open_no = e.open_no
UNION ALL
SELECT c.approval_no,
       '6',
       c.current_step,
       c.approval_status,
       '2',
       ss.student_no,
       tc.open_no,
       gr.enroll_no,
       c.apply_time,
       c.reason,
       CAST(NULL AS CHAR(20)),
       CAST(NULL AS CHAR(1)),
       CAST(NULL AS DATETIME(3)),
       'grade_check',
       ss.college_code
FROM grade_check c
JOIN grade_record gr ON gr.grade_record_no = c.grade_record_no
JOIN enrollment e ON e.enroll_no = gr.enroll_no
JOIN student_status ss ON ss.student_no = e.student_no
JOIN teaching_class tc ON tc.open_no = e.open_no
UNION ALL
SELECT sc.approval_no,
       '7',
       sc.current_step,
       sc.approval_status,
       sc.applicant_type,
       sc.applicant_no,
       CAST(NULL AS CHAR(10)),
       CAST(NULL AS SIGNED),
       sc.apply_time,
       sc.reason,
       CAST(NULL AS CHAR(20)),
       CAST(NULL AS CHAR(1)),
       CAST(NULL AS DATETIME(3)),
       'status_change',
       ss.college_code
FROM status_change sc
JOIN student_status ss ON ss.student_no = sc.student_no
UNION ALL
SELECT rb.approval_no,
       '8',
       rb.current_step,
       rb.approval_status,
       '1',
       rb.applicant_no,
       CAST(NULL AS CHAR(10)),
       CAST(NULL AS SIGNED),
       rb.apply_time,
       rb.reason,
       CAST(NULL AS CHAR(20)),
       CAST(NULL AS CHAR(1)),
       CAST(NULL AS DATETIME(3)),
       'room_booking',
       t.college_code
FROM room_booking rb
LEFT JOIN teacher t ON t.teacher_no = rb.applicant_no
UNION ALL
SELECT c.approval_no,
       '9',
       c.current_step,
       c.approval_status,
       '2',
       tp.student_no,
       CAST(NULL AS CHAR(10)),
       CAST(NULL AS SIGNED),
       c.apply_time,
       c.reason,
       CAST(NULL AS CHAR(20)),
       CAST(NULL AS CHAR(1)),
       CAST(NULL AS DATETIME(3)),
       'thesis_change',
       ss.college_code
FROM thesis_change c
JOIN thesis_project tp ON tp.project_no = c.project_no
JOIN student_status ss ON ss.student_no = tp.student_no
UNION ALL
SELECT tp.approval_no,
       '9',
       tp.current_step,
       tp.approval_status,
       '1',
       tp.tutor_no,
       CAST(NULL AS CHAR(10)),
       CAST(NULL AS SIGNED),
       tp.apply_time,
       CAST(NULL AS CHAR) AS reason,
       CAST(NULL AS CHAR(20)),
       CAST(NULL AS CHAR(1)),
       CAST(NULL AS DATETIME(3)),
       'thesis_topic',
       t.college_code
FROM thesis_topic tp
LEFT JOIN teacher t ON t.teacher_no = tp.tutor_no
WHERE tp.approval_no IS NOT NULL
UNION ALL
SELECT tm.approval_no,
       '9',
       tm.current_step,
       tm.approval_status,
       '2',
       tp.student_no,
       CAST(NULL AS CHAR(10)),
       CAST(NULL AS SIGNED),
       tm.submit_time,
       CAST(NULL AS CHAR) AS reason,
       CAST(NULL AS CHAR(20)),
       CAST(NULL AS CHAR(1)),
       CAST(NULL AS DATETIME(3)),
       'thesis_material',
       ss.college_code
FROM thesis_material tm
JOIN thesis_project tp ON tp.project_no = tm.task_no
JOIN student_status ss ON ss.student_no = tp.student_no
WHERE tm.approval_no IS NOT NULL
UNION ALL
SELECT r.approval_no,
       '10',
       r.current_step,
       r.approval_status,
       '1',
       r.applicant_no,
       r.open_no,
       r.enroll_no,
       r.apply_time,
       r.reason,
       CAST(NULL AS CHAR(20)),
       CAST(NULL AS CHAR(1)),
       CAST(NULL AS DATETIME(3)),
       'grade_review',
       p.college_code
FROM grade_review r
JOIN teaching_class tc ON tc.open_no = r.open_no
JOIN plan p ON p.plan_no = tc.plan_no;

-- 6. 待办审批列表：按岗位与环节过滤
CREATE OR REPLACE VIEW v_pending_approval AS
SELECT a.approval_no,
       a.biz_type,
       a.current_step,
       a.approval_status AS status,
       a.applicant_type,
       a.applicant_no,
       a.open_no,
       a.enroll_no,
       a.apply_time,
       a.reason
FROM v_approval a
WHERE a.approval_status IN ('1', '2')
  AND f_approval_visible(a.open_no,a.enroll_no,a.current_step,a.applicant_type,a.applicant_no,a.college_code) = 1;

-- 6. 班级课表：由教学班的上课安排关联出周次 × 星期 × 节次网格
CREATE OR REPLACE VIEW v_class_schedule AS
SELECT tc.term_code,
       cg.class_no,
       k.name                                          AS class_name,
       s.weekday,
       s.start_period,
       s.end_period,
       s.start_week,
       s.end_week,
       s.week_parity,
       tc.open_no,
       tc.course_no,
       co.name                                         AS course_name,
       t.name                                          AS teacher_names,
       r.name                                          AS room_names
FROM class_session s
JOIN teaching_class tc ON tc.open_no = s.open_no
JOIN class_group cg ON cg.open_no = s.open_no
JOIN course co ON co.course_no = tc.course_no
JOIN class k ON k.class_no = cg.class_no
LEFT JOIN teacher t ON t.teacher_no = s.teacher_no
LEFT JOIN room r ON r.building_code = s.building_code AND r.room_no = s.room_no
WHERE s.status = '1'
  AND f_class_visible(cg.class_no, tc.open_no) = 1;

-- ---------------------------------------------------------------------
-- 以下 4 个视图按业务清单补充：业务清单要求学生／教师课表、考表与成绩分布
-- ---------------------------------------------------------------------

-- 7. 学生某学期课表
CREATE OR REPLACE VIEW v_student_schedule AS
SELECT e.student_no,
       e.term_code,
       e.open_no,
       co.course_no,
       co.name                                         AS course_name,
       co.credits,
       s.weekday,
       s.start_period,
       s.end_period,
       s.start_week,
       s.end_week,
       s.week_parity,
       CONCAT(s.building_code, '-', s.room_no)         AS room_id,
       CASE WHEN s.session_no IS NULL THEN (
                SELECT GROUP_CONCAT(t.name ORDER BY t.name)
                  FROM teaching_assignment ta JOIN teacher t ON t.teacher_no = ta.teacher_no
                 WHERE ta.open_no = e.open_no)
            ELSE (SELECT t.name FROM teacher t WHERE t.teacher_no = s.teacher_no) END AS teacher_names
FROM enrollment e
JOIN teaching_class tc ON tc.open_no = e.open_no
JOIN course co ON co.course_no = tc.course_no
LEFT JOIN class_session s ON s.open_no = e.open_no AND s.status = '1'
WHERE e.status = '1'
  AND f_scope_self('student', e.student_no) = 1;

-- 8. 教师某学期课表
CREATE OR REPLACE VIEW v_teacher_schedule AS
SELECT ta.teacher_no,
       tc.term_code,
       tc.open_no,
       co.course_no,
       co.name                                         AS course_name,
       s.weekday,
       s.start_period,
       s.end_period,
       s.start_week,
       s.end_week,
       s.week_parity,
       CONCAT(s.building_code, '-', s.room_no)         AS room_id,
       (SELECT GROUP_CONCAT(k.name ORDER BY k.name)
          FROM class_group cg JOIN class k ON k.class_no = cg.class_no
         WHERE cg.open_no = tc.open_no)               AS class_names
FROM teaching_assignment ta
JOIN teaching_class tc ON tc.open_no = ta.open_no
JOIN course co ON co.course_no = tc.course_no
LEFT JOIN class_session s
       ON s.open_no = tc.open_no AND s.status = '1' AND s.teacher_no = ta.teacher_no
WHERE f_scope_self('teacher', ta.teacher_no) = 1
  AND (s.session_no IS NOT NULL
       OR NOT EXISTS (SELECT 1 FROM class_session s2
                       WHERE s2.open_no = tc.open_no AND s2.status = '1'));

-- 常规考试取有效修读。补考仅收本次修读存在已发布不及格成绩且尚未达标的学生。
-- 缓考由原修读的获准申请定位，已分配的申请不得再次使用。
CREATE OR REPLACE VIEW v_exam_candidates AS
SELECT ec.exam_no,ec.open_no,e.enroll_no,e.student_no,d.deferral_no
FROM exam_class ec JOIN exam_schedule x USING(exam_no)
JOIN enrollment e ON e.open_no=ec.open_no AND e.status='1'
JOIN teaching_class tc ON tc.open_no=e.open_no
LEFT JOIN (
    SELECT df.enroll_no,df.deferral_no FROM exam_deferral df
    WHERE df.approval_status='3'
      AND NOT EXISTS (SELECT 1 FROM exam_assignment ea WHERE ea.deferral_no=df.deferral_no)
) d ON x.type='3' AND d.enroll_no=e.enroll_no
WHERE (x.type='1' AND e.term_code=x.term_code)
   OR (x.type='2' AND EXISTS (
        SELECT 1 FROM grade_record g JOIN grading_scheme gs ON gs.open_no=e.open_no
        WHERE g.enroll_no=e.enroll_no AND g.grade_mark='1' AND g.pub_time<=NOW(3)
          AND g.total_score<gs.pass_threshold)
       AND NOT EXISTS (SELECT 1 FROM v_passed_course p
                       WHERE p.student_no=e.student_no AND p.course_no=e.course_no)
       AND NOT EXISTS (SELECT 1 FROM exam_assignment prev JOIN exam_schedule old USING(exam_no)
                       WHERE prev.enroll_no=e.enroll_no AND old.type='2' AND old.status='2'))
   OR (x.type='3' AND d.deferral_no IS NOT NULL);

CREATE OR REPLACE VIEW v_current_assignment AS
SELECT ea.exam_no,ea.room_seq_no,ea.enroll_no,e.student_no,e.open_no,ea.deferral_no
FROM exam_assignment ea JOIN enrollment e USING(enroll_no)
JOIN exam_schedule x ON x.exam_no=ea.exam_no AND x.status='2'
WHERE NOT EXISTS (
    SELECT 1 FROM exam_deferral d
    WHERE d.enroll_no=ea.enroll_no AND d.exam_no=ea.exam_no AND d.approval_status='3'
);

CREATE OR REPLACE VIEW v_exam_roster AS
SELECT DISTINCT x.exam_no,x.name AS exam_name,x.type,x.term_code,x.exam_date,x.start_period,
       x.end_period,x.status,ca.open_no,tc.course_no,co.name AS course_name,
       er.room_seq_no,er.building_code,er.room_no,er.capacity_snapshot,er.assigned_count,
       (SELECT GROUP_CONCAT(t.name ORDER BY t.teacher_no)
        FROM exam_invigilator ei JOIN teacher t USING(teacher_no)
        WHERE ei.exam_no=x.exam_no AND ei.room_seq_no=er.room_seq_no) AS invigilators
FROM exam_schedule x JOIN exam_room er USING(exam_no)
JOIN v_current_assignment ca ON ca.exam_no=x.exam_no AND ca.room_seq_no=er.room_seq_no
JOIN teaching_class tc ON tc.open_no=ca.open_no JOIN course co USING(course_no)
WHERE f_exam_visible(ca.open_no)=1
  AND (f_role_allowed('student')=0 OR f_scope_self('student',ca.student_no)=1);

CREATE OR REPLACE VIEW v_exam_students AS
SELECT v.exam_no,v.term_code,v.course_no,v.open_no,v.exam_date,v.start_period,v.end_period,
       v.room_seq_no,v.building_code,v.room_no,c.student_no,s.name AS student_name
FROM v_exam_roster v JOIN v_current_assignment c USING(exam_no,room_seq_no,open_no)
JOIN student s ON s.student_no=c.student_no
WHERE f_role_allowed('teacher,dept,admin')=1;

CREATE OR REPLACE VIEW v_invigilation AS
SELECT i.teacher_no,i.invigilator_role,x.exam_no,x.term_code,x.exam_date,x.start_period,x.end_period,
       r.room_seq_no,r.building_code,r.room_no
FROM exam_invigilator i JOIN exam_schedule x USING(exam_no) JOIN exam_room r USING(exam_no,room_seq_no)
WHERE x.status='2' AND f_scope_self('teacher',i.teacher_no)=1;

-- 10. 单个教学班的成绩分布：按分数段统计
CREATE OR REPLACE VIEW v_grade_distribution AS
SELECT g.open_no,
       tc.term_code,
       tc.course_no,
       b.band_name,
       b.band_no,
       COUNT(gr.grade_record_no)                       AS student_count
FROM (SELECT DISTINCT open_no FROM teaching_class) g
JOIN teaching_class tc ON tc.open_no = g.open_no
JOIN grading_scheme gs ON gs.open_no = g.open_no
JOIN gpa_rule_band b ON b.gpa_rule_no = gs.gpa_rule_no AND b.gpa_ver_no = gs.gpa_ver_no
LEFT JOIN enrollment e ON e.open_no = g.open_no AND e.status = '1'
LEFT JOIN v_ranked_grade gr
       ON gr.enroll_no=e.enroll_no AND gr.enrollment_rank=1
      AND gr.total_score >= b.lower_bound
      AND (gr.total_score < b.upper_bound OR (b.upper_included = 1 AND gr.total_score <= b.upper_bound))
WHERE f_open_visible(g.open_no) = 1
GROUP BY g.open_no, tc.term_code, tc.course_no, b.band_name, b.band_no;

-- 评教结果按实际教师与逐题答案聚合，按题执行最小样本限制。
CREATE OR REPLACE VIEW v_review_indicators AS
SELECT r.batch_no,b.term_code,e.open_no,tc.course_no,r.teacher_no,i.item_code,i.item_title,
       i.weight,COUNT(DISTINCT r.enroll_no) AS sample_count,AVG(a.num_score) AS mean_score
FROM review_result r
JOIN review_batch b ON b.batch_no=r.batch_no
JOIN enrollment e ON e.enroll_no=r.enroll_no
JOIN teaching_class tc ON tc.open_no=e.open_no AND tc.term_code=b.term_code
JOIN JSON_TABLE(r.answers,'$[*]' COLUMNS(
        item_code VARCHAR(64) PATH '$.item_code',
        num_score DECIMAL(5,1) PATH '$.num_score')) a
JOIN review_item i ON i.item_code=a.item_code AND i.batch_no=r.batch_no
WHERE b.type='1' AND b.status='4' AND b.pub_time IS NOT NULL AND b.pub_time<=NOW(3)
  AND a.num_score IS NOT NULL AND f_role_allowed('teacher,dept,admin,report')=1
  AND f_open_visible(e.open_no)=1
  AND (f_role_allowed('teacher')=0 OR f_scope_self('teacher',r.teacher_no)=1)
GROUP BY r.batch_no,b.term_code,e.open_no,tc.course_no,r.teacher_no,i.item_code,i.item_title,i.weight
HAVING COUNT(DISTINCT r.enroll_no)>=MAX(b.min_sample);

CREATE OR REPLACE VIEW v_review_course AS
SELECT term_code,teacher_no,course_no,
       ROUND(SUM(mean_score*sample_count*weight)/NULLIF(SUM(sample_count*weight),0),2) AS score
FROM v_review_indicators
GROUP BY term_code,teacher_no,course_no;
