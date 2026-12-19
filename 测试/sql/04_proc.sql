-- =====================================================================
-- 受控写入口：需要并发判定或跨表一致的写入收敛为存储过程（设计说明书 6.1.6）
-- 过程本身不开事务也不提交，事务边界由调用方按一次业务操作划定（6.4）
-- 加锁顺序统一：先锁业务根（教学班、考试、成绩记录、单据），再锁资源行
-- =====================================================================
SET NAMES utf8mb4;
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION';

DROP PROCEDURE IF EXISTS sp_require_transaction;
DROP PROCEDURE IF EXISTS sp_audit;
DROP PROCEDURE IF EXISTS sp_precheck_slot;
DROP PROCEDURE IF EXISTS sp_check_slot_conflict;
DROP PROCEDURE IF EXISTS sp_occupy;
DROP PROCEDURE IF EXISTS sp_install_session;
DROP PROCEDURE IF EXISTS sp_apply_session_change;
DROP PROCEDURE IF EXISTS sp_apply_booking;
DROP PROCEDURE IF EXISTS sp_book_approved;
DROP FUNCTION IF EXISTS f_week_count;
DROP PROCEDURE IF EXISTS sp_apply_schedule;
DROP PROCEDURE IF EXISTS sp_schedule_class;
DROP PROCEDURE IF EXISTS sp_reschedule;
DROP PROCEDURE IF EXISTS sp_exam_arrange;
DROP PROCEDURE IF EXISTS sp_publish_exam;
DROP PROCEDURE IF EXISTS sp_submit_review;
DROP PROCEDURE IF EXISTS sp_submit_exam_score;
DROP PROCEDURE IF EXISTS sp_enroll;
DROP PROCEDURE IF EXISTS sp_withdraw;
DROP PROCEDURE IF EXISTS sp_submit_grades;
DROP PROCEDURE IF EXISTS sp_publish_grades;
DROP PROCEDURE IF EXISTS sp_apply_change;
DROP PROCEDURE IF EXISTS sp_approve;
DROP PROCEDURE IF EXISTS sp_grad_audit;
DROP PROCEDURE IF EXISTS sp_reconcile_count;

DROP FUNCTION IF EXISTS f_week_overlap;
DROP FUNCTION IF EXISTS f_weighted_score;
DROP PROCEDURE IF EXISTS sp_validate_period;
DROP PROCEDURE IF EXISTS sp_check_classroom;
DROP PROCEDURE IF EXISTS sp_effect_status;
DROP PROCEDURE IF EXISTS sp_confirm_topic;
DROP PROCEDURE IF EXISTS sp_apply_item_change;

DELIMITER $$

-- 保存点仅在活动事务内有效，先确认调用方已开启事务，再进入跨表写入。
CREATE PROCEDURE sp_require_transaction()
BEGIN
    DECLARE EXIT HANDLER FOR 1305
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='请先开启业务事务，失败时回滚整笔操作';
    SAVEPOINT edu_transaction_check;
    RELEASE SAVEPOINT edu_transaction_check;
END$$

-- 先求交集。相交区间只有一周时，周型还必须包含该周。
CREATE FUNCTION f_week_overlap(
    a_start INT, a_end INT, a_parity CHAR(1), b_start INT, b_end INT, b_parity CHAR(1)
) RETURNS TINYINT DETERMINISTIC NO SQL
BEGIN
    DECLARE lo INT DEFAULT GREATEST(a_start, b_start);
    DECLARE hi INT DEFAULT LEAST(a_end, b_end);
    DECLARE parity CHAR(1) DEFAULT IF(a_parity='0', b_parity, a_parity);
    IF a_parity <> '0' AND b_parity <> '0' AND a_parity <> b_parity THEN
        RETURN 0;
    END IF;
    RETURN lo < hi OR (lo = hi AND (parity='0' OR parity=IF(MOD(lo,2)=1,'1','2')));
END$$

CREATE FUNCTION f_week_count(first_week INT,last_week INT,parity CHAR(1))
RETURNS INT DETERMINISTIC NO SQL
BEGIN
    IF last_week<first_week THEN RETURN 0; END IF;
    IF parity='0' THEN RETURN last_week-first_week+1; END IF;
    RETURN FLOOR((last_week+MOD(parity,2))/2)-FLOOR((first_week-1+MOD(parity,2))/2);
END$$

CREATE PROCEDURE sp_validate_period(
    IN p_term VARCHAR(12), IN p_day INT, IN p_start INT, IN p_end INT,
    IN p_first INT, IN p_last INT, IN p_parity CHAR(1)
)
BEGIN
    IF p_day IS NULL OR p_day NOT BETWEEN 1 AND 7 OR p_parity IS NULL
       OR p_parity NOT IN ('0','1','2') OR p_first IS NULL OR p_last IS NULL
       OR p_first < 1 OR p_last > 26 OR NOT f_week_overlap(p_first,p_last,p_parity,p_first,p_last,p_parity)
       OR NOT EXISTS (SELECT 1 FROM term WHERE term_code=p_term AND p_last<=weeks
                      AND DATE_ADD(start_date, INTERVAL ((p_last-1)*7+p_day-1) DAY)<=end_date)
       OR p_start IS NULL OR p_end IS NULL OR p_start<1 OR p_end>14 OR p_start>p_end
       OR (SELECT COUNT(*) FROM timeslot WHERE term_code=p_term
           AND period_no BETWEEN p_start AND p_end) <> p_end-p_start+1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_PERIOD: 时段超出校历、周型或节次定义';
    END IF;
END$$

-- 排课、调课按同一标准复核容量和设备。计划开放的名额必须有座位。
CREATE PROCEDURE sp_check_classroom(
    IN p_open CHAR(10), IN p_building CHAR(8), IN p_room CHAR(10)
)
BEGIN
    DECLARE seats INT;
    DECLARE required_seats INT;
    DECLARE mode_code CHAR(1);
    DECLARE room_kind VARCHAR(100);
    SELECT r.capacity, rt.name INTO seats,room_kind
      FROM room r JOIN room_type rt USING(room_type_no)
      JOIN building b USING(building_code)
     WHERE r.building_code=p_building AND r.room_no=p_room
       AND b.status='1' AND r.status='1' AND rt.schedulable_flag=1 FOR UPDATE OF r;
    IF seats IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SCHEDULE: 教室不可用或该类型不允许排课';
    END IF;
    SELECT GREATEST(capacity,COALESCE(scheduled_count,0)), teach_mode INTO required_seats,mode_code
      FROM teaching_class WHERE open_no=p_open FOR SHARE;
    IF seats<required_seats THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SCHEDULE: 教室容量不足，无法覆盖开放名额与排课人数';
    END IF;
    IF mode_code='2' AND room_kind<>'多媒体教室' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SCHEDULE: 本班需要多媒体教室';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- 0. sp_audit 写一条操作日志：受控写入口在提交前调用，记谁在何时对什么对象做了什么（4.5）
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_audit(
    IN p_obj_type VARCHAR(20),
    IN p_obj_id   VARCHAR(40),
    IN p_event    VARCHAR(20),
    IN p_operator VARCHAR(20),
    IN p_ip       VARCHAR(45)
)
BEGIN
    INSERT INTO audit_log (log_no, obj_type, obj_id, operator_no, event, oper_time, source_ip)
    VALUES (LEFT(REPLACE(UUID(), '-', ''), 30), p_obj_type, p_obj_id,
            IFNULL(NULLIF(p_operator, ''), 'SYSTEM'), p_event, NOW(3), p_ip);
END$$

-- ---------------------------------------------------------------------
-- 1. sp_check_slot_conflict 冲突判定：直接查上课安排、已发布考试与获批借用，
--    只检查调用方给出的资源；冲突时以调用方前缀报错（4.2）
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_check_slot_conflict(
    IN p_prefix          VARCHAR(20),
    IN p_term            VARCHAR(12),
    IN p_weekday         INT,
    IN p_start_period    INT,
    IN p_end_period      INT,
    IN p_start_week      INT,
    IN p_end_week        INT,
    IN p_week_parity     CHAR(1),
    IN p_building        CHAR(8),
    IN p_room            CHAR(10),
    IN p_teacher         CHAR(20),
    IN p_class_no        VARCHAR(30),
    IN p_student         CHAR(20),
    IN p_ignore_session  INT,
    IN p_ignore_booking  CHAR(30)
)
BEGIN
    DECLARE v_conflict INT DEFAULT 0;
    DECLARE v_msg VARCHAR(128);

    IF p_building IS NOT NULL AND p_room IS NOT NULL THEN
        SELECT COUNT(*) INTO v_conflict
        FROM class_session s JOIN teaching_class tc ON tc.open_no = s.open_no
        WHERE s.status = '1' AND tc.term_code = p_term
          AND s.building_code = p_building AND s.room_no = p_room
          AND s.weekday = p_weekday
          AND s.start_period <= p_end_period AND s.end_period >= p_start_period
          AND f_week_overlap(s.start_week,s.end_week,s.week_parity,
                             p_start_week,p_end_week,p_week_parity)
          AND (p_ignore_session IS NULL OR s.session_no <> p_ignore_session)
        FOR SHARE OF s;
        IF v_conflict = 0 THEN
            SELECT COUNT(*) INTO v_conflict
            FROM exam_schedule x JOIN exam_room er ON er.exam_no = x.exam_no
            JOIN term t ON t.term_code = x.term_code
            WHERE x.status = '2' AND x.term_code = p_term
              AND er.building_code = p_building AND er.room_no = p_room
              AND WEEKDAY(x.exam_date) + 1 = p_weekday
              AND x.start_period <= p_end_period AND x.end_period >= p_start_period
              AND f_week_overlap(p_start_week,p_end_week,p_week_parity,
                                 1 + FLOOR(DATEDIFF(x.exam_date,t.start_date) / 7),
                                 1 + FLOOR(DATEDIFF(x.exam_date,t.start_date) / 7),'0')
            FOR SHARE OF er;
        END IF;
        IF v_conflict = 0 THEN
            SELECT COUNT(*) INTO v_conflict
            FROM room_booking rb
            WHERE rb.approval_status = '3' AND rb.term_code = p_term
              AND rb.building_code = p_building AND rb.room_no = p_room
              AND rb.weekday = p_weekday
              AND rb.start_period <= p_end_period AND rb.end_period >= p_start_period
              AND f_week_overlap(rb.start_week,rb.end_week,rb.week_parity,
                                 p_start_week,p_end_week,p_week_parity)
              AND (p_ignore_booking IS NULL OR rb.approval_no <> p_ignore_booking)
            FOR SHARE OF rb;
        END IF;
        IF v_conflict > 0 THEN
            SET v_msg = CONCAT(p_prefix, ': 时间冲突，教室在该时段已被占用');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
        END IF;
    END IF;

    IF p_teacher IS NOT NULL THEN
        SELECT COUNT(*) INTO v_conflict
        FROM class_session s JOIN teaching_class tc ON tc.open_no = s.open_no
        WHERE s.status = '1' AND tc.term_code = p_term
          AND s.teacher_no = p_teacher
          AND s.weekday = p_weekday
          AND s.start_period <= p_end_period AND s.end_period >= p_start_period
          AND f_week_overlap(s.start_week,s.end_week,s.week_parity,
                             p_start_week,p_end_week,p_week_parity)
          AND (p_ignore_session IS NULL OR s.session_no <> p_ignore_session)
        FOR SHARE OF s;
        IF v_conflict = 0 THEN
            SELECT COUNT(*) INTO v_conflict
            FROM exam_invigilator ei
            JOIN exam_schedule x ON x.exam_no = ei.exam_no
            JOIN term t ON t.term_code = x.term_code
            WHERE x.status = '2' AND x.term_code = p_term
              AND ei.teacher_no = p_teacher
              AND WEEKDAY(x.exam_date) + 1 = p_weekday
              AND x.start_period <= p_end_period AND x.end_period >= p_start_period
              AND f_week_overlap(p_start_week,p_end_week,p_week_parity,
                                 1 + FLOOR(DATEDIFF(x.exam_date,t.start_date) / 7),
                                 1 + FLOOR(DATEDIFF(x.exam_date,t.start_date) / 7),'0')
            FOR SHARE OF ei;
        END IF;
        IF v_conflict > 0 THEN
            SET v_msg = CONCAT(p_prefix, ': 时间冲突，教师在该时段已有安排');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
        END IF;
    END IF;

    IF p_class_no IS NOT NULL THEN
        SELECT COUNT(*) INTO v_conflict
        FROM class_session s
        JOIN teaching_class tc ON tc.open_no = s.open_no
        JOIN class_group cg ON cg.open_no = s.open_no
        WHERE s.status = '1' AND tc.term_code = p_term
          AND cg.class_no = p_class_no
          AND s.weekday = p_weekday
          AND s.start_period <= p_end_period AND s.end_period >= p_start_period
          AND f_week_overlap(s.start_week,s.end_week,s.week_parity,
                             p_start_week,p_end_week,p_week_parity)
          AND (p_ignore_session IS NULL OR s.session_no <> p_ignore_session)
        FOR SHARE OF s;
        IF v_conflict > 0 THEN
            SET v_msg = CONCAT(p_prefix, ': 时间冲突，班级在该时段已有安排');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
        END IF;
    END IF;

    IF p_student IS NOT NULL THEN
        SELECT COUNT(*) INTO v_conflict
        FROM enrollment e
        JOIN class_session s ON s.open_no = e.open_no AND s.status = '1'
        JOIN teaching_class tc ON tc.open_no = s.open_no
        WHERE e.student_no = p_student AND e.status = '1' AND e.term_code = p_term
          AND tc.term_code = p_term
          AND s.weekday = p_weekday
          AND s.start_period <= p_end_period AND s.end_period >= p_start_period
          AND f_week_overlap(s.start_week,s.end_week,s.week_parity,
                             p_start_week,p_end_week,p_week_parity)
          AND (p_ignore_session IS NULL OR s.session_no <> p_ignore_session)
        FOR SHARE OF e, s;
        IF v_conflict = 0 THEN
            SELECT COUNT(*) INTO v_conflict
            FROM exam_assignment ea
            JOIN enrollment e ON e.enroll_no = ea.enroll_no
            JOIN exam_schedule x ON x.exam_no = ea.exam_no
            JOIN term t ON t.term_code = x.term_code
            WHERE x.status = '2' AND x.term_code = p_term
              AND e.student_no = p_student AND e.status = '1'
              AND WEEKDAY(x.exam_date) + 1 = p_weekday
              AND x.start_period <= p_end_period AND x.end_period >= p_start_period
              AND f_week_overlap(p_start_week,p_end_week,p_week_parity,
                                 1 + FLOOR(DATEDIFF(x.exam_date,t.start_date) / 7),
                                 1 + FLOOR(DATEDIFF(x.exam_date,t.start_date) / 7),'0')
              AND NOT EXISTS (
                  SELECT 1 FROM exam_deferral d
                  WHERE d.enroll_no = ea.enroll_no AND d.exam_no = ea.exam_no
                    AND d.approval_status = '3')
            FOR SHARE OF ea;
        END IF;
        IF v_conflict > 0 THEN
            SET v_msg = CONCAT(p_prefix, ': 时间冲突，学生在该时段已有课程或考试');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
        END IF;
    END IF;
