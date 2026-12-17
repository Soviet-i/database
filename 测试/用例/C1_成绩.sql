-- =====================================================================
-- 成绩管理模块用例（业务清单 10 条 + 相关完整性约束）
-- 每条用例独立登记结论，文件末尾统一回滚，可任意顺序执行
-- =====================================================================
SET NAMES utf8mb4;
-- 会话身份：用例以教务处岗身份查询，视图按身份裁剪行（6.3）
SET @app_role = 'admin';
SET timestamp=UNIX_TIMESTAMP('2026-12-15 12:00:00');
START TRANSACTION;

-- ---------------------------------------------------------------- 查询类
CALL t_case('CJ-01', '成绩', 'C29', '成绩-查学生某课成绩',
    '学生查询本人某学期某门课程成绩，已完成评教',
    '返回总评 95.0 与绩点 4.0');
CALL p_assert_eq('CJ-01',
    (SELECT CONCAT(IFNULL(total_score, '遮蔽'), '/', IFNULL(gpa_point, '遮蔽'))
       FROM v_student_transcript
      WHERE student_no = 'S2023001' AND term_code = '2025-2026-1' AND course_no = 'C0003'),
    '95.0/4.0', '数据库系统原理 95 分，绩点 4.0');

CALL t_case('CJ-02', '成绩', 'C29', '成绩-查学生某课成绩',
    '未完成评教时，成绩单视图遮蔽分数与绩点',
    '计算机网络成绩返回空，评教状态为应评');
CALL p_assert_eq('CJ-02',
    (SELECT CONCAT(IFNULL(total_score, '遮蔽'), '/', IFNULL(gpa_point, '遮蔽'), '/', review_flag)
       FROM v_student_transcript
      WHERE student_no = 'S2023001' AND term_code = '2025-2026-1' AND course_no = 'C0005'),
    '遮蔽/遮蔽/1', '评教未完成，分数与绩点均不返回');

CALL t_case('CJ-03', '成绩', 'C29', '成绩-学生查学期成绩',
    '学生查询某学期所有课程成绩',
    '2025-2026-1 返回 4 门课程，其中 3 门已评教可见分数；未发布的成绩记录不进视图');
CALL p_assert_eq('CJ-03',
    (SELECT CONCAT(
        (SELECT CONCAT(COUNT(*), '/', SUM(CASE WHEN total_score IS NOT NULL THEN 1 ELSE 0 END))
           FROM v_student_transcript
          WHERE student_no = 'S2023001' AND term_code = '2025-2026-1'),
        '/',
        (SELECT COUNT(*) FROM v_student_transcript
          WHERE student_no='S2023001' AND open_no='OP2520003'
            AND (grade_record_no IS NOT NULL OR total_score IS NOT NULL OR gpa_point IS NOT NULL)))),
    '4/3/0', '4 门课中 3 门评教已完成可见分数；未发布的 GR000049 无成绩号、分数及绩点');

CALL t_case('CJ-04', '成绩', '', '成绩-查教师课程全部成绩',
    '教师查询自己所授某学期某门课程的全体学生成绩',
    '王慧敏的软件工程教学班返回 8 名学生及各自总评');
CALL p_assert_eq('CJ-04',
    (SELECT GROUP_CONCAT(CONCAT(student_no,':',total_score) ORDER BY student_no)
       FROM v_teacher_roster
      WHERE teacher_no='T002' AND term_code='2025-2026-2' AND course_no='C0006'),
    'S2023001:89.0,S2023002:76.0,S2023003:83.0,S2023004:70.0,S2023005:66.0,S2023006:62.0,S2023007:80.0,S2023008:92.0',
    '逐人核对有效修读的成绩');

CALL t_case('CJ-05', '成绩', '', '成绩-查教师课程全部成绩',
    '非本人授课的教师看不到该教学班名单',
    '陈立群查询王慧敏的教学班返回 0 行');
CALL p_assert_eq('CJ-05',
    (SELECT COUNT(*) FROM v_teacher_roster WHERE teacher_no = 'T001' AND open_no = 'OP2520003'),
    '0', '名单按授课教师裁剪');

-- ---------------------------------------------------------------- 统计类
CALL t_case('CJ-06', '成绩', '', '成绩-成绩分布',
    '为教师生成某教学班的成绩分布',
    '数据库系统原理：优 3 人、良 2 人、中 1 人、及格 1 人、不及格 1 人');
