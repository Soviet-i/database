-- =====================================================================
-- 考试、评教、毕设、教室四个模块用例
-- =====================================================================
SET NAMES utf8mb4;
-- 会话身份：用例以教务处岗身份查询，视图按身份裁剪行（6.3）
SET @app_role = 'admin';
SET timestamp=UNIX_TIMESTAMP('2026-12-15 12:00:00');
START TRANSACTION;

-- ---------------------------------------------------------------- 考试安排
INSERT INTO exam_schedule (exam_no, name, type, term_code, exam_stage, exam_date,
                           start_period, end_period, status, revision)
VALUES ('EXTEST01', '数据挖掘导论期末考试', '1', '2025-2026-2', '3', '2026-06-26', 3, 4, '1', 1),
       ('EXTEST02', '软件工程期末考试', '1', '2025-2026-2', '3', '2026-06-26', 3, 4, '1', 1);
INSERT INTO exam_class (exam_no, open_no)
VALUES ('EXTEST01', 'OP2520002'), ('EXTEST02', 'OP2520003');

CALL t_case('KS-01', '考试', 'C16', '考试-安排考试',
    '给某学期的一门课程安排考试',
    '考场与监考写入，考试状态转为已发布，教室、监考教师各一条及 8 位学生应考分配');
CALL sp_exam_arrange('EXTEST01', '1', 'B', '201', 'T006', 3, 4);
CALL p_assert_eq('KS-01',
    (SELECT CONCAT(
        (SELECT status FROM exam_schedule WHERE exam_no = 'EXTEST01'), '/',
        (SELECT COUNT(*) FROM exam_room WHERE exam_no = 'EXTEST01'), '/',
        (SELECT COUNT(*) FROM exam_invigilator WHERE exam_no = 'EXTEST01'), '/',
        (SELECT COUNT(*) FROM exam_assignment WHERE exam_no = 'EXTEST01'))),
    '2/1/1/8', '一场一室、一名监考、八名学生');

CALL t_case('KS-02', '考试', 'C15', '考试-安排考试',
    '同一时段把另一场考试排进已被占用的教室',
    '被拒绝，考场时间冲突');
CALL p_assert_error('KS-02', 1644, 'SP_EXAM',
    'CALL sp_exam_arrange(''EXTEST02'', ''1'', ''B'', ''201'', ''T002'', 3, 4)',
    'B201 在同一日期同一节次已被 EXTEST01 占用');

CALL t_case('KS-03', '考试', 'C15', '考试-安排考试',
    '考场空闲但监考教师在同一时段已有监考',
    '被拒绝，监考教师冲突');
SAVEPOINT sp_exam_teacher;
CALL p_assert_error('KS-03', 1644, 'SP_EXAM',
    'CALL sp_exam_arrange(''EXTEST02'', ''1'', ''A'', ''103'', ''T006'', 3, 4)',
    '周海涛同一时段已在 B201 监考');
ROLLBACK TO SAVEPOINT sp_exam_teacher;

CALL t_case('KS-04', '考试', 'C16', '考试-安排考试',
    '把 8 人的考试排进 5 座的教室',
    '被拒绝，考场容量不足');
CALL p_assert_error('KS-04', 1644, '容量不足',
    'CALL sp_exam_arrange(''EXTEST02'', ''1'', ''A'', ''104'', ''T002'', 3, 4)',
    'A104 只有 5 个座位');

CALL t_case('KS-05', '考试', '', '考试-排考事务失败',
    '排考在第二步失败时整笔回滚',
    '应考分配与考场不落库，考试仍是草稿状态');
SAVEPOINT sp_exam_fail;
CALL p_try('CALL sp_exam_arrange(''EXTEST02'', ''1'', ''A'', ''103'', ''T006'', 3, 4)', @ks05a);
ROLLBACK TO SAVEPOINT sp_exam_fail;
CALL p_assert_eq('KS-05',
    CONCAT(@ks05a, '/',
           (SELECT CONCAT(
               (SELECT COUNT(*) FROM exam_assignment
                 WHERE exam_no = 'EXTEST02'), '/',
               (SELECT COUNT(*) FROM exam_room WHERE exam_no = 'EXTEST02'), '/',
               (SELECT status FROM exam_schedule WHERE exam_no = 'EXTEST02')))),
    '1/0/0/1', '监考教师冲突导致排考失败，回滚后无应考分配与考场残留，考试仍为草稿');

