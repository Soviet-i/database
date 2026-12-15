-- =====================================================================
-- 课程管理模块用例：四类课表、排课与四类冲突、选课与容量、调课与作废原占用
-- 每条用例独立登记结论，文件末尾统一回滚
-- =====================================================================
SET NAMES utf8mb4;
-- 会话身份：用例以教务处岗身份查询，视图按身份裁剪行（6.3）
SET @app_role = 'admin';
SET timestamp=UNIX_TIMESTAMP('2026-12-15 12:00:00');
START TRANSACTION;

-- ---------------------------------------------------------------- 课表查询
CALL t_case('KC-01', '课程', '', '课程-学生课表',
    '查询某个学生某学期课表',
    '张伟 2026-2027-1 有 2 条修读，其中人工智能导论落在周三 3-4 节');
CALL p_assert_eq('KC-01',
    (SELECT CONCAT(COUNT(*), '/',
        MAX(CASE WHEN course_no = 'C1003' AND weekday = 3 AND start_period = 3
                 THEN CONCAT(weekday, '-', start_period, '-', end_period) END))
       FROM v_student_schedule WHERE student_no = 'S2023001' AND term_code = '2026-2027-1'),
    '2/3-3-4', '两条修读，一条已排课落在周三 3-4 节');

CALL t_case('KC-02', '课程', '', '课程-教师课表',
    '查询某个教师某学期课表',
    '周海涛 2026-2027-1 教 1 个教学班，周三 3-4 节，在 A-101');
CALL p_assert_eq('KC-02',
    (SELECT CONCAT(COUNT(*), '/', MAX(weekday), '-', MAX(start_period), '-', MAX(room_id))
       FROM v_teacher_schedule WHERE teacher_no = 'T006' AND term_code = '2026-2027-1'),
    '1/3-3-A-101', '一个教学班，课时与教室正确');

CALL t_case('KC-03', '课程', '', '课程-班级课表',
    '查询某个班级某一学期课表',
    '计科2301 在 2026-2027-1 有 2 门课：周三 3-4 与周四 1-2');
CALL p_assert_eq('KC-03',
    (SELECT GROUP_CONCAT(CONCAT(course_no, ':', weekday, '-', start_period) ORDER BY weekday)
       FROM v_class_schedule WHERE class_no = 'K2301' AND term_code = '2026-2027-1'),
    'C1003:3-3,C2002:4-1', '两门课的时间格位正确');

CALL t_case('KC-04', '课程', '', '课程-教室课表',
    '查询某个教室某一学期课表',
    'A101 在 2026-2027-1 只有 1 条占用，周三 3-4 节');
CALL p_assert_eq('KC-04',
    (SELECT CONCAT(COUNT(*), '/', MAX(weekday), '-', MAX(start_period), '/', MAX(status))
       FROM v_room_schedule WHERE term_code = '2026-2027-1' AND room_id = 'A-101'),
    '1/3-3/1', '只有一条有效占用');

CALL t_case('KC-05', '课程', '', '课程-选修课名单',
    '教师查询自己开设的某一门选修课有哪些学生选修',
    '周海涛的人工智能导论（C1003）有 5 名学生选修');
CALL p_assert_eq('KC-05',
    (SELECT CONCAT(COUNT(*), '/', COUNT(DISTINCT student_no))
       FROM v_teacher_roster WHERE teacher_no = 'T006' AND open_no = 'OP2610001'),
    '5/5', '名单按授课教师裁剪，5 人无重复');

CALL t_case('KC-06', '课程', '', '课程-开课情况统计',
    '教务员统计本学期所有课程的开课情况',
    '2026-2027-1 共 7 个教学班，其中 3 个尚未排课，全部归属计算机学院');
CALL p_assert_eq('KC-06',
    (SELECT CONCAT(COUNT(*), '/', SUM(CASE WHEN status = '1' THEN 1 ELSE 0 END), '/',
                   COUNT(DISTINCT college_code), '/', MAX(college_code))
       FROM v_dept_teaching_class WHERE term_code = '2026-2027-1'),
    '7/3/1/C01', '7 个教学班、3 个待排课、1 个开课学院');