CALL p_assert_eq('CJ-06',
    (SELECT GROUP_CONCAT(CONCAT(band_name, ':', student_count) ORDER BY band_no)
       FROM v_grade_distribution WHERE open_no = 'OP2510001' AND student_count > 0),
    '不及格:1,及格:1,中:1,良:2,优:3', '五档分布与原始成绩一致');

CALL t_case('CJ-07', '成绩', '', '成绩-专业年级不及格课程',
    '教务员统计某专业某年级学生的所有不及格课程',
    '计算机专业 2023 级共 7 条不及格记录，涉及 5 名学生');
CALL p_assert_eq('CJ-07',
    (SELECT CONCAT(COUNT(*), '/', COUNT(DISTINCT e.student_no))
       FROM enrollment e
       JOIN grade_record gr ON gr.enroll_no = e.enroll_no AND gr.grade_mark = '1'
       JOIN student_status ss ON ss.student_no=e.student_no
       JOIN student s ON s.student_no=e.student_no JOIN grading_scheme gs ON gs.open_no=e.open_no
      WHERE e.status='1' AND gr.pub_time IS NOT NULL AND gr.total_score<gs.pass_threshold
        AND ss.major_code='M001' AND s.enroll_year=2023),
    '7/5', '只统计已发布成绩，未发布的不计入');

CALL t_case('CJ-08', '成绩', '', '成绩-不及格学分',
    '教务员统计某同学的不及格学分总数',
    '王芳不及格学分合计 7.0（计算机网络 3.0 + 操作系统 4.0）');
CALL p_assert_eq('CJ-08',
    (SELECT COALESCE(SUM(co.credits),0)
       FROM course co WHERE EXISTS (
           SELECT 1 FROM enrollment e JOIN grade_record g USING(enroll_no)
           JOIN grading_scheme gs USING(open_no)
           WHERE e.student_no='S2023002' AND e.course_no=co.course_no AND e.status='1'
             AND g.pub_time IS NOT NULL AND g.grade_mark IN ('1','2','3') AND g.total_score<gs.pass_threshold)
        AND NOT EXISTS (SELECT 1 FROM v_passed_course p
                        WHERE p.student_no='S2023002' AND p.course_no=co.course_no)),
    '7.0', '按课程学分累加，重复修读不重复计');

CALL t_case('CJ-09', '成绩', 'C27', '成绩-专业选修学分',
    '教务员统计毕业年级每位同学获得的专业选修课学分总数',
    '8 名毕业年级学生中 7 人得 4.0 学分、1 人得 2.0 学分，合计 30.0');
CALL p_assert_eq('CJ-09',
    (SELECT GROUP_CONCAT(c ORDER BY student_no) FROM (
        SELECT ss.student_no, SUM(IF(v.course_no IS NULL,0,pi.credits)) AS c
        FROM student_status ss JOIN student s USING(student_no)
        LEFT JOIN program_major pm ON pm.major_code=ss.major_code AND pm.is_primary=1
        LEFT JOIN program p ON p.program_no=pm.program_no AND p.grade_year=s.enroll_year AND p.status='2'
        LEFT JOIN program_item pi ON pi.program_no=p.program_no
        LEFT JOIN study_requirement r ON r.requirement_no=pi.requirement_no
        LEFT JOIN v_passed_course v ON v.student_no=ss.student_no AND v.course_no=pi.course_no
                                   AND r.name='专业选修课'
        WHERE ss.status='1' AND ss.expect_grad_date>='2026-09-07' AND ss.expect_grad_date<'2027-09-07'
        GROUP BY ss.student_no) t),
    '4.0,4.0,4.0,4.0,4.0,4.0,2.0,4.0', '按学号顺序核对，零学分学生仍保留');

-- ---------------------------------------------------------------- 约束类
CALL t_case('CJ-10', '成绩', 'C17', '成绩-超100分记录',
    '在成绩记录中插入一条大于 100 分的成绩',
    '被 CHECK 约束拒绝，插入不成功');
CALL p_assert_error('CJ-10', 3819, 'CK_GRADE_RECORD_TOTAL_SCORE',
    'INSERT INTO grade_record (grade_record_no, enroll_no, grade_mark, total_score, entry_status, entry_time) '
    'VALUES (''GRTEST105'', 1, ''2'', 105.0, ''2'', NOW(3))',
    '总评 105 分超出 0-100 值域');

CALL t_case('CJ-11', '成绩', 'C05', '',
    '同一选课记录重复录入正考成绩',
    '同一修读的正考成绩记录唯一，第二条被拒绝');