END$$

-- ---------------------------------------------------------------------
-- 2. sp_precheck_slot 申请阶段的预检：只回答"当前能否提交"，不写安排（4.2）
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_precheck_slot(
    IN p_resource_type CHAR(10),
    IN p_resource_id   VARCHAR(60),
    IN p_term_code     VARCHAR(12),
    IN p_weekday       TINYINT,
    IN p_start_period  TINYINT,
    IN p_end_period    TINYINT,
    IN p_start_week    TINYINT,
    IN p_end_week      TINYINT,
    IN p_week_parity   CHAR(1)
)
BEGIN
    CALL sp_validate_period(p_term_code,p_weekday,p_start_period,p_end_period,p_start_week,p_end_week,p_week_parity);
    IF p_resource_type IN ('1','4') THEN
        CALL sp_check_slot_conflict('SP_PRECHECK',p_term_code,p_weekday,p_start_period,p_end_period,
            p_start_week,p_end_week,p_week_parity,
            SUBSTRING_INDEX(p_resource_id,'-',1),
            SUBSTRING(p_resource_id FROM LOCATE('-',p_resource_id)+1),
            NULL,NULL,NULL,NULL,NULL);
    ELSEIF p_resource_type='2' THEN
        CALL sp_check_slot_conflict('SP_PRECHECK',p_term_code,p_weekday,p_start_period,p_end_period,
            p_start_week,p_end_week,p_week_parity,NULL,NULL,p_resource_id,NULL,NULL,NULL,NULL);
    ELSEIF p_resource_type='3' THEN
        CALL sp_check_slot_conflict('SP_PRECHECK',p_term_code,p_weekday,p_start_period,p_end_period,
            p_start_week,p_end_week,p_week_parity,NULL,NULL,NULL,p_resource_id,NULL,NULL,NULL);
    ELSEIF p_resource_type='5' THEN
        CALL sp_check_slot_conflict('SP_PRECHECK',p_term_code,p_weekday,p_start_period,p_end_period,
            p_start_week,p_end_week,p_week_parity,NULL,NULL,NULL,NULL,p_resource_id,NULL,NULL);
    ELSE
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_PRECHECK: 资源类型只能为 1 教室、2 教师、3 班级或 5 学生';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- 2. sp_schedule_class 排课：校验资格与教室性质，再按资源检查冲突并写入上课安排
--    冲突检查覆盖教师、学生（班级）、时间、地点四类（业务清单要求）
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_schedule_class(
    IN p_open_no       CHAR(10),
    IN p_building_code CHAR(8),
    IN p_room_no       CHAR(10),
    IN p_weekday       TINYINT,
    IN p_start_period  TINYINT,
    IN p_end_period    TINYINT,
    IN p_start_week    TINYINT,
    IN p_end_week      TINYINT,
    IN p_week_parity   CHAR(1),
    IN p_teacher_no    CHAR(20)
)
BEGIN
    CALL sp_install_session(p_open_no,p_building_code,p_room_no,p_weekday,p_start_period,p_end_period,
                            p_start_week,p_end_week,p_week_parity,p_teacher_no,'1');
END$$

CREATE PROCEDURE sp_install_session(
    IN p_open_no       CHAR(10),
    IN p_building_code CHAR(8),
    IN p_room_no       CHAR(10),
    IN p_weekday       TINYINT,
    IN p_start_period  TINYINT,
    IN p_end_period    TINYINT,
    IN p_start_week    TINYINT,
    IN p_end_week      TINYINT,
    IN p_week_parity   CHAR(1),
    IN p_teacher_no    CHAR(20),
    IN p_source CHAR(1)
)
BEGIN
    DECLARE v_term      VARCHAR(12);
    DECLARE v_course    CHAR(8);
    DECLARE v_status    CHAR(1);
    DECLARE v_people    INT DEFAULT 0;
    DECLARE v_qual      INT DEFAULT 0;
    DECLARE v_assign    INT DEFAULT 0;
    DECLARE v_done      INT DEFAULT 0;
    DECLARE v_class_no  VARCHAR(30);
    DECLARE v_student   CHAR(20);
    DECLARE v_lock_key  VARCHAR(30);
    DECLARE v_session   INT;
    DECLARE cur_student CURSOR FOR
        SELECT student_no FROM enrollment WHERE open_no=p_open_no AND status='1' ORDER BY student_no;
    DECLARE cur_class CURSOR FOR
        SELECT cg.class_no FROM class_group cg WHERE cg.open_no = p_open_no ORDER BY cg.class_no;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;

    CALL sp_require_transaction();
    -- 先锁业务根
    SELECT term_code, course_no, status,
           GREATEST(IFNULL(selected_count, 0), IFNULL(scheduled_count, 0))
      INTO v_term, v_course, v_status, v_people
      FROM teaching_class WHERE open_no = p_open_no FOR UPDATE;

    IF v_term IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_SCHEDULE: 教学班不存在';
    END IF;
    IF p_source='1' AND v_status NOT IN ('1','2') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_SCHEDULE: 只有待排课或已排课的教学班可以排课';
    END IF;

    -- 按固定顺序锁住四类资源的主数据，再在锁内判定冲突
    CALL sp_check_classroom(p_open_no,p_building_code,p_room_no);
    SELECT teacher_no INTO v_lock_key FROM teacher WHERE teacher_no=p_teacher_no FOR UPDATE;
    SET v_done = 0;

    OPEN cur_class;
    lock_class: LOOP
        FETCH cur_class INTO v_class_no;
        IF v_done = 1 THEN LEAVE lock_class; END IF;
        SELECT class_no INTO v_lock_key FROM class WHERE class_no=v_class_no FOR UPDATE;
        SET v_done = 0;
    END LOOP;
    CLOSE cur_class;
    SET v_done = 0;

    OPEN cur_student;
    lock_student: LOOP
        FETCH cur_student INTO v_student;
        IF v_done = 1 THEN LEAVE lock_student; END IF;
        SELECT student_no INTO v_lock_key FROM student WHERE student_no=v_student FOR UPDATE;
        SET v_done = 0;
    END LOOP;
    CLOSE cur_student;
    SET v_done = 0;

    -- 授课资格（C25）与排课时段
    CALL sp_validate_period(v_term,p_weekday,p_start_period,p_end_period,p_start_week,p_end_week,p_week_parity);
    SELECT COUNT(*) INTO v_qual
      FROM teaching_qualification q JOIN teacher t USING(teacher_no) JOIN term tr ON tr.term_code=v_term
     WHERE q.teacher_no=p_teacher_no AND q.course_no=v_course AND t.employ_status='1'
       AND q.valid_from<=DATE_ADD(tr.start_date,INTERVAL (
           (p_start_week-1 + IF(p_week_parity<>'0' AND MOD(p_start_week,2)<>MOD(p_week_parity,2),1,0))*7
           + p_weekday-1) DAY) FOR SHARE;
    IF v_qual = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_SCHEDULE: 该教师不具备本课程的授课资格';
    END IF;

    SELECT COUNT(*) INTO v_assign FROM teaching_assignment
     WHERE open_no = p_open_no AND teacher_no = p_teacher_no FOR SHARE;
    IF v_assign = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_SCHEDULE: 该教师未承担本教学班';
    END IF;

    -- 教室、教师、班级、学生四类资源逐一判定，任一冲突即整条命令失败
    CALL sp_check_slot_conflict('SP_SCHEDULE',v_term,p_weekday,p_start_period,p_end_period,
        p_start_week,p_end_week,p_week_parity,p_building_code,p_room_no,NULL,NULL,NULL,NULL,NULL);
    CALL sp_check_slot_conflict('SP_SCHEDULE',v_term,p_weekday,p_start_period,p_end_period,
        p_start_week,p_end_week,p_week_parity,NULL,NULL,p_teacher_no,NULL,NULL,NULL,NULL);

    SET v_done = 0;
    OPEN cur_class;
    check_class: LOOP
        FETCH cur_class INTO v_class_no;
        IF v_done = 1 THEN LEAVE check_class; END IF;
        CALL sp_check_slot_conflict('SP_SCHEDULE',v_term,p_weekday,p_start_period,p_end_period,
            p_start_week,p_end_week,p_week_parity,NULL,NULL,NULL,v_class_no,NULL,NULL,NULL);
    END LOOP;
    CLOSE cur_class;

    SET v_done = 0;
    OPEN cur_student;
    check_student: LOOP
        FETCH cur_student INTO v_student;
        IF v_done = 1 THEN LEAVE check_student; END IF;
        CALL sp_check_slot_conflict('SP_SCHEDULE',v_term,p_weekday,p_start_period,p_end_period,
            p_start_week,p_end_week,p_week_parity,NULL,NULL,NULL,NULL,v_student,NULL,NULL);
    END LOOP;
    CLOSE cur_student;

    INSERT INTO class_session(open_no,teacher_no,building_code,room_no,weekday,start_period,
                              end_period,start_week,end_week,week_parity,status)
    VALUES(p_open_no,p_teacher_no,p_building_code,p_room_no,p_weekday,p_start_period,
           p_end_period,p_start_week,p_end_week,p_week_parity,'1');
    SET v_session = LAST_INSERT_ID();

    UPDATE teaching_class
       SET status = IF(p_source='1','2',v_status), scheduled_count = v_people
     WHERE open_no = p_open_no;
    CALL sp_audit('class_session',CAST(v_session AS CHAR),IF(p_source='1','排课','调课'),@app_login_no,NULL);
END$$

