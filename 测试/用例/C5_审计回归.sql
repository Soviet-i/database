-- 设计审计回归。统一业务时钟，所有业务写入最终回滚。
SET NAMES utf8mb4;
SET @app_role='admin', @app_login_no=NULL;
SET timestamp=UNIX_TIMESTAMP('2026-12-15 12:00:00');
START TRANSACTION;

CALL t_case('FH-01','审计回归','C16','课程-学生选课','缩容到已选人数以下','5 人班缩为 4 席应被拒绝');
CALL p_assert_error('FH-01',3819,'CK_TEACHING_CLASS_SELECTED_COUNT',
    'UPDATE teaching_class SET capacity=4 WHERE open_no=''OP2610001''','缩容不得造成超额');

CALL t_case('FH-02','审计回归','C16','课程-排课','空班排入过小教室','按开放名额判容量');
CALL p_assert_error('FH-02',1644,'容量不足',
    'CALL sp_schedule_class(''OP2610005'',''A'',''104'',2,1,2,1,16,''0'',''T003'')','空班也需要足够座位');

SAVEPOINT schedule;
UPDATE teaching_class SET teach_mode='2' WHERE open_no='OP2610005';
CALL t_case('FH-03','审计回归','C15','课程-排课','多媒体课排入普通教室','拒绝设备不匹配');
CALL p_assert_error('FH-03',1644,'多媒体教室',
    'CALL sp_schedule_class(''OP2610005'',''A'',''102'',2,1,2,1,16,''0'',''T003'')','普通教室容量足够但缺多媒体');
UPDATE teaching_qualification SET valid_from='2030-01-01' WHERE teacher_no='T003' AND course_no='C0005';
CALL t_case('FH-04','审计回归','C25','课程-排课','资格尚未生效','拒绝排课');
CALL p_assert_error('FH-04',1644,'授课资格',
    'CALL sp_schedule_class(''OP2610005'',''A'',''103'',2,1,2,1,16,''0'',''T003'')','2030 年的授权不能排 2026 年的课');
ROLLBACK TO schedule;

CALL t_case('FH-05','审计回归','C15','课程-排课冲突','单周第 1～3 周和第 2 周','同教室同节次，两条均有效');
CALL sp_schedule_class('OP2610005','A','103',7,1,2,1,3,'1','T003');
CALL sp_precheck_slot('1','A-103','2026-2027-1',7,1,2,2,2,'0');
CALL sp_schedule_class('OP2610005','A','103',7,1,2,2,2,'0','T003');
CALL p_assert_eq('FH-05',(SELECT COUNT(*) FROM class_session
    WHERE open_no='OP2610005' AND status='1' AND weekday=7 AND start_period=1),2,'没有共同上课周，预检和排课均放行');
CALL t_case('FH-06','审计回归','C15','','校历范围','拒绝本学期未定义的周次和节次');
CALL p_assert_error('FH-06',1644,'SP_PERIOD',
    'CALL sp_precheck_slot(''1'',''A-103'',''2026-2027-1'',7,14,14,26,26,''0'')','第 26 周第 14 节超出校历');
CALL t_case('FH-07','审计回归','C11','课程-学生选课','误传往期窗口','拒绝跨学期选课');
CALL p_assert_error('FH-07',1644,'窗口','CALL sp_enroll(''S2024002'',''OP2610004'',1,@en)','往期阶段已关闭');
SAVEPOINT withdrawal;
UPDATE enrollment_window SET close_time='2026-12-15 12:00:00' WHERE window_no=6;
CALL t_case('FH-08','审计回归','C11','课程-学生选课','恰好到退选截止时刻','拒绝退选');
CALL p_assert_error('FH-08',1644,'退选窗口','CALL sp_withdraw(70)','精确到截止时刻');
ROLLBACK TO withdrawal;
SAVEPOINT public_course;
DELETE FROM class_group WHERE open_no='OP2610004';
CALL t_case('FH-09','审计回归','C15','课程-学生选课','无行政班的选修课与个人课表冲突','按真实课次拒绝');
CALL p_assert_error('FH-09',1644,'时间冲突','CALL sp_enroll(''S2023001'',''OP2610004'',3,@en)','周三第 3、4 节冲突');
ROLLBACK TO public_course;
CALL t_case('FH-10','审计回归','C06','','只改开课计划编号','拒绝课程不符的引用');
CALL p_assert_error('FH-10',1644,'不匹配的计划',
    'UPDATE teaching_class SET plan_no=14 WHERE open_no=''OP2610005''','替换计划也检查冗余');