CALL p_assert_error('CJ-11', 1062, 'GRADE_RECORD_UK1',
    'INSERT INTO grade_record (grade_record_no, enroll_no, grade_mark, total_score, entry_status, entry_time) '
    'VALUES (''GRTEST201'', 1, ''1'', 60.0, ''2'', NOW(3))',
    '选课记录号与成绩标记构成唯一键');

CALL t_case('CJ-12', '成绩', 'C21', '',
    '改写已发布成绩的身份列',
    '触发器拒绝修改选课记录号，已发布成绩不可换行');
CALL p_assert_error('CJ-12', 1644, '身份列',
    'UPDATE grade_record SET enroll_no = 2 WHERE grade_record_no = ''GR000001''',
    '已发布成绩的身份列被触发器锁定');

CALL t_case('CJ-13', '成绩', 'C20', '',
    '审批人审批本人提交的单据',
    '被拒绝，审批人与申请人不得为同一人');
CALL p_assert_error('CJ-13', 1644, '审批人不得审批本人',
    'CALL sp_approve(''AP202601000003'', ''T002'', ''1'', ''本人审批'')',
    '申请人 T002 与审批人相同');

CALL t_case('CJ-14', '成绩', 'C20', '',
    '修改教室审批记录',
    '触发器拒绝更新，分域审批记录只可追加');
CALL p_assert_error('CJ-14', 1644, '只可追加',
    'UPDATE resource_approval_step SET opinion = ''事后改写'' WHERE approval_no = ''AP202601000001'' AND step_ord = 1',
    '审批留痕不允许改写');

-- ---------------------------------------------------------------- 改分流程
CALL t_case('CJ-15', '成绩', 'C21', '成绩-教师改分',
    '教师给自己承担的某门课程中的某个学生修改成绩',
    '终审通过后总评由 58.0 改为 62.0，并记录生效时间');
CALL sp_approve('AP202601000003', 'A001', '1', '初审同意');
CALL sp_approve('AP202601000003', 'A002', '1', '终审同意');
CALL p_assert_eq('CJ-15',
    (SELECT CONCAT(gr.total_score, '/', IFNULL(gc.effect_time IS NOT NULL, 0))
       FROM grade_record gr JOIN grade_change gc ON gc.grade_record_no = gr.grade_record_no
      WHERE gc.grade_change_no = 'GC202601000001'),
    '62.0/1', '改分申请单记审批状态，成绩审批记录留痕，总评更新且记生效时间');

CALL t_case('CJ-16', '成绩', 'C12', '成绩-教师改分',
    '同一张改分申请单重复终审',
    '单据已办结，第二次审批被拒绝');
CALL p_assert_error('CJ-16', 1644, '已办结',
    'CALL sp_approve(''AP202601000003'', ''A002'', ''1'', ''重复审批'')',
    '状态已是通过，不能再审');

CALL t_case('CJ-17', '成绩', 'C14', '成绩-改分事务失败',
    '成绩修改事务在第三步失败时整笔回滚',
    '申请单与成绩修改都不落库，数据库回到操作前状态');
SAVEPOINT sp_change;
CALL sp_apply_change('GR000001', 96.0, '模拟事务失败', 'T002', @gc_no, @ap_no);
CALL sp_approve(@ap_no, 'A001', '1', '初审通过');
-- 在本单初审后模拟原值变化，终审必须发现冲突并且能回滚。
UPDATE grade_item_score SET score=94 WHERE grade_record_no='GR000001';
CALL p_try('CALL sp_approve(@ap_no,''A002'',''1'',''终审'')',@cj17a);
ROLLBACK TO SAVEPOINT sp_change;
CALL p_assert_eq('CJ-17',
    CONCAT(@cj17a, '/',
           (SELECT CONCAT(
               (SELECT COUNT(*) FROM grade_change WHERE grade_record_no = 'GR000001'),
               '/',
               (SELECT total_score FROM grade_record WHERE grade_record_no = 'GR000001')))),
    '1/0/95.0', '第三步被拒绝，回滚后既没有改分申请，也没有改动成绩');

-- ---------------------------------------------------------------- 提交与发布
CALL t_case('CJ-18', '成绩', 'C17', '',
    '成绩明细缺项时整班提交',
    '被拒绝，缺项不允许提交');
CALL p_assert_error('CJ-18', 1644, '缺项',
    'CALL sp_submit_grades(''OP2520004'', ''T005'', @ap_x)',
    '周敏的期末明细为空，禁止提交');

CALL t_case('CJ-19', '成绩', 'C17', '',
    '成绩项权重合计不等于 10000 基点时提交',
    '被拒绝，权重校验不通过');
