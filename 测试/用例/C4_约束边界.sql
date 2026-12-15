-- =====================================================================
-- 完整性约束专项：补齐表 6-3 中尚未被业务用例直接命中的编号
-- 能被库强制拦截的用"必须失败"，只能靠过程或数据表达的用断言记录真实行为
-- =====================================================================
SET NAMES utf8mb4;
-- 会话身份：用例以教务处岗身份查询，视图按身份裁剪行（6.3）
SET @app_role = 'admin';
SET timestamp=UNIX_TIMESTAMP('2026-12-15 12:00:00');
START TRANSACTION;

CALL t_case('YS-01', '约束边界', 'C01', '',
    '插入一个已存在的学院代码',
    '主键冲突，业务码唯一');
CALL p_assert_error('YS-01', 1062, 'PRIMARY',
    'INSERT INTO college (college_code, name, type, campus, status) VALUES (''C01'', ''重复学院'', ''1'', ''主校区'', ''1'')',
    '学院代码是主键');

CALL t_case('YS-02', '约束边界', 'C02', '',
    '两个学生用同一个证件号哈希',
    '唯一约束拒绝，证件号哈希不可重复');
CALL p_assert_error('YS-02', 1062, 'STUDENT_UK1',
    'INSERT INTO student (student_no, name, enroll_year, enroll_date, id_card_hash) '
    'SELECT ''S9999001'', ''重号生'', 2023, ''2023-09-01'', id_card_hash FROM student WHERE student_no = ''S2023001''',
    '复用张伟的证件号哈希');

CALL t_case('YS-03', '约束边界', 'C03', '',
    '给已有学籍的学生再插一条学籍',
    '主键冲突，一人只有一条当前学籍');
CALL p_assert_error('YS-03', 1062, 'PRIMARY',
    'INSERT INTO student_status (student_no, status, study_status) VALUES (''S2023001'', ''2'', ''2'')',
    '学号已是学籍表主键');

CALL t_case('YS-04', '约束边界', 'C04', '',
    '同一教师同一生效日期重复登记职称',
    '复合主键冲突');
CALL p_assert_error('YS-04', 1062, 'PRIMARY',
    'INSERT INTO title_change (teacher_no, effect_date, title, assess_date) VALUES (''T002'', ''2018-09-01'', ''2'', ''2018-06-15'')',
    '工号加生效日期是主键');

CALL t_case('YS-05', '约束边界', 'C06', '',
    '专业挂到一个不存在的学院',
    '外键拒绝');
CALL p_assert_error('YS-05', 1452, 'FK_MAJOR_COLLEGE',
    'INSERT INTO major (major_code, name, discipline, duration_years, degree_type, status, college_code) '
    'VALUES (''M999'', ''测试专业'', ''工学'', 4, ''1'', ''1'', ''C99'')',
    '学院代码 C99 不存在');

CALL t_case('YS-06', '约束边界', 'C08', '',
    '检查班级表是否冗余存了学院、学生表是否冗余存了学籍状态',
    '两张表都没有这些列，学院经专业传递、学籍状态在学籍表');
CALL p_assert_eq('YS-06',
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = DATABASE()
        AND ((table_name = 'class' AND column_name = 'college_code')
          OR (table_name = 'student' AND column_name = 'status'))),
    '0', '冗余列在结构上不存在');

CALL t_case('YS-07', '约束边界', 'C09', '',
    '删除一张已被业务单引用的审批单',
    '外键 RESTRICT 拒绝删除');
CALL p_assert_error('YS-07', 1451, 'foreign key',
    'DELETE FROM approval WHERE approval_no = ''AP202601000002''',
    '缓考单与审批记录都引用了它');

CALL t_case('YS-08', '约束边界', 'C10', '',
    '把教学班状态改成一个不存在的值',
    'CHECK 拒绝，状态值域受控');
CALL p_assert_error('YS-08', 3819, 'CK_TEACHING_CLASS_STATUS',
    'UPDATE teaching_class SET status = ''9'' WHERE open_no = ''OP2610001''',
    '状态只允许 1 到 6');

CALL t_case('YS-09', '约束边界', 'C11', '',
    '把选课状态改成一个不存在的值',
    'CHECK 拒绝，选课状态只有已选与已退选');
CALL p_assert_error('YS-09', 3819, 'CK_ENROLLMENT_STATUS',
    'UPDATE enrollment SET status = ''9'' WHERE enroll_no = 1',
    '选课状态只允许 1 与 2');

CALL t_case('YS-10', '约束边界', 'C13', '',
    '检查异动状态机是否由数据表达',
    'change_rule 表里登记了每类异动允许的起止状态，新增类别不改代码');
CALL p_assert_eq('YS-10',
    (SELECT GROUP_CONCAT(CONCAT(type_code, ':', from_status, '>', to_status) ORDER BY type_code, from_status)
       FROM change_rule WHERE type_code IN ('CT01', 'CT02')),
    'CT01:1>2,CT02:2>1', '休学与复学的迁移方向正确');

