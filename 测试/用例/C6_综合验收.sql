-- 五项业务决策的端到端样本。每段在保存点后独立构造，结束时恢复。
SET NAMES utf8mb4;
SET @app_role='admin', @app_login_no=NULL;
SET timestamp=UNIX_TIMESTAMP('2026-12-15 12:00:00');
START TRANSACTION;

-- 两班合场，120 名考生分两室。按考场序号分配，每间 60 名。
SAVEPOINT seats;
INSERT INTO teaching_class(open_no,plan_no,course_no,term_code,capacity,selected_count,status)
VALUES ('ECLASS01',9,'C1003','2026-2027-1',60,60,'5'),
       ('ECLASS02',9,'C1003','2026-2027-1',60,60,'5');
INSERT INTO teaching_assignment(open_no,teacher_no,teach_role,assigned_hours)
VALUES ('ECLASS01','T001','1',32),('ECLASS02','T006','1',32);
INSERT INTO student(student_no,name,enroll_year,enroll_date)
WITH RECURSIVE numbers AS (SELECT 1 AS n UNION ALL SELECT n+1 FROM numbers WHERE n<120)
SELECT CONCAT('TEST',LPAD(n,3,'0')),CONCAT('考生',n),2023,'2023-09-01' FROM numbers;
INSERT INTO student_status(student_no,status,study_status)
SELECT student_no,'1','1' FROM student WHERE student_no LIKE 'TEST%';
INSERT INTO enrollment(student_no,open_no,window_no,course_no,term_code,enroll_time,status,study_nature,exempt_flag,review_flag)
SELECT student_no,IF(student_no<='TEST060','ECLASS01','ECLASS02'),3,'C1003','2026-2027-1',NOW(),'1','1',0,'1'
FROM student WHERE student_no LIKE 'TEST%';
INSERT INTO exam_schedule(exam_no,name,type,term_code,exam_stage,exam_date,start_period,end_period,status,revision)
VALUES ('R2-EX','合场期末考试','1','2026-2027-1','3','2027-01-04',1,2,'1',1);
INSERT INTO exam_class(exam_no,open_no) VALUES ('R2-EX','ECLASS01'),('R2-EX','ECLASS02');
SET @rooms=JSON_ARRAY(JSON_OBJECT('seq',1,'building','A','room','101','teacher','T002','assistants',JSON_ARRAY('T004'),'count',60),
                      JSON_OBJECT('seq',2,'building','A','room','103','teacher','T003','count',60));
CALL t_case('YH-01','综合验收','C16','考试-安排考试','少配一个名额','合计 119，拒绝发布');
CALL p_assert_error('YH-01',1644,'分室人数合计',
    'CALL sp_publish_exam(''R2-EX'',JSON_SET(@rooms,''$[1].count'',59))','按实际应考集核对总数');
CALL sp_publish_exam('R2-EX',@rooms);
CALL t_case('YH-02','综合验收','C16','考试-安排考试','两班 120 人按学号分两室','各 60 人，120 个不同学号，考场、监考与分配共 125 条');
CALL p_assert_eq('YH-02',(SELECT CONCAT(COUNT(DISTINCT student_no),'/',SUM(room_seq_no=1),'/',SUM(room_seq_no=2),
    '/', (SELECT (SELECT COUNT(*) FROM exam_room WHERE exam_no='R2-EX')
                + (SELECT COUNT(*) FROM exam_invigilator WHERE exam_no='R2-EX')
                + (SELECT COUNT(*) FROM exam_assignment WHERE exam_no='R2-EX')))
    FROM v_exam_students WHERE exam_no='R2-EX'),'120/60/60/125','核对考生集合与三类考务记录');
SET @app_role='teacher',@app_login_no='T004';
CALL t_case('YH-23','综合验收','C15','考试-安排考试','合场考试第一室安排副监考','副监考仅查到本人负责的第一室');
CALL p_assert_eq('YH-23',(SELECT GROUP_CONCAT(CONCAT(room_seq_no,'/',invigilator_role)) FROM v_invigilation
    WHERE exam_no='R2-EX'),'1/2','副监考参与监考分配，工号与考场对应');