UPDATE grading_item SET weight_point = 6000 WHERE open_no = 'OP2520003';
CALL p_assert_error('CJ-19', 1644, '权重合计',
    'CALL sp_submit_grades(''OP2520003'', ''T002'', @ap_y)',
    '总评项权重被改为 6000 基点');
UPDATE grading_item SET weight_point = 10000 WHERE open_no = 'OP2520003';

CALL t_case('CJ-20', '成绩', 'C14', '',
    '整班提交、两级审批后发布成绩',
    '登分状态变为已提交，两级审批通过后写入发布时间');
CALL sp_submit_grades('OP2520003', 'T002', @ap_submit);
CALL sp_approve(@ap_submit, 'A001', '1', '初审同意');
CALL sp_approve(@ap_submit, 'A002', '1', '终审同意');
CALL sp_publish_grades('OP2520003');
CALL p_assert_eq('CJ-20',
    (SELECT CONCAT(COUNT(*), '/', MIN(entry_status), '/', COUNT(pub_time))
       FROM grade_record gr JOIN enrollment e ON e.enroll_no = gr.enroll_no
      WHERE e.open_no = 'OP2520003' AND gr.grade_mark = '1'),
    '8/3/8', '8 条成绩全部已提交并发布');

CALL t_case('CJ-21', '成绩', 'C14', '',
    '未经审核直接发布成绩',
    '被拒绝，没有通过的审核单不能发布');
CALL p_assert_error('CJ-21', 1644, '尚未通过审核',
    'CALL sp_publish_grades(''OP2510001'')',
    '该教学班没有通过的审核单');

CALL t_case('CJ-22','成绩','C14','','退回后更正重提','8 人回到已录，重提生成新单');
SAVEPOINT retry_submission;
UPDATE grade_item_score SET score=95 WHERE grade_record_no='GR000064' AND score IS NULL;
CALL sp_submit_grades('OP2520004','T005',@first);
CALL sp_approve(@first,'A001','2','请核对分数');
SET @restored=(SELECT COUNT(*) FROM grade_record g JOIN enrollment e USING(enroll_no)
               WHERE e.open_no='OP2520004' AND g.entry_status='2' AND g.pub_time IS NULL);
CALL sp_submit_grades('OP2520004','T005',@second);
CALL p_assert_eq('CJ-22', CONCAT(@restored,'/',@first<>@second,'/',
    (SELECT approval_status FROM grade_review WHERE approval_no=@first)), '8/1/4','整班可重提且保留原退回单');

CALL t_case('CJ-23','成绩','C14','','退回后仍尝试发布','本轮终审退回后拒绝发布');
CALL sp_approve(@second,'A001','1','初审同意');
CALL sp_approve(@second,'A002','2','终审退回');
CALL p_assert_error('CJ-23',1644,'尚未通过审核','CALL sp_publish_grades(''OP2520004'')','终审退回后禁止发布');
ROLLBACK TO SAVEPOINT retry_submission;

CALL t_case('CJ-24', '成绩', 'C17', '',
    '成绩取边界值 0、100 与越界值 −0.1、100.1',
    '0 与 100 可以入库，−0.1 与 100.1 被 CHECK 拒绝');
CALL p_try('INSERT INTO grade_record (grade_record_no, enroll_no, grade_mark, total_score, entry_status, entry_time) '
    'VALUES (''GRBND001'', 1, ''2'', 0.0, ''2'', NOW(3))', @cj24a);
CALL p_try('INSERT INTO grade_record (grade_record_no, enroll_no, grade_mark, total_score, entry_status, entry_time) '
    'VALUES (''GRBND002'', 1, ''3'', 100.0, ''2'', NOW(3))', @cj24b);
CALL p_try('INSERT INTO grade_record (grade_record_no, enroll_no, grade_mark, total_score, entry_status, entry_time) '
    'VALUES (''GRBND003'', 1, ''5'', -0.1, ''2'', NOW(3))', @cj24c);
CALL p_try('INSERT INTO grade_record (grade_record_no, enroll_no, grade_mark, total_score, entry_status, entry_time) '
    'VALUES (''GRBND004'', 1, ''6'', 100.1, ''2'', NOW(3))', @cj24d);
CALL p_assert_eq('CJ-24', CONCAT(@cj24a, @cj24b, '/', @cj24c, @cj24d), '00/11',
    '总评 0 与 100 可入库，−0.1 与 100.1 越界被拒绝');

ROLLBACK;