CALL t_case('FH-11','审计回归','','','学分非半分步长','拒绝 3.1 学分');
CALL p_assert_error('FH-11',3819,'CK_COURSE_CREDITS','UPDATE course SET credits=3.1 WHERE course_no=''C0003''','学分须为 0.5 的倍数');

SAVEPOINT exams;
INSERT INTO exam_schedule(exam_no,name,type,term_code,exam_stage,exam_date,start_period,end_period,status,revision)
VALUES ('FH-E1','甲','1','2025-2026-2','3','2026-06-26',3,4,'1',1),
       ('FH-E2','乙','1','2025-2026-2','3','2026-06-26',3,4,'1',1);
INSERT INTO exam_class (exam_no,open_no) VALUES ('FH-E1','OP2520002'),('FH-E2','OP2520003');
CALL sp_exam_arrange('FH-E1','1','B','201','T006',3,4);
CALL t_case('FH-12','审计回归','C15','考试-安排考试','考生相同，监考及教室各异','拒绝学生撞考');
CALL p_assert_error('FH-12',1644,'SP_EXAM',
    'CALL sp_exam_arrange(''FH-E2'',''1'',''A'',''103'',''T002'',3,4)','相同 8 人不能同时参加两场考试');
CALL t_case('FH-13','审计回归','C16','考试-安排考试','对已发布考试重复分配整场人数','重复发布被拒');
CALL p_assert_error('FH-13',1644,'已发布考试',
    'CALL sp_exam_arrange(''FH-E1'',''2'',''B'',''202'',''T005'',3,4)','禁止重复分配');
CALL t_case('FH-14','审计回归','C15','考试-安排考试','发布参数与考表节次不同','拒绝错节');
CALL p_assert_error('FH-14',1644,'节次与考试安排',
    'CALL sp_exam_arrange(''FH-E2'',''1'',''A'',''103'',''T002'',5,6)','场次与考试安排同源');
CALL t_case('FH-15','审计回归','C15','考试-学生考表','当前个人考表','排除本人已获缓考和撤销场次');
SET @app_role='student',@app_login_no='S2023002';
SET @before_cancel=(SELECT GROUP_CONCAT(exam_no) FROM v_exam_roster WHERE term_code='2025-2026-1');
UPDATE exam_schedule SET status='4' WHERE exam_no='EX20260102';
CALL p_assert_eq('FH-15',CONCAT(@before_cancel,'/',(SELECT COUNT(*) FROM v_exam_roster
    WHERE term_code='2025-2026-1')),'EX20260102/0','缓考后剩 1 场，另一场撤销后为 0');
SET @app_role='admin',@app_login_no=NULL;
ROLLBACK TO exams;