SET @app_role='student',@app_login_no='TEST061';
CALL t_case('YH-03','综合验收','','考试-学生考表','第二室首位考生查本人考场','只返回 A103');
CALL p_assert_eq('YH-03',(SELECT GROUP_CONCAT(CONCAT(building_code,room_no)) FROM v_exam_roster WHERE exam_no='R2-EX'),
    'A103','按分配结果定位个人考场');
SET @app_role='teacher',@app_login_no='T001';
CALL t_case('YH-04','综合验收','','考试-考试学生名单','合场后任课教师仅查本人班级','本班 60 人，首尾学号正确');
CALL p_assert_eq('YH-04',(SELECT CONCAT(COUNT(*),'/',MIN(student_no),'/',MAX(student_no)) FROM v_exam_students
    WHERE exam_no='R2-EX'),'60/TEST001/TEST060','按教学班裁剪名单');
ROLLBACK TO seats;

-- 补考和缓考均通过实际分配取得资格，沿用原修读。
SAVEPOINT marks;
SET @app_role='admin',@app_login_no=NULL;
INSERT INTO exam_schedule(exam_no,name,type,term_code,exam_stage,exam_date,start_period,end_period,status,revision)
VALUES ('R2-M','数据库补考','2','2026-2027-1','1','2026-09-12',1,2,'1',1),
       ('R2-D','数据库缓考','3','2026-2027-1','1','2026-09-12',3,4,'1',1);
INSERT INTO exam_class(exam_no,open_no) VALUES ('R2-M','OP2510001'),('R2-D','OP2510001');
CALL sp_exam_arrange('R2-M',1,'A','101','T001',1,2);
CALL sp_exam_arrange('R2-D',1,'A','101','T001',3,4);
CALL t_case('YH-05','综合验收','C26','考试-缓考名单','分别核对补考与获准缓考','补考仅修读 6，缓考仅修读 2 并绑定获准申请');
CALL p_assert_eq('YH-05',(SELECT GROUP_CONCAT(CONCAT(exam_no,':',enroll_no,':',IFNULL(deferral_no,'-')) ORDER BY exam_no)
    FROM exam_assignment WHERE exam_no IN ('R2-D','R2-M')),'R2-D:2:DF2026001,R2-M:6:-','补缓考名单及审批来源');
CALL t_case('YH-06','综合验收','C26','','其他学生补考录分','没有个人分配即拒绝');
CALL p_assert_error('YH-06',1644,'场次、教师','CALL sp_submit_exam_score(''R2-M'',1,''T002'',76,@ap)','不能把正考通过者补录进名单');
SET timestamp=UNIX_TIMESTAMP('2026-09-12 09:39:59');
CALL t_case('YH-29','综合验收','C26','','补考结束前一秒提交实分','当场尚未结束，拒绝录分');
CALL p_assert_error('YH-29',1644,'场次、教师','CALL sp_submit_exam_score(''R2-M'',6,''T002'',76,@ap)','按末节下课时刻判断');
SET timestamp=UNIX_TIMESTAMP('2026-12-15 12:00:00');
SAVEPOINT retry_mark;
CALL sp_submit_exam_score('R2-M',6,'T002',58,@ap);
CALL sp_approve(@ap,'A001','1','初审');
CALL sp_approve(@ap,'A002','1','终审');
CALL t_case('YH-24','综合验收','C27','','正考和补考均为 58','均未达标，保留两次记录，计入较早发布的正考');
CALL p_assert_eq('YH-24',(SELECT CONCAT(COUNT(*),'/',MAX(IF(counted,grade_source,NULL)),'/',
    (SELECT COUNT(*) FROM v_passed_course WHERE student_no='S2023006' AND course_no='C0003'))
    FROM v_student_transcript WHERE student_no='S2023006' AND open_no='OP2510001'),'2/正考/0','同分决胜与学分达标分别核验');
