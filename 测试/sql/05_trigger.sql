-- =====================================================================
-- 触发器：拦截非法更新与删除（设计说明书 6.1.6 的 trg_*_immutable 一类）
-- 约束编号对应表 6-3：C19 同一查卷目标至多一项在办、C20 审批留痕只追加、
-- C21 已发布／已审对象不得覆盖原值、C26 缓考标记须有获准依据、C17 评教分制
-- =====================================================================
SET NAMES utf8mb4;

DROP TRIGGER IF EXISTS trg_approval_step_no_update;
DROP TRIGGER IF EXISTS trg_approval_step_no_delete;
DROP TRIGGER IF EXISTS trg_grade_record_pub_lock;
DROP TRIGGER IF EXISTS trg_thesis_material_audited;
DROP TRIGGER IF EXISTS trg_thesis_change_final;
DROP TRIGGER IF EXISTS trg_teaching_class_redundancy;
DROP TRIGGER IF EXISTS trg_grade_check_no_dup;
DROP TRIGGER IF EXISTS trg_grade_record_defer_basis;
DROP TRIGGER IF EXISTS trg_grade_record_defer_basis_upd;
DROP TRIGGER IF EXISTS trg_review_answer_item_range;

DROP TRIGGER IF EXISTS trg_plan_identity;
DROP TRIGGER IF EXISTS trg_class_plan_insert;
DROP TRIGGER IF EXISTS trg_enrollment_identity;
DROP TRIGGER IF EXISTS trg_enrollment_update;
DROP TRIGGER IF EXISTS trg_topic_eligibility;
DROP TRIGGER IF EXISTS trg_project_eligibility;
DROP TRIGGER IF EXISTS trg_review_answer_immutable;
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
      JOIN approval a ON a.approval_no = gc.approval_no
     WHERE gc.grade_record_no = NEW.grade_record_no
       AND IFNULL(gc.item_no, -1) = IFNULL(NEW.item_no, -1)
       AND a.status IN ('1', '2');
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
          JOIN approval a ON a.approval_no = d.approval_no
         JOIN enrollment e ON e.enroll_no=d.enroll_no AND e.status='1'
          JOIN exam_class ec ON ec.exam_no=d.exam_no AND ec.open_no=e.open_no
         WHERE d.enroll_no=NEW.enroll_no AND a.biz_type='4' AND a.status='3'
           AND a.applicant_no=e.student_no;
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
          JOIN approval a ON a.approval_no = d.approval_no
         JOIN enrollment e ON e.enroll_no=d.enroll_no AND e.status='1'
          JOIN exam_class ec ON ec.exam_no=d.exam_no AND ec.open_no=e.open_no
         WHERE d.enroll_no=NEW.enroll_no AND a.biz_type='4' AND a.status='3'
           AND a.applicant_no=e.student_no;
        IF v_ok_u = 0 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'TRG: 缓考标记须有获准的缓考申请，不得单独落库';
        END IF;
    END IF;
END$$

-- C17：数值型评教得分落在该指标声明的分制内（review_item.value_range 形如 1-5）
CREATE TRIGGER trg_review_answer_item_range
BEFORE INSERT ON review_answer
FOR EACH ROW
BEGIN
    DECLARE v_range VARCHAR(10);
    DECLARE v_low   DECIMAL(5,1);
    DECLARE v_high  DECIMAL(5,1);
    DECLARE v_options TEXT;
    DECLARE v_type CHAR(1);
    SELECT i.item_type INTO v_type
    FROM review_sheet h JOIN review_item i ON i.batch_no=h.batch_no AND i.item_code=NEW.item_code
    JOIN review_batch b ON b.batch_no=h.batch_no JOIN teaching_class tc ON tc.open_no=h.open_no
    WHERE h.answer_no=NEW.answer_no AND tc.term_code=b.term_code
      AND DATE(h.submit_time) BETWEEN b.start_date AND b.end_date;
    IF v_type IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 答卷的指标、批次、时间或教学班不匹配';
    END IF;
    IF (NEW.num_score IS NOT NULL)+(NEW.opt_answer IS NOT NULL)+(NEW.text_answer IS NOT NULL)<>1
       OR (v_type='1' AND NEW.num_score IS NULL) OR (v_type='2' AND NEW.opt_answer IS NULL)
       OR (v_type='3' AND COALESCE(TRIM(NEW.text_answer),'')='') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 答案与题型不符';
    END IF;
    IF NEW.num_score IS NOT NULL THEN
        SELECT value_range INTO v_range FROM review_item WHERE item_code = NEW.item_code;
        IF v_range LIKE '%-%' THEN
            SET v_low  = CAST(SUBSTRING_INDEX(v_range, '-', 1) AS DECIMAL(5,1));
            SET v_high = CAST(SUBSTRING_INDEX(v_range, '-', -1) AS DECIMAL(5,1));
            IF NEW.num_score < v_low OR NEW.num_score > v_high THEN
                SIGNAL SQLSTATE '45000'
                    SET MESSAGE_TEXT = 'TRG: 评教得分超出该指标声明的分制';
            END IF;
        END IF;
    END IF;
    -- 选项答案的取值随问卷而定，写死值域没有意义，按指标声明的选项集合校验
    IF NEW.opt_answer IS NOT NULL THEN
        SELECT options INTO v_options FROM review_item WHERE item_code = NEW.item_code;
        IF v_options IS NOT NULL
           AND LOCATE(CONCAT('|',NEW.opt_answer,'|'),CONCAT('|',v_options,'|'))=0 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'TRG: 评教选项答案不在该指标声明的选项集合内';
        END IF;
    END IF;
END$$

-- C20：审批记录只追加不可改删
CREATE TRIGGER trg_review_answer_immutable BEFORE UPDATE ON review_answer FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='TRG: 已提交答卷不得覆盖';
END$$

CREATE TRIGGER trg_approval_step_no_update
BEFORE UPDATE ON approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 审批记录只可追加，不允许修改';
END$$

CREATE TRIGGER trg_approval_step_no_delete
BEFORE DELETE ON approval_step
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 审批记录只可追加，不允许删除';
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
        IF NOT (NEW.storage_uri <=> OLD.storage_uri)
           OR NOT (NEW.checksum <=> OLD.checksum)
           OR NOT (NEW.file_name <=> OLD.file_name) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'TRG: 已审阶段提交的文件不得覆盖，需重新提交';
        END IF;
    END IF;
END$$

-- C21：已终审变更单的原值列不得改写
CREATE TRIGGER trg_thesis_change_final
BEFORE UPDATE ON thesis_change
FOR EACH ROW
BEGIN
    DECLARE v_approval CHAR(1) DEFAULT NULL;
    SELECT status INTO v_approval FROM approval WHERE approval_no = OLD.approval_no;
    IF v_approval = '3' AND NOT (NEW.old_value <=> OLD.old_value) THEN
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
        SELECT 1 FROM timeslot_occupancy o JOIN room r ON o.resource_id=CONCAT(r.building_code,'-',r.room_no)
        WHERE o.source_doc_no=OLD.open_no AND o.term_code=OLD.term_code AND o.resource_type='1'
          AND o.status='1' AND o.source_type IN ('1','4') AND r.capacity<NEW.capacity FOR SHARE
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