-- ---------------------------------------------------------------- 排课与冲突
CALL t_case('KC-24', '课程', 'C25', '课程-排课冲突',
    '派一个没有该课程授课资格的教师去排课',
    '被拒绝，先校验授课资格，未进入占用登记');
CALL p_assert_error('KC-24', 1644, '不具备',
    'CALL sp_schedule_class(''OP2610005'', ''A'', ''102'', 2, 1, 2, 1, 16, ''0'', ''T005'')',
    '孙雅琴没有计算机网络（C0005）的授课资格');

CALL t_case('KC-07', '课程', '', '课程-排课',
    '教务员为某一门课程排课',
    '计算机网络排到 A102 周二 1-2 节后，教学班转为已排课，教室、教师、班级三类占用各写一条');
CALL sp_schedule_class('OP2610005', 'A', '102', 2, 1, 2, 1, 16, '0', 'T003');
CALL p_assert_eq('KC-07',
    (SELECT CONCAT(
        (SELECT CONCAT(status, '/', IFNULL(scheduled_count, -1)) FROM teaching_class WHERE open_no = 'OP2610005'),
        '/',
        (SELECT COUNT(*) FROM timeslot_occupancy
          WHERE source_doc_no = 'OP2610005' AND status = '1'))),
    '2/0/3', '状态转已排课，三类资源占用齐备');

CALL t_case('KC-08', '课程', 'C15', '课程-排课冲突',
    '同一时间把另一个教学班排进已被占用的教室',
    '被拒绝，提示时间资源冲突');
CALL p_assert_error('KC-08', 1644, 'SP_OCCUPY',
    'CALL sp_schedule_class(''OP2610006'', ''A'', ''101'', 3, 3, 4, 1, 16, ''0'', ''T001'')',
    'A101 周三 3-4 已被 OP2610001 占用');

CALL t_case('KC-09', '课程', 'C15', '课程-排课冲突',
    '教室空闲但授课教师在同一时段已有课',
    '被拒绝，教师资源冲突在教室占用之后被拦下');
SAVEPOINT sp_teacher;
CALL p_try('CALL sp_schedule_class(''OP2610006'', ''A'', ''103'', 3, 3, 4, 1, 16, ''0'', ''T001'')', @kc09a);
SET @kc09_partial = (SELECT COUNT(*) FROM timeslot_occupancy
                      WHERE resource_type = '1' AND resource_id = 'A-103' AND weekday = 3
                        AND start_period = 3 AND term_code = '2026-2027-1' AND status = '1');
ROLLBACK TO SAVEPOINT sp_teacher;
SET @kc09_after = (SELECT COUNT(*) FROM timeslot_occupancy
                    WHERE resource_type = '1' AND resource_id = 'A-103' AND weekday = 3
                      AND start_period = 3 AND term_code = '2026-2027-1' AND status = '1');
CALL p_assert_eq('KC-09', CONCAT(@kc09a, '/', @kc09_partial, '/', @kc09_after), '1/1/0',
    '陈立群周三 3-4 已在 A102 上课，排课在教师这一步被拦下；失败前教室占用已写入，回滚后无残留');

CALL t_case('KC-10', '课程', 'C15', '课程-排课冲突',
    '教室与教师都空闲，但学生班级在同一时段已有课',
    '被拒绝，班级资源冲突');
SAVEPOINT sp_class;
CALL p_assert_error('KC-10', 1644, 'SP_OCCUPY',
    'CALL sp_schedule_class(''OP2610005'', ''A'', ''103'', 3, 3, 4, 1, 16, ''0'', ''T003'')',
    '计科2301 周三 3-4 已有人工智能导论');
ROLLBACK TO SAVEPOINT sp_class;

CALL t_case('KC-11', '课程', 'C16', '课程-排课冲突',
    '把 6 人的教学班排进 5 座的小教室',
    '被拒绝，教室容量不足');
CALL p_assert_error('KC-11', 1644, '容量不足',
    'CALL sp_schedule_class(''OP2610007'', ''A'', ''104'', 2, 3, 4, 1, 16, ''0'', ''T001'')',
    'A104 只有 5 个座位，教学班已选 6 人');