ROLLBACK TO retry_mark;
CALL sp_submit_exam_score('R2-M',6,'T002',76,@ap);
CALL sp_approve(@ap,'A001','1','初审');
SET @unpublished=(SELECT COUNT(*) FROM v_student_transcript WHERE student_no='S2023006' AND grade_mark='2');
CALL sp_approve(@ap,'A002','1','终审');
SET @app_role='student',@app_login_no='S2023006';
CALL t_case('YH-07','综合验收','C27','成绩-查学生某课成绩','正考 58，补考 76','终审前隐藏补考，终审后保留正考，计入补考 76');
CALL p_assert_eq('YH-07',(SELECT CONCAT(@unpublished,'/',GROUP_CONCAT(CONCAT(grade_source,':',total_score,':',counted)
    ORDER BY grade_mark)) FROM v_student_transcript WHERE course_no='C0003'),
    '0/正考:58.0:0,补考:76.0:1','最高成绩与考试来源绑定');
SET @app_role='teacher',@app_login_no='T002';
CALL t_case('YH-25','综合验收','C27','成绩-成绩分布','教师查询补考发布后的名单与分布','教师名单注明补考 76，中等两人，不及格零人');
CALL p_assert_eq('YH-25',(SELECT CONCAT(grade_source,'/',total_score,'/',
    (SELECT SUM(student_count) FROM v_grade_distribution WHERE open_no='OP2510001' AND band_name='中'),'/',
    (SELECT SUM(student_count) FROM v_grade_distribution WHERE open_no='OP2510001' AND band_name='不及格'))
    FROM v_teacher_roster WHERE enroll_no=6),'补考/76.0/2/0','按本次修读取一条有效实分');
SET @app_role='admin',@app_login_no=NULL;
CALL sp_submit_exam_score('R2-D',2,'T002',82,@ap);
CALL sp_approve(@ap,'A001','1','初审');
CALL sp_approve(@ap,'A002','1','终审');
CALL t_case('YH-08','综合验收','C26','','缓考分数与获准申请可追溯','真实考试及获准缓考单相符');
CALL p_assert_eq('YH-08',(SELECT CONCAT(exam_no,'/',mark_reason,'/',total_score) FROM grade_record
    WHERE enroll_no=2 AND grade_mark='4' AND pub_time IS NOT NULL),'R2-D/DF2026001/82.0','缓考证据链');
ROLLBACK TO marks;

-- 两名教师，一门课程，一次完成，两个独立得分。
SAVEPOINT review;
INSERT INTO teaching_assignment(open_no,teacher_no,teach_role,assigned_hours) VALUES ('OP2610001','T001','2',16);
INSERT INTO review_batch(batch_no,type,year,term_code,start_date,end_date,status,min_sample)
VALUES ('R2-B','1',2026,'2026-2027-1','2026-12-14','2026-12-16','2',2);
INSERT INTO review_item(item_code,item_title,item_type,required_flag,options,value_range,weight,sort_no,batch_no)
VALUES ('R2-Q','教学效果','1','1','1|2|3|4|5','1-5',100,1,'R2-B');
SET @form=JSON_ARRAY(JSON_OBJECT('teacher','T001','item','R2-Q','score',5),
                     JSON_OBJECT('teacher','T006','item','R2-Q','score',2));
