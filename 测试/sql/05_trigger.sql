-- =====================================================================
-- 触发器：拦截非法更新与删除（设计说明书 6.1.6 的 trg_*_immutable 一类）
-- 约束编号对应表 6-3：C19 同一查卷目标至多一项在办、C20 审批留痕只追加、
-- C21 已发布／已审对象不得覆盖原值、C26 缓考标记须有获准依据、C17 评教分制
-- =====================================================================
SET NAMES utf8mb4;

DROP TRIGGER IF EXISTS trg_approval_step_no_update;
DROP TRIGGER IF EXISTS trg_approval_step_no_delete;
DROP TRIGGER IF EXISTS trg_course_approval_step_no_update;
DROP TRIGGER IF EXISTS trg_course_approval_step_no_delete;
DROP TRIGGER IF EXISTS trg_grade_approval_step_no_update;
DROP TRIGGER IF EXISTS trg_grade_approval_step_no_delete;
DROP TRIGGER IF EXISTS trg_exam_approval_step_no_update;
DROP TRIGGER IF EXISTS trg_exam_approval_step_no_delete;
DROP TRIGGER IF EXISTS trg_status_approval_step_no_update;
DROP TRIGGER IF EXISTS trg_status_approval_step_no_delete;
DROP TRIGGER IF EXISTS trg_resource_approval_step_no_update;
DROP TRIGGER IF EXISTS trg_resource_approval_step_no_delete;
DROP TRIGGER IF EXISTS trg_thesis_approval_step_no_update;
DROP TRIGGER IF EXISTS trg_thesis_approval_step_no_delete;
DROP TRIGGER IF EXISTS trg_grade_record_pub_lock;
DROP TRIGGER IF EXISTS trg_thesis_material_audited;
DROP TRIGGER IF EXISTS trg_thesis_change_final;
DROP TRIGGER IF EXISTS trg_teaching_class_redundancy;
DROP TRIGGER IF EXISTS trg_grade_check_no_dup;
DROP TRIGGER IF EXISTS trg_grade_record_defer_basis;
DROP TRIGGER IF EXISTS trg_grade_record_defer_basis_upd;
DROP TRIGGER IF EXISTS trg_review_result_validate;

DROP TRIGGER IF EXISTS trg_plan_identity;
DROP TRIGGER IF EXISTS trg_class_plan_insert;
DROP TRIGGER IF EXISTS trg_enrollment_identity;
DROP TRIGGER IF EXISTS trg_enrollment_update;
DROP TRIGGER IF EXISTS trg_topic_eligibility;
DROP TRIGGER IF EXISTS trg_project_eligibility;
DROP TRIGGER IF EXISTS trg_review_result_immutable;
DELIMITER $$

-- C19：同一成绩记录（同一成绩项）至多一条在办查卷申请
CREATE TRIGGER trg_grade_check_no_dup
BEFORE INSERT ON grade_check
FOR EACH ROW
BEGIN
    DECLARE v_dup INT DEFAULT 0;
    DECLARE v_record CHAR(30);
    SELECT grade_record_no INTO v_record FROM grade_record WHERE grade_record_no=NEW.grade_record_no FOR UPDATE;
    SELECT COUNT(*) INTO v_dup
      FROM grade_check gc
     WHERE gc.grade_record_no = NEW.grade_record_no
       AND IFNULL(gc.item_no, -1) = IFNULL(NEW.item_no, -1)
       AND gc.approval_status IN ('1', '2');
    IF v_dup > 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'TRG: 同一成绩项已有在办的查卷申请，至多一项进行中';
    END IF;
END$$

-- C26：打缓考标记须有该修读的获准缓考申请
CREATE TRIGGER trg_grade_record_defer_basis
BEFORE INSERT ON grade_record
FOR EACH ROW
BEGIN
    DECLARE v_ok INT DEFAULT 0;
    IF NEW.grade_mark = '4' THEN
        SELECT COUNT(*) INTO v_ok
          FROM exam_deferral d
          JOIN enrollment e ON e.enroll_no=d.enroll_no AND e.status='1'
          JOIN exam_class ec ON ec.exam_no=d.exam_no AND ec.open_no=e.open_no
         WHERE d.enroll_no=NEW.enroll_no AND d.approval_status='3';
        IF v_ok = 0 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'TRG: 缓考标记须有获准的缓考申请，不得单独落库';
        END IF;
    END IF;
END$$