CALL t_case('YS-11', '约束边界', 'C19', '',
    '对同一个成绩项同时发起两条查卷申请',
    '第二条被拒绝，同一查卷目标至多一条在办申请');
INSERT INTO approval (approval_no, biz_type, current_step, status, applicant_type, applicant_no, apply_time)
VALUES ('APTESTC1901', '6', '1', '1', '2', 'S2023003', NOW(3)),
       ('APTESTC1902', '6', '1', '1', '2', 'S2023003', NOW(3));
INSERT INTO grade_check (grade_check_no, grade_record_no, item_no, reason, target_type, apply_time, approval_no)
VALUES ('GCTEST01', 'GR000001', NULL, '复核总评', '1', NOW(3), 'APTESTC1901');
CALL p_assert_error('YS-11', 1644, '在办的查卷',
    'INSERT INTO grade_check (grade_check_no, grade_record_no, item_no, reason, target_type, apply_time, approval_no) '
    'VALUES (''GCTEST02'', ''GR000001'', NULL, ''再次复核总评'', ''1'', NOW(3), ''APTESTC1902'')',
    '第一条在办时，第二条查卷申请被触发器拒绝');

CALL t_case('YS-12','约束边界','C23','','毕业资格核算逐人校验',
    '成绩不完整时跳过。补全后 8 人要求学分均为 160，已获学分不足，逐人判为不毕业');
SAVEPOINT graduate;
-- 此例隔离验证普通课程学分门槛。含独立毕设的方案由 C6 验收。
DELETE FROM program_item WHERE program_no=1 AND is_thesis=1;
CALL sp_grad_audit('GA-PENDING','A002');
SET @pending_count=(SELECT COUNT(*) FROM grad_audit WHERE batch_no='GA-PENDING');
UPDATE grade_item_score SET score=95 WHERE grade_record_no='GR000064' AND score IS NULL;
UPDATE grade_record SET entry_status='3',pub_time=NOW(3) WHERE pub_time IS NULL;
CALL sp_grad_audit('GATEST01','A002');
CALL p_assert_eq('YS-12',(SELECT CONCAT(@pending_count,'/',COUNT(*),'/',MIN(required_credits),'/',
        MAX(required_credits),'/',SUM(audit_conclusion='不毕业' AND earned_credits<required_credits),'/',
        GROUP_CONCAT(earned_credits ORDER BY student_no))
    FROM grad_audit WHERE batch_no='GATEST01'),
    '0/8/160.0/160.0/8/17.0,13.0,20.0,20.0,17.0,13.0,18.0,20.0','待核入库数、结论数、最低与最高要求、正确结论数、逐人实得学分');
ROLLBACK TO SAVEPOINT graduate;

CALL t_case('YS-13', '约束边界', 'C26', '',
    '给成绩记录打上缓考标记但不挂缓考申请',
    '被拒绝，缓考标记须有获准的缓考申请作依据');
CALL p_assert_error('YS-13', 1644, '获准的缓考',
    'INSERT INTO grade_record (grade_record_no, enroll_no, grade_mark, mark_reason, entry_status) '
    'VALUES (''GRTEST401'', 1, ''4'', NULL, ''1'')',
    '没有获准的缓考申请，缓考标记被触发器拒绝');

CALL t_case('YS-14', '约束边界', 'C15', '',
    '时间片占用的节次取 0、15 与边界值 1、14',
    '0 与 15 被 CHECK 拒绝，1 与 14 可以入库');
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND'', ''2026-2027-1'', 6, 0, 1, 1, 16, ''0'', ''1'', ''1'')', @y14a);
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND'', ''2026-2027-1'', 6, 15, 15, 1, 16, ''0'', ''1'', ''1'')', @y14b);
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND'', ''2026-2027-1'', 6, 1, 1, 1, 16, ''0'', ''1'', ''1''), '
    '       (''5'', ''BND'', ''2026-2027-1'', 6, 14, 14, 1, 16, ''0'', ''1'', ''1'')', @y14c);
CALL p_assert_eq('YS-14', CONCAT(@y14a, @y14b, '/', @y14c), '11/0',
    '起始节 0 与 15 越界被拒绝，边界 1 与 14 均可入库');

CALL t_case('YS-15', '约束边界', 'C15', '',
    '时间片占用的周次取 0、27 与边界值 1、26',
    '0 与 27 被 CHECK 拒绝，1 与 26 可以入库');
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND2'', ''2026-2027-1'', 6, 1, 2, 0, 16, ''0'', ''1'', ''1'')', @y15a);
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND2'', ''2026-2027-1'', 6, 1, 2, 1, 27, ''0'', ''1'', ''1'')', @y15b);
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND2'', ''2026-2027-1'', 6, 1, 2, 1, 26, ''0'', ''1'', ''1'')', @y15c);
CALL p_assert_eq('YS-15', CONCAT(@y15a, @y15b, '/', @y15c), '11/0',
    '周次 0 与 27 越界被拒绝，1 到 26 是合法边界区间');