SET @app_role='student',@app_login_no='S2023001';
CALL t_case('YH-09','综合验收','C19','评教-学生评分','合讲只评一人','缺另一名教师的必答项');
CALL p_assert_error('YH-09',1644,'所有教师','CALL sp_submit_review(65,''R2-B'',JSON_REMOVE(@form,''$[1]''))','漏评时拒绝');
CALL t_case('YH-10','综合验收','C22','评教-学生评分','最后一位教师评分越界','整次提交撤销');
CALL p_assert_error('YH-10',1644,'分制','CALL sp_submit_review(65,''R2-B'',JSON_SET(@form,''$[1].score'',9))','后半段失败也撤销前半段');
SET @partial=(SELECT COUNT(*) FROM review_result WHERE batch_no='R2-B');
CALL sp_submit_review(65,'R2-B',@form);
CALL t_case('YH-11','综合验收','C19','评教-学生评分','同一修读重复提交','已评后拒绝');
CALL p_assert_error('YH-11',1644,'本课已评','CALL sp_submit_review(65,''R2-B'',@form)','一门课仅提交一次');
SET @app_login_no='S2023002';
CALL sp_submit_review(66,'R2-B',@form);
SET @app_role='admin',@app_login_no=NULL;
SET timestamp=UNIX_TIMESTAMP('2026-12-17 12:00:00');
UPDATE review_batch SET status='4',pub_time=NOW(3) WHERE batch_no='R2-B';
CALL t_case('YH-12','综合验收','C29','评教-学生评分','评教结果、评分与完成标记','失败残留 0，四条评教结果，两条完成，逐师均分 5 与 2');
CALL p_assert_eq('YH-12',(SELECT CONCAT(@partial,'/',SUM(sample_count),'/',
    (SELECT COUNT(*) FROM enrollment WHERE open_no='OP2610001' AND review_flag='2'),'/',
    GROUP_CONCAT(CONCAT(teacher_no,':',ROUND(mean_score,1)) ORDER BY teacher_no))
    FROM v_review_indicators WHERE batch_no='R2-B'),'0/4/2/T001:5.0,T006:2.0','各教师得分独立');
SET @app_role='teacher',@app_login_no='T006';
CALL t_case('YH-13','综合验收','C22','评教-课程详细结果','合讲教师只能看到本人得分','仅返回 2.00');
CALL p_assert_eq('YH-13',(SELECT GROUP_CONCAT(score) FROM v_review_course WHERE course_no='C1003'),'2.00','不展示另一位教师的分数');
ROLLBACK TO review;

-- 第 8 周周三这一段换成周六、另一教师和教室。原周次两侧保持不变。
SET @app_role='admin',@app_login_no=NULL;
SET timestamp=UNIX_TIMESTAMP('2026-10-12 12:00:00');
SAVEPOINT adjust;
INSERT INTO teaching_assignment(open_no,teacher_no,teach_role,assigned_hours)
VALUES ('OP2610001','T001','2',2);
CALL sp_apply_session_change(9,8,8,'T006','调整一周','A','103','T001',6,5,6,8,8,'0',@sc,@ap);
CALL sp_approve(@ap,'A001','1','同意');
CALL sp_approve(@ap,'A002','1','同意');
CALL sp_reschedule(@ap);
CALL t_case('YH-14','综合验收','C15','课程-教师调课','第 8 周单次调课并换教师','原段拆为 1～7、9～16 周，新课仅第 8 周');
CALL p_assert_eq('YH-14',(SELECT GROUP_CONCAT(CONCAT(start_week,'-',end_week,':',weekday,':',room_no,':',teacher_no)
    ORDER BY start_week) FROM class_session WHERE open_no='OP2610001' AND status='1'),
    '1-7:3:101:T006,8-8:6:103:T001,9-16:3:101:T006','原时段与目标时段均按批准范围保存');
CALL t_case('YH-15','综合验收','C15','课程-教师调课','课表同步','五名学生新时段有效，原时段只有当周释放');
CALL p_assert_eq('YH-15',(SELECT CONCAT(COUNT(*),'/',SUM(weekday=6),'/',
    SUM(weekday=3 AND start_week<=8 AND end_week>=8)) FROM v_student_schedule
    WHERE open_no='OP2610001' AND term_code='2026-2027-1'),'15/5/0','学生三段课表');