-- ---------------------------------------------------------------- 考表与名单
CALL t_case('KS-06', '考试', '', '考试-学生考表',
    '学生查询某个学期的个人考表',
    '张伟 2025-2026-1 有 2 场考试，日期分别为 1 月 5 日与 1 月 7 日');
CALL p_assert_eq('KS-06',
    (SELECT CONCAT(COUNT(DISTINCT ex.exam_no), '/',
                   GROUP_CONCAT(DISTINCT DATE_FORMAT(ex.exam_date, '%m-%d') ORDER BY ex.exam_date))
       FROM v_exam_students ex WHERE ex.student_no='S2023001' AND ex.term_code='2025-2026-1'),
    '2/01-05,01-07', '两场考试，与所选课程对应');

CALL t_case('KS-07', '考试', '', '考试-教师考表',
    '教师查询某个学期个人教授课程的考表',
    '王慧敏 2025-2026-1 教两门课，只有数据库一门安排考试，因此考表 1 场');
CALL p_assert_eq('KS-07',
    (SELECT CONCAT(COUNT(DISTINCT ex.exam_no), '/', COUNT(DISTINCT ta.open_no))
       FROM teaching_assignment ta
       JOIN exam_class ec ON ec.open_no = ta.open_no
       JOIN exam_schedule ex ON ex.exam_no = ec.exam_no
      WHERE ta.teacher_no = 'T002' AND ex.term_code = '2025-2026-1'),
    '1/1', '两门课中只有一门有考试');

CALL t_case('KS-08', '考试', '', '考试-考试学生名单',
    '教师查询自己某学期某门课程的考试学生名单',
    '在册 8 人，1 人获准缓考，原考场 7 人');
SET @app_role='teacher', @app_login_no='T002';
CALL p_assert_eq('KS-08',
    (SELECT GROUP_CONCAT(student_no ORDER BY student_no)
     FROM v_exam_students WHERE exam_no='EX20260101' AND room_seq_no='1' AND open_no='OP2510001'),
    'S2023001,S2023003,S2023004,S2023005,S2023006,S2023007,S2023008','按本人教学班逐人核对考试名单');
SET @app_role='admin', @app_login_no='A002';

CALL t_case('KS-09', '考试', '', '考试-缓考名单',
    '教务员查询某个学期的所有缓考名单',
    '2025-2026-1 有 1 条缓考申请，挂已通过的审批单');
CALL p_assert_eq('KS-09',
    (SELECT CONCAT(COUNT(*), '/', MAX(d.approval_no), '/', MAX(a.status))
       FROM exam_deferral d JOIN approval a ON a.approval_no = d.approval_no
       JOIN exam_schedule ex ON ex.exam_no = d.exam_no
      WHERE ex.term_code = '2025-2026-1'),
    '1/AP202601000002/3', '一条缓考且审批已通过');

CALL t_case('KS-10', '考试', 'C07', '',
    '缓考申请挂一个不存在的审批单',
    '被外键拒绝');
CALL p_assert_error('KS-10', 1452, 'FK_EXAM_DEFERRAL_APPROVAL',
    'INSERT INTO exam_deferral (deferral_no, reason, material_ref, apply_date, enroll_no, exam_no, approval_no) '
    'VALUES (''DFTEST'', ''测试'', ''oss://x'', ''2026-01-03'', 2, ''EX20260101'', ''APNOTEXIST'')',
    '审批单号不存在');

-- ---------------------------------------------------------------- 评教
CALL t_case('PJ-01', '评教', '', '评教-发起评教',
    '教务员发起一次评教任务，设置起止时间并发布题目',
    '新批次 5 道题目，权重合计 100');
INSERT INTO review_batch (batch_no, type, year, term_code, start_date, end_date, status, min_sample)
VALUES ('RBTEST01', '1', 2026, '2026-2027-1', '2026-12-15', '2027-01-05', '2', 3);
INSERT INTO review_item (item_code, item_title, item_type, required_flag, options, value_range, weight, sort_no, batch_no)
VALUES ('RBTEST01-I01', '教学态度', '1', '1', '1|2|3|4|5', '1-5', 20.0, 1, 'RBTEST01'),
       ('RBTEST01-I02', '教学内容', '1', '1', '1|2|3|4|5', '1-5', 20.0, 2, 'RBTEST01'),
       ('RBTEST01-I03', '教学方法', '1', '1', '1|2|3|4|5', '1-5', 20.0, 3, 'RBTEST01'),
       ('RBTEST01-I04', '教学效果', '1', '1', '1|2|3|4|5', '1-5', 20.0, 4, 'RBTEST01'),
       ('RBTEST01-I05', '总体评价', '1', '1', '1|2|3|4|5', '1-5', 20.0, 5, 'RBTEST01');