SAVEPOINT scores;
UPDATE grade_item_score SET item_no=1 WHERE grade_record_no='GR000049';
CALL t_case('FH-16','审计回归','C17','','错班成绩项冒充必录项','拒绝提交');
CALL p_assert_error('FH-16',1644,'缺项','CALL sp_submit_grades(''OP2520003'',''T002'',@ap)','项目数相同，项目归属错误');
ROLLBACK TO scores;
CALL sp_apply_change('GR000001',96,'更正','T002',@gc,@ap);
CALL t_case('FH-17','审计回归','C21','成绩-教师改分','第二份未结改分单','同一成绩在办时拒绝');
CALL p_assert_error('FH-17',1644,'在办改分','CALL sp_apply_change(''GR000001'',97,''重复'',''T002'',@gc2,@ap2)','同一旧值不能重复申请');
CALL t_case('FH-18','审计回归','C20','成绩-教师改分','其他学院初审','拒绝跨学院审批');
CALL p_assert_error('FH-18',1644,'审批岗位或学院','CALL sp_approve(@ap,''A003'',''1'',''同意'')','错误学院');
CALL sp_approve(@ap,'A001','1','同意');
SAVEPOINT stale;
UPDATE grade_item_score SET score=94 WHERE grade_record_no='GR000001';
CALL t_case('FH-19','审计回归','C21','成绩-改分事务失败','原值已变','本单终审批复与写分一并撤销');
CALL p_assert_error('FH-19',1644,'原成绩或修改资格','CALL sp_approve(@ap,''A002'',''1'',''同意'')','旧值失效');
ROLLBACK TO stale;
CALL sp_approve(@ap,'A002','1','同意');
CALL t_case('FH-20','审计回归','C21','成绩-教师改分','改分明细和总评同步','原值 95，新值 96，两处均为 96');
CALL p_assert_eq('FH-20',(SELECT CONCAT(c.old_score,'/',c.new_score,'/',g.total_score,'/',s.score)
    FROM grade_change c JOIN grade_record g USING(grade_record_no)
    JOIN grade_item_score s ON s.grade_record_no=c.grade_record_no AND s.item_no=c.item_no
    WHERE c.grade_change_no=@gc AND c.effect_time IS NOT NULL),'95.0/96.0/96.0/96.0','改分前后值可核对');
ROLLBACK TO scores;

CALL t_case('FH-21','审计回归','C17','','平时 80 期末 90，获批后期末 95','30% 与 70% 加权，87.0 改至 90.5');
UPDATE grade_item_score SET score=95 WHERE grade_record_no='GR000064' AND score IS NULL;
UPDATE grade_item_score SET score=80 WHERE grade_record_no='GR000057' AND item_no=8;
CALL sp_submit_grades('OP2520004','T005',@sub);
CALL sp_approve(@sub,'A001','1','初审');
CALL sp_approve(@sub,'A002','1','终审');
CALL sp_publish_grades('OP2520004');
SET @initial=(SELECT total_score FROM grade_record WHERE grade_record_no='GR000057');
CALL sp_apply_item_change('GR000057',9,95,'期末分更正','T005',@gc,@ap);
CALL sp_approve(@ap,'A001','1','初审');
CALL sp_approve(@ap,'A002','1','终审');
CALL p_assert_eq('FH-21',(SELECT CONCAT(@initial,'/',total_score) FROM grade_record
    WHERE grade_record_no='GR000057'),'87.0/90.5','总评按项目重算一次');
ROLLBACK TO scores;
INSERT INTO grade_record (grade_record_no,enroll_no,grade_mark,total_score,entry_status,entry_time,pub_time)
VALUES ('FH-MAKEUP',6,'2',76,'3',NOW(),NOW());
CALL t_case('FH-22','审计回归','C27','成绩-查学生某课成绩','正考失败后补考通过','保留两次成绩，学分只计一次');
CALL p_assert_eq('FH-22',(SELECT CONCAT(GROUP_CONCAT(total_score ORDER BY grade_mark),'/',
    (SELECT COUNT(*) FROM v_passed_course WHERE student_no='S2023006' AND course_no='C0003'))
    FROM v_student_transcript WHERE student_no='S2023006' AND open_no='OP2510001'),
    '58.0,76.0/1','历史两条，达标课程一条');
ROLLBACK TO scores;

SAVEPOINT status_case;
UPDATE status_change SET type_code='CT03',new_value='状态=4' WHERE change_no='SC2026001';
CALL sp_approve('AP202601000005','A001','1','初审');
CALL sp_approve('AP202601000005','A002','1','终审');
SET @prior=(SELECT status FROM student_status WHERE student_no='S2023007');
CALL sp_effect_status('SC2026001','A002');
CALL t_case('FH-23','审计回归','C13','','审批与退学生效分离','终审仍在读，执行生效后退学');
CALL p_assert_eq('FH-23',(SELECT CONCAT(@prior,'/',ss.status,'/',sc.effect_status)
    FROM student_status ss JOIN status_change sc USING(student_no) WHERE sc.change_no='SC2026001'),
    '1/4/2','按 CT03 规则生效');