CALL t_case('YH-16','综合验收','C12','课程-教师调课','重复办理原单','禁止重复生效');
CALL p_assert_error('YH-16',1644,'未生效','CALL sp_reschedule(@ap)','已处理单据保持原结果');
ROLLBACK TO adjust;

SAVEPOINT parity;
CALL sp_schedule_class('OP2610005','A','102',2,1,2,1,15,'1','T003');
CALL sp_schedule_class('OP2610005','A','102',4,3,4,1,16,'0','T003');
SET @session=(SELECT session_no FROM class_session WHERE open_no='OP2610005' AND weekday=2 AND status='1');
CALL sp_apply_session_change(@session,5,9,'T003','连续三次单周课','A','103','T003',6,1,2,6,10,'2',@sc,@ap);
CALL sp_approve(@ap,'A001','1','初审');
CALL sp_approve(@ap,'A002','1','终审');
CALL sp_reschedule(@ap);
CALL t_case('YH-17','综合验收','C15','课程-教师调课','单周部分区间改双周','保留周四全段，三个周六和五次周二');
CALL p_assert_eq('YH-17',(SELECT CONCAT(SUM(IF(weekday=4,1,0)),'/',
    SUM(IF(weekday=6,f_week_count(start_week,end_week,week_parity),0)),'/',
    SUM(IF(weekday=2,f_week_count(start_week,end_week,week_parity),0)))
    FROM class_session WHERE open_no='OP2610005' AND status='1'),'1/3/5','按实际周计数');
ROLLBACK TO parity;

SAVEPOINT borrowing;
CALL sp_apply_booking('T001','2026-2027-1','A','103',60,6,1,2,10,10,'0','社团活动',@ap);
CALL sp_approve(@ap,'A001','1','初审');
CALL sp_apply_booking('T002','2026-2027-1','A','103',60,6,1,2,10,10,'0','另一活动',@ap2);
CALL sp_approve(@ap2,'A001','1','同意');
CALL sp_approve(@ap2,'A002','1','同意');
CALL t_case('YH-18','综合验收','C15','教室-借用','另一借用获批后房间被占','终审复验发现冲突');
CALL p_assert_error('YH-18',1644,'SP_BOOK','CALL sp_approve(@ap,''A002'',''1'',''终审'')','终审失败回滚');
CALL t_case('YH-19','综合验收','C12','教室-借用','冲突后审批与时段','单据留在终审，仅一条初审轨迹');
CALL p_assert_eq('YH-19',(SELECT CONCAT(rb.approval_status,'/',COUNT(*))
    FROM room_booking rb JOIN resource_approval_step s USING(approval_no)
    WHERE rb.approval_no=@ap GROUP BY rb.approval_status),'2/1','审批和教室安排同成同败');
ROLLBACK TO borrowing;

SET timestamp=UNIX_TIMESTAMP('2026-12-15 12:00:00');
SAVEPOINT major_limit;
INSERT INTO class_major(open_no,major_code) VALUES('OP2610004','M001');
CALL t_case('YH-26','综合验收','','课程-学生选课','教学班仅限其他专业','拒绝跨专业选课');
CALL p_assert_error('YH-26',1644,'专业不在限选范围',
    'CALL sp_enroll(''S2024002'',''OP2610004'',4,@en)','按当前学籍判定');
INSERT INTO class_major(open_no,major_code) VALUES('OP2610004','M002');
CALL sp_enroll('S2024002','OP2610004',4,@en);
CALL t_case('YH-27','综合验收','','课程-学生选课','限选名单增加该生当前专业','成功修读且只占一个名额');
CALL p_assert_eq('YH-27',(SELECT CONCAT(tc.selected_count,'/',e.student_no) FROM teaching_class tc
    JOIN enrollment e USING(open_no) WHERE e.enroll_no=@en),'1/S2024002','核对修读和教学班人数');
ROLLBACK TO major_limit;