-- ---------------------------------------------------------------------
-- 指定原安排及实际周次。未经审批只写请求，不修改上课安排。
CREATE PROCEDURE sp_apply_session_change(
    IN p_session INT, IN p_from INT, IN p_through INT, IN p_applicant CHAR(20), IN p_reason TEXT,
    IN p_building CHAR(8), IN p_room CHAR(10), IN p_teacher CHAR(20),
    IN p_day INT, IN p_sp INT, IN p_ep INT, IN p_sw INT, IN p_ew INT, IN p_parity CHAR(1),
    OUT p_change CHAR(30), OUT p_approval CHAR(30)
)
BEGIN
    DECLARE v_open CHAR(10);
    DECLARE v_term VARCHAR(12);
    DECLARE v_sw INT;
    DECLARE v_ew INT;
    DECLARE v_parity CHAR(1);
    DECLARE v_periods INT;
    DECLARE v_done INT DEFAULT 0;
    DECLARE v_class_no VARCHAR(30);
    DECLARE v_student CHAR(20);
    DECLARE cur_class CURSOR FOR
        SELECT cg.class_no FROM class_group cg WHERE cg.open_no = v_open ORDER BY cg.class_no;
    DECLARE cur_student CURSOR FOR
        SELECT student_no FROM enrollment WHERE open_no = v_open AND status = '1' ORDER BY student_no;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;

    CALL sp_require_transaction();
    SELECT s.open_no,tc.term_code,s.start_week,s.end_week,s.week_parity,s.end_period-s.start_period
      INTO v_open,v_term,v_sw,v_ew,v_parity,v_periods
      FROM class_session s JOIN teaching_class tc USING(open_no)
     WHERE s.session_no=p_session AND s.status='1' AND s.teacher_no=p_applicant
       AND tc.status IN ('2','3') FOR SHARE;
    IF v_open IS NULL OR (@app_role='teacher' AND NOT (@app_login_no <=> p_applicant))
       OR p_from IS NULL OR p_through IS NULL OR p_from<v_sw OR p_through>v_ew
       OR NOT f_week_overlap(p_from,p_through,v_parity,p_from,p_through,v_parity) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SHIFT: 原课次、申请人或周次范围无效';
    END IF;
    CALL sp_validate_period(v_term,p_day,p_sp,p_ep,p_sw,p_ew,p_parity);
    IF p_ep-p_sp<>v_periods OR f_week_count(p_from,p_through,v_parity)<>f_week_count(p_sw,p_ew,p_parity) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SHIFT: 调课前后课次与节数须相同';
    END IF;
    CALL sp_check_classroom(v_open,p_building,p_room);
    IF NOT EXISTS (
        SELECT 1 FROM teaching_assignment ta JOIN teaching_class tc USING(open_no)
        JOIN teacher t ON t.teacher_no=ta.teacher_no AND t.employ_status='1'
        JOIN teaching_qualification q ON q.teacher_no=ta.teacher_no AND q.course_no=tc.course_no
        JOIN term tr ON tr.term_code=tc.term_code
        WHERE ta.open_no=v_open AND ta.teacher_no=p_teacher
          AND q.valid_from<=DATE_ADD(tr.start_date,INTERVAL (
              (p_sw-1 + IF(p_parity<>'0' AND MOD(p_sw,2)<>MOD(p_parity,2),1,0))*7+p_day-1) DAY)
        FOR SHARE
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SHIFT: 目标教师未承担本班或不具备授课资格';
    END IF;
    CALL sp_check_slot_conflict('SP_SHIFT',v_term,p_day,p_sp,p_ep,p_sw,p_ew,p_parity,
        p_building,p_room,NULL,NULL,NULL,p_session,NULL);
    CALL sp_check_slot_conflict('SP_SHIFT',v_term,p_day,p_sp,p_ep,p_sw,p_ew,p_parity,
        NULL,NULL,p_teacher,NULL,NULL,p_session,NULL);
    SET v_done = 0;
    OPEN cur_class;
    check_class: LOOP
        FETCH cur_class INTO v_class_no;
        IF v_done = 1 THEN LEAVE check_class; END IF;
        CALL sp_check_slot_conflict('SP_SHIFT',v_term,p_day,p_sp,p_ep,p_sw,p_ew,p_parity,
            NULL,NULL,NULL,v_class_no,NULL,p_session,NULL);
    END LOOP;
    CLOSE cur_class;
    SET v_done = 0;
    OPEN cur_student;
    check_student: LOOP
        FETCH cur_student INTO v_student;
        IF v_done = 1 THEN LEAVE check_student; END IF;
        CALL sp_check_slot_conflict('SP_SHIFT',v_term,p_day,p_sp,p_ep,p_sw,p_ew,p_parity,
            NULL,NULL,NULL,NULL,v_student,p_session,NULL);
    END LOOP;
    CLOSE cur_student;
    SET p_approval=CONCAT('AP',HEX(RANDOM_BYTES(14)));
    SET p_change=CONCAT('SC',HEX(RANDOM_BYTES(14)));
    INSERT INTO schedule_change(change_no,open_no,change_type,applicant_no,apply_time,reason,approval_no,
        session_no,from_week,through_week,target_teacher_no,target_building_code,target_room_no,
        target_weekday,target_start_period,target_end_period,target_start_week,target_end_week,target_week_parity,
        current_step,approval_status)
    VALUES(p_change,v_open,'1',p_applicant,NOW(3),p_reason,p_approval,p_session,p_from,p_through,p_teacher,
           p_building,p_room,p_day,p_sp,p_ep,p_sw,p_ew,p_parity,'1','1');
    CALL sp_audit('schedule_change',p_change,'调课申请',p_applicant,NULL);
END$$

-- 保留已有的整班停课和唯一课次整体平移调用。多个原安排须明确选择。
CREATE PROCEDURE sp_apply_schedule(
    IN p_open_no CHAR(10), IN p_change_type CHAR(1), IN p_applicant CHAR(20), IN p_reason TEXT,
    IN p_building CHAR(8), IN p_room CHAR(10), IN p_weekday TINYINT,
    IN p_start_period TINYINT, IN p_end_period TINYINT, IN p_start_week TINYINT,
    IN p_end_week TINYINT, IN p_week_parity CHAR(1), OUT p_change_no CHAR(30), OUT p_approval_no CHAR(30)
)
BEGIN
    DECLARE v_session INT;
    DECLARE v_rows INT;
    DECLARE v_from INT;
    DECLARE v_through INT;
    IF p_change_type='1' THEN
        SELECT COUNT(*),MIN(session_no),MIN(start_week),MAX(end_week)
          INTO v_rows,v_session,v_from,v_through FROM class_session
         WHERE open_no=p_open_no AND status='1' FOR SHARE;
        IF v_rows<>1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SHIFT: 原课次不唯一，需指定调整对象';
        END IF;
        CALL sp_apply_session_change(v_session,v_from,v_through,p_applicant,p_reason,p_building,p_room,
            p_applicant,p_weekday,p_start_period,p_end_period,p_start_week,p_end_week,p_week_parity,
            p_change_no,p_approval_no);
    ELSEIF p_change_type='2' AND EXISTS (
        SELECT 1 FROM teaching_assignment ta JOIN teaching_class tc USING(open_no)
         WHERE ta.open_no=p_open_no AND ta.teacher_no=p_applicant AND tc.status IN ('2','3') FOR SHARE
    ) AND (COALESCE(@app_role,'')<>'teacher' OR @app_login_no=p_applicant) THEN
        SET p_approval_no=CONCAT('AP',HEX(RANDOM_BYTES(14)));
        SET p_change_no=CONCAT('SC',HEX(RANDOM_BYTES(14)));
        INSERT INTO schedule_change(change_no,open_no,change_type,applicant_no,apply_time,reason,approval_no,
                                    current_step,approval_status)
        VALUES(p_change_no,p_open_no,'2',p_applicant,NOW(3),p_reason,p_approval_no,'1','1');
        CALL sp_audit('schedule_change',p_change_no,'停课申请',p_applicant,NULL);
    ELSE
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SHIFT: 申请类型、教学班或任课关系无效';
    END IF;
END$$

-- 原安排保留。将原区间拆成左段、目标段、右段，跳过没有实际课次的单双周区间。
CREATE PROCEDURE sp_reschedule(IN p_approval_no CHAR(30))
BEGIN
    DECLARE v_open CHAR(10);
    DECLARE v_term VARCHAR(12);
    DECLARE v_change CHAR(30);
    DECLARE v_kind CHAR(1);
    DECLARE v_session INT;
    DECLARE v_from INT;
    DECLARE v_through INT;
    DECLARE v_teacher CHAR(20);
    DECLARE v_building CHAR(8);
    DECLARE v_room CHAR(10);
    DECLARE v_day INT;
    DECLARE v_sp INT;
    DECLARE v_ep INT;
    DECLARE v_sw INT;
    DECLARE v_ew INT;
    DECLARE v_p CHAR(1);
    DECLARE old_teacher CHAR(20);
    DECLARE old_building CHAR(8);
    DECLARE old_room CHAR(10);
    DECLARE old_day INT;
    DECLARE old_sp INT;
    DECLARE old_ep INT;
    DECLARE old_sw INT;
    DECLARE old_ew INT;
    DECLARE old_p CHAR(1);
    SELECT sc.change_no,sc.open_no,sc.change_type,tc.term_code,sc.session_no,sc.from_week,sc.through_week,
           sc.target_teacher_no,sc.target_building_code,sc.target_room_no,sc.target_weekday,
           sc.target_start_period,sc.target_end_period,sc.target_start_week,sc.target_end_week,sc.target_week_parity
      INTO v_change,v_open,v_kind,v_term,v_session,v_from,v_through,v_teacher,v_building,v_room,v_day,
           v_sp,v_ep,v_sw,v_ew,v_p
      FROM schedule_change sc
      JOIN teaching_class tc ON tc.open_no=sc.open_no
     WHERE sc.approval_no=p_approval_no AND sc.change_type IN ('1','2') AND tc.open_no=sc.open_no
       AND sc.approval_status='3' AND sc.effect_time IS NULL FOR UPDATE;
    IF v_change IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SHIFT: 仅审批通过且未生效的单据可办理';
    END IF;
    IF v_kind='2' THEN
        UPDATE class_session SET status='0' WHERE open_no=v_open AND status='1';
        UPDATE teaching_class SET status='4' WHERE open_no=v_open;
    ELSE
        SELECT teacher_no,building_code,room_no,weekday,start_period,end_period,start_week,end_week,week_parity
          INTO old_teacher,old_building,old_room,old_day,old_sp,old_ep,old_sw,old_ew,old_p
          FROM class_session WHERE session_no=v_session AND open_no=v_open AND status='1' FOR UPDATE;
        IF old_teacher IS NULL OR v_from IS NULL OR v_through IS NULL OR v_from<old_sw OR v_through>old_ew
           OR f_week_count(v_from,v_through,old_p)<>f_week_count(v_sw,v_ew,v_p)
           OR v_ep-v_sp<>old_ep-old_sp THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SHIFT: 原安排已变或课时不符，请重提';
        END IF;
        UPDATE class_session SET status='0' WHERE session_no=v_session;
        IF f_week_count(old_sw,v_from-1,old_p)>0 THEN
            CALL sp_install_session(v_open,old_building,old_room,old_day,old_sp,old_ep,
                                    old_sw,v_from-1,old_p,old_teacher,'4');
        END IF;
        IF f_week_count(v_through+1,old_ew,old_p)>0 THEN
            CALL sp_install_session(v_open,old_building,old_room,old_day,old_sp,old_ep,
                                    v_through+1,old_ew,old_p,old_teacher,'4');
        END IF;
        CALL sp_install_session(v_open,v_building,v_room,v_day,v_sp,v_ep,v_sw,v_ew,v_p,v_teacher,'4');
    END IF;
    UPDATE schedule_change SET effect_time=NOW(3) WHERE change_no=v_change;
    CALL sp_audit('schedule_change',v_change,'调停课生效',@app_login_no,NULL);
END$$

-- 单室入口保留原参数，多室入口按考场顺序和学号分配名额。
CREATE PROCEDURE sp_exam_arrange(
    IN p_exam_no CHAR(30), IN p_room_seq_no TINYINT, IN p_building_code CHAR(8),
    IN p_room_no CHAR(10), IN p_teacher_no CHAR(20), IN p_start_period TINYINT, IN p_end_period TINYINT
)
BEGIN
    IF NOT EXISTS (SELECT 1 FROM exam_schedule WHERE exam_no=p_exam_no
                   AND start_period=p_start_period AND end_period=p_end_period FOR SHARE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 节次与考试安排不一致';
    END IF;
    CALL sp_publish_exam(p_exam_no,JSON_ARRAY(JSON_OBJECT('seq',p_room_seq_no,
        'building',p_building_code,'room',p_room_no,'teacher',p_teacher_no)));
END$$

CREATE PROCEDURE sp_publish_exam(IN p_exam CHAR(30), IN p_rooms JSON)
BEGIN
    DECLARE v_term VARCHAR(12);
    DECLARE v_date DATE;
    DECLARE v_day INT;
    DECLARE v_week INT;
    DECLARE v_start INT;
    DECLARE v_end INT;
    DECLARE v_status CHAR(1);
    DECLARE v_type CHAR(1);
    DECLARE v_total INT;
    DECLARE v_distinct INT;
    DECLARE v_left INT;
    DECLARE v_seq INT;
    DECLARE v_lot INT;
    DECLARE v_building CHAR(8);
    DECLARE v_room CHAR(10);
    DECLARE v_teacher CHAR(20);
    DECLARE v_student CHAR(20);
    DECLARE v_enroll INT;
    DECLARE v_defer CHAR(30);
    DECLARE v_quota INT;
    DECLARE v_rstatus CHAR(1);
    DECLARE v_rcap INT;
    DECLARE v_emp CHAR(1);
    DECLARE v_lock CHAR(20);
    DECLARE done BOOL DEFAULT FALSE;
    DECLARE rooms CURSOR FOR
        SELECT room_seq_no,assigned_count,CONCAT(building_code,'-',room_no)
          FROM exam_room WHERE exam_no=p_exam ORDER BY room_seq_no;
    DECLARE room_input CURSOR FOR
        SELECT j.seq_no,j.building,j.room_id,j.quota
          FROM JSON_TABLE(p_rooms,'$[*]' COLUMNS (
              seq_no INT PATH '$.seq', building CHAR(8) PATH '$.building',
              room_id CHAR(10) PATH '$.room', quota INT PATH '$.count')) j
         ORDER BY j.building,j.room_id;
    DECLARE teacher_input CURSOR FOR
        SELECT j.instructor AS instructor FROM JSON_TABLE(p_rooms,'$[*]' COLUMNS (
            instructor CHAR(20) PATH '$.teacher')) j
        UNION
        SELECT j.instructor FROM JSON_TABLE(p_rooms,'$[*].assistants[*]' COLUMNS (
            instructor VARCHAR(64) PATH '$')) j
        ORDER BY instructor;
    DECLARE candidate_input CURSOR FOR
        SELECT DISTINCT student_no FROM v_exam_candidates WHERE exam_no=p_exam ORDER BY student_no;
    DECLARE teachers CURSOR FOR
        SELECT teacher_no FROM exam_invigilator WHERE exam_no=p_exam ORDER BY teacher_no;
    DECLARE candidates CURSOR FOR
        SELECT student_no,enroll_no,deferral_no FROM v_exam_candidates
         WHERE exam_no=p_exam ORDER BY student_no,enroll_no FOR UPDATE;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET done=TRUE;

    CALL sp_require_transaction();
    SELECT x.term_code,x.exam_date,x.start_period,x.end_period,x.status,x.type,
           1+FLOOR(DATEDIFF(x.exam_date,t.start_date)/7)
      INTO v_term,v_date,v_start,v_end,v_status,v_type,v_week
      FROM exam_schedule x JOIN term t USING(term_code) WHERE x.exam_no=p_exam FOR UPDATE;
    IF v_term IS NULL OR v_date IS NULL OR v_status<>'1'
       OR EXISTS (SELECT 1 FROM exam_room WHERE exam_no=p_exam) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 仅草稿可发布，已发布考试须另起修订';
    END IF;
    SET v_day=WEEKDAY(v_date)+1;
    IF v_type='1' AND EXISTS (SELECT 1 FROM exam_class ec JOIN teaching_class tc USING(open_no)
                              WHERE ec.exam_no=p_exam AND tc.term_code<>v_term) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 覆盖教学班的学期与考试不一致';
    END IF;
    IF p_rooms IS NULL OR JSON_TYPE(p_rooms)<>'ARRAY' OR JSON_LENGTH(p_rooms)=0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 缺少考场';
    END IF;
    IF EXISTS (
        SELECT 1 FROM JSON_TABLE(p_rooms,'$[*]' COLUMNS (
            staff JSON PATH '$.assistants')) j
        WHERE j.staff IS NOT NULL AND JSON_TYPE(j.staff)<>'ARRAY'
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 副监考名单无效';
    END IF;
    SELECT COUNT(*),COUNT(DISTINCT student_no) INTO v_total,v_distinct
      FROM v_exam_candidates WHERE exam_no=p_exam FOR UPDATE;
    IF v_total=0 OR v_total<>v_distinct THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 名单为空或同一学生重复应考';
    END IF;

    -- 按固定顺序锁住考场、监考教师与考生，再逐项判定冲突
    SET done=FALSE;
    OPEN room_input;
    lock_rooms: LOOP
        FETCH room_input INTO v_seq,v_building,v_room,v_quota;
        IF done THEN LEAVE lock_rooms; END IF;
        SET v_rstatus=NULL;
        SET v_rcap=NULL;
        SELECT r.status,r.capacity INTO v_rstatus,v_rcap
          FROM room r WHERE r.building_code=v_building AND r.room_no=v_room FOR UPDATE;
        SET done=FALSE;
        IF v_seq IS NULL OR v_seq NOT BETWEEN 1 AND 127
           OR v_building IS NULL OR v_room IS NULL
           OR COALESCE(v_rstatus,'0')<>'1' OR v_rcap IS NULL
           OR (JSON_LENGTH(p_rooms)>1 AND v_quota IS NULL)
           OR COALESCE(v_quota,v_total) NOT BETWEEN 1 AND v_rcap THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 考场容量不足或场地、监考信息不合法';
        END IF;
    END LOOP;
    CLOSE room_input;

    SET done=FALSE;
    OPEN teacher_input;
    lock_teachers: LOOP
        FETCH teacher_input INTO v_teacher;
        IF done THEN LEAVE lock_teachers; END IF;
        SET v_emp=NULL;
        SELECT employ_status INTO v_emp FROM teacher WHERE teacher_no=v_teacher FOR UPDATE;
        SET done=FALSE;
        IF COALESCE(v_emp,'0')<>'1' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 考场容量不足或场地、监考信息不合法';
        END IF;
    END LOOP;
    CLOSE teacher_input;

    SET done=FALSE;
    OPEN candidate_input;
    lock_students: LOOP
        FETCH candidate_input INTO v_student;
        IF done THEN LEAVE lock_students; END IF;
        SET v_lock=NULL;
        SELECT student_no INTO v_lock FROM student WHERE student_no=v_student FOR UPDATE;
        SET done=FALSE;
    END LOOP;
    CLOSE candidate_input;

    CALL sp_validate_period(v_term,v_day,v_start,v_end,v_week,v_week,'0');

    SET done=FALSE;
    OPEN room_input;
    check_rooms: LOOP
        FETCH room_input INTO v_seq,v_building,v_room,v_quota;
        IF done THEN LEAVE check_rooms; END IF;
        CALL sp_check_slot_conflict('SP_EXAM',v_term,v_day,v_start,v_end,v_week,v_week,'0',
            v_building,v_room,NULL,NULL,NULL,NULL,NULL);
    END LOOP;
    CLOSE room_input;

    SET done=FALSE;
    OPEN teacher_input;
    check_teachers: LOOP
        FETCH teacher_input INTO v_teacher;
        IF done THEN LEAVE check_teachers; END IF;
        CALL sp_check_slot_conflict('SP_EXAM',v_term,v_day,v_start,v_end,v_week,v_week,'0',
            NULL,NULL,v_teacher,NULL,NULL,NULL,NULL);
    END LOOP;
    CLOSE teacher_input;

    SET done=FALSE;
    OPEN candidate_input;
    check_students: LOOP
        FETCH candidate_input INTO v_student;
        IF done THEN LEAVE check_students; END IF;
        CALL sp_check_slot_conflict('SP_EXAM',v_term,v_day,v_start,v_end,v_week,v_week,'0',
            NULL,NULL,NULL,NULL,v_student,NULL,NULL);
    END LOOP;
    CLOSE candidate_input;

    INSERT INTO exam_room (exam_no,room_seq_no,capacity_snapshot,assigned_count,alloc_time,building_code,room_no)
    SELECT p_exam,j.seq_no,r.capacity,COALESCE(j.quota,v_total),NOW(3),r.building_code,r.room_no
    FROM JSON_TABLE(p_rooms,'$[*]' COLUMNS (
        seq_no INT PATH '$.seq', building CHAR(8) PATH '$.building',
        room_id CHAR(10) PATH '$.room',quota INT PATH '$.count')) j
    JOIN room r ON r.building_code=j.building AND r.room_no=j.room_id;
    IF (SELECT SUM(assigned_count) FROM exam_room WHERE exam_no=p_exam)<>v_total THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 分室人数合计与应考名单不符';
    END IF;
    INSERT INTO exam_invigilator (exam_no,room_seq_no,teacher_no,invigilator_role)
    SELECT p_exam,seq_no,instructor,'1' FROM JSON_TABLE(p_rooms,'$[*]' COLUMNS (
        seq_no INT PATH '$.seq',instructor CHAR(20) PATH '$.teacher')) j;
    INSERT INTO exam_invigilator (exam_no,room_seq_no,teacher_no,invigilator_role)
    SELECT p_exam,j.seq_no,j.instructor,'2'
    FROM JSON_TABLE(p_rooms,'$[*]' COLUMNS (
        seq_no INT PATH '$.seq',
        NESTED PATH '$.assistants[*]' COLUMNS(instructor VARCHAR(64) PATH '$'))) j
    WHERE j.instructor IS NOT NULL;

    SET done=FALSE;
    SET v_left=0;
    OPEN rooms;
    OPEN candidates;
    assign_candidates: LOOP
        FETCH candidates INTO v_student,v_enroll,v_defer;
        IF done THEN LEAVE assign_candidates; END IF;
        IF v_left=0 THEN
            FETCH rooms INTO v_seq,v_left,v_room;
            IF done THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 名单已变化，缺少考场名额';
            END IF;
        END IF;
        INSERT INTO exam_assignment(exam_no,enroll_no,room_seq_no,deferral_no,alloc_time)
        VALUES(p_exam,v_enroll,v_seq,v_defer,NOW(3));
        SET v_left=v_left-1;
    END LOOP;
    CLOSE candidates;
    CLOSE rooms;
    IF (SELECT COUNT(*) FROM exam_assignment WHERE exam_no=p_exam)<>v_total THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM: 应考人数变化，请重新试排';
    END IF;
    UPDATE exam_schedule SET status='2' WHERE exam_no=p_exam;
    CALL sp_audit('exam_schedule',p_exam,'发布考试',@app_login_no,NULL);
END$$

-- 一次提交全班授课教师的答案。JSON 数组内每条为一名教师的一项答案。
CREATE PROCEDURE sp_submit_review(IN p_enroll INT,IN p_batch CHAR(30),IN p_answers JSON)
BEGIN
    DECLARE v_open CHAR(10);
    DECLARE v_student CHAR(20);
    DECLARE v_flag CHAR(1);
    DECLARE v_term VARCHAR(12);
    DECLARE v_teacher CHAR(20);
    DECLARE v_done BOOL DEFAULT FALSE;
    DECLARE teachers CURSOR FOR
        SELECT teacher_no FROM teaching_assignment WHERE open_no=v_open ORDER BY teacher_no FOR SHARE;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done=TRUE;

    CALL sp_require_transaction();
    SELECT student_no,open_no,term_code,review_flag INTO v_student,v_open,v_term,v_flag
    FROM enrollment WHERE enroll_no=p_enroll AND status='1' FOR UPDATE;
    IF v_student IS NULL OR NOT (@app_role <=> 'student') OR NOT (v_student <=> @app_login_no) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_REVIEW: 只可提交本人有效修读的评价';
    END IF;
    IF v_flag<>'1' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_REVIEW: 本课已评';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM review_batch WHERE batch_no=p_batch AND type='1'
                   AND term_code=v_term AND status='2' AND CURDATE() BETWEEN start_date AND end_date FOR SHARE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_REVIEW: 本学期评教窗口未开放';
    END IF;
    IF p_answers IS NULL OR JSON_TYPE(p_answers)<>'ARRAY' OR JSON_LENGTH(p_answers)=0
       OR NOT EXISTS (SELECT 1 FROM teaching_assignment WHERE open_no=v_open)
       OR EXISTS (
        SELECT 1 FROM JSON_TABLE(p_answers,'$[*]' COLUMNS(
            teacher_id VARCHAR(64) PATH '$.teacher',item_id VARCHAR(64) PATH '$.item')) j
        LEFT JOIN teaching_assignment ta ON ta.open_no=v_open AND ta.teacher_no=j.teacher_id
        LEFT JOIN review_item i ON i.item_code=j.item_id AND i.batch_no=p_batch
        WHERE ta.teacher_no IS NULL OR i.item_code IS NULL
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_REVIEW: 教师或题目不属于本次评价';
    END IF;
    IF EXISTS (
        SELECT 1 FROM teaching_assignment ta JOIN review_item i ON i.batch_no=p_batch
        LEFT JOIN JSON_TABLE(p_answers,'$[*]' COLUMNS(
            teacher_id VARCHAR(64) PATH '$.teacher',item_id VARCHAR(64) PATH '$.item')) j
            ON ta.teacher_no=j.teacher_id AND i.item_code=j.item_id
        WHERE ta.open_no=v_open GROUP BY ta.teacher_no,i.item_code,i.required_flag
        HAVING COUNT(j.item_id)>1 OR (i.required_flag='1' AND COUNT(j.item_id)=0)
    ) OR EXISTS (
        SELECT 1 FROM teaching_assignment ta WHERE ta.open_no=v_open AND NOT EXISTS (
            SELECT 1 FROM JSON_TABLE(p_answers,'$[*]' COLUMNS(teacher_id VARCHAR(64) PATH '$.teacher')) j
            WHERE j.teacher_id=ta.teacher_no)
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_REVIEW: 请一次提交所有教师的必答题，每题限一份答案';
    END IF;
    SAVEPOINT before_review_write;
    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            ROLLBACK TO SAVEPOINT before_review_write;
            RELEASE SAVEPOINT before_review_write;
            RESIGNAL;
        END;
        OPEN teachers;
        submit_each: LOOP
            FETCH teachers INTO v_teacher;
            IF v_done THEN LEAVE submit_each; END IF;
            INSERT INTO review_result(enroll_no,teacher_no,batch_no,submit_time,answers,total_score)
            SELECT p_enroll,v_teacher,p_batch,CURDATE(),
                   JSON_ARRAYAGG(JSON_OBJECT('item_code',j.item_id,'num_score',j.points,
                                             'opt_answer',j.opt,'text_answer',j.remark)),
                   ROUND(SUM(j.points*i.weight)/NULLIF(SUM(CASE WHEN j.points IS NOT NULL THEN i.weight END),0),1)
            FROM JSON_TABLE(p_answers,'$[*]' COLUMNS(
                teacher_id VARCHAR(64) PATH '$.teacher',item_id VARCHAR(64) PATH '$.item',
                points DECIMAL(5,1) PATH '$.score' ERROR ON ERROR,
                opt VARCHAR(100) PATH '$.option',remark TEXT PATH '$.text')) j
            JOIN review_item i ON i.batch_no=p_batch AND i.item_code=j.item_id
            WHERE j.teacher_id=v_teacher;
        END LOOP;
        CLOSE teachers;
        UPDATE enrollment SET review_flag='2',review_time=CURDATE() WHERE enroll_no=p_enroll;
        CALL sp_audit('enrollment',CAST(p_enroll AS CHAR),'完成课程评价',v_student,NULL);
    END;
    RELEASE SAVEPOINT before_review_write;
END$$

-- 补考、缓考按真实分数提交。审批绑定修读，正考成绩和既有发布时间保留。
CREATE PROCEDURE sp_submit_exam_score(IN p_exam CHAR(30), IN p_enroll INT, IN p_teacher CHAR(20),
    IN p_score DECIMAL(5,1), OUT p_approval CHAR(30))
BEGIN
    DECLARE v_type CHAR(1);
    DECLARE v_open CHAR(10);
    DECLARE v_mark CHAR(1);
    DECLARE v_ref CHAR(30);
    DECLARE v_record CHAR(30);
    CALL sp_require_transaction();
    SELECT x.type,e.open_no,a.deferral_no INTO v_type,v_open,v_ref
      FROM exam_assignment a JOIN exam_schedule x USING(exam_no)
      JOIN enrollment e USING(enroll_no) JOIN teaching_assignment ta USING(open_no)
      JOIN timeslot ts ON ts.term_code=x.term_code AND ts.period_no=x.end_period
     WHERE a.exam_no=p_exam AND a.enroll_no=p_enroll AND ta.teacher_no=p_teacher
       AND e.status='1' AND x.status='2' AND x.type IN ('2','3')
       AND TIMESTAMP(x.exam_date,ts.end_time)<=NOW(3) FOR UPDATE;
    IF v_type IS NULL OR p_score IS NULL OR p_score NOT BETWEEN 0 AND 100
       OR (@app_role='teacher' AND NOT (@app_login_no <=> p_teacher)) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM_GRADE: 场次、教师、修读或得分不符';
    END IF;
    IF EXISTS (SELECT 1 FROM grade_review WHERE enroll_no=p_enroll AND approval_status IN ('1','2') FOR UPDATE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM_GRADE: 本次修读已有在审成绩';
    END IF;
    SET v_mark=IF(v_type='2','2','4');
    SELECT grade_record_no INTO v_record FROM grade_record
      WHERE enroll_no=p_enroll AND grade_mark=v_mark FOR UPDATE;
    IF v_record IS NULL THEN
        SET v_record=CONCAT('GR',HEX(RANDOM_BYTES(14)));
        INSERT INTO grade_record(grade_record_no,enroll_no,exam_no,grade_mark,mark_reason,
                                 total_score,entry_status,entry_time)
        VALUES (v_record,p_enroll,p_exam,v_mark,COALESCE(v_ref,p_exam),p_score,'3',NOW(3));
    ELSE
        UPDATE grade_record SET total_score=p_score,entry_status='3',entry_time=NOW(3),
               exam_no=p_exam,mark_reason=COALESCE(v_ref,p_exam)
         WHERE grade_record_no=v_record AND pub_time IS NULL AND entry_status IN ('1','2');
        IF ROW_COUNT()<>1 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EXAM_GRADE: 已提交或已发布';
        END IF;
    END IF;
    SET p_approval=CONCAT('AP',HEX(RANDOM_BYTES(14)));
    INSERT INTO grade_review(review_no,open_no,enroll_no,applicant_no,reason,apply_time,approval_no,
                             current_step,approval_status)
    VALUES(CONCAT('GRV',HEX(RANDOM_BYTES(12))),v_open,p_enroll,p_teacher,'补缓考成绩审核',NOW(3),p_approval,
           '1','1');
    CALL sp_audit('grade_record',v_record,'提交补缓考成绩',p_teacher,NULL);
END$$

-- 6. sp_enroll 选课：判学籍、判状态、判重复、判先修、判容量、判时间冲突
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_enroll(
    IN  p_student_no CHAR(20),
    IN  p_open_no    CHAR(10),
    IN  p_window_no  INT,
    OUT p_enroll_no  INT
)
BEGIN
    DECLARE v_course    CHAR(8);
    DECLARE v_term      VARCHAR(12);
    DECLARE v_status     CHAR(1);
    DECLARE v_capacity   INT;
    DECLARE v_selected   INT;
    DECLARE v_study      CHAR(1);
    DECLARE v_dup        INT DEFAULT 0;
    DECLARE v_need       INT DEFAULT 0;
    DECLARE v_ok         INT DEFAULT 0;
    DECLARE v_lock_key   CHAR(20);
    DECLARE v_done       INT DEFAULT 0;
    DECLARE v_wday       TINYINT;
    DECLARE v_sp         TINYINT;
    DECLARE v_ep         TINYINT;
    DECLARE v_sw         TINYINT;
    DECLARE v_ew         TINYINT;
    DECLARE v_parity     CHAR(1);
    DECLARE cur_slot CURSOR FOR
        SELECT DISTINCT s.weekday, s.start_period, s.end_period, s.start_week, s.end_week, s.week_parity
          FROM class_session s
         WHERE s.open_no = p_open_no AND s.status = '1'
         ORDER BY s.weekday, s.start_period, s.start_week;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;

    IF @app_role='student' AND NOT (@app_login_no <=> p_student_no) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_ENROLL: 只能为本人选课';
    END IF;
    SELECT status INTO v_study FROM student_status WHERE student_no = p_student_no FOR SHARE;
    IF v_study IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_ENROLL: 该学生没有学籍记录';
    END IF;
    IF v_study <> '1' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_ENROLL: 学籍非在读，不得选课';
    END IF;

    SELECT course_no, term_code, capacity, selected_count, status
      INTO v_course, v_term, v_capacity, v_selected, v_status
      FROM teaching_class WHERE open_no = p_open_no FOR UPDATE;
    IF v_course IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_ENROLL: 教学班不存在';
    END IF;
    IF v_status <> '3' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_ENROLL: 教学班当前不是可选状态';
    END IF;

    SELECT student_no INTO v_lock_key FROM student WHERE student_no=p_student_no FOR UPDATE;

    IF NOT EXISTS (
        SELECT 1 FROM enrollment_window w JOIN student s ON s.enroll_year=w.grade_year
        WHERE s.student_no=p_student_no AND w.window_no=p_window_no AND w.term_code=v_term
          AND w.category IN ('1','2') AND w.status='2'
          AND NOW(3)>=w.open_time AND NOW(3)<w.close_time FOR SHARE
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_ENROLL: 本人所在年级本学期选课窗口未开放';
    END IF;

    -- 一人一学期一门课至多一条有效修读（C18）
    SELECT COUNT(*) INTO v_dup FROM enrollment
     WHERE student_no = p_student_no AND course_no = v_course
       AND term_code = v_term AND status = '1';
    IF v_dup > 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_ENROLL: 本学期已修读该课程，重修请另走重修入口';
    END IF;

    IF EXISTS (SELECT 1 FROM class_major WHERE open_no=p_open_no)
       AND NOT EXISTS (SELECT 1 FROM class_major cm JOIN student_status ss USING(major_code)
                       WHERE cm.open_no=p_open_no AND ss.student_no=p_student_no) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_ENROLL: 专业不在限选范围';
    END IF;
    -- 先修课要求
    SELECT COUNT(*) INTO v_need FROM course_prerequisite WHERE course_no = v_course;
    IF v_need > 0 THEN
        SELECT COUNT(*) INTO v_ok
          FROM course_prerequisite cp
         WHERE cp.course_no = v_course
           AND EXISTS (
               SELECT 1 FROM enrollment e2
                 JOIN grade_record g2 ON g2.enroll_no = e2.enroll_no AND g2.grade_mark IN ('1','2','3','4')
                WHERE e2.student_no = p_student_no AND e2.status='1'
                  AND e2.course_no = cp.prereq_course_no
                  AND g2.pub_time<=NOW(3)
                  AND g2.total_score >= cp.min_score);
        IF v_ok < v_need THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_ENROLL: 未满足该课程的先修要求';
        END IF;
    END IF;

    -- 最后一个名额允许成功，超过容量就拒绝（C16）
    IF v_selected >= v_capacity THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_ENROLL: 教学班已满，超出选课容量';
    END IF;

    SELECT COUNT(*) INTO v_ok FROM class_session
     WHERE open_no = p_open_no AND status = '1';
    IF v_ok = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_ENROLL: 缺少有效课次';
    END IF;

    -- 按实际课次核对，公选课可不挂行政班。
    SET v_done = 0;
    OPEN cur_slot;
    check_slot: LOOP
        FETCH cur_slot INTO v_wday, v_sp, v_ep, v_sw, v_ew, v_parity;
        IF v_done = 1 THEN LEAVE check_slot; END IF;
        CALL sp_check_slot_conflict('SP_ENROLL',v_term,v_wday,v_sp,v_ep,v_sw,v_ew,v_parity,
            NULL,NULL,NULL,NULL,p_student_no,NULL,NULL);
    END LOOP;
    CLOSE cur_slot;

    INSERT INTO enrollment
        (student_no, open_no, window_no, course_no, term_code, enroll_time,
         status, study_nature, exempt_flag, review_flag)
    VALUES
        (p_student_no, p_open_no, p_window_no, v_course, v_term, NOW(3),
         '1', '1', 0, '1');
    SET p_enroll_no = LAST_INSERT_ID();

    UPDATE teaching_class SET selected_count = selected_count + 1 WHERE open_no = p_open_no;

    CALL sp_audit('enrollment', CAST(p_enroll_no AS CHAR), '选课', p_student_no, NULL);
END$$

-- ---------------------------------------------------------------------
-- 7. sp_withdraw 退选：已选人数减一、记录退选时间
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_withdraw(IN p_enroll_no INT)
BEGIN
    DECLARE v_status  CHAR(1);
    DECLARE v_open    CHAR(10);
    DECLARE v_student CHAR(20);
    DECLARE v_term VARCHAR(12);
    DECLARE v_root CHAR(10);

    SELECT open_no INTO v_root FROM enrollment WHERE enroll_no=p_enroll_no;
    SELECT term_code INTO v_term FROM teaching_class WHERE open_no=v_root FOR UPDATE;
    SELECT status,open_no,student_no INTO v_status,v_open,v_student
      FROM enrollment WHERE enroll_no=p_enroll_no AND open_no=v_root FOR UPDATE;
    IF @app_role='student' AND NOT (@app_login_no <=> v_student) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_WITHDRAW: 只能为本人退选';
    END IF;
    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_WITHDRAW: 选课记录不存在';
    END IF;
    IF v_status <> '1' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_WITHDRAW: 只有已选状态可以退选';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM enrollment_window w JOIN student s ON s.enroll_year=w.grade_year
        WHERE s.student_no=v_student AND w.term_code=v_term AND w.category='3' AND w.status='2'
          AND NOW(3)>=w.open_time AND NOW(3)<w.close_time FOR SHARE
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_WITHDRAW: 本学期退选窗口未开放或已截止';
    END IF;

    UPDATE enrollment
       SET status = '2', withdraw_time = NOW(3)
     WHERE enroll_no = p_enroll_no;

    UPDATE teaching_class SET selected_count = selected_count - 1
     WHERE open_no = v_open;

    CALL sp_audit('enrollment', CAST(p_enroll_no AS CHAR), '退选', v_student, NULL);
END$$

-- ---------------------------------------------------------------------
-- 权重以万分之一表示，在合计后按方案统一保留一位小数。
CREATE FUNCTION f_weighted_score(p_record CHAR(30),p_open CHAR(10),p_rule CHAR(1))
RETURNS DECIMAL(5,1) READS SQL DATA
BEGIN
    DECLARE v_score DECIMAL(12,6);
    SELECT SUM(i.weight_point*s.score)/10000 INTO v_score
      FROM grading_item i LEFT JOIN grade_item_score s
        ON s.item_no=i.item_no AND s.grade_record_no=p_record
     WHERE i.open_no=p_open AND i.included=1
    HAVING SUM(i.weight_point)=10000 AND COUNT(s.score)=COUNT(*);
    IF v_score IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SCORE: 权重或明细不完整';
    END IF;
    RETURN CASE p_rule WHEN '2' THEN CEIL(v_score*10)/10
                       WHEN '3' THEN TRUNCATE(v_score,1)
                       ELSE ROUND(v_score,1) END;
END$$

-- 8. sp_submit_grades 整班校验与提交，并建待审成绩审核申请
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_submit_grades(
    IN  p_open_no     CHAR(10),
    IN  p_teacher_no  CHAR(20),
    OUT p_approval_no CHAR(30)
)
BEGIN
    DECLARE v_count INT;
    DECLARE v_scheme CHAR(1);
    DECLARE v_round CHAR(1);
    DECLARE v_root CHAR(10);
    DECLARE v_review CHAR(30);
    SELECT open_no INTO v_root FROM teaching_class WHERE open_no=p_open_no FOR UPDATE;
    IF v_root IS NULL OR NOT EXISTS (
        SELECT 1 FROM teaching_assignment WHERE open_no=p_open_no AND teacher_no=p_teacher_no
    ) OR (@app_role='teacher' AND NOT (@app_login_no <=> p_teacher_no)) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SUBMIT: 仅限本班任课教师';
    END IF;
    SELECT status,rounding_rule INTO v_scheme,v_round FROM grading_scheme
    WHERE open_no=p_open_no FOR SHARE;
    IF NOT (v_scheme <=> '2') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SUBMIT: 计分方案未确认';
    END IF;
    IF (SELECT COALESCE(SUM(weight_point),0) FROM grading_item
        WHERE open_no=p_open_no AND included=1)<>10000 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SUBMIT: 成绩项权重合计不等于 10000 基点';
    END IF;

    SELECT COUNT(*) INTO v_count FROM enrollment WHERE open_no=p_open_no AND status='1' FOR UPDATE;
    IF v_count=0 OR EXISTS (
        SELECT 1 FROM enrollment e LEFT JOIN grade_record g
          ON g.enroll_no=e.enroll_no AND g.grade_mark='1'
        WHERE e.open_no=p_open_no AND e.status='1'
          AND (g.grade_record_no IS NULL OR g.entry_status<>'2' OR g.pub_time IS NOT NULL)
        FOR UPDATE
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SUBMIT: 名单缺失或存在非已录的正考成绩';
    END IF;

    -- 对应到每名学生的每个必录项目。仅比较行数无法识别错班项目。
    IF EXISTS (
        SELECT 1 FROM enrollment e JOIN grade_record g USING(enroll_no)
        JOIN grading_item i ON i.open_no=e.open_no AND i.included=1
        LEFT JOIN grade_item_score s ON s.grade_record_no=g.grade_record_no AND s.item_no=i.item_no
        WHERE e.open_no=p_open_no AND e.status='1' AND g.grade_mark='1' AND s.score IS NULL
        FOR UPDATE
    ) OR EXISTS (
        SELECT 1 FROM enrollment e JOIN grade_record g USING(enroll_no)
        JOIN grade_item_score s USING(grade_record_no) JOIN grading_item i USING(item_no)
        WHERE e.open_no=p_open_no AND e.status='1' AND i.open_no<>p_open_no
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SUBMIT: 成绩明细缺项或成绩项不属于本班';
    END IF;
    IF EXISTS (
        SELECT 1 FROM enrollment e JOIN grade_record g USING(enroll_no)
        WHERE e.open_no=p_open_no AND e.status='1' AND g.grade_mark IN ('4','5','6')
          AND COALESCE(TRIM(g.mark_reason),'')=''
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SUBMIT: 特殊标记缺少依据';
    END IF;

    -- 每班同一时间至多一轮有效审核。退回的单据保留供查阅。
    IF EXISTS (SELECT 1 FROM grade_review WHERE open_no=p_open_no AND enroll_no IS NULL
               AND approval_status IN ('1','2','3') FOR UPDATE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SUBMIT: 本班已有有效成绩审核单';
    END IF;
    SET p_approval_no=CONCAT('AP',HEX(RANDOM_BYTES(14)));
    SET v_review=CONCAT('GRV',HEX(RANDOM_BYTES(12)));
    INSERT INTO grade_review(review_no,open_no,enroll_no,applicant_no,reason,apply_time,approval_no,
                             current_step,approval_status)
    VALUES (v_review,p_open_no,NULL,p_teacher_no,'整班成绩提交审核',NOW(3),
            p_approval_no,'1','1');
    UPDATE grade_record g JOIN enrollment e USING(enroll_no)
       SET g.total_score=f_weighted_score(g.grade_record_no,p_open_no,v_round),
           g.entry_status='3',g.entry_time=NOW(3)
     WHERE e.open_no=p_open_no AND e.status='1' AND g.grade_mark='1' AND g.entry_status='2';
    IF ROW_COUNT()<>v_count THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_SUBMIT: 修读名单已发生变化';
    END IF;
    CALL sp_audit('grade_review',v_review,'成绩提交',p_teacher_no,NULL);
END$$

-- ---------------------------------------------------------------------
-- 9. sp_publish_grades 整班发布：一次写完本班成绩记录的发布时间（C14）
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_publish_grades(IN p_open_no CHAR(10))
BEGIN
    DECLARE v_expected INT;
    DECLARE v_pass INT DEFAULT 0;
    DECLARE v_rows INT DEFAULT 0;
    DECLARE v_status CHAR(1);

    -- 先锁业务根：同一教学班的发布串行，整班发布时间一次写完（C14、6.4）
    SELECT status INTO v_status FROM teaching_class WHERE open_no = p_open_no FOR UPDATE;
    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_PUBLISH: 教学班不存在';
    END IF;

    SELECT COUNT(*) INTO v_pass FROM grade_review
     WHERE open_no=p_open_no AND enroll_no IS NULL AND approval_status='3' FOR UPDATE;
    IF v_pass <> 1 OR EXISTS (
        SELECT 1 FROM grade_review WHERE open_no=p_open_no AND enroll_no IS NULL
           AND approval_status IN ('1','2') FOR UPDATE
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_PUBLISH: 该教学班成绩尚未通过审核，不能发布';
    END IF;

    SELECT COUNT(*) INTO v_expected FROM enrollment WHERE open_no=p_open_no AND status='1' FOR SHARE;
    SELECT COUNT(*) INTO v_rows FROM grade_record g JOIN enrollment e USING(enroll_no)
     WHERE e.open_no=p_open_no AND e.status='1' AND g.grade_mark='1'
       AND g.entry_status='3' AND g.pub_time IS NULL AND g.total_score IS NOT NULL FOR UPDATE;
    IF v_expected=0 OR v_rows<>v_expected THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_PUBLISH: 待发布成绩与有效修读名单不一致';
    END IF;
    UPDATE grade_record gr
      JOIN enrollment e ON e.enroll_no = gr.enroll_no
       SET gr.pub_time = NOW(3)
     WHERE e.open_no = p_open_no AND gr.grade_mark = '1' AND e.status='1'
       AND gr.entry_status = '3' AND gr.pub_time IS NULL;
    SET v_rows = ROW_COUNT();
    IF v_rows <> v_expected THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_PUBLISH: 没有待发布的成绩记录';
    END IF;

    CALL sp_audit('teaching_class', p_open_no, '成绩发布', @app_login_no, NULL);
END$$

-- ---------------------------------------------------------------------
-- 10. sp_apply_change 申请修改成绩：写改分申请（审批状态待审），不改当前成绩
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_apply_change(
    IN  p_grade_record_no CHAR(30),
    IN  p_new_score       DECIMAL(5,1),
    IN  p_reason          TEXT,
    IN  p_applicant_no    CHAR(20),
    OUT p_grade_change_no CHAR(30),
    OUT p_approval_no     CHAR(30)
)
BEGIN
    CALL sp_apply_item_change(p_grade_record_no,NULL,p_new_score,p_reason,p_applicant_no,
                              p_grade_change_no,p_approval_no);
END$$

-- 对多项目方案必须指定需要更正的明细；单项总评沿用原调用方式。
CREATE PROCEDURE sp_apply_item_change(
    IN p_record CHAR(30), IN p_item INT, IN p_new_score DECIMAL(5,1), IN p_reason TEXT,
    IN p_applicant CHAR(20), OUT p_change CHAR(30), OUT p_approval CHAR(30)
)
BEGIN
    DECLARE v_open CHAR(10);
    DECLARE v_term VARCHAR(12);
    DECLARE v_enroll INT;
    DECLARE v_old DECIMAL(5,1);
    DECLARE v_item INT;
    SELECT e.open_no,e.term_code,e.enroll_no INTO v_open,v_term,v_enroll
      FROM enrollment e JOIN grade_record g USING(enroll_no)
     WHERE g.grade_record_no=p_record AND g.pub_time IS NOT NULL AND e.status='1' FOR UPDATE;
    IF v_open IS NULL OR NOT EXISTS (
        SELECT 1 FROM teaching_assignment WHERE teacher_no=p_applicant AND open_no=v_open
    ) OR (@app_role='teacher' AND NOT (@app_login_no <=> p_applicant)) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPLY: 成绩未发布或申请人无本班授课权';
    END IF;
    IF p_new_score IS NULL OR p_new_score NOT BETWEEN 0 AND 100 OR COALESCE(TRIM(p_reason),'')='' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPLY: 新分数或理由无效';
    END IF;
    IF EXISTS (SELECT 1 FROM grade_change c
               WHERE c.grade_record_no=p_record AND c.approval_status IN ('1','2') FOR UPDATE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPLY: 该成绩已有在办改分申请';
    END IF;
    SELECT i.item_no,s.score INTO v_item,v_old
      FROM grading_item i JOIN grade_item_score s USING(item_no)
     WHERE i.open_no=v_open AND s.grade_record_no=p_record AND i.included=1
       AND (i.item_no=p_item OR (p_item IS NULL AND i.weight_point=10000)) FOR UPDATE;
    IF v_old IS NULL OR v_old=p_new_score THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPLY: 请指定本班有效成绩项并提供有变化的分数';
    END IF;
    SET p_approval=CONCAT('AP',HEX(RANDOM_BYTES(14)));
    SET p_change=CONCAT('GC',HEX(RANDOM_BYTES(14)));
    INSERT INTO grade_change (grade_change_no,grade_record_no,item_no,term_code,
                              old_score,new_score,reason,applicant_no,apply_time,approval_no,
                              current_step,approval_status)
    VALUES (p_change,p_record,v_item,v_term,v_old,p_new_score,p_reason,p_applicant,NOW(3),p_approval,
            '1','1');
    CALL sp_audit('grade_change',p_change,'改分申请',p_applicant,NULL);
END$$

-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_apply_booking(
    IN p_teacher CHAR(20), IN p_term VARCHAR(12), IN p_building CHAR(8), IN p_room CHAR(10),
    IN p_people INT, IN p_day INT, IN p_start INT, IN p_end INT, IN p_first INT, IN p_last INT,
    IN p_parity CHAR(1), IN p_reason TEXT, OUT p_approval CHAR(30)
)
BEGIN
    CALL sp_require_transaction();
    IF p_people IS NULL OR p_people<1 OR COALESCE(TRIM(p_reason),'')=''
       OR (@app_role='teacher' AND NOT (@app_login_no <=> p_teacher))
       OR NOT EXISTS (SELECT 1 FROM teacher WHERE teacher_no=p_teacher AND employ_status='1' FOR UPDATE)
       OR NOT EXISTS (SELECT 1 FROM room WHERE building_code=p_building AND room_no=p_room
                      AND status='1' AND capacity>=p_people) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_BOOK: 申请人、借用事由或教室条件不符';
    END IF;
    CALL sp_precheck_slot('1',CONCAT(p_building,'-',p_room),p_term,p_day,p_start,p_end,p_first,p_last,p_parity);
    IF EXISTS (SELECT 1 FROM room_booking rb
               WHERE rb.applicant_no=p_teacher AND rb.approval_status IN ('1','2','3')
                 AND rb.term_code=p_term AND rb.weekday=p_day
                 AND rb.start_period<=p_end AND rb.end_period>=p_start
                 AND f_week_overlap(rb.start_week,rb.end_week,rb.week_parity,p_first,p_last,p_parity) FOR UPDATE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_BOOK: 同一时段已有借用申请';
    END IF;
    SET p_approval=CONCAT('AP',HEX(RANDOM_BYTES(14)));
    INSERT INTO room_booking(approval_no,term_code,building_code,room_no,applicant_no,apply_time,reason,
                             people_count,weekday,start_period,end_period,start_week,end_week,week_parity,
                             current_step,approval_status)
    VALUES(p_approval,p_term,p_building,p_room,p_teacher,NOW(3),p_reason,p_people,p_day,p_start,p_end,
           p_first,p_last,p_parity,'1','1');
    CALL sp_audit('room_booking',p_approval,'借用申请',p_teacher,NULL);
END$$

CREATE PROCEDURE sp_book_approved(IN p_approval CHAR(30))
BEGIN
    DECLARE v_room VARCHAR(60);
    DECLARE v_room2 VARCHAR(60);
    DECLARE v_people INT;
    DECLARE v_people2 INT;
    DECLARE v_rstatus CHAR(1);
    DECLARE v_rcap INT;
    DECLARE v_term VARCHAR(12);
    DECLARE v_day INT;
    DECLARE v_start INT;
    DECLARE v_end INT;
    DECLARE v_first INT;
    DECLARE v_last INT;
    DECLARE v_parity CHAR(1);
    -- 先读借用单定位教室，再按教室、借用单的固定顺序加锁
    SELECT CONCAT(building_code,'-',room_no),people_count
      INTO v_room,v_people
      FROM room_booking WHERE approval_no=p_approval;
    IF v_room IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_BOOK: 获批教室不可用或容量不足';
    END IF;
    SET v_rstatus=NULL;
    SET v_rcap=NULL;
    SELECT r.status,r.capacity INTO v_rstatus,v_rcap
      FROM room r
     WHERE r.building_code=SUBSTRING_INDEX(v_room,'-',1)
       AND r.room_no=SUBSTRING(v_room FROM LOCATE('-',v_room)+1)
       FOR UPDATE;
    SELECT CONCAT(b.building_code,'-',b.room_no),b.people_count,
           b.term_code,b.weekday,b.start_period,b.end_period,
           b.start_week,b.end_week,b.week_parity
      INTO v_room2,v_people2,v_term,v_day,v_start,v_end,v_first,v_last,v_parity
      FROM room_booking b WHERE b.approval_no=p_approval FOR UPDATE;
    IF v_room2 IS NULL OR v_room2<>v_room OR v_people2<>v_people
       OR COALESCE(v_rstatus,'0')<>'1' OR v_rcap IS NULL OR v_rcap<v_people2 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_BOOK: 获批教室不可用或容量不足';
    END IF;
    CALL sp_validate_period(v_term,v_day,v_start,v_end,v_first,v_last,v_parity);
    CALL sp_check_slot_conflict('SP_BOOK',v_term,v_day,v_start,v_end,v_first,v_last,v_parity,
        SUBSTRING_INDEX(v_room2,'-',1),SUBSTRING(v_room2 FROM LOCATE('-',v_room2)+1),
        NULL,NULL,NULL,NULL,p_approval);
END$$

-- 11. sp_approve 审批推进：写分域审批记录、推进业务单环节、终审通过时联动业务单
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_approve(
    IN p_approval_no CHAR(30),
    IN p_admin_no    CHAR(20),
    IN p_result      CHAR(1),
    IN p_opinion     TEXT
)
BEGIN
    DECLARE v_src VARCHAR(30) DEFAULT NULL;
    DECLARE v_step CHAR(1) DEFAULT NULL;
    DECLARE v_status CHAR(1) DEFAULT NULL;
    DECLARE v_biz CHAR(2) DEFAULT NULL;
    DECLARE v_appl CHAR(20) DEFAULT NULL;
    DECLARE v_kind CHAR(1) DEFAULT NULL;
    DECLARE v_open CHAR(10) DEFAULT NULL;
    DECLARE v_enroll INT DEFAULT NULL;
    DECLARE v_college VARCHAR(10) DEFAULT NULL;
    DECLARE v_doc_key CHAR(30) DEFAULT NULL;
    DECLARE v_material_req INT DEFAULT NULL;
    DECLARE v_record CHAR(30);
    DECLARE v_item INT;
    DECLARE v_round CHAR(1);
    DECLARE v_student CHAR(20);
    DECLARE v_gc CHAR(30);
    DECLARE v_chg_type CHAR(1);
    DECLARE v_oldv TEXT;
    DECLARE v_newv TEXT;
    DECLARE v_proj CHAR(30);
    DECLARE v_topic CHAR(30);
    DECLARE v_target CHAR(30);
    DECLARE v_old_topic CHAR(30);
    DECLARE v_new_cn VARCHAR(100);
    DECLARE v_new_en VARCHAR(100);
    DECLARE v_old_cn VARCHAR(100);
    DECLARE v_old_en VARCHAR(100);
    DECLARE v_cur_cn VARCHAR(100);
    DECLARE v_cur_en VARCHAR(100);
    DECLARE v_status_proj CHAR(1);
    DECLARE v_cap INT;
    DECLARE v_used INT;
    DECLARE v_topic_year INT;
    DECLARE v_student_year INT;

    -- 按业务单定位审批对象并锁定业务根；审批状态在业务单上，环节记录分域存放
    SELECT 'schedule_change', CAST(sc.change_type AS CHAR(2)), sc.current_step, sc.approval_status,
           '1', sc.applicant_no, sc.open_no, NULL, p.college_code, sc.change_no, NULL
      INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
      FROM schedule_change sc JOIN teaching_class tc ON tc.open_no=sc.open_no
      JOIN plan p ON p.plan_no=tc.plan_no
     WHERE sc.approval_no=p_approval_no FOR UPDATE;
    IF v_src IS NULL THEN
        SELECT 'exemption_apply', '3', x.current_step, x.approval_status, '2', ss.student_no,
               tc.open_no, x.enroll_no, ss.college_code, x.exempt_no, NULL
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM exemption_apply x JOIN enrollment e ON e.enroll_no=x.enroll_no
          JOIN student_status ss ON ss.student_no=e.student_no
          JOIN teaching_class tc ON tc.open_no=e.open_no
         WHERE x.approval_no=p_approval_no FOR UPDATE;
    END IF;
    IF v_src IS NULL THEN
        SELECT 'grade_review', '10', r.current_step, r.approval_status, '1', r.applicant_no,
               r.open_no, r.enroll_no, p.college_code, r.review_no, NULL
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM grade_review r JOIN teaching_class tc ON tc.open_no=r.open_no
          JOIN plan p ON p.plan_no=tc.plan_no
         WHERE r.approval_no=p_approval_no FOR UPDATE;
    END IF;
    IF v_src IS NULL THEN
        SELECT 'grade_change', '5', c.current_step, c.approval_status, '1', c.applicant_no,
               e.open_no, gr.enroll_no, ss.college_code, c.grade_change_no, NULL
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM grade_change c JOIN grade_record gr ON gr.grade_record_no=c.grade_record_no
          JOIN enrollment e ON e.enroll_no=gr.enroll_no
          JOIN student_status ss ON ss.student_no=e.student_no
         WHERE c.approval_no=p_approval_no FOR UPDATE;
    END IF;
    IF v_src IS NULL THEN
        SELECT 'grade_check', '6', c.current_step, c.approval_status, '2', ss.student_no,
               e.open_no, gr.enroll_no, ss.college_code, c.grade_check_no, NULL
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM grade_check c JOIN grade_record gr ON gr.grade_record_no=c.grade_record_no
          JOIN enrollment e ON e.enroll_no=gr.enroll_no
          JOIN student_status ss ON ss.student_no=e.student_no
         WHERE c.approval_no=p_approval_no FOR UPDATE;
    END IF;
    IF v_src IS NULL THEN
        SELECT 'exam_deferral', '4', d.current_step, d.approval_status, '2', ss.student_no,
               tc.open_no, d.enroll_no, ss.college_code, d.deferral_no, NULL
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM exam_deferral d JOIN enrollment e ON e.enroll_no=d.enroll_no
          JOIN student_status ss ON ss.student_no=e.student_no
          JOIN teaching_class tc ON tc.open_no=e.open_no
         WHERE d.approval_no=p_approval_no FOR UPDATE;
    END IF;
    IF v_src IS NULL THEN
        SELECT 'status_change', '7', sc.current_step, sc.approval_status, sc.applicant_type,
               sc.applicant_no, NULL, NULL, ss.college_code, sc.change_no, NULL
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM status_change sc JOIN student_status ss ON ss.student_no=sc.student_no
         WHERE sc.approval_no=p_approval_no FOR UPDATE;
    END IF;
    IF v_src IS NULL THEN
        SELECT 'room_booking', '8', rb.current_step, rb.approval_status, '1', rb.applicant_no,
               NULL, NULL, t.college_code, rb.approval_no, NULL
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM room_booking rb LEFT JOIN teacher t ON t.teacher_no=rb.applicant_no
         WHERE rb.approval_no=p_approval_no FOR UPDATE;
    END IF;
    IF v_src IS NULL THEN
        SELECT 'thesis_topic', '9', tp.current_step, tp.approval_status, '1', tp.tutor_no,
               NULL, NULL, t.college_code, tp.topic_no, NULL
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM thesis_topic tp LEFT JOIN teacher t ON t.teacher_no=tp.tutor_no
         WHERE tp.approval_no=p_approval_no FOR UPDATE;
    END IF;
    IF v_src IS NULL THEN
        SELECT 'thesis_material', '9', tm.current_step, tm.approval_status, '2', tp.student_no,
               NULL, NULL, ss.college_code, tm.task_no, tm.req_no
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM thesis_material tm JOIN thesis_project tp ON tp.project_no=tm.task_no
          JOIN student_status ss ON ss.student_no=tp.student_no
         WHERE tm.approval_no=p_approval_no FOR UPDATE;
    END IF;
    IF v_src IS NULL THEN
        SELECT 'thesis_change', '9', c.current_step, c.approval_status, '2', tp.student_no,
               NULL, NULL, ss.college_code, c.change_no, NULL
          INTO v_src,v_biz,v_step,v_status,v_kind,v_appl,v_open,v_enroll,v_college,v_doc_key,v_material_req
          FROM thesis_change c JOIN thesis_project tp ON tp.project_no=c.project_no
          JOIN student_status ss ON ss.student_no=tp.student_no
         WHERE c.approval_no=p_approval_no FOR UPDATE;
    END IF;

    IF v_src IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_APPROVE: 业务单不存在';
    END IF;
    IF v_status NOT IN ('1', '2') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_APPROVE: 该业务单已办结，不能重复审批';
    END IF;
    IF p_result IS NULL OR p_result NOT IN ('1', '2') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_APPROVE: 审批结果只能为 1 同意或 2 退回';
    END IF;
    IF @app_login_no IS NOT NULL
       AND (NOT (@app_login_no <=> p_admin_no) OR NOT (@app_role <=> IF(v_step='1','dept','admin'))) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 审批人须为当前办理人';
    END IF;
    IF p_result='2' AND COALESCE(TRIM(p_opinion),'')='' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 退回必须填写理由';
    END IF;
    IF p_admin_no = v_appl THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'SP_APPROVE: 审批人不得审批本人提交的单据';
    END IF;
    IF NOT ((v_step='1' AND v_status='1') OR (v_step='2' AND v_status='2')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 审批环节与状态不符';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM admin WHERE staff_no=p_admin_no AND employ_status='1' AND post=v_step
          AND ((v_step='1' AND data_scope='2' AND college_code=v_college)
            OR (v_step='2' AND data_scope='1'))
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 审批岗位或学院不匹配';
    END IF;

    IF v_src IN ('schedule_change','exemption_apply') THEN
        INSERT INTO course_approval_step
            (approval_no, step_ord, step_name, admin_no, result, opinion, approve_time, change_no, exempt_no)
        VALUES
            (p_approval_no, CAST(v_step AS UNSIGNED),
             CASE v_step WHEN '1' THEN '院系岗初审' ELSE '教务处岗终审' END,
             p_admin_no, p_result, p_opinion, NOW(3),
             CASE WHEN v_src='schedule_change' THEN v_doc_key END,
             CASE WHEN v_src='exemption_apply' THEN v_doc_key END);
    ELSEIF v_src IN ('grade_change','grade_check','grade_review') THEN
        INSERT INTO grade_approval_step
            (approval_no, step_ord, step_name, admin_no, result, opinion, approve_time,
             grade_change_no, grade_check_no, review_no)
        VALUES
            (p_approval_no, CAST(v_step AS UNSIGNED),
             CASE v_step WHEN '1' THEN '院系岗初审' ELSE '教务处岗终审' END,
             p_admin_no, p_result, p_opinion, NOW(3),
             CASE WHEN v_src='grade_change' THEN v_doc_key END,
             CASE WHEN v_src='grade_check' THEN v_doc_key END,
             CASE WHEN v_src='grade_review' THEN v_doc_key END);
    ELSEIF v_src='exam_deferral' THEN
        INSERT INTO exam_approval_step
            (approval_no, step_ord, step_name, admin_no, result, opinion, approve_time, deferral_no)
        VALUES
            (p_approval_no, CAST(v_step AS UNSIGNED),
             CASE v_step WHEN '1' THEN '院系岗初审' ELSE '教务处岗终审' END,
             p_admin_no, p_result, p_opinion, NOW(3), v_doc_key);
    ELSEIF v_src='status_change' THEN
        INSERT INTO status_approval_step
            (approval_no, step_ord, step_name, admin_no, result, opinion, approve_time, change_no)
        VALUES
            (p_approval_no, CAST(v_step AS UNSIGNED),
             CASE v_step WHEN '1' THEN '院系岗初审' ELSE '教务处岗终审' END,
             p_admin_no, p_result, p_opinion, NOW(3), v_doc_key);
    ELSEIF v_src='room_booking' THEN
        INSERT INTO resource_approval_step
            (approval_no, step_ord, step_name, admin_no, result, opinion, approve_time)
        VALUES
            (p_approval_no, CAST(v_step AS UNSIGNED),
             CASE v_step WHEN '1' THEN '院系岗初审' ELSE '教务处岗终审' END,
             p_admin_no, p_result, p_opinion, NOW(3));
    ELSE
        INSERT INTO thesis_approval_step
            (approval_no, step_ord, step_name, admin_no, result, opinion, approve_time,
             topic_no, material_task_no, material_req_no, change_no)
        VALUES
            (p_approval_no, CAST(v_step AS UNSIGNED),
             CASE v_step WHEN '1' THEN '院系岗初审' ELSE '教务处岗终审' END,
             p_admin_no, p_result, p_opinion, NOW(3),
             CASE WHEN v_src='thesis_topic' THEN v_doc_key END,
             CASE WHEN v_src='thesis_material' THEN v_doc_key END,
             CASE WHEN v_src='thesis_material' THEN v_material_req END,
             CASE WHEN v_src='thesis_change' THEN v_doc_key END);
    END IF;

    IF p_result = '2' THEN
        IF v_src='schedule_change' THEN
            UPDATE schedule_change SET approval_status = '4' WHERE change_no=v_doc_key;
        ELSEIF v_src='exemption_apply' THEN
            UPDATE exemption_apply SET approval_status = '4' WHERE exempt_no=v_doc_key;
        ELSEIF v_src='grade_review' THEN
            UPDATE grade_review SET approval_status = '4' WHERE review_no=v_doc_key;
        ELSEIF v_src='grade_change' THEN
            UPDATE grade_change SET approval_status = '4' WHERE grade_change_no=v_doc_key;
        ELSEIF v_src='grade_check' THEN
            UPDATE grade_check SET approval_status = '4' WHERE grade_check_no=v_doc_key;
        ELSEIF v_src='exam_deferral' THEN
            UPDATE exam_deferral SET approval_status = '4' WHERE deferral_no=v_doc_key;
        ELSEIF v_src='status_change' THEN
            UPDATE status_change SET approval_status = '4' WHERE change_no=v_doc_key;
        ELSEIF v_src='room_booking' THEN
            UPDATE room_booking SET approval_status = '4' WHERE approval_no=v_doc_key;
        ELSEIF v_src='thesis_topic' THEN
            UPDATE thesis_topic SET approval_status = '4', pub_status = '1' WHERE topic_no=v_doc_key;
        ELSEIF v_src='thesis_material' THEN
            UPDATE thesis_material
               SET approval_status = '4', audit_result = '3', audit_opinion = p_opinion,
                   auditor_no = p_admin_no, audit_time = NOW(3)
             WHERE task_no=v_doc_key AND req_no=v_material_req;
        ELSE
            UPDATE thesis_change SET approval_status = '4' WHERE change_no=v_doc_key;
        END IF;
        IF v_biz='10' AND v_enroll IS NOT NULL THEN
            UPDATE grade_record SET entry_status='2'
             WHERE enroll_no=v_enroll AND grade_mark IN ('2','4') AND entry_status='3' AND pub_time IS NULL;
        ELSEIF v_biz='10' THEN
            UPDATE grade_record g JOIN enrollment e USING(enroll_no)
               SET g.entry_status='2'
             WHERE e.open_no=v_open AND g.grade_mark='1' AND g.entry_status='3' AND g.pub_time IS NULL;
        END IF;
    ELSEIF v_step = '1' THEN
        IF v_src='schedule_change' THEN
            UPDATE schedule_change SET approval_status='2', current_step='2' WHERE change_no=v_doc_key;
        ELSEIF v_src='exemption_apply' THEN
            UPDATE exemption_apply SET approval_status='2', current_step='2' WHERE exempt_no=v_doc_key;
        ELSEIF v_src='grade_review' THEN
            UPDATE grade_review SET approval_status='2', current_step='2' WHERE review_no=v_doc_key;
        ELSEIF v_src='grade_change' THEN
            UPDATE grade_change SET approval_status='2', current_step='2' WHERE grade_change_no=v_doc_key;
        ELSEIF v_src='grade_check' THEN
            UPDATE grade_check SET approval_status='2', current_step='2' WHERE grade_check_no=v_doc_key;
        ELSEIF v_src='exam_deferral' THEN
            UPDATE exam_deferral SET approval_status='2', current_step='2' WHERE deferral_no=v_doc_key;
        ELSEIF v_src='status_change' THEN
            UPDATE status_change SET approval_status='2', current_step='2' WHERE change_no=v_doc_key;
        ELSEIF v_src='room_booking' THEN
            UPDATE room_booking SET approval_status='2', current_step='2' WHERE approval_no=v_doc_key;
        ELSEIF v_src='thesis_topic' THEN
            UPDATE thesis_topic SET approval_status='2', current_step='2', pub_status='2' WHERE topic_no=v_doc_key;
        ELSEIF v_src='thesis_material' THEN
            UPDATE thesis_material SET approval_status='2', current_step='2'
             WHERE task_no=v_doc_key AND req_no=v_material_req;
        ELSE
            UPDATE thesis_change SET approval_status='2', current_step='2' WHERE change_no=v_doc_key;
        END IF;
    ELSE
        IF v_src='schedule_change' THEN
            UPDATE schedule_change SET approval_status='3' WHERE change_no=v_doc_key;
        ELSEIF v_src='exemption_apply' THEN
            UPDATE exemption_apply SET approval_status='3' WHERE exempt_no=v_doc_key;
        ELSEIF v_src='grade_review' THEN
            UPDATE grade_review SET approval_status='3' WHERE review_no=v_doc_key;
        ELSEIF v_src='grade_change' THEN
            UPDATE grade_change SET approval_status='3' WHERE grade_change_no=v_doc_key;
        ELSEIF v_src='grade_check' THEN
            UPDATE grade_check SET approval_status='3' WHERE grade_check_no=v_doc_key;
        ELSEIF v_src='exam_deferral' THEN
            UPDATE exam_deferral SET approval_status='3' WHERE deferral_no=v_doc_key;
        ELSEIF v_src='status_change' THEN
            UPDATE status_change SET approval_status='3' WHERE change_no=v_doc_key;
        ELSEIF v_src='room_booking' THEN
            UPDATE room_booking SET approval_status='3' WHERE approval_no=v_doc_key;
        ELSEIF v_src='thesis_topic' THEN
            UPDATE thesis_topic SET approval_status='3', pub_status='3' WHERE topic_no=v_doc_key;
        ELSEIF v_src='thesis_material' THEN
            UPDATE thesis_material
               SET approval_status='3', audit_result='2', audit_opinion=p_opinion,
                   auditor_no=p_admin_no, audit_time=NOW(3)
             WHERE task_no=v_doc_key AND req_no=v_material_req;
        ELSE
            UPDATE thesis_change SET approval_status='3' WHERE change_no=v_doc_key;
        END IF;

        -- 终审通过后联动业务单
        IF v_biz='10' AND v_enroll IS NOT NULL THEN
            UPDATE grade_record g JOIN v_current_assignment a ON a.exam_no=g.exam_no AND a.enroll_no=g.enroll_no
               SET g.pub_time=NOW(3)
             WHERE g.enroll_no=v_enroll AND a.open_no=v_open AND g.grade_mark IN ('2','4')
               AND g.entry_status='3' AND g.pub_time IS NULL AND g.total_score IS NOT NULL;
            IF ROW_COUNT()<>1 THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 待发布补缓考成绩不唯一或资格已失效';
            END IF;
        ELSEIF v_biz='5' THEN
            SELECT c.grade_change_no,c.grade_record_no,i.item_no,e.open_no,gs.rounding_rule
              INTO v_gc,v_record,v_item,v_open,v_round
              FROM grade_change c JOIN grade_record g USING(grade_record_no)
              JOIN enrollment e ON e.enroll_no=g.enroll_no
              JOIN grading_scheme gs ON gs.open_no=e.open_no
              JOIN grading_item i ON i.open_no=e.open_no AND i.included=1
               AND (c.item_no=i.item_no OR (c.item_no IS NULL AND i.weight_point=10000))
              JOIN grade_item_score s ON s.grade_record_no=c.grade_record_no AND s.item_no=i.item_no
              JOIN teaching_assignment ta ON ta.open_no=e.open_no AND ta.teacher_no=v_appl
             WHERE c.approval_no=p_approval_no AND g.pub_time IS NOT NULL AND e.status='1'
               AND c.effect_time IS NULL AND s.score=c.old_score
               AND (i.weight_point<>10000 OR g.total_score=c.old_score)
               AND c.new_score IS NOT NULL AND c.new_score<>c.old_score FOR UPDATE;
            IF v_gc IS NULL THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 原成绩或修改资格已变化';
            END IF;
            UPDATE grade_item_score s JOIN grade_change c ON c.grade_change_no=v_gc
               SET s.score=c.new_score
             WHERE s.grade_record_no=v_record AND s.item_no=v_item AND s.score=c.old_score;
            IF ROW_COUNT()<>1 THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 成绩项更新冲突';
            END IF;
            UPDATE grade_record SET total_score=f_weighted_score(v_record,v_open,v_round)
             WHERE grade_record_no=v_record;
            UPDATE grade_change SET effect_time=NOW(3) WHERE grade_change_no=v_gc;
            CALL sp_audit('grade_change',v_gc,'改分生效',p_admin_no,NULL);
        ELSEIF v_biz='9' AND v_src='thesis_change' THEN
            SELECT type, old_value, new_value, project_no
              INTO v_chg_type, v_oldv, v_newv, v_proj
              FROM thesis_change WHERE change_no=v_doc_key FOR UPDATE;
            SELECT topic_no, status INTO v_topic, v_status_proj
              FROM thesis_project WHERE project_no=v_proj FOR UPDATE;
            IF v_topic IS NULL OR v_status_proj<>'1' THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 毕设任务不存在或已不在进行中';
            END IF;
            IF v_chg_type='1' THEN
                IF v_newv IS NULL OR NOT JSON_VALID(v_newv) THEN
                    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 题目变更拟值格式无效';
                END IF;
                SET v_new_cn = COALESCE(JSON_UNQUOTE(JSON_EXTRACT(v_newv,'$.title_cn')),
                                        JSON_UNQUOTE(JSON_EXTRACT(v_newv,'$.title')));
                SET v_new_en = COALESCE(JSON_UNQUOTE(JSON_EXTRACT(v_newv,'$.title_en')),
                                        JSON_UNQUOTE(JSON_EXTRACT(v_newv,'$.english_title')));
                IF COALESCE(TRIM(v_new_cn),'')='' OR COALESCE(TRIM(v_new_en),'')='' THEN
                    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 题目变更缺乏完整中英文题名';
                END IF;
                SELECT title_cn, title_en INTO v_cur_cn, v_cur_en
                  FROM thesis_topic WHERE topic_no=v_topic FOR UPDATE;
                IF v_oldv IS NOT NULL AND JSON_VALID(v_oldv) THEN
                    SET v_old_cn = COALESCE(JSON_UNQUOTE(JSON_EXTRACT(v_oldv,'$.title_cn')),
                                            JSON_UNQUOTE(JSON_EXTRACT(v_oldv,'$.title')));
                    SET v_old_en = COALESCE(JSON_UNQUOTE(JSON_EXTRACT(v_oldv,'$.title_en')),
                                            JSON_UNQUOTE(JSON_EXTRACT(v_oldv,'$.english_title')));
                    IF (v_old_cn IS NOT NULL AND NOT (v_old_cn <=> v_cur_cn))
                       OR (v_old_en IS NOT NULL AND NOT (v_old_en <=> v_cur_en)) THEN
                        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 原题目已变化，需核对重提';
                    END IF;
                END IF;
                UPDATE thesis_topic SET title_cn=v_new_cn, title_en=v_new_en WHERE topic_no=v_topic;
                UPDATE thesis_change SET effect_time=NOW(3) WHERE change_no=v_doc_key;
            ELSEIF v_chg_type='2' THEN
                IF v_newv IS NULL OR NOT JSON_VALID(v_newv) THEN
                    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 导师变更拟值格式无效';
                END IF;
                SET v_target = COALESCE(JSON_UNQUOTE(JSON_EXTRACT(v_newv,'$.topic_no')),
                                        JSON_UNQUOTE(JSON_EXTRACT(v_newv,'$.new_topic_no')));
                IF COALESCE(TRIM(v_target),'')='' THEN
                    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 导师变更缺少目标课题';
                END IF;
                IF v_oldv IS NOT NULL AND JSON_VALID(v_oldv) THEN
                    SET v_old_topic = COALESCE(JSON_UNQUOTE(JSON_EXTRACT(v_oldv,'$.topic_no')),
                                               JSON_UNQUOTE(JSON_EXTRACT(v_oldv,'$.old_topic_no')));
                    IF v_old_topic IS NOT NULL AND v_old_topic<>v_topic THEN
                        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 原课题已变化，需核对重提';
                    END IF;
                ELSEIF v_oldv IS NOT NULL AND TRIM(v_oldv)<>'' AND v_oldv<>v_topic THEN
                    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 原课题已变化，需核对重提';
                END IF;
                SELECT YEAR(expect_grad_date) INTO v_student_year
                  FROM student_status WHERE student_no=v_appl AND status='1' FOR SHARE;
                SELECT capacity, grad_year INTO v_cap, v_topic_year
                  FROM thesis_topic WHERE topic_no=v_target FOR UPDATE;
                IF v_student_year IS NULL OR v_cap IS NULL OR v_topic_year<>v_student_year THEN
                    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 学生状态或目标课题届别不符';
                END IF;
                SELECT COUNT(*) INTO v_used FROM thesis_project
                 WHERE topic_no=v_target AND status<>'3' AND project_no<>v_proj FOR UPDATE;
                IF v_used>=v_cap THEN
                    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 目标课题容量已满';
                END IF;
                UPDATE thesis_project SET topic_no=v_target WHERE project_no=v_proj;
                UPDATE thesis_change SET effect_time=NOW(3) WHERE change_no=v_doc_key;
            ELSE
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 未知的毕设变更类型';
            END IF;
        ELSEIF v_biz='8' THEN
            CALL sp_book_approved(p_approval_no);
        ELSEIF v_biz='3' THEN
            UPDATE enrollment e JOIN exemption_apply x ON e.enroll_no=x.enroll_no
               SET e.exempt_flag=1
             WHERE x.approval_no=p_approval_no AND x.confirm_result='1' AND e.status='1'
               AND e.student_no=v_appl AND EXISTS (
                   SELECT 1 FROM teaching_assignment ta
                   WHERE ta.open_no=e.open_no AND ta.teacher_no=x.confirm_no);
            IF ROW_COUNT()<>1 THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 缺少有效修读或任课教师免听确认';
            END IF;
        ELSEIF v_biz='4' THEN
            SELECT x.exam_no,e.student_no INTO v_record,v_student
              FROM exam_deferral d JOIN enrollment e ON e.enroll_no=d.enroll_no
              JOIN exam_class ec ON ec.open_no=e.open_no AND ec.exam_no=d.exam_no
              JOIN exam_assignment ea ON ea.exam_no=ec.exam_no AND ea.enroll_no=e.enroll_no
              JOIN exam_schedule x ON x.exam_no=ec.exam_no
              JOIN timeslot t ON t.term_code=x.term_code AND t.period_no=x.start_period
             WHERE d.approval_no=p_approval_no AND e.status='1' AND e.student_no=v_appl
               AND x.status='2' AND TIMESTAMP(x.exam_date,t.start_time)>NOW(3) FOR UPDATE;
            IF v_record IS NULL THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_APPROVE: 原考场次无效或已开考';
            END IF;
        END IF;
    END IF;

    CALL sp_audit(v_src, CASE WHEN v_src='thesis_material' THEN CONCAT(v_doc_key,'/',v_material_req) ELSE v_doc_key END, '审批', p_admin_no, NULL);
END$$

-- ---------------------------------------------------------------------
-- 业务类型 7 只审批。到生效学期后逐单执行，原值冲突单独留存。
CREATE PROCEDURE sp_effect_status(IN p_change CHAR(30), IN p_staff CHAR(20))
effect: BEGIN
    DECLARE v_student CHAR(20);
    DECLARE v_type CHAR(20);
    DECLARE v_term VARCHAR(12);
    DECLARE v_snapshot TEXT;
    DECLARE v_target TEXT;
    DECLARE v_current TEXT;
    DECLARE v_from CHAR(1);
    DECLARE v_to CHAR(1);
    DECLARE v_affil TINYINT;
    DECLARE v_college CHAR(10);
    DECLARE v_major CHAR(20);
    DECLARE v_class VARCHAR(30);
    DECLARE v_grade INT;
    DECLARE v_final TINYINT;
    IF NOT EXISTS (SELECT 1 FROM admin WHERE staff_no=p_staff AND post='2'
                   AND data_scope='1' AND employ_status='1') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EFFECT: 仅教务处岗可生效';
    END IF;
    SELECT sc.student_no,sc.type_code,sc.effect_term,sc.old_snapshot,sc.new_value
      INTO v_student,v_type,v_term,v_snapshot,v_target
      FROM status_change sc JOIN term t ON t.term_code=sc.effect_term
     WHERE sc.change_no=p_change AND sc.effect_status='1' AND sc.approval_status='3'
       AND t.start_date<=(SELECT start_date FROM term WHERE current_flag=1) FOR UPDATE;
    IF v_student IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EFFECT: 异动尚未获准、未到期或已处理';
    END IF;
    SELECT college_code,major_code,class_no,current_grade,status
      INTO v_college,v_major,v_class,v_grade,v_from
      FROM student_status WHERE student_no=v_student FOR UPDATE;
    SET v_current=CONCAT('学院=',COALESCE(v_college,''),';专业=',COALESCE(v_major,''),
                         ';班级=',COALESCE(v_class,''),';年级=',COALESCE(v_grade,''),';状态=',v_from);
    IF NOT (v_snapshot <=> v_current) THEN
        UPDATE status_change SET effect_status='3' WHERE change_no=p_change;
        CALL sp_audit('status_change',p_change,'原值冲突',p_staff,NULL);
        LEAVE effect;
    END IF;
    SELECT r.to_status,t.change_affil,t.is_final INTO v_to,v_affil,v_final
      FROM change_rule r JOIN change_type t USING(type_code)
     WHERE r.type_code=v_type AND r.from_status=v_from;
    IF v_to IS NULL OR v_from IN ('4','5','6','7') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EFFECT: 当前学籍状态与异动类别不匹配';
    END IF;
    IF v_affil=1 THEN
        IF NOT JSON_VALID(COALESCE(v_target,'')) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EFFECT: 缺少结构化的目标归属';
        END IF;
        IF JSON_EXTRACT(v_target,'$.current_grade') IS NOT NULL THEN
            SET v_grade=CAST(JSON_UNQUOTE(JSON_EXTRACT(v_target,'$.current_grade')) AS SIGNED);
            IF v_grade<1 THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EFFECT: 目标年级无效';
            END IF;
        END IF;
        SET v_class=NULL;
        SELECT k.class_no,m.major_code,m.college_code INTO v_class,v_major,v_college
          FROM class k JOIN major m USING(major_code)
         WHERE k.class_no=JSON_UNQUOTE(JSON_EXTRACT(v_target,'$.class_no'))
           AND m.major_code=JSON_UNQUOTE(JSON_EXTRACT(v_target,'$.major_code'))
           AND m.college_code=JSON_UNQUOTE(JSON_EXTRACT(v_target,'$.college_code')) FOR SHARE;
        IF v_class IS NULL THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_EFFECT: 目标班级、专业与学院不匹配';
        END IF;
    END IF;
    UPDATE student_status SET status=v_to,effect_term=v_term,college_code=v_college,
           major_code=v_major,class_no=v_class,current_grade=v_grade,study_status=IF(v_final=1 OR v_to='2','2','1')
     WHERE student_no=v_student;
    UPDATE status_change SET effect_status='2',effect_time=NOW(3),effect_operator=p_staff
     WHERE change_no=p_change;
    CALL sp_audit('status_change',p_change,'异动生效',p_staff,NULL);
END$$

-- OC-08-09：按学生、课题、申请的顺序锁定。教师确认、建立任务、结束其他申请为同一事务。
CREATE PROCEDURE sp_confirm_topic(
    IN p_apply CHAR(30), IN p_teacher CHAR(20), IN p_result CHAR(1),
    IN p_opinion TEXT, OUT p_project CHAR(30)
)
BEGIN
    DECLARE v_student CHAR(20);
    DECLARE v_topic CHAR(30);
    DECLARE v_year INT;
    DECLARE v_capacity INT;
    DECLARE v_count INT;

    SET p_project=NULL;
    SELECT student_no,topic_no INTO v_student,v_topic FROM thesis_topic_apply WHERE apply_no=p_apply;
    SELECT YEAR(expect_grad_date) INTO v_year FROM student_status
     WHERE student_no=v_student AND status='1' FOR UPDATE;
    SELECT capacity INTO v_capacity FROM thesis_topic
     WHERE topic_no=v_topic AND grad_year=v_year AND tutor_no=p_teacher AND pub_status='3' FOR UPDATE;
    IF v_capacity IS NULL OR p_result IS NULL OR p_result NOT IN ('2','3')
       OR (@app_role='teacher' AND NOT (@app_login_no <=> p_teacher))
       OR NOT EXISTS (SELECT 1 FROM thesis_topic_apply
                       WHERE apply_no=p_apply AND student_no=v_student AND topic_no=v_topic
                         AND status='1' FOR UPDATE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_TOPIC: 申请、资格、导师或处理状态不匹配';
    END IF;

    IF p_result='2' THEN
        SELECT COUNT(*) INTO v_count FROM thesis_project p JOIN thesis_topic t USING(topic_no)
         WHERE p.student_no=v_student AND p.status<>'3' AND t.grad_year=v_year FOR UPDATE;
        IF v_count>0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_TOPIC: 该生本届已有有效任务';
        END IF;
        SELECT COUNT(*) INTO v_count FROM thesis_project
         WHERE topic_no=v_topic AND status<>'3' FOR UPDATE;
        IF v_count>=v_capacity THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_TOPIC: 课题容量已满';
        END IF;
    END IF;

    UPDATE thesis_topic_apply SET status=p_result,opinion=COALESCE(p_opinion,''),handle_time=CURDATE()
     WHERE apply_no=p_apply;
    IF p_result='2' THEN
        SET p_project=CONCAT('PJ',HEX(RANDOM_BYTES(14)));
        INSERT INTO thesis_project(project_no,student_no,topic_no,apply_no,status,confirm_date)
        VALUES(p_project,v_student,v_topic,p_apply,'1',CURDATE());
        UPDATE thesis_topic_apply a JOIN thesis_topic t USING(topic_no)
           SET a.status='5',a.handle_time=CURDATE()
         WHERE a.student_no=v_student AND a.status='1' AND t.grad_year=v_year;
    END IF;
    CALL sp_audit('thesis_topic_apply',p_apply,'处理选题',p_teacher,NULL);
END$$

-- 每人每批一次核算。学分以入学级对应的主修方案为准，独立于学生查分权限。
CREATE PROCEDURE sp_grad_audit(IN p_batch_no CHAR(30), IN p_staff_no CHAR(20))
BEGIN
    DECLARE term_start DATE;
    DECLARE term_count INT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        DROP TEMPORARY TABLE IF EXISTS tmp_grad_decision;
        RESIGNAL;
    END;
    IF NOT EXISTS (SELECT 1 FROM admin WHERE staff_no=p_staff_no AND post='2'
                   AND data_scope='1' AND employ_status='1') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_GRAD: 仅教务处岗可核算毕业资格';
    END IF;
    SELECT COUNT(*),MIN(start_date) INTO term_count,term_start FROM term WHERE current_flag=1;
    IF term_count<>1 OR term_start IS NULL OR COALESCE(TRIM(p_batch_no),'')='' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='SP_GRAD: 当前学期或批次号无效';
    END IF;

    -- 临时表统一固定问题清单和结论的读取时点，随本次调用释放。
    CREATE TEMPORARY TABLE tmp_grad_decision AS
    WITH cohort AS (
        SELECT ss.student_no,ss.major_code,s.enroll_year
        FROM student_status ss JOIN student s USING(student_no)
        WHERE ss.status='1' AND ss.expect_grad_date>=term_start
          AND ss.expect_grad_date<DATE_ADD(term_start,INTERVAL 12 MONTH)
    ), candidate AS (
        SELECT c.student_no,COUNT(p.program_no) AS versions,MIN(p.program_no) AS program_no
        FROM cohort c LEFT JOIN program_major m ON m.major_code=c.major_code AND m.is_primary=1
        LEFT JOIN program p ON p.program_no=m.program_no AND p.grade_year=c.enroll_year AND p.status='2'
        GROUP BY c.student_no
    ), assessment AS (
        SELECT c.student_no,c.versions,p.program_no,p.total_credits,p.req_major,p.req_limited,p.req_free,
               i.course_no,i.credits,i.is_thesis,r.name AS category,tp.total_score AS thesis_score,
               IF(i.is_thesis=1,COALESCE(tp.total_score>=60,0),v.course_no IS NOT NULL) AS passed
        FROM candidate c LEFT JOIN program p ON p.program_no=c.program_no
        LEFT JOIN program_item i ON i.program_no=c.program_no
        LEFT JOIN study_requirement r ON r.requirement_no=i.requirement_no
        LEFT JOIN v_passed_course v ON v.student_no=c.student_no AND v.course_no=i.course_no AND i.is_thesis=0
        LEFT JOIN (
            SELECT pr.student_no,MAX(pr.total_score) AS total_score
            FROM thesis_project pr JOIN thesis_topic tt USING(topic_no)
            JOIN student_status ss USING(student_no)
            WHERE tt.grad_year=YEAR(ss.expect_grad_date) AND pr.status='2'
              AND pr.pub_time<=NOW(3)
            GROUP BY pr.student_no HAVING COUNT(*)=1
        ) tp ON tp.student_no=c.student_no AND i.is_thesis=1
    ), credit AS (
        SELECT student_no,versions,program_no,total_credits,req_major,req_limited,req_free,
               COUNT(course_no) AS item_count,COUNT(DISTINCT course_no) AS course_count,
               SUM(is_thesis) AS thesis_items,MAX(thesis_score) AS thesis_score,
               SUM(IF(passed,credits,0)) AS earned,
               SUM(IF(category='必修课' AND NOT passed,1,0)) AS missing_core,
               SUM(IF(category='必修课' AND passed,credits,0)) AS core_credit,
               SUM(IF(category='专业选修课' AND passed,credits,0)) AS limited_credit,
               SUM(IF(category='通识选修课' AND passed,credits,0)) AS free_credit
        FROM assessment
        GROUP BY student_no,versions,program_no,total_credits,req_major,req_limited,req_free
    )
    SELECT b.*,
           CASE WHEN versions<>1 THEN '适用主修方案缺失或不唯一'
                WHEN item_count=0 OR item_count<>course_count THEN '方案条目缺失或重复'
                WHEN thesis_items>1 THEN '方案存在多个毕设认定条目'
                WHEN thesis_items=1 AND thesis_score IS NULL THEN '本届毕设尚未完成或未发布'
                WHEN EXISTS (
                    SELECT 1 FROM enrollment e JOIN teaching_class tc USING(open_no)
                    LEFT JOIN grade_record g USING(enroll_no)
                    WHERE e.student_no=b.student_no AND e.status='1'
                      AND NOT EXISTS (SELECT 1 FROM program_item pi WHERE pi.program_no=b.program_no
                                      AND pi.course_no=e.course_no AND pi.is_thesis=1)
                      AND (g.pub_time IS NULL OR g.pub_time>NOW(3) OR (g.grade_mark IN ('1','2','3','4') AND g.total_score IS NULL))
                      AND (g.grade_record_no IS NOT NULL OR tc.status='5')
                ) THEN '存在未发布或缺失的成绩'
           END AS issue,
           CASE WHEN earned>=total_credits AND missing_core=0 AND (thesis_items=0 OR thesis_score>=60)
                  AND core_credit>=COALESCE(req_major,0) AND limited_credit>=COALESCE(req_limited,0)
                  AND free_credit>=COALESCE(req_free,0)
                THEN '毕业' ELSE '不毕业' END AS conclusion
    FROM credit b;

    -- 同一批号重试保留已形成的正式结论。复审使用新批号。
    INSERT INTO grad_audit
        (student_no,batch_no,required_credits,earned_credits,audit_conclusion,auditor_no,audit_time,remark)
    SELECT d.student_no,p_batch_no,d.total_credits,d.earned,d.conclusion,p_staff_no,NOW(),
           CONCAT('培养方案 ',d.program_no,'，未通过必修课 ',d.missing_core,' 门')
    FROM tmp_grad_decision d WHERE d.issue IS NULL
      AND NOT EXISTS (SELECT 1 FROM grad_audit ga WHERE ga.batch_no=p_batch_no AND ga.student_no=d.student_no);
    CALL sp_audit('grad_audit',p_batch_no,'毕业核算',p_staff_no,NULL);
    SELECT student_no,issue FROM tmp_grad_decision WHERE issue IS NOT NULL ORDER BY student_no;
    DROP TEMPORARY TABLE tmp_grad_decision;
END$$

-- ---------------------------------------------------------------------
-- 13. sp_reconcile_count 名额核对：把已选人数与修读计数对一遍，差异写日志（6.1.3）
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_reconcile_count(OUT p_diff INT)
BEGIN
    SELECT COUNT(*) INTO p_diff
      FROM teaching_class tc
     WHERE IFNULL(tc.selected_count, 0) <> (
               SELECT COUNT(*) FROM enrollment e
                WHERE e.open_no = tc.open_no AND e.status = '1');

    IF p_diff > 0 THEN
        CALL sp_audit('teaching_class', 'ALL', '名额核对', @app_login_no, NULL);
    END IF;
END$$

DELIMITER ;