CALL t_case('KC-12', '课程', '', '课程-排课冲突',
    '把课排进维修中的教室与不允许排课的报告厅',
    '两处都被拒绝，教室状态与教室类型都参与判定');
CALL p_try('CALL sp_schedule_class(''OP2610005'', ''A'', ''105'', 2, 1, 2, 1, 16, ''0'', ''T003'')', @kc12a);
CALL p_try('CALL sp_schedule_class(''OP2610005'', ''B'', ''301'', 2, 1, 2, 1, 16, ''0'', ''T003'')', @kc12b);
CALL p_assert_eq('KC-12', CONCAT(@kc12a, @kc12b), '11',
    'A105 维修中、B301 是不可排课的报告厅，两处都被拒绝');

CALL t_case('KC-13', '课程', '', '课程-排课事务失败',
    '排课过程中第二步失败时整笔回滚',
    '教室占用不落库，教学班仍是待排课');
SAVEPOINT sp_fail;
CALL p_try('CALL sp_schedule_class(''OP2610006'', ''A'', ''103'', 3, 3, 4, 1, 16, ''0'', ''T001'')', @kc13a);
ROLLBACK TO SAVEPOINT sp_fail;
CALL p_assert_eq('KC-13',
    CONCAT(@kc13a, '/', (SELECT CONCAT(
        (SELECT COUNT(*) FROM timeslot_occupancy
          WHERE source_doc_no = 'OP2610006' AND status = '1'),
        '/',
        (SELECT status FROM teaching_class WHERE open_no = 'OP2610006')))),
    '1/0/1', '排课在教师冲突处失败，无占用残留，教学班仍为待排课');

-- ---------------------------------------------------------------- 选课与退选
CALL t_case('KC-14', '课程', 'C16', '课程-学生选课',
    '选一门已选满的选修课',
    '被拒绝，已选人数已达容量上限');
CALL p_assert_error('KC-14', 1644, '教学班已满',
    'CALL sp_enroll(''S2024002'', ''OP2610001'', 4, @en)',
    '人工智能导论 A 班 5 个名额已满');

CALL t_case('KC-15', '课程', 'C16', '课程-学生选课',
    '选一门尚有余量的选修课',
    '选课记录写入、已选人数加一、该生时间片占用复制一条');
CALL sp_enroll('S2024002', 'OP2610004', 4, @en_ok);
CALL p_assert_eq('KC-15',
    (SELECT CONCAT(
        (SELECT selected_count FROM teaching_class WHERE open_no = 'OP2610004'),
        '/',
        (SELECT COUNT(*) FROM enrollment WHERE student_no = 'S2024002'
            AND open_no = 'OP2610004' AND status = '1'),
        '/',
        (SELECT COUNT(*) FROM timeslot_occupancy WHERE resource_type = '5'
            AND resource_id = 'S2024002' AND source_doc_no = 'OP2610004' AND status = '1'))),
    '1/1/1', '名额、修读记录、学生占用三者同步');

CALL t_case('KC-16', '课程', 'C18', '课程-学生选课',
    '同一学期重复修读同一门课程',
    '被拒绝，一人一学期一门课至多一条有效修读');
CALL p_assert_error('KC-16', 1644, '本学期已修读',
    'CALL sp_enroll(''S2023001'', ''OP2610002'', 3, @en2)',
    '张伟本学期已修人工智能导论，不允许再选 B 班');

CALL t_case('KC-17', '课程', 'C24', '课程-学生选课',
    '学籍状态非在读的学生选课',
    '被拒绝，休学学生不得选课');
UPDATE student_status SET status = '2' WHERE student_no = 'S2024002';
CALL p_assert_error('KC-17', 1644, '学籍非在读',
    'CALL sp_enroll(''S2024002'', ''OP2610003'', 4, @en3)',
    '该生学籍已置为休学');

CALL t_case('KC-18', '课程', '', '课程-学生选课',
    '未修完先修课就选后续课程',
    '被拒绝，先修要求不满足');