CALL p_assert_eq('PJ-01',
    (SELECT CONCAT(COUNT(*), '/', SUM(weight), '/', MAX(b.status))
       FROM review_item i JOIN review_batch b ON b.batch_no = i.batch_no
      WHERE i.batch_no = 'RBTEST01'),
    '5/100.0/2', '5 道题、权重合计 100、批次已开放');

SET @app_role='teacher', @app_login_no='T002';
CALL t_case('PJ-02', '评教', '', '评教-课程详细结果',
    '教师查询某一门课程的详细评教结果',
    '软件工程课程返回 5 个指标项，每项由 8 条评教结果平均');
CALL p_assert_eq('PJ-02',
    (SELECT GROUP_CONCAT(CONCAT(sample_count,':',ROUND(mean_score,2)) ORDER BY item_code)
       FROM v_review_indicators WHERE batch_no='RB2025A' AND open_no='OP2520003'),
    '8:4.20,8:4.30,8:4.40,8:4.50,8:4.60','每题 8 份且按题号核对均值');

CALL t_case('PJ-03', '评教', '', '评教-教师学期结果',
    '教师查询自己某学期教授所有课程的综合得分',
    '王慧敏 2025-2026-2 只有 1 门课，综合得分为 4.40');
CALL p_assert_eq('PJ-03',
    (SELECT GROUP_CONCAT(CONCAT(course_no,':',score) ORDER BY course_no) FROM v_review_course
      WHERE term_code='2025-2026-2'),
    'C0006:4.40','按教师本人可见范围核对课程号及加权综合得分');

SET @app_role='admin', @app_login_no='A002';
CALL t_case('PJ-04', '评教', '', '评教-后10%名单',
    '教务员查询某学期评教成绩后 10% 的教师',
    '2025-2026-2 共 4 名教师，后 10% 取 1 人，为周海涛');
CALL p_assert_eq('PJ-04',
    (WITH scores AS (
        SELECT teacher_no,AVG(score) AS avg_score
        FROM v_review_course WHERE term_code='2025-2026-2' GROUP BY teacher_no
    ), ranked AS (
        SELECT teacher_no,ROW_NUMBER() OVER (ORDER BY avg_score,teacher_no) AS pos,COUNT(*) OVER () AS n
        FROM scores
    )
    SELECT GROUP_CONCAT(teacher_no ORDER BY pos) FROM ranked WHERE pos<=CEIL(n*0.1)),
    'T006','按工号汇总后取人数向上取整的末 10%，同分按工号排序');

CALL t_case('PJ-05', '评教', 'C29', '评教-学生评分',
    '学生为单教师教学班提交课程评分',
    '评教结果写入 1 行、含 5 项答案，修读行的评教状态由应评转已评并记时间');
SET @app_role='student', @app_login_no='S2023006';
CALL sp_submit_review(71,'RBTEST01',JSON_ARRAY(
    JSON_OBJECT('teacher','T005','item','RBTEST01-I01','score',5),
    JSON_OBJECT('teacher','T005','item','RBTEST01-I02','score',5),
    JSON_OBJECT('teacher','T005','item','RBTEST01-I03','score',4),
    JSON_OBJECT('teacher','T005','item','RBTEST01-I04','score',4),
    JSON_OBJECT('teacher','T005','item','RBTEST01-I05','score',5)));
SET @app_role='admin', @app_login_no=NULL;
CALL p_assert_eq('PJ-05',
    (SELECT CONCAT(
        (SELECT CONCAT(COUNT(*), '/', IFNULL(MAX(JSON_LENGTH(answers)), 0))
           FROM review_result WHERE batch_no='RBTEST01'), '/',
        (SELECT review_flag FROM enrollment WHERE student_no = 'S2023006' AND open_no = 'OP2610003'))),
    '1/5/2', '1 行评教结果含 5 项答案，评教状态转为已评');

CALL t_case('PJ-06', '评教', 'C22', '评教-学生评分',
    '重复写入同一修读对同一教师的评教结果',
    '被主键拒绝，一师一行');
CALL p_assert_error('PJ-06',1062,'PRIMARY',
    'INSERT INTO review_result(enroll_no,teacher_no,batch_no,submit_time,answers,total_score)
     SELECT enroll_no,teacher_no,batch_no,submit_time,answers,total_score
     FROM review_result WHERE batch_no=''RBTEST01'' LIMIT 1',
    '同一修读对同一教师只留一条评教结果');