-- 小型培养方案：20 分普通课程，8 分独立毕设，额外构造同课程的及格修读以验证防重。
SET timestamp=UNIX_TIMESTAMP('2027-06-20 12:00:00');
SAVEPOINT thesis;
UPDATE grade_item_score SET score=95 WHERE grade_record_no='GR000064' AND score IS NULL;
UPDATE grade_record SET entry_status='3',pub_time=NOW(3) WHERE pub_time IS NULL;
UPDATE program SET total_credits=28,req_major=13,req_limited=4,req_free=3 WHERE program_no=1;
DELETE FROM program_item WHERE program_no=1 AND course_no IN ('C0001','C0002','C1003');
UPDATE thesis_project SET total_score=59,grade_level='不及格' WHERE student_no='S2023004';
INSERT INTO plan(plan_no,status,mismatch_flag,credits,total_hours,course_no,term_code,college_code,assessment_no,staff_no)
VALUES (601,'3',0,8,256,'C9001','2025-2026-2','C01',3,'A001');
INSERT INTO teaching_class(open_no,plan_no,course_no,term_code,capacity,selected_count,status)
VALUES ('R2THESIS',601,'C9001','2025-2026-2',20,1,'5');
INSERT INTO grading_scheme(open_no,status,weight_precision,rounding_rule,pass_threshold)
VALUES ('R2THESIS','2',10000,'1',60);
INSERT INTO enrollment(student_no,open_no,window_no,course_no,term_code,enroll_time,status,study_nature,exempt_flag,review_flag)
VALUES ('S2023003','R2THESIS',2,'C9001','2025-2026-2','2025-12-27','1','1',0,'2');
INSERT INTO grade_record(grade_record_no,enroll_no,grade_mark,total_score,entry_status,pub_time)
VALUES ('R2-DUP',LAST_INSERT_ID(),'1',95,'3',NOW(3));
CALL sp_grad_audit('R2-GRAD','A002');
CALL t_case('YH-20','综合验收','C23','','任务和课程同时出现','20 加 8 恰好达标，独立毕设只计一次');
CALL p_assert_eq('YH-20',(SELECT CONCAT(earned_credits,'/',audit_conclusion) FROM grad_audit
    WHERE batch_no='R2-GRAD' AND student_no='S2023003'),'28.0/毕业','同一成果去重');
CALL t_case('YH-21','综合验收','C23','','毕设不合格和缺结果','已发布 59 分不毕业，缺任务待核');
CALL p_assert_eq('YH-21',(SELECT CONCAT(earned_credits,'/',audit_conclusion,'/',
    (SELECT COUNT(*) FROM grad_audit WHERE batch_no='R2-GRAD' AND student_no='S2023008'))
    FROM grad_audit WHERE batch_no='R2-GRAD' AND student_no='S2023004'),
    '20.0/不毕业/0','区分未发布与不及格');
UPDATE program_item SET requirement_no=1 WHERE program_no=1 AND is_thesis=1;
UPDATE program SET req_major=21 WHERE program_no=1;
CALL sp_grad_audit('R2-CORE','A002');
CALL t_case('YH-28','综合验收','C23','','培养方案把毕设归入必修类别','任务满足必修门槛，总学分仍为 28');
CALL p_assert_eq('YH-28',(SELECT CONCAT(earned_credits,'/',audit_conclusion) FROM grad_audit
    WHERE batch_no='R2-CORE' AND student_no='S2023003'),'28.0/毕业','类别与总学分共用认定结果');
UPDATE thesis_project SET pub_time=NULL WHERE student_no='S2023003';
CALL sp_grad_audit('R2-UNPUB','A002');
CALL t_case('YH-22','综合验收','C27','','普通课程有同名成绩，毕设尚未发布','不得替代独立毕设结论');
CALL p_assert_eq('YH-22',(SELECT COUNT(*) FROM grad_audit WHERE batch_no='R2-UNPUB'
    AND student_no='S2023003'),0,'未发布毕设列入待核');
ROLLBACK TO thesis;
ROLLBACK;