CALL t_case('YS-16', '约束边界', 'C15', '',
    '节次区间：相邻不算冲突、部分重叠算冲突、先校验区间合法性',
    '1-2 与 3-4 可以共存，2-3 与 1-2 冲突，结束节小于起始节被 CHECK 拒绝');
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND3'', ''2026-2027-1'', 6, 5, 4, 1, 16, ''0'', ''1'', ''1'')', @y16a);
SAVEPOINT sp_bnd3;
CALL p_try('CALL sp_occupy(''5'', ''BND3'', ''2026-2027-1'', 6, 1, 2, 1, 16, ''0'', ''1'', ''DOC1'', ''A'')', @y16b);
CALL p_try('CALL sp_occupy(''5'', ''BND3'', ''2026-2027-1'', 6, 3, 4, 1, 16, ''0'', ''1'', ''DOC2'', ''A'')', @y16c);
CALL p_try('CALL sp_occupy(''5'', ''BND3'', ''2026-2027-1'', 6, 2, 3, 1, 16, ''0'', ''1'', ''DOC3'', ''A'')', @y16d);
CALL p_assert_eq('YS-16', CONCAT(@y16a, @y16b, @y16c, @y16d), '1001',
    '结束节小于起始节被拒绝，相邻 3-4 可入库，2-3 与 1-2 相交被拒');
ROLLBACK TO SAVEPOINT sp_bnd3;

CALL t_case('YS-17', '约束边界', 'C15', '',
    '星期取 0、8 与边界值 1、7',
    '0 与 8 被 CHECK 拒绝，1 与 7 可以入库');
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND4'', ''2026-2027-1'', 0, 1, 2, 1, 16, ''0'', ''1'', ''1'')', @y17a);
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND4'', ''2026-2027-1'', 8, 1, 2, 1, 16, ''0'', ''1'', ''1'')', @y17b);
CALL p_try('INSERT INTO timeslot_occupancy (resource_type, resource_id, term_code, weekday, start_period, '
    'end_period, start_week, end_week, week_parity, source_type, status) '
    'VALUES (''5'', ''BND4'', ''2026-2027-1'', 1, 1, 2, 1, 16, ''0'', ''1'', ''1''), '
    '       (''5'', ''BND4'', ''2026-2027-1'', 7, 1, 2, 1, 16, ''0'', ''1'', ''1'')', @y17c);
CALL p_assert_eq('YS-17', CONCAT(@y17a, @y17b, '/', @y17c), '11/0',
    '星期 0 与 8 越界被拒绝，边界 1 与 7 均可入库');

CALL t_case('YS-18', '约束边界', 'C15', '',
    '单双周：单周与双周相交可共存，全周与单双周相交都冲突；周次不相交的两次登记可以并存',
    '节次区间相交时，单双周互斥的两次占用允许并存，周型为全周的第三次被挡住；周次区间不相交的登记各有各的主键，可以并存；与已有行完全同区间的重复登记被拒绝');
SAVEPOINT sp_parity;
CALL p_try('CALL sp_occupy(''5'', ''BND5'', ''2026-2027-1'', 6, 1, 2, 1, 16, ''1'', ''1'', ''DOC4'', ''A'')', @y18a);
CALL p_try('CALL sp_occupy(''5'', ''BND5'', ''2026-2027-1'', 6, 2, 3, 1, 16, ''2'', ''1'', ''DOC6'', ''A'')', @y18b);
CALL p_try('CALL sp_occupy(''5'', ''BND5'', ''2026-2027-1'', 6, 3, 4, 1, 16, ''0'', ''1'', ''DOC5'', ''A'')', @y18c);
CALL p_try('CALL sp_occupy(''5'', ''BND5'', ''2026-2027-1'', 6, 1, 2, 17, 18, ''0'', ''1'', ''DOC7'', ''A'')', @y18d);
CALL p_try('CALL sp_occupy(''5'', ''BND5'', ''2026-2027-1'', 6, 1, 2, 1, 16, ''0'', ''1'', ''DOC8'', ''A'')', @y18e);
CALL p_assert_eq('YS-18', CONCAT(@y18a, @y18b, @y18c, @y18d, @y18e), '00101',
    '单周 1-2 入库、双周 2-3 与它节次相交仍可入库、全周 3-4 与双周那行相交被拒；周次 17-18 与 1-16 不相交，可以并存；同为 1-16 全周 1-2 的重复登记被拒');
ROLLBACK TO SAVEPOINT sp_parity;

ROLLBACK;