CALL t_case('PJ-07', '评教', 'C17', '评教-学生评分',
    '提交一个超出题目 1-5 分制的评分',
    '被拒绝，得分须落在该指标声明的分制内');
CALL p_assert_error('PJ-07',1644,'分制',
    'INSERT INTO review_result(enroll_no,teacher_no,batch_no,submit_time,answers)
     SELECT e.enroll_no,ta.teacher_no,''RBTEST01'',CURDATE(),
            JSON_ARRAY(JSON_OBJECT(''item_code'',''RBTEST01-I01'',''num_score'',9))
     FROM enrollment e JOIN teaching_assignment ta ON ta.open_no=e.open_no
     WHERE e.student_no=''S2023001'' AND e.open_no=''OP2610001'' AND ta.teacher_no=''T006'' LIMIT 1',
    '1～5 分题不接受 9 分');
CALL t_case('PJ-08','评教','C17','评教-学生评分','提交 101 分的评分','由指标分制校验拒绝');
CALL p_assert_error('PJ-08',1644,'分制',
    'INSERT INTO review_result(enroll_no,teacher_no,batch_no,submit_time,answers)
     SELECT e.enroll_no,ta.teacher_no,''RBTEST01'',CURDATE(),
            JSON_ARRAY(JSON_OBJECT(''item_code'',''RBTEST01-I01'',''num_score'',101))
     FROM enrollment e JOIN teaching_assignment ta ON ta.open_no=e.open_no
     WHERE e.student_no=''S2023001'' AND e.open_no=''OP2610001'' AND ta.teacher_no=''T006'' LIMIT 1',
    '1～5 分题不接受 101 分');

-- ---------------------------------------------------------------- 毕业设计
CALL t_case('BS-01', '毕设', 'C28', '毕设-学生选题',
    '学生选择毕设题目',
    '选题申请写入，状态为待审；学籍非在读的学生被拒绝选题');
INSERT INTO thesis_topic_apply (apply_no, status, opinion, withdraw_reason, apply_time,
                                handle_time, student_no, topic_no)
VALUES ('TATEST001', '1', '', '', NOW(3), NULL, 'S2023007', 'TP2027001');
CALL p_assert_eq('BS-01',
    (SELECT CONCAT(COUNT(*), '/', MAX(status), '/', MAX(tutor_no))
       FROM thesis_topic_apply a JOIN thesis_topic t ON t.topic_no = a.topic_no
      WHERE a.student_no = 'S2023007' AND a.topic_no = 'TP2027001'),
    '1/1/T001', '申请已写入且指向导师陈立群的题目');

CALL t_case('BS-02', '毕设', '', '毕设-教师出题',
    '教师出毕设题目',
    '题目落库，导师为出题教师，容量为 3 时可被查询');
INSERT INTO thesis_topic (topic_no, grad_year, title_cn, title_en, abstract, tutor_outside,
                          capacity, pub_status, source, type, research_dir, apply_limit, scope,
                          tutor_no)
VALUES ('TP2027007', '2027', '选课冲突检测的索引优化', 'Index Optimization',
        '研究排课冲突查询的索引设计', '', 3, '3', '1', '1', '数据库', 1.0, '计算机学院', 'T001');
CALL p_assert_eq('BS-02',
    (SELECT CONCAT(COUNT(*), '/', MAX(tutor_no), '/', MAX(capacity))
       FROM thesis_topic WHERE topic_no = 'TP2027007' AND grad_year = 2027),
    '1/T001/3', '题目已发布，导师与容量正确');

CALL t_case('BS-03', '毕设', 'C17', '毕设-教师出题',
    '出题时把容量填成 0',
    '被 CHECK 约束拒绝，容量必须大于 0');
CALL p_assert_error('BS-03', 3819, 'CK_THESIS_TOPIC_CAPACITY',
    'INSERT INTO thesis_topic (topic_no, grad_year, title_cn, title_en, abstract, tutor_outside, '
    'capacity, pub_status, tutor_no) VALUES (''TPTEST0'', 2027, ''空题'', '''', ''x'', '''', 0, ''1'', ''T001'')',
    '容量 0 不符合 CHECK');

CALL t_case('BS-04', '毕设', '', '毕设-未选题名单',
    '教务员查询还未选择毕设题目的学生名单',
    '2023 级 8 人中 3 人尚未形成毕设任务');