ROLLBACK TO status_case;
CALL sp_approve('AP202601000005','A001','1','初审');
CALL sp_approve('AP202601000005','A002','1','终审');
UPDATE student_status SET current_grade=3 WHERE student_no='S2023007';
CALL sp_effect_status('SC2026001','A002');
CALL t_case('FH-24','审计回归','C20','','原值快照发生变化','保持学籍，单据记冲突');
CALL p_assert_eq('FH-24',(SELECT CONCAT(ss.status,'/',sc.effect_status)
    FROM student_status ss JOIN status_change sc USING(student_no) WHERE sc.change_no='SC2026001'),
    '1/3','异动生效时检查原值');
ROLLBACK TO status_case;

UPDATE student_status SET status='2' WHERE student_no='S2023007';
CALL t_case('FH-25','审计回归','C28','毕设-学生选题','休学生提交选题申请','拒绝非在读学生');
CALL p_assert_error('FH-25',1644,'在读学生',
    'INSERT INTO thesis_topic_apply(apply_no,status,opinion,withdraw_reason,apply_time,student_no,topic_no)
     VALUES (''FH-APP'',''1'','''','''',NOW(),''S2023007'',''TP2027001'')','核对本人学籍和课题届别');
ROLLBACK TO status_case;
INSERT INTO thesis_topic_apply(apply_no,status,opinion,withdraw_reason,apply_time,student_no,topic_no)
VALUES ('FH-APP','2','同意','',NOW(),'S2023001','TP2027002');
CALL t_case('FH-26','审计回归','C28','毕设-学生选题','同一学生同届第二个任务','拒绝第二次确认');
CALL p_assert_error('FH-26',1644,'已有毕设任务',
    'INSERT INTO thesis_project(project_no,student_no,topic_no,apply_no,status,confirm_date)
     VALUES (''FH-PROJ'',''S2023001'',''TP2027002'',''FH-APP'',''1'',CURDATE())','同届限一个有效任务');
ROLLBACK TO status_case;
CALL t_case('FH-27','审计回归','','评教-学生评分','跨评价批次答题','拒绝错批次指标');
CALL p_assert_error('FH-27',1644,'指标、批次',
    'INSERT INTO review_result(enroll_no,teacher_no,batch_no,submit_time,answers)
     SELECT e.enroll_no,''T003'',''RB2025B'',''2026-01-15'',
            JSON_ARRAY(JSON_OBJECT(''item_code'',''RB2025A-I01'',''num_score'',4))
     FROM enrollment e WHERE e.open_no=''OP2510002'' ORDER BY e.enroll_no LIMIT 1','A 批的指标不能作为 B 批答案');

SAVEPOINT graduation;
UPDATE grade_item_score SET score=95 WHERE grade_record_no='GR000064' AND score IS NULL;
UPDATE grade_record SET entry_status='3',pub_time=NOW(3) WHERE pub_time IS NULL;
UPDATE program SET status='3' WHERE program_no=1;
CALL sp_grad_audit('FH-NONE','A002');
CALL t_case('FH-28','审计回归','C23','','有效培养方案缺失','零条正式结论');
CALL p_assert_eq('FH-28',(SELECT COUNT(*) FROM grad_audit WHERE batch_no='FH-NONE'),0,'缺方案列为待核');
UPDATE program SET status='2',total_credits=20,req_major=13,req_limited=4,req_free=3 WHERE program_no=1;
DELETE FROM program_item WHERE program_no=1 AND course_no IN ('C0001','C0002','C1003','C9001');
CALL sp_grad_audit('FH-LIMIT','A002');
CALL t_case('FH-29','审计回归','C23','','恰好达到总量和分类要求','3 人毕业、5 人不毕业');
CALL p_assert_eq('FH-29',(SELECT GROUP_CONCAT(student_no ORDER BY student_no)
    FROM grad_audit WHERE batch_no='FH-LIMIT' AND audit_conclusion='毕业'),
    'S2023003,S2023004,S2023008','核对达标学生名单');
ROLLBACK TO graduation;

SAVEPOINT thesis;
INSERT INTO thesis_topic_apply(apply_no,status,opinion,withdraw_reason,apply_time,student_no,topic_no)
VALUES ('FH-A1','1','','',NOW(),'S2023007','TP2027001'),
       ('FH-A2','1','','',NOW(),'S2023007','TP2027002'),
       ('FH-A3','1','','',NOW(),'S2023008','TP2027001');
SET @app_role='teacher',@app_login_no='T001';
CALL sp_confirm_topic('FH-A1','T001','2','接收',@project);
CALL t_case('FH-30','审计回归','C28','毕设-学生选题','教师确认最后一个课题名额','新建一个任务，其余申请失效');
CALL p_assert_eq('FH-30',CONCAT(
    (SELECT COUNT(*) FROM thesis_project WHERE student_no='S2023007' AND project_no=@project),
    '/', (SELECT status FROM thesis_topic_apply WHERE apply_no='FH-A2')),
    '1/5','确认选题和失效同步');
CALL t_case('FH-31','审计回归','C28','毕设-学生选题','已满课题再次确认','拒绝第三个任务');
CALL p_assert_error('FH-31',1644,'容量已满',
    'CALL sp_confirm_topic(''FH-A3'',''T001'',''2'',''接收'',@another)','终审时核对容量');
SET @app_role='admin',@app_login_no=NULL;
ROLLBACK TO thesis;

SAVEPOINT defer_exam;
SET timestamp=UNIX_TIMESTAMP('2026-01-02 10:00:00');
INSERT INTO approval(approval_no,biz_type,current_step,status,applicant_type,applicant_no,enroll_no,apply_time)
VALUES ('FH-DEFER','4','1','1','2','S2023001',1,NOW());
INSERT INTO exam_deferral(deferral_no,reason,material_ref,apply_date,enroll_no,exam_no,approval_no)
VALUES ('FH-DF','因病','test.pdf',CURDATE(),1,'EX20260101','FH-DEFER');
CALL sp_approve('FH-DEFER','A001','1','同意');
CALL sp_approve('FH-DEFER','A002','1','同意');
CALL t_case('FH-32','审计回归','C26','考试-缓考名单','缓考终审后本人退出当前应考名单','本人不在当前应考名单，其他 6 位学生及 3 项考务资源仍有效');
CALL p_assert_eq('FH-32',(SELECT CONCAT(
    (SELECT COUNT(*) FROM v_current_assignment WHERE exam_no='EX20260101' AND student_no='S2023001'),'/',
    (SELECT COUNT(*) FROM v_current_assignment WHERE exam_no='EX20260101'),'/',
    (SELECT (SELECT COUNT(*) FROM exam_room WHERE exam_no='EX20260101')
          + (SELECT COUNT(*) FROM exam_invigilator WHERE exam_no='EX20260101')))),
    '0/6/3','缓考对当前应考名单与考务资源的影响');
ROLLBACK TO defer_exam;
SET timestamp=UNIX_TIMESTAMP('2026-12-15 12:00:00');

SAVEPOINT multi_slot;
CALL sp_schedule_class('OP2610005','A','102',2,1,2,1,16,'0','T003');
CALL sp_schedule_class('OP2610005','A','102',4,3,4,1,16,'0','T003');
CALL t_case('FH-33','审计回归','C15','课程-教师调课','原课次无法唯一定位','拒绝覆盖整个教学班的课表');
CALL p_assert_error('FH-33',1644,'原课次不唯一',
    'CALL sp_apply_schedule(''OP2610005'',''1'',''T003'',''调整周二'',''A'',''103'',6,1,2,1,16,''0'',@sc,@ap)',
    '原安排有两段，必须传入明确的安排号');
ROLLBACK TO multi_slot;
ROLLBACK;