-- C26：缓考标记改为缓考时同样校验获准依据
CREATE TRIGGER trg_grade_record_defer_basis_upd
BEFORE UPDATE ON grade_record
FOR EACH ROW
BEGIN
    DECLARE v_ok_u INT DEFAULT 0;
    IF NEW.grade_mark = '4' AND NOT (NEW.grade_mark <=> OLD.grade_mark) THEN
        SELECT COUNT(*) INTO v_ok_u
          FROM exam_deferral d
          JOIN enrollment e ON e.enroll_no=d.enroll_no AND e.status='1'
          JOIN exam_class ec ON ec.exam_no=d.exam_no AND ec.open_no=e.open_no
         WHERE d.enroll_no=NEW.enroll_no AND d.approval_status='3';
        IF v_ok_u = 0 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'TRG: 缓考标记须有获准的缓考申请，不得单独落库';
        END IF;
    END IF;
END$$

-- C17／C22：评教结果逐题校验题型、分制与选项，并核对修读、教师、批次和必答指标
CREATE TRIGGER trg_review_result_validate
BEFORE INSERT ON review_result
FOR EACH ROW
BEGIN
    DECLARE v_status CHAR(1);
    DECLARE v_open CHAR(10);
    DECLARE v_term VARCHAR(12);
    SELECT e.status,e.open_no,e.term_code INTO v_status,v_open,v_term
    FROM enrollment e WHERE e.enroll_no=NEW.enroll_no;
    IF v_status IS NULL OR v_status<>'1' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'TRG: 评教结果的指标、批次、时间或教学班不匹配';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM teaching_assignment ta
                   WHERE ta.open_no=v_open AND ta.teacher_no=NEW.teacher_no)
       OR NOT EXISTS (SELECT 1 FROM review_batch b
                      WHERE b.batch_no=NEW.batch_no AND b.type='1' AND b.term_code=v_term
                        AND DATE(NEW.submit_time) BETWEEN b.start_date AND b.end_date) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'TRG: 评教结果的指标、批次、时间或教学班不匹配';
    END IF;
    IF NEW.answers IS NULL OR JSON_TYPE(NEW.answers)<>'ARRAY' OR JSON_LENGTH(NEW.answers)=0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 评教结果缺少逐题答案';
    END IF;
    IF EXISTS (
        SELECT 1 FROM JSON_TABLE(NEW.answers,'$[*]' COLUMNS(
            item_code VARCHAR(64) PATH '$.item_code')) j
        LEFT JOIN review_item i ON i.batch_no=NEW.batch_no AND i.item_code=j.item_code
        WHERE i.item_code IS NULL
    ) OR EXISTS (
        SELECT 1 FROM JSON_TABLE(NEW.answers,'$[*]' COLUMNS(
            item_code VARCHAR(64) PATH '$.item_code')) j
        GROUP BY j.item_code HAVING COUNT(*)>1
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'TRG: 评教结果的指标、批次或题目归属不匹配';
    END IF;
    IF EXISTS (
        SELECT 1 FROM JSON_TABLE(NEW.answers,'$[*]' COLUMNS(
            item_code VARCHAR(64) PATH '$.item_code',
            num_score DECIMAL(5,1) PATH '$.num_score',
            opt_answer VARCHAR(100) PATH '$.opt_answer',
            text_answer TEXT PATH '$.text_answer')) j
        JOIN review_item i ON i.batch_no=NEW.batch_no AND i.item_code=j.item_code
        WHERE (j.num_score IS NOT NULL)+(j.opt_answer IS NOT NULL)+(j.text_answer IS NOT NULL)<>1
           OR (i.item_type='1' AND j.num_score IS NULL)
           OR (i.item_type='2' AND j.opt_answer IS NULL)
           OR (i.item_type='3' AND COALESCE(TRIM(j.text_answer),'')='')
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 答案与题型不符';
    END IF;
    IF EXISTS (
        SELECT 1 FROM JSON_TABLE(NEW.answers,'$[*]' COLUMNS(
            item_code VARCHAR(64) PATH '$.item_code',
            num_score DECIMAL(5,1) PATH '$.num_score')) j
        JOIN review_item i ON i.batch_no=NEW.batch_no AND i.item_code=j.item_code
        WHERE j.num_score IS NOT NULL AND i.value_range LIKE '%-%'
          AND (j.num_score < CAST(SUBSTRING_INDEX(i.value_range,'-',1) AS DECIMAL(5,1))
            OR j.num_score > CAST(SUBSTRING_INDEX(i.value_range,'-',-1) AS DECIMAL(5,1)))
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'TRG: 评教得分超出该指标声明的分制';
    END IF;
    -- 选项答案的取值随问卷而定，写死值域没有意义，按指标声明的选项集合校验
    IF EXISTS (
        SELECT 1 FROM JSON_TABLE(NEW.answers,'$[*]' COLUMNS(
            item_code VARCHAR(64) PATH '$.item_code',
            opt_answer VARCHAR(100) PATH '$.opt_answer')) j
        JOIN review_item i ON i.batch_no=NEW.batch_no AND i.item_code=j.item_code
        WHERE j.opt_answer IS NOT NULL AND i.options IS NOT NULL
          AND LOCATE(CONCAT('|',j.opt_answer,'|'),CONCAT('|',i.options,'|'))=0
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'TRG: 评教选项答案不在该指标声明的选项集合内';
    END IF;
    IF EXISTS (
        SELECT 1 FROM review_item i
        WHERE i.batch_no=NEW.batch_no AND i.required_flag='1'
          AND NOT EXISTS (
            SELECT 1 FROM JSON_TABLE(NEW.answers,'$[*]' COLUMNS(
                item_code VARCHAR(64) PATH '$.item_code')) j
            WHERE j.item_code=i.item_code)
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 评教结果缺少必答指标';
    END IF;
END$$

-- C22：已提交的评教结果不得覆盖
CREATE TRIGGER trg_review_result_immutable BEFORE UPDATE ON review_result FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 已提交评教结果不得覆盖';
END$$

CREATE TRIGGER trg_course_approval_step_no_update
BEFORE UPDATE ON course_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许修改';
END$$

CREATE TRIGGER trg_course_approval_step_no_delete
BEFORE DELETE ON course_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许删除';
END$$

CREATE TRIGGER trg_grade_approval_step_no_update
BEFORE UPDATE ON grade_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许修改';
END$$

CREATE TRIGGER trg_grade_approval_step_no_delete
BEFORE DELETE ON grade_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许删除';
END$$

CREATE TRIGGER trg_exam_approval_step_no_update
BEFORE UPDATE ON exam_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许修改';
END$$

CREATE TRIGGER trg_exam_approval_step_no_delete
BEFORE DELETE ON exam_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许删除';
END$$

CREATE TRIGGER trg_status_approval_step_no_update
BEFORE UPDATE ON status_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许修改';
END$$

CREATE TRIGGER trg_status_approval_step_no_delete
BEFORE DELETE ON status_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许删除';
END$$

CREATE TRIGGER trg_resource_approval_step_no_update
BEFORE UPDATE ON resource_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许修改';
END$$

CREATE TRIGGER trg_resource_approval_step_no_delete
BEFORE DELETE ON resource_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许删除';
END$$

CREATE TRIGGER trg_thesis_approval_step_no_update
BEFORE UPDATE ON thesis_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许修改';
END$$

CREATE TRIGGER trg_thesis_approval_step_no_delete
BEFORE DELETE ON thesis_approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 分域审批记录只可追加，不允许删除';
END$$

-- C21：已发布成绩的身份列与发布时间不得改写（总评由改分过程按审批结果写入，不拦）
CREATE TRIGGER trg_grade_record_pub_lock
BEFORE UPDATE ON grade_record
FOR EACH ROW
BEGIN
    IF OLD.pub_time IS NOT NULL THEN
        IF NOT (NEW.pub_time <=> OLD.pub_time) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 已发布成绩的发布时间不可改写';
        END IF;
        IF NOT (NEW.exam_no <=> OLD.exam_no)
           OR NOT (NEW.enroll_no <=> OLD.enroll_no)
           OR NOT (NEW.grade_mark <=> OLD.grade_mark)
           OR NOT (NEW.grade_record_no <=> OLD.grade_record_no) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 已发布成绩的身份列不可改写';
        END IF;
    END IF;
END$$

-- C21：已审阶段提交的文件列不得覆盖
CREATE TRIGGER trg_thesis_material_audited
BEFORE UPDATE ON thesis_material
FOR EACH ROW
BEGIN
    IF OLD.audit_result = '2' THEN
        IF NOT (NEW.storage_uri <=> OLD.storage_uri) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 已审阶段提交的文件不得覆盖，需重新提交';
        END IF;
    END IF;
END$$

-- C21：已终审变更单的原值列不得改写
CREATE TRIGGER trg_thesis_change_final
BEFORE UPDATE ON thesis_change
FOR EACH ROW
BEGIN
    IF OLD.approval_status = '3' AND NOT (NEW.old_value <=> OLD.old_value) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 已终审变更单的原值列不可改写';
    END IF;
END$$

-- 计划、教学班和修读中的课程与学期必须指向同一事实。
CREATE TRIGGER trg_plan_identity BEFORE UPDATE ON plan FOR EACH ROW
BEGIN
    IF (OLD.course_no<>NEW.course_no OR OLD.term_code<>NEW.term_code)
       AND EXISTS (SELECT 1 FROM teaching_class WHERE plan_no=OLD.plan_no FOR SHARE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 已派生教学班的计划不能更换课程或学期';
    END IF;
END$$

CREATE TRIGGER trg_class_plan_insert BEFORE INSERT ON teaching_class FOR EACH ROW
BEGIN
    IF NOT EXISTS (SELECT 1 FROM plan WHERE plan_no=NEW.plan_no
                   AND course_no=NEW.course_no AND term_code=NEW.term_code FOR SHARE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 教学班与开课计划不一致';
    END IF;
END$$

CREATE TRIGGER trg_teaching_class_redundancy BEFORE UPDATE ON teaching_class FOR EACH ROW
BEGIN
    IF (NEW.plan_no<>OLD.plan_no OR NEW.course_no<>OLD.course_no OR NEW.term_code<>OLD.term_code)
       AND (NOT EXISTS (SELECT 1 FROM plan WHERE plan_no=NEW.plan_no
                        AND course_no=NEW.course_no AND term_code=NEW.term_code FOR SHARE)
            OR NEW.course_no<>OLD.course_no OR NEW.term_code<>OLD.term_code) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 教学班不能更换课程、学期或引用不匹配的计划';
    END IF;
    IF NEW.capacity>OLD.capacity AND EXISTS (
        SELECT 1 FROM class_session s JOIN room r
          ON r.building_code=s.building_code AND r.room_no=s.room_no
        WHERE s.open_no=OLD.open_no AND s.status='1' AND r.capacity<NEW.capacity FOR SHARE
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 扩容超过现有教室容量';
    END IF;
END$$

CREATE TRIGGER trg_enrollment_identity BEFORE INSERT ON enrollment FOR EACH ROW
BEGIN
    IF NOT EXISTS (SELECT 1 FROM teaching_class WHERE open_no=NEW.open_no
                   AND term_code=NEW.term_code AND course_no=NEW.course_no FOR SHARE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 修读与教学班课程学期不一致';
    END IF;
END$$

CREATE TRIGGER trg_enrollment_update BEFORE UPDATE ON enrollment FOR EACH ROW
BEGIN
    IF NEW.student_no<>OLD.student_no OR NEW.open_no<>OLD.open_no OR NEW.course_no<>OLD.course_no
       OR NEW.term_code<>OLD.term_code OR NEW.window_no<>OLD.window_no
       OR (OLD.status='2' AND NEW.status='1') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 修读身份固定，退后重选须建立新记录';
    END IF;
END$$

-- 学生和题目是确认时的两个互斥资源，任何写入方均需核对申请、届别和余量。
CREATE TRIGGER trg_topic_eligibility BEFORE INSERT ON thesis_topic_apply FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM student_status ss JOIN thesis_topic t ON t.grad_year=YEAR(ss.expect_grad_date)
        WHERE ss.student_no=NEW.student_no AND ss.status='1'
          AND t.topic_no=NEW.topic_no AND t.pub_status='3' FOR SHARE
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 仅在读学生可以申请本届已发布课题';
    END IF;
END$$

CREATE TRIGGER trg_project_eligibility BEFORE INSERT ON thesis_project FOR EACH ROW
BEGIN
    DECLARE v_year INT;
    DECLARE v_capacity INT;
    SELECT YEAR(expect_grad_date) INTO v_year FROM student_status
     WHERE student_no=NEW.student_no AND status='1' FOR UPDATE;
    SELECT capacity INTO v_capacity FROM thesis_topic
     WHERE topic_no=NEW.topic_no AND grad_year=v_year AND pub_status='3' FOR UPDATE;
    IF v_capacity IS NULL OR NOT EXISTS (
        SELECT 1 FROM thesis_topic_apply WHERE apply_no=NEW.apply_no AND status='2'
          AND student_no=NEW.student_no AND topic_no=NEW.topic_no FOR SHARE
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 申请、学生、课题或届别不一致';
    END IF;
    IF NEW.status<>'3' AND EXISTS (
        SELECT 1 FROM thesis_project p JOIN thesis_topic t USING(topic_no)
        WHERE p.student_no=NEW.student_no AND t.grad_year=v_year AND p.status<>'3'
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 学生本届已有毕设任务';
    END IF;
    IF NEW.status<>'3' AND (SELECT COUNT(*) FROM thesis_project
        WHERE topic_no=NEW.topic_no AND status<>'3')>=v_capacity THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 课题容量已满';
    END IF;
END$$

DELIMITER ;