UPDATE teaching_class SET status = '3' WHERE open_no = 'OP2610006';
CALL p_assert_error('KC-18', 1644, '先修要求',
    'CALL sp_enroll(''S2024004'', ''OP2610006'', 4, @en4)',
    '数据结构要求先修程序设计基础且成绩不低于 60，该生尚无该课成绩');

CALL t_case('KC-19', '课程', '', '课程-学生选课',
    '选一门与本学期已选课程时间冲突的课',
    '被拒绝，学生时间片冲突');
CALL p_assert_error('KC-19', 1644, '时间冲突',
    'CALL sp_enroll(''S2024001'', ''OP2610004'', 4, @en5)',
    '孙浩已在周三 3-4 有人工智能导论');

CALL t_case('KC-20', '课程', 'C11', '课程-学生选课',
    '学生在退选截止前退掉一门课，随后又选回同一门课',
    '退选后选课记录转已退选、已选人数减一、学生占用作废；再选回时不撞已作废的占用行');
CALL sp_withdraw((SELECT enroll_no FROM enrollment
                   WHERE student_no = 'S2024001' AND open_no = 'OP2610002' AND status = '1'));
SET @kc20_withdraw = (SELECT CONCAT(
        (SELECT selected_count FROM teaching_class WHERE open_no = 'OP2610002'),
        '/',
        (SELECT status FROM enrollment WHERE student_no = 'S2024001'
            AND open_no = 'OP2610002'),
        '/',
        (SELECT COUNT(*) FROM timeslot_occupancy WHERE resource_type = '5'
            AND resource_id = 'S2024001' AND source_doc_no = 'OP2610002' AND status = '1')));
CALL p_try('CALL sp_enroll(''S2024001'', ''OP2610002'', 4, @kc20_no)', @kc20_again);
CALL p_assert_eq('KC-20',
    CONCAT(@kc20_withdraw, '|', @kc20_again, '/',
           (SELECT COUNT(*) FROM timeslot_occupancy WHERE resource_type = '5'
              AND resource_id = 'S2024001' AND source_doc_no = 'OP2610002' AND status = '1'), '/',
           (SELECT COUNT(*) FROM timeslot_occupancy WHERE resource_type = '5'
              AND resource_id = 'S2024001' AND source_doc_no = 'OP2610002')),
    '0/2/0|0/1/1', '退选后名额退回、状态已退选、占用作废；再选成功，占用行复用已作废的那一条');

-- ---------------------------------------------------------------- 调课与统计
CALL t_case('KC-21', '课程', 'C12', '课程-教师调课',
    '教师申请调课，两级审批通过后生效',
    '原周一 3-4 的教室、教师、班级与学生占用全部作废，改为周四 3-4 在 A103');
CALL sp_approve('AP202601000004', 'A001', '1', '因设备调试同意调课');
CALL sp_approve('AP202601000004', 'A002', '1', '同意');
CALL sp_reschedule('AP202601000004');
CALL p_assert_eq('KC-21',
    (SELECT CONCAT(
        SUM(CASE WHEN resource_type = '1' THEN 1 ELSE 0 END), '/',
        SUM(CASE WHEN resource_type = '2' THEN 1 ELSE 0 END), '/',
        SUM(CASE WHEN resource_type = '3' THEN 1 ELSE 0 END), '/',
        SUM(CASE WHEN resource_type = '5' THEN 1 ELSE 0 END), '/',
        SUM(CASE WHEN weekday = 4 AND start_period = 3 THEN 1 ELSE 0 END), '/',
        SUM(CASE WHEN weekday = 1 THEN 1 ELSE 0 END))
       FROM timeslot_occupancy WHERE source_doc_no = 'OP2520001' AND status = '1'),
    '1/1/1/8/11/0',
    '教室、教师、班级各 1 条加 8 名学生，共 11 条全部搬到周四 3-4，周一无残留');

CALL t_case('KC-22', '课程', 'C12', '课程-教师调课',
    '调课审批尚未通过，就先改课表',
    '被拒绝，调课须在审批通过后生效');