CALL p_assert_eq('BS-04',
    (SELECT CONCAT(COUNT(*), '/', GROUP_CONCAT(ss.student_no ORDER BY ss.student_no))
       FROM student_status ss
      WHERE ss.status = '1'
        AND ss.expect_grad_date >= '2026-09-07' AND ss.expect_grad_date < '2027-09-07'
        AND NOT EXISTS (SELECT 1 FROM thesis_project p WHERE p.student_no = ss.student_no)),
    '3/S2023006,S2023007,S2023008', '三人未选题');

CALL t_case('BS-05', '毕设', '', '毕设-毕设90分以上',
    '教务员统计毕设成绩 90 分以上的学生名单',
    '按已发布成绩统计，共 2 人：张伟 92 分、李娜 95 分');
CALL p_assert_eq('BS-05',
    (SELECT CONCAT(COUNT(*), '/', GROUP_CONCAT(student_no ORDER BY student_no))
       FROM thesis_project
      WHERE pub_time IS NOT NULL AND total_score >= 90),
    '2/S2023001,S2023003', '两人优秀，未发布的不计入');

CALL t_case('BS-06', '毕设', 'C21', '毕设-学生选题',
    '覆盖已审通过的阶段提交文件',
    '触发器拒绝改写存储路径');
CALL p_assert_error('BS-06', 1644, '已审阶段提交',
    'UPDATE thesis_material SET storage_uri = ''oss://thesis/PJ2027001/替换版.pdf'' WHERE task_no = ''PJ2027001'' AND req_no = 1',
    '该阶段提交已审通过');

-- ---------------------------------------------------------------- 教室
CALL t_case('JS-01', '教室', 'C15', '教室-借用',
    '借用一间教室举办讲座',
    '借用写入一条待审申请，终审通过后进入教室安排；同一时段再借被拒绝');
CALL sp_apply_booking('T001','2026-2027-1','A','103',80,5,5,6,16,16,'0','讲座',@booking);
CALL sp_approve(@booking,'A001','1','同意');
SET @held=(SELECT COUNT(*) FROM v_room_schedule
           WHERE term_code='2026-2027-1' AND room_id='A-103' AND weekday=5
             AND start_period=5 AND source_type='3' AND source_doc_no=@booking);
CALL sp_approve(@booking,'A002','1','同意');
CALL p_assert_eq('JS-01',
    (SELECT CONCAT(@held,'/',COUNT(*), '/', MAX(source_type))
       FROM v_room_schedule
      WHERE term_code='2026-2027-1' AND room_id='A-103' AND weekday=5
        AND start_period=5 AND source_doc_no=@booking),
    '0/1/3', '初审前后教室安排无记录，终审通过后按原申请生效');

CALL t_case('JS-02', '教室', 'C15', '教室-借用',
    '同一教室同一时段重复借用',
    '被拒绝，借用预检发现时间冲突');
CALL p_assert_error('JS-02', 1644, 'SP_PRECHECK',
    'CALL sp_apply_booking(''T002'',''2026-2027-1'',''A'',''103'',80,5,5,6,16,16,''0'',''重复借用'',@booking2)',
    '该时段已被借用占用');

CALL t_case('JS-03', '教室', '', '教室-空闲查询',
    '查询某教室某一周的空闲时间',
    'A101 在 2026-2027-1 周三只有 3-4 节被占，其余 10 个节次空闲');
CALL p_assert_eq('JS-03',
    (WITH RECURSIVE days AS (
        SELECT 1 AS day_no UNION ALL SELECT day_no+1 FROM days WHERE day_no<7
    ), free_slots AS (
        SELECT d.day_no,t.period_no FROM days d CROSS JOIN timeslot t CROSS JOIN room r
        WHERE t.term_code='2026-2027-1' AND r.building_code='A' AND r.room_no='101' AND r.status='1'
          AND NOT EXISTS (
              SELECT 1 FROM v_room_schedule o WHERE o.term_code=t.term_code AND o.room_id='A-101'
                AND o.status='1' AND o.weekday=d.day_no AND t.period_no BETWEEN o.start_period AND o.end_period
                AND f_week_overlap(o.start_week,o.end_week,o.week_parity,8,8,'0'))
    )
    SELECT CONCAT(COUNT(*),'/',GROUP_CONCAT(IF(day_no=3,period_no,NULL) ORDER BY period_no))
    FROM free_slots),
    '82/1,2,5,6,7,8,9,10,11,12','第 8 周全周空闲 82 节，逐项核对周三的空闲节次');

ROLLBACK;