INSERT INTO approval (approval_no, biz_type, current_step, status, applicant_type,
                      applicant_no, open_no, apply_time, reason)
VALUES ('APTESTKC22', '1', '1', '1', '1', 'T006', 'OP2520002', NOW(3), '临时调课申请');
INSERT INTO schedule_change (change_no, open_no, change_type, applicant_no, apply_time, reason,
                             target_building_code, target_room_no, target_weekday,
                             target_start_period, target_end_period,
                             target_start_week, target_end_week, target_week_parity, approval_no)
VALUES ('SCTESTKC22', 'OP2520002', '1', 'T006', NOW(3), '临时调课申请',
        'A', '103', 4, 3, 4, 1, 16, '0', 'APTESTKC22');
CALL p_assert_error('KC-22', 1644, '审批通过',
    'CALL sp_reschedule(''APTESTKC22'')',
    '该调课单仍是待审状态');

CALL t_case('KC-23', '课程', '', '课程-调课统计',
    '教务员统计某学院所有教师在某学期的调课情况',
    '2025-2026-2 计算机学院共 1 张调课单，已通过');
CALL p_assert_eq('KC-23',
    (SELECT GROUP_CONCAT(CONCAT(teacher_no,':',n) ORDER BY teacher_no) FROM (
        SELECT t.teacher_no,COUNT(a.approval_no) AS n
        FROM teacher t LEFT JOIN schedule_change sc ON sc.applicant_no=t.teacher_no AND sc.change_type='1'
        LEFT JOIN teaching_class tc ON tc.open_no=sc.open_no AND tc.term_code='2025-2026-2'
        LEFT JOIN approval a ON a.approval_no=sc.approval_no AND a.status='3' AND tc.open_no IS NOT NULL
        WHERE t.college_code='C01' GROUP BY t.teacher_no) totals),
    'T001:0,T002:0,T003:0,T004:1,T006:0,T007:0','教师所属学院逐人核对已通过调课，含零次');

CALL t_case('KC-25', '课程', 'C12', '课程-调课申请',
    '教师选新时段提交调课申请：写调课单与待审审批单，提交时只做预检',
    '调课单记下目标周次与节次，审批单停在待审，原占用一行不动');
CALL sp_apply_schedule('OP2610001', '1', 'T006', '实验室维修，申请周六补课',
    'A', '104', 6, 1, 2, 1, 16, '0', @kc25_no, @kc25_appr);
CALL p_assert_eq('KC-25',
    (SELECT CONCAT(sc.change_type, '/', sc.target_weekday, '/', sc.target_start_period, '/', a.status, '/',
                   (SELECT COUNT(*) FROM timeslot_occupancy o
                     WHERE o.source_doc_no = 'OP2610001' AND o.status = '1'))
       FROM schedule_change sc JOIN approval a ON a.approval_no = sc.approval_no
      WHERE sc.change_no = @kc25_no),
    '1/6/1/1/8', '调课单记目标星期与起始节，审批单待审，原占用仍是 8 行');

CALL t_case('KC-26', '课程', 'C12', '课程-停课生效',
    '停课申请两级通过后生效：只作废占用，不登记新时段，教学班置停课',
    '该教学班的 5 条有效占用全部作废，教学班状态转为停课');
CALL sp_apply_schedule('OP2610002', '2', 'T001', '教室整修，申请停课',
    NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, @kc26_no, @kc26_appr);
CALL sp_approve(@kc26_appr, 'A001', '1', '同意停课');
CALL sp_approve(@kc26_appr, 'A002', '1', '同意');
CALL sp_reschedule(@kc26_appr);
CALL p_assert_eq('KC-26',
    (SELECT CONCAT(
        (SELECT COUNT(*) FROM timeslot_occupancy WHERE source_doc_no = 'OP2610002' AND status = '1'), '/',
        tc.status, '/', sc.change_type)
       FROM teaching_class tc, schedule_change sc
      WHERE tc.open_no = 'OP2610002' AND sc.change_no = @kc26_no),
    '0/4/2', '占用全部作废，教学班置停课，单据类型为停课');

ROLLBACK;
