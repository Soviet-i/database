# -*- coding: utf-8 -*-
"""
教务系统概念模型（PowerDesigner CDM 的**唯一数据源**）
=========================================================================
本文件只有数据，没有逻辑。改模型＝改这里，然后运行：

    python build.py            # 生成 ../教务系统概念模型.cdm + 报告
    python build.py --check    # 只校验，不写文件

写法速查
--------
domain(code, name, no=, fill=, panel=(行, 列))      域；panel 只影响全局图分块
entity(code=, name=, domain=, attrs=[...])          实体；attrs 每项：
     ("名称", "CODE", "类型", "标志", "备注")        标志可省；备注可省
     标志：PK 主标识 / NN 非空 / UQ 唯一键成员
     类型：A10 定长串 / VA50 变长串 / TXT 长文本 / I 整数 /
           N8 数值 / N8,2 定点小数 / D 日期 / DT 日期时间 / BL 布尔
relationship(源, 目标, 联系名, 基数)                 端点可写实体代码或实体名称
     基数：1:1 / 1:n / m:n / 0..1:n / 1:0..n / 0..1:0..n …（左:右）
     可选 ident="to"（右边依赖左边，即识别联系，弱实体用）
weak_ref(源, 目标, 说明)                            多态弱引用：不生成联系对象，只作审计留痕

约定（引擎会检查）
-----------------
1. 每个实体必须有主标识；**弱实体可以没有自有主标识**，此时必须有一条指向它的识别联系
   （ident="to"），由父实体的主标识迁移成主键。
2. 外键**只由联系表达**，不要在子实体里重复写父实体的主标识列，
   否则 PD 生成 PDM 时会多迁移一列。
3. 实体代码、属性代码用大写 ASCII；中文只出现在名称里。
4. 属性代码在实体内唯一即可；数据项代码由引擎拼成 ``实体代码_属性代码``。
5. 图片由 MODEL["diagrams"] 显式列出；``auto_diagrams=False`` 关掉"每域自动一张"。
6. 多态引用（操作日志的"对象类型＋对象标识"）用 weak_refs 声明，
   不建强联系——这是 7.4.2 R-SP-09、R-OP-10 的口径。

规模：9 个域 / 63 个实体 / 468 个属性 / 112 条联系 / 11 张图。
=========================================================================
"""

MODEL = dict(
    name="教务系统概念数据模型",
    code="EDU_GLOBAL_CDM",
    comment="九域集成的全局概念模型：63 个实体、112 条联系；含弱实体（识别联系）、码表、"
            "明细与审计类实体，可直接生成逻辑模型、物理模型与建库 DDL。",
    output="../教务系统概念模型.cdm",
    auto_diagrams=False,

    # ------------------------------------------------------------------
    # 域：panel 是全局图里的 3×3 面板格位（行, 列）；颜色用于实体填充
    # ------------------------------------------------------------------
    domains=[
        dict(code="ORG", name="组织与人员域", no="①", fill="#DEEAF6", panel=(0, 0)),
        dict(code="KC", name="课程与选课域", no="②", fill="#FFF2CC", panel=(0, 1)),
        dict(code="KS", name="考试域", no="④", fill="#E4DFEC", panel=(0, 2)),
        dict(code="XJ", name="学籍域", no="⑤", fill="#E2EFDA", panel=(1, 0)),
        dict(code="HUB", name="审批与审计域", no="⑨", fill="#F2F2F2", panel=(1, 1)),
        dict(code="CJ", name="成绩域", no="③", fill="#DDEBF7", panel=(1, 2)),
        dict(code="BS", name="毕业设计域", no="⑦", fill="#FCE4D6", panel=(2, 0)),
        dict(code="PJ", name="评教与审计域", no="⑧", fill="#FBE2E2", panel=(2, 1)),
        dict(code="ZY", name="资源与场地域", no="⑥", fill="#EDEDED", panel=(2, 2)),
    ],

    # ------------------------------------------------------------------
    # 实体（63 个）
    # ------------------------------------------------------------------
    entities=[
        # ================= ① 组织与人员（8） =================
        dict(code="COLLEGE", name="学院", domain="ORG", note="教学组织单位；开课、人事与经费归属的落点", attrs=[
            ("学院代码", "CODE", "A10", "PK"),
            ("学院名称", "NAME", "VA50", "NN"),
            ("学院简称", "SHORT_NAME", "VA20"),
            ("类型", "TYPE", "A1", "NN", "学院/系/中心"),
            ("所属校区", "CAMPUS", "VA20"),
            ("负责人工号", "LEADER_NO", "A20", "", "教师工号，弱引用"),
            ("联系电话", "PHONE", "VA20"),
            ("状态", "STATUS", "A1", "NN", "1 在用/2 停用"),
        ]),
        dict(code="MAJOR", name="专业", domain="ORG", note="培养单位，隶属学院", attrs=[
            ("专业代码", "CODE", "A20", "PK"),
            ("专业名称", "NAME", "VA50", "NN"),
            ("部颁专业代码", "NATIONAL_CODE", "VA20"),
            ("部颁专业名称", "NATIONAL_NAME", "VA80"),
            ("学科门类", "DISCIPLINE", "VA20", "NN", "13 大门类"),
            ("学制", "DURATION_YEARS", "I", "NN", "年"),
            ("授予学位", "DEGREE_TYPE", "A1", "NN", "学士/硕士/博士"),
            ("专业方向说明", "DIRECTION", "VA200"),
            ("状态", "STATUS", "A1", "NN", "1 在用/2 停用"),
        ]),
        dict(code="CLASS", name="班级", domain="ORG", note="行政班；不存学院代码，学院经专业传递", attrs=[
            ("班级编号", "CODE", "A30", "PK"),
            ("班级名称", "NAME", "VA50", "NN"),
            ("年级", "GRADE_YEAR", "I", "NN", "入学级，年"),
            ("状态", "STATUS", "A1", "NN", "1 在用/2 已毕业/3 已撤"),
        ]),
        dict(code="STUDENT", name="学生", domain="ORG", note="只放固有属性；当前学院/专业/班级见学籍", attrs=[
            ("学号", "NO", "A20", "PK"),
            ("姓名", "NAME", "VA50", "NN"),
            ("性别", "GENDER", "A1", "", "1 男/2 女"),
            ("出生日期", "BIRTH_DATE", "D"),
            ("身份证号", "ID_CARD", "A64", "", "敏感；18 位"),
            ("民族", "ETHNIC", "VA20"),
            ("生源地", "HOMETOWN", "VA60"),
            ("学制", "DURATION_YEARS", "I", "", "年"),
            ("入学级", "ENROLL_YEAR", "I", "NN", "入学年份，永不改变"),
            ("入学日期", "ENROLL_DATE", "D", "NN"),
            ("入学专业代码", "ENROLL_MAJOR_CODE", "A20", "", "弱引用；入学即固定"),
            ("高考考生号", "GAOKAO_NO", "VA20"),
            ("联系电话", "PHONE", "VA20"),
            ("电子邮箱", "EMAIL", "VA100"),
        ]),
        dict(code="TEACHER", name="教师", domain="ORG", note="授课、监考、导师、评教对象的统一主体", attrs=[
            ("工号", "NO", "A20", "PK"),
            ("姓名", "NAME", "VA50", "NN"),
            ("性别", "GENDER", "A1", "", "1 男/2 女"),
            ("出生日期", "BIRTH_DATE", "D"),
            ("身份证号", "ID_CARD", "A64", "", "敏感"),
            ("职称", "TITLE", "A1", "", "教授/副教授/讲师/助教/其他"),
            ("学历", "EDUCATION", "A1"),
            ("学位", "DEGREE", "A1"),
            ("研究方向", "RESEARCH_FIELD", "VA200"),
            ("入职日期", "HIRE_DATE", "D"),
            ("联系电话", "PHONE", "VA20"),
            ("电子邮箱", "EMAIL", "VA100"),
            ("在职状态", "EMPLOY_STATUS", "A1", "NN", "1 在职/2 离职/3 退休/4 外聘"),
        ]),
        dict(code="ADMIN", name="教务管理员", domain="ORG", note="岗位细分院系岗/教务处岗，不拆实体", attrs=[
            ("教工号", "NO", "A20", "PK"),
            ("姓名", "NAME", "VA50", "NN"),
            ("岗位", "POST", "A1", "NN", "院系岗/教务处岗"),
            ("数据范围", "DATA_SCOPE", "A1", "", "全校/本院系"),
            ("联系电话", "PHONE", "VA20"),
            ("在职状态", "EMPLOY_STATUS", "A1", "NN", "1 在职/2 离职/3 退休"),
        ]),
        dict(code="TITLE_CHANGE", name="职称变更", domain="ORG", note="教师职称历史；只追加，同一时刻一条有效", attrs=[
            ("生效日期", "EFFECT_DATE", "D", "PK"),
            ("职称", "TITLE", "A1", "NN", "教授/副教授/讲师/助教/其他"),
            ("评定日期", "ASSESS_DATE", "D"),
            ("备注", "REMARK", "VA200"),
        ]),
        dict(code="TEACHING_QUALIFICATION", name="授课资格", domain="ORG", note="教师可授的课程与起始时间；资格长期有效", attrs=[
            ("课程号", "COURSE_NO", "A8", "PK", "与工号共同构成弱实体主键"),
            ("有效期起", "VALID_FROM", "D", "NN"),
        ]),

        # ================= ⑤ 学籍（6） =================
        dict(code="STUDENT_STATUS", name="学籍", domain="XJ", note="学生的当前归属与状态快照；主键＝学号（弱实体）", attrs=[
            ("当前年级", "CURRENT_GRADE", "I", "", "年；留级会变"),
            ("学籍状态", "STATUS", "A1", "NN", "1 在读/2 休学/3 保留学籍/4 退学/5 肄业/6 毕业/7 结业"),
            ("在校状态", "STUDY_STATUS", "A1", "NN", "1 在校/2 离校"),
            ("状态生效学期", "EFFECT_TERM", "VA12"),
            ("预计毕业日期", "EXPECT_GRAD_DATE", "D"),
        ]),
        dict(code="STATUS_CHANGE", name="学籍异动", domain="XJ", note="只追加；保留原值快照与目标值，审批状态记在本单，审批环节另存学籍审批记录", attrs=[
            ("异动单号", "NO", "A30", "PK", "XJ-YYYYMM-NNN"),
            ("申请人类型", "APPLICANT_TYPE", "A1", "NN", "1 教师代提/2 学生本人"),
            ("申请人编号", "APPLICANT_NO", "A20", "NN", "教师工号或学号，弱引用"),
            ("申请时间", "APPLY_TIME", "DT", "NN"),
            ("生效学期", "EFFECT_TERM", "VA12"),
            ("原值快照", "OLD_SNAPSHOT", "TXT", "", "学院/专业/班级/年级/状态"),
            ("目标值", "NEW_VALUE", "TXT", "", "空表示该项不变"),
            ("异动原因", "REASON", "TXT"),
            ("生效状态", "EFFECT_STATUS", "A1", "NN", "1 待生效/2 已生效/3 冲突待裁决"),
            ("生效时间", "EFFECT_TIME", "DT"),
            ("生效人", "EFFECT_OPERATOR", "A20"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "NN", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "NN", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
        dict(code="CHANGE_TYPE", name="异动类别", domain="XJ", note="异动种类字典；13 类", attrs=[
            ("类别编号", "CODE", "A20", "PK", "如 SUSPEND/TRANSFER"),
            ("名称", "NAME", "VA50", "NN", "休学/转专业/退学…"),
            ("分类", "CATEGORY", "A1", "NN", "状态变更/归属变更/终结"),
            ("是否改归属", "CHANGE_AFFIL", "BL", "NN"),
            ("生效规则", "EFFECT_RULE", "A1", "", "审批日/下一学期/下一学年/毕业审核时"),
            ("是否终态", "IS_FINAL", "BL", "NN"),
        ]),
        dict(code="CHANGE_RULE", name="异动类别规则", domain="XJ", note="状态机的数据化表示：类别＋原状态→新状态", attrs=[
            ("原学籍状态", "FROM_STATUS", "A1", "PK", "1~7"),
            ("新学籍状态", "TO_STATUS", "A1", "NN", "1~7"),
            ("规则说明", "REMARK", "VA200"),
        ]),
        dict(code="FAMILY", name="家庭成员", domain="XJ", note="学籍卡片附表；主键＝学号＋姓名＋关系", attrs=[
            ("姓名", "NAME", "VA50", "PK"),
            ("关系", "RELATION", "A1", "PK", "父/母/配偶/子女"),
            ("证件类型", "ID_TYPE", "A1"),
            ("证件号哈希", "ID_NO", "A64"),
            ("联系电话", "PHONE", "VA20"),
            ("是否在职", "WORKING", "BL"),
        ]),
        dict(code="GRAD_AUDIT", name="毕业资格审核", domain="XJ", note="每生每批次一条结论；主键＝学号＋审核批次", attrs=[
            ("审核批次", "BATCH", "A30", "PK"),
            ("要求学分", "REQUIRED_CREDITS", "N5,1", "NN"),
            ("已获学分", "EARNED_CREDITS", "N5,1", "NN"),
            ("审核结论", "AUDIT_CONCLUSION", "VA10", "NN", "毕业/不毕业"),
            ("审核时间", "AUDIT_TIME", "DT"),
            ("审核人", "AUDITOR_NO", "A20"),
            ("备注", "REMARK", "VA200"),
        ]),
        # ================= ② 课程与选课（12） =================
        dict(code="COURSE", name="课程", domain="KC", note="培养方案中的课程；先修关系自反", attrs=[
            ("课程号", "NO", "A8", "PK"),
            ("课程名称", "NAME", "VA50", "NN"),
            ("英文名称", "EN_NAME", "VA60"),
            ("学分", "CREDITS", "N3,1", "NN"),
            ("总学时", "TOTAL_HOURS", "I", "NN"),
            ("讲课学时", "LECTURE_HOURS", "I"),
            ("实践学时", "PRACTICE_HOURS", "I"),
            ("课程类别", "TYPE", "A1", "NN", "公共课/专业课/实践教学课/思政/双创"),
            ("课程简介", "INTRO", "TXT"),
            ("状态", "STATUS", "A1", "NN", "1 在用/2 停用"),
        ]),
        dict(code="PROGRAM", name="培养方案", domain="KC", note="某专业某年级的课程总体安排；一版启用后条目不再改", attrs=[
            ("方案编号", "ID", "I", "PK"),
            ("方案名称", "NAME", "VA50", "NN"),
            ("适用年级", "GRADE_YEAR", "I", "NN", "入学级"),
            ("学制", "DURATION_YEARS", "I", "NN"),
            ("总学分", "TOTAL_CREDITS", "N5,1", "NN"),
            ("总学时", "TOTAL_HOURS", "I"),
            ("必修学分要求", "REQ_MAJOR", "N5,1", "NN", "毕业最低必修学分"),
            ("限选学分要求", "REQ_LIMITED", "N5,1", "NN", "毕业最低限选学分"),
            ("任选学分要求", "REQ_FREE", "N5,1", "NN", "毕业最低任选学分"),
            ("版本号", "VERSION_NO", "A10", "NN"),
            ("生效学年", "EFFECT_YEAR", "I"),
            ("状态", "STATUS", "A1", "NN", "1 草拟/2 启用/3 停用"),
        ]),
        dict(code="PROGRAM_ITEM", name="培养方案条目", domain="KC", note="方案中「一门课＋其修读与考核规定」一行", attrs=[
            ("条目编号", "ID", "I", "PK"),
            ("建议开课学期", "SUGGEST_TERM", "I", "NN", "方案内第 N 学期"),
            ("学分", "CREDITS", "N3,1", "NN"),
            ("总学时", "TOTAL_HOURS", "I", "NN"),
            ("讲课学时", "LECTURE_HOURS", "I"),
            ("实践学时", "PRACTICE_HOURS", "I"),
            ("是否计入学分绩点", "GPA_FLAG", "BL", "NN"),
            ("毕设认定", "IS_THESIS", "BL", "NN", "1 从当届毕设任务认定实践学分"),
        ]),
        dict(code="STUDY_REQUIREMENT", name="修读要求", domain="KC", note="必修/限选/任选/选修（码表）", attrs=[
            ("修读要求编号", "ID", "I", "PK"),
            ("名称", "NAME", "VA50", "NN"),
            ("是否计入必修学分", "MAJOR_CREDIT_FLAG", "BL", "NN"),
            ("排序", "SORT_NO", "I"),
        ]),
        dict(code="ASSESSMENT_TYPE", name="考核方式", domain="KC", note="考试/考查（码表）；决定是否进排考", attrs=[
            ("考核方式编号", "ID", "I", "PK"),
            ("考核名称", "NAME", "VA50", "NN"),
            ("是否安排考试", "EXAM_FLAG", "BL", "NN"),
            ("成绩构成说明", "COMPOSE_DESC", "VA60"),
        ]),
        dict(code="PLAN", name="开课计划", domain="KC", note="某学期某学院对某门课的开课安排；教学班的上一层", attrs=[
            ("开课计划编号", "ID", "I", "PK"),
            ("学分", "CREDITS", "N3,1", "NN"),
            ("总学时", "TOTAL_HOURS", "I", "NN"),
            ("讲课学时", "LECTURE_HOURS", "I"),
            ("实践学时", "PRACTICE_HOURS", "I"),
            ("状态", "STATUS", "A1", "NN", "1 待建班/2 待排课/3 已发布/4 已撤销"),
            ("计划班级数", "PLANNED_CLASS_COUNT", "I"),
            ("违和标志", "MISMATCH_FLAG", "BL", "", "学分学时与培养方案条目不符"),
            ("已确认标志", "CONFIRM_FLAG", "BL", "", "违和后二次确认"),
        ]),
        dict(code="TEACHING_CLASS", name="教学班", domain="KC", note="一门课在一学期的开课单元；所有教学结果的挂载点", attrs=[
            ("开课编号", "NO", "A10", "PK", "学期码＋5 位流水"),
            ("分组名称", "GROUP_NAME", "VA60"),
            ("选课容量", "CAPACITY", "I", "NN"),
            ("已选人数", "SELECTED_COUNT", "I", "NN"),
            ("排课人数", "SCHEDULED_COUNT", "I"),
            ("状态", "STATUS", "A1", "NN", "1 待排课/2 已排课/3 可选/4 停课/5 已结课/6 已撤销"),
            ("上课方式", "TEACH_MODE", "A1"),
            ("周学时", "WEEKLY_HOURS", "I"),
            ("每周上课次数", "WEEKLY_SESSIONS", "I", "", "可变参数，按本班上课方式设定"),
            ("每次连排节数", "PERIODS_PER_SESSION", "I", "", "连续排几节；与每周上课次数共同决定周学时"),
        ]),
        dict(code="TERM", name="学期", domain="KC", note="时间坐标系；全库统一学年学期码", attrs=[
            ("学年学期码", "CODE", "VA12", "PK", "2026-2027-1"),
            ("学年", "ACADEMIC_YEAR", "A9", "NN"),
            ("学期序", "TERM_NO", "I", "NN"),
            ("开始日期", "START_DATE", "D", "NN"),
            ("结束日期", "END_DATE", "D", "NN"),
            ("教学周数", "WEEKS", "I", "NN"),
            ("当前学期标志", "CURRENT_FLAG", "BL", "NN"),
            ("状态", "STATUS", "A1", "", "1 未开始/2 进行中/3 已结束"),
        ]),
        dict(code="ENROLLMENT_WINDOW", name="选课阶段", domain="KC", note="选课/退选/免听的开放时段；替代在学期上挂七个时间字段", attrs=[
            ("选课阶段编号", "ID", "I", "PK"),
            ("阶段名称", "NAME", "VA50", "NN"),
            ("阶段类别", "CATEGORY", "A1", "NN", "1 正选/2 补选/3 退选/4 重修报名/5 免听申请"),
            ("开放时间", "OPEN_TIME", "DT", "NN"),
            ("截止时间", "CLOSE_TIME", "DT", "NN"),
            ("适用年级", "GRADE_YEAR", "I", "", "空＝全部年级"),
            ("状态", "STATUS", "A1", "NN", "1 未开始/2 开放/3 已关闭"),
        ]),
        dict(code="ENROLLMENT", name="选课记录", domain="KC", note="学生的一次修读；成绩的唯一上游；学生与教学班的 m:n 实体化", attrs=[
            ("选课记录号", "ID", "I", "PK"),
            ("选课时间", "ENROLL_TIME", "DT", "NN"),
            ("状态", "STATUS", "A1", "NN", "1 已选/2 已退选"),
            ("修读性质", "STUDY_NATURE", "A1", "NN", "1 初修/2 重修/3 补修"),
            ("免听标识", "EXEMPT_FLAG", "BL", "NN", "与状态正交"),
            ("退选时间", "WITHDRAW_TIME", "DT"),
            ("补重学期", "MAKEUP_TERM", "VA12"),
            ("评教状态", "REVIEW_FLAG", "A1", "NN", "1 应评/2 已评"),
            ("评教时间", "REVIEW_TIME", "DT"),
        ]),
        dict(code="CLASS_SESSION", name="上课安排", domain="KC", note="时段、地点和教师一致的一段课次", attrs=[
            ("安排号", "SESSION_NO", "I", "PK"),
            ("星期", "WEEKDAY", "TI", "NN"),
            ("起始节", "START_PERIOD", "TI", "NN"),
            ("结束节", "END_PERIOD", "TI", "NN"),
            ("起始周", "START_WEEK", "TI", "NN"),
            ("结束周", "END_WEEK", "TI", "NN"),
            ("单双周", "WEEK_PARITY", "A1", "NN"),
            ("状态", "STATUS", "A1", "NN"),
        ]),
        dict(code="SCHEDULE_CHANGE", name="调课单", domain="KC", note="调课与停课的申请单；目标时段与目标教室记在本单，审批状态记在本单，审批环节另存课程审批记录", attrs=[
            ("调课单号", "NO", "A30", "PK"),
            ("变更类型", "CHANGE_TYPE", "A1", "NN", "1 调课/2 停课"),
            ("申请人工号", "APPLICANT_NO", "A20", "NN", "教师工号，弱引用"),
            ("申请时间", "APPLY_TIME", "DT", "NN"),
            ("申请事由", "REASON", "TXT"),
            ("原起始周", "FROM_WEEK", "TI"),
            ("原结束周", "THROUGH_WEEK", "TI"),
            ("生效时间", "EFFECT_TIME", "DT"),
            ("目标起始周", "TARGET_START_WEEK", "TI"),
            ("目标结束周", "TARGET_END_WEEK", "TI"),
            ("目标单双周", "TARGET_WEEK_PARITY", "A1", "", "0 全周/1 单周/2 双周"),
            ("目标星期", "TARGET_WEEKDAY", "TI"),
            ("目标起始节", "TARGET_START_PERIOD", "TI"),
            ("目标结束节", "TARGET_END_PERIOD", "TI"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "NN", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "NN", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
        dict(code="EXEMPTION_APPLY", name="免听申请", domain="KC", note="免听申请单；申请人由选课记录带出，审批状态记在本单，审批环节另存课程审批记录", attrs=[
            ("免听申请号", "NO", "A30", "PK"),
            ("申请事由", "REASON", "TXT"),
            ("申请时间", "APPLY_TIME", "DT", "NN"),
            ("教师确认人工号", "CONFIRM_NO", "A20", "", "免听前置确认，不是审批环节"),
            ("教师确认结果", "CONFIRM_RESULT", "A1", "", "1 同意/2 不同意"),
            ("教师确认时间", "CONFIRM_TIME", "DT"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "NN", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "NN", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
        dict(code="ATTACHMENT", name="附件", domain="KC", note="申请随附的证明材料；按单据类型与审批单号逻辑引用业务单（R-KC-25）", attrs=[
            ("附件编号", "ID", "I", "PK"),
            ("所属单据类型", "DOC_TYPE", "A2", "NN", "1 调课/2 停课/3 免听/4 缓考/5 改分/6 查卷/7 学籍异动/8 借用/9 毕设/10 成绩审核"),
            ("材料类型", "MATERIAL_TYPE", "A1"),
            ("存储路径", "STORAGE_URI", "VA200"),
            ("上传人工号", "UPLOADER_NO", "A20"),
            ("上传时间", "UPLOAD_TIME", "DT", "NN"),
            ("审批单号", "APPROVAL_NO", "A30", "", "逻辑引用对应业务单，不建外键"),
        ]),

        # ================= ③ 成绩（9） =================
        dict(code="GRADING_SCHEME", name="计分方案", domain="CJ", note="一个教学班的成绩计算规则；弱实体（教学班）", attrs=[
            ("方案状态", "STATUS", "A1", "NN", "1 草稿/2 已确认/3 停用"),
            ("权重精度", "WEIGHT_PRECISION", "I", "", "权重按基点计，合计 10000"),
            ("舍入方式", "ROUNDING_RULE", "A1", "", "四舍五入/进位/截断，总评只舍入一次"),
            ("及格线", "PASS_THRESHOLD", "N5,1", "", "0~100，随方案冻结"),
        ]),
        dict(code="GRADING_ITEM", name="成绩项", domain="CJ", note="方案中的一个成绩构成；门数与名称随课程自由配置", attrs=[
            ("成绩项号", "ID", "I", "PK"),
            ("项目编号", "ITEM_CODE", "A20", "NN", "同一计分方案内唯一"),
            ("项目名称", "NAME", "VA50", "NN"),
            ("权重基点", "WEIGHT_POINT", "N5", "NN", "基点 0~10000，合计 10000"),
            ("是否计入总评", "INCLUDED", "BL", "NN"),
            ("展示顺序", "SORT_NO", "I"),
        ]),
        dict(code="GRADE_RECORD", name="成绩记录", domain="CJ", note="一名学生一次修读的一条成绩；正考、补考、重修各占一条", attrs=[
            ("成绩记录号", "NO", "A30", "PK"),
            ("成绩标记", "GRADE_MARK", "A1", "NN", "1 正考/2 补考/3 重修/4 缓考/5 缺考/6 作弊/7 免修"),
            ("标记依据", "MARK_REASON", "TXT"),
            ("总评成绩", "TOTAL_SCORE", "N5,1", "", "0~100，未录为空"),
            ("登分状态", "ENTRY_STATUS", "A1", "NN", "1 未录/2 已录/3 已提交"),
            ("录入时间", "ENTRY_TIME", "DT"),
            ("发布时间", "PUB_TIME", "DT", "", "为空即未对外发布"),
        ]),
        dict(code="GRADE_ITEM_SCORE", name="成绩明细", domain="CJ", note="一条成绩下某个成绩项的实得分；弱实体（成绩记录＋成绩项）", attrs=[
            ("得分", "SCORE", "N5,1", "", "0~100，未录为空"),
            ("录入方式", "ENTRY_MODE", "A1", "", "单录/导入"),
        ]),
        dict(code="GRADE_CHANGE", name="改分申请", domain="CJ", note="对已发布成绩的一次拟更正；原值与新值都留在本单上，审批状态记在本单，审批环节另存成绩审批记录", attrs=[
            ("改分申请号", "NO", "A30", "PK"),
            ("申请学期码", "TERM_CODE", "VA12"),
            ("原成绩", "OLD_SCORE", "N5,1", "", "申请时该总评或成绩项的值"),
            ("新成绩", "NEW_SCORE", "N5,1", "", "审批通过后写入成绩的值"),
            ("变更原因", "REASON", "TXT"),
            ("凭据引用", "EVIDENCE_REF", "VA200"),
            ("申请人工号", "APPLICANT_NO", "A20", "NN", "教师工号，弱引用"),
            ("申请时间", "APPLY_TIME", "DT", "NN"),
            ("生效时间", "EFFECT_TIME", "DT", "", "审批通过并写入成绩记录的时间"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "NN", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "NN", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
        dict(code="GRADE_CHECK", name="查卷申请", domain="CJ", note="只核查不改分；查出错误后另起改分申请，审批状态记在本单，审批环节另存成绩审批记录", attrs=[
            ("查卷申请号", "NO", "A30", "PK"),
            ("申请原因", "REASON", "TXT"),
            ("目标类别", "TARGET_TYPE", "A1", "NN", "1 总评/2 成绩项"),
            ("查卷结论", "CHECK_CONCLUSION", "VA200"),
            ("申请时间", "APPLY_TIME", "DT", "NN"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "NN", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "NN", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
        dict(code="GRADE_REVIEW", name="成绩审核申请", domain="CJ", note="整班成绩提交或补缓考成绩的个人审核单；审批状态记在本单，审批环节另存成绩审批记录", attrs=[
            ("成绩审核申请号", "NO", "A30", "PK"),
            ("申请事由", "REASON", "TXT"),
            ("申请人工号", "APPLICANT_NO", "A20", "NN", "教师工号，弱引用"),
            ("申请时间", "APPLY_TIME", "DT", "NN"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "NN", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "NN", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
        dict(code="PAPER_ANALYSIS", name="试卷分析", domain="CJ", note="授课教师对该教学班的试卷分析；弱实体（教学班）", attrs=[
            ("分析正文", "BODY", "TXT"),
            ("分析时间", "RECORD_TIME", "DT"),
        ]),
        dict(code="GPA_RULE", name="绩点规则", domain="CJ", note="按版本成套，一版下面挂若干档位；换版只加新版本", attrs=[
            ("规则编号", "NO", "A20", "PK"),
            ("版本号", "VERSION_NO", "I", "PK"),
            ("生效范围", "EFFECT_SCOPE", "VA60"),
            ("状态", "STATUS", "A1", "NN", "1 启用/2 停用"),
        ]),
        dict(code="GPA_RULE_BAND", name="绩点档位", domain="CJ", note="一个分数区间与对应绩点；弱实体（绩点规则版本＋档位序号）", attrs=[
            ("档位序号", "BAND_NO", "I", "PK", "一版内从 1 起"),
            ("档位名称", "BAND_NAME", "VA10", "NN", "优/良/中/及格，或 A/B/C"),
            ("起始分", "LOWER_BOUND", "N5,1", "NN"),
            ("结束分", "UPPER_BOUND", "N5,1", "NN"),
            ("边界归属", "UPPER_INCLUDED", "BL", "", "TRUE 含上界"),
            ("绩点", "POINTS", "N3,1", "NN", "0~5"),
        ]),

        # ================= ④ 考试（3） =================
        dict(code="EXAM_SCHEDULE", name="考试安排", domain="KS", note="一场考试活动的时间与发布版本；修订不覆盖旧行", attrs=[
            ("考试编号", "NO", "A30", "PK"),
            ("活动名称", "NAME", "VA50"),
            ("考试类别", "TYPE", "A1", "NN", "1 正考/2 补考/3 缓考"),
            ("考试学期码", "TERM_CODE", "VA12", "NN"),
            ("考试学期类别", "EXAM_STAGE", "A1", "", "期初/期中/期末"),
            ("考试日期", "EXAM_DATE", "D", "NN"),
            ("起始节", "START_PERIOD", "TI", "NN", "1~14"),
            ("结束节", "END_PERIOD", "TI", "NN", "不小于起始节"),
            ("状态", "STATUS", "A1", "NN", "1 草稿/2 已发布/3 已替换/4 已撤销"),
            ("修订号", "REVISION", "I"),
            ("撤销原因", "CANCEL_REASON", "TXT"),
        ]),
        dict(code="EXAM_ROOM", name="考场分配", domain="KS", note="考试在具体教室的场地分配；弱实体（考试＋序号）", attrs=[
            ("考场分配序号", "SEQ_NO", "TI", "PK"),
            ("考场容量快照", "CAPACITY_SNAPSHOT", "I"),
            ("分配人数", "ASSIGNED_COUNT", "I", "", "按分室名单计数"),
            ("分配时间", "ALLOC_TIME", "DT"),
        ]),
        dict(code="EXAM_ASSIGNMENT", name="应考分配", domain="KS", note="同一考试中每条应考修读唯一归室", attrs=[
            ("分配时间", "ALLOC_TIME", "DT", "NN"),
        ]),
        dict(code="EXAM_DEFERRAL", name="缓考申请", domain="KS", note="针对一次选课记录的某场考试提出缓考；审批状态记在本单，审批环节另存考试审批记录", attrs=[
            ("缓考申请号", "NO", "A30", "PK"),
            ("申请原因", "REASON", "TXT"),
            ("证明材料引用", "MATERIAL_REF", "VA200"),
            ("申请日期", "APPLY_DATE", "D", "NN"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "NN", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "NN", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),

        # ================= ⑥ 资源与场地（5） =================
        dict(code="ROOM_BOOKING", name="教室借用单", domain="ZY", note="借用审批对应的目标教室、人数和时段；申请人、事由与审批进度都记在本单", attrs=[
            ("借用单号", "APPROVAL_NO", "A30", "PK", "与审批单号同值"),
            ("申请人工号", "APPLICANT_NO", "A20", "NN", "教师工号，弱引用"),
            ("申请时间", "APPLY_TIME", "DT", "NN"),
            ("申请事由", "REASON", "TXT"),
            ("使用人数", "PEOPLE_COUNT", "I", "NN"),
            ("星期", "WEEKDAY", "TI", "NN"),
            ("起始节", "START_PERIOD", "TI", "NN"),
            ("结束节", "END_PERIOD", "TI", "NN"),
            ("起始周", "START_WEEK", "TI", "NN"),
            ("结束周", "END_WEEK", "TI", "NN"),
            ("单双周", "WEEK_PARITY", "A1", "NN"),
            ("当前环节", "CURRENT_STEP", "A1", "NN", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "NN", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
        dict(code="BUILDING", name="教学楼", domain="ZY", note="教室所在楼栋；教室是它的弱实体", attrs=[
            ("教学楼号", "CODE", "A8", "PK", "如 教一"),
            ("教学楼名称", "NAME", "VA50", "NN"),
            ("校区", "CAMPUS", "VA20"),
            ("楼层数", "FLOORS", "I"),
            ("状态", "STATUS", "A1", "NN", "1 在用/2 停用"),
        ]),
        dict(code="ROOM_TYPE", name="教室类型", domain="ZY", note="普通/多媒体/机房/实验室（码表）；不可排课类型只能借用", attrs=[
            ("教室类型编号", "ID", "I", "PK"),
            ("类型名称", "NAME", "VA50", "NN"),
            ("是否可排课", "SCHEDULABLE_FLAG", "BL", "NN"),
        ]),
        dict(code="ROOM", name="教室", domain="ZY", note="上课与考试场地；主键＝教学楼号＋教室号（弱实体）", attrs=[
            ("教室号", "NO", "A10", "PK", "楼内唯一"),
            ("教室名称", "NAME", "VA50"),
            ("容量", "CAPACITY", "I", "NN"),
            ("教学功能区", "FUNCTION_AREA", "VA60"),
            ("状态", "STATUS", "A1", "NN", "1 可用/2 维修/3 停用/4 锁定"),
        ]),
        dict(code="TIMESLOT", name="节次基准", domain="ZY", note="节次时间基准；主键＝学年学期码＋节次（弱实体）", attrs=[
            ("节次", "PERIOD", "TI", "PK", "1~14"),
            ("起始时刻", "START_TIME", "TM", "", "只取 HH:MM"),
            ("结束时刻", "END_TIME", "TM", "", "只取 HH:MM"),
            ("节次类型", "SLOT_TYPE", "A1", "", "上午/下午/晚上"),
            ("每节时长", "PERIOD_MINUTES", "I", "NN", "可变参数，默认 45 分钟"),
            ("课间时长", "BREAK_MINUTES", "I", "NN", "可变参数，默认 10 分钟"),
        ]),

        # ================= ⑨ 审批与审计（8） =================
        dict(code="COURSE_APPROVAL_STEP", name="课程审批记录", domain="HUB", note="调课、停课与免听的环节流水，按业务域分表存放，只追加、不可改删", attrs=[
            ("记录号", "ID", "I", "PK"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "审批记录按此号归集"),
            ("环节序号", "STEP_ORD", "TI", "NN UQ", "1、2 两环"),
            ("环节名", "STEP_NAME", "VA20", "NN", "院系岗初审/教务处岗终审"),
            ("审批结果", "RESULT", "A1", "NN", "1 同意/2 退回"),
            ("审批意见", "OPINION", "TXT"),
            ("审批时间", "APPROVE_TIME", "DT", "NN"),
        ]),
        dict(code="GRADE_APPROVAL_STEP", name="成绩审批记录", domain="HUB", note="改分、查卷与成绩审核的环节流水，按业务域分表存放，只追加、不可改删", attrs=[
            ("记录号", "ID", "I", "PK"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "审批记录按此号归集"),
            ("环节序号", "STEP_ORD", "TI", "NN UQ", "1、2 两环"),
            ("环节名", "STEP_NAME", "VA20", "NN", "院系岗初审/教务处岗终审"),
            ("审批结果", "RESULT", "A1", "NN", "1 同意/2 退回"),
            ("审批意见", "OPINION", "TXT"),
            ("审批时间", "APPROVE_TIME", "DT", "NN"),
        ]),
        dict(code="EXAM_APPROVAL_STEP", name="考试审批记录", domain="HUB", note="缓考申请的环节流水，按业务域分表存放，只追加、不可改删", attrs=[
            ("记录号", "ID", "I", "PK"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "审批记录按此号归集"),
            ("环节序号", "STEP_ORD", "TI", "NN UQ", "1、2 两环"),
            ("环节名", "STEP_NAME", "VA20", "NN", "院系岗初审/教务处岗终审"),
            ("审批结果", "RESULT", "A1", "NN", "1 同意/2 退回"),
            ("审批意见", "OPINION", "TXT"),
            ("审批时间", "APPROVE_TIME", "DT", "NN"),
        ]),
        dict(code="STATUS_APPROVAL_STEP", name="学籍审批记录", domain="HUB", note="学籍异动申请的环节流水，按业务域分表存放，只追加、不可改删", attrs=[
            ("记录号", "ID", "I", "PK"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "审批记录按此号归集"),
            ("环节序号", "STEP_ORD", "TI", "NN UQ", "1、2 两环"),
            ("环节名", "STEP_NAME", "VA20", "NN", "院系岗初审/教务处岗终审"),
            ("审批结果", "RESULT", "A1", "NN", "1 同意/2 退回"),
            ("审批意见", "OPINION", "TXT"),
            ("审批时间", "APPROVE_TIME", "DT", "NN"),
        ]),
        dict(code="RESOURCE_APPROVAL_STEP", name="教室审批记录", domain="HUB", note="教室借用申请的环节流水，按业务域分表存放，只追加、不可改删", attrs=[
            ("记录号", "ID", "I", "PK"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "对应教室借用单，审批记录按此号归集"),
            ("环节序号", "STEP_ORD", "TI", "NN UQ", "1、2 两环"),
            ("环节名", "STEP_NAME", "VA20", "NN", "院系岗初审/教务处岗终审"),
            ("审批结果", "RESULT", "A1", "NN", "1 同意/2 退回"),
            ("审批意见", "OPINION", "TXT"),
            ("审批时间", "APPROVE_TIME", "DT", "NN"),
        ]),
        dict(code="THESIS_APPROVAL_STEP", name="毕设审批记录", domain="HUB", note="毕设课题、阶段提交与变更申请的环节流水，按业务域分表存放，只追加、不可改删", attrs=[
            ("记录号", "ID", "I", "PK"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "审批记录按此号归集"),
            ("环节序号", "STEP_ORD", "TI", "NN UQ", "1、2 两环"),
            ("环节名", "STEP_NAME", "VA20", "NN", "院系岗初审/教务处岗终审"),
            ("审批结果", "RESULT", "A1", "NN", "1 同意/2 退回"),
            ("审批意见", "OPINION", "TXT"),
            ("审批时间", "APPROVE_TIME", "DT", "NN"),
        ]),
        dict(code="AUDIT_LOG", name="操作日志", domain="HUB", note="业务事件留痕；按对象类型＋对象标识弱引用，不建强联系", attrs=[
            ("日志号", "NO", "A30", "PK"),
            ("对象类型", "OBJ_TYPE", "A20", "NN"),
            ("对象标识", "OBJ_ID", "A40", "NN"),
            ("操作人工号", "OPERATOR_NO", "A20"),
            ("事件", "EVENT", "A20", "NN", "登录/新增/修改/删除/导出/审批"),
            ("操作时间", "OPER_TIME", "DT", "NN"),
            ("来源IP", "SOURCE_IP", "VA45"),
        ]),
        # ================= ⑧ 评教（3） =================
        dict(code="REVIEW_BATCH", name="评价批次", domain="PJ", note="一次评教/调查的组织单元", attrs=[
            ("批次号", "NO", "A30", "PK"),
            ("评价类别", "TYPE", "A1", "NN", "课程评价/满意度调查"),
            ("年度", "YEAR", "I"),
            ("学期码", "TERM_CODE", "VA12"),
            ("开始日期", "START_DATE", "D", "NN"),
            ("截止日期", "END_DATE", "D", "NN"),
            ("状态", "STATUS", "A1", "NN", "1 草拟/2 开放/3 关闭/4 结果已发布"),
            ("最小样本阈值", "MIN_SAMPLE", "I", "", "低于则抑制"),
            ("结果发布时间", "PUB_TIME", "DT"),
        ]),
        dict(code="REVIEW_ITEM", name="问卷指标", domain="PJ", note="本批次采用的一份问卷的题目与权重；一个批次一套", attrs=[
            ("指标代码", "ITEM_CODE", "A20", "PK"),
            ("题目", "ITEM_TITLE", "VA200", "NN"),
            ("题型", "ITEM_TYPE", "A1", "NN", "数值评分/单选/多选/文本"),
            ("必答标记", "REQUIRED_FLAG", "A1", "NN"),
            ("选项集合", "OPTIONS", "TXT"),
            ("值域", "VALUE_RANGE", "VA10"),
            ("权重", "WEIGHT", "N4,1"),
            ("展示顺序", "SORT_NO", "I"),
        ]),
        dict(code="REVIEW_RESULT", name="评教结果", domain="PJ", note="一名学生一门课对一位教师的评教结果；一师一行，问卷答案按题存 JSON", attrs=[
            ("提交时间", "SUBMIT_TIME", "DT", "NN"),
            ("问卷答案", "ANSWERS", "JSON", "NN"),
            ("总评分", "TOTAL_SCORE", "N5,1"),
        ]),

        # ================= ⑦ 毕业设计（6） =================
        dict(code="THESIS_TOPIC", name="毕设课题", domain="BS", note="题目目录；题名与内容直接存本表，不再分版本，审批状态与发布状态各记各的", attrs=[
            ("课题编号", "NO", "A30", "PK"),
            ("届别", "GRAD_YEAR", "I", "NN"),
            ("中文题目", "TITLE_CN", "VA100", "NN"),
            ("英文题目", "TITLE_EN", "VA100"),
            ("简介", "ABSTRACT", "TXT"),
            ("来源", "SOURCE", "A1"),
            ("类型", "TYPE", "A1"),
            ("研究方向", "RESEARCH_DIR", "VA60"),
            ("指导教师工号", "TUTOR_NO", "A20", "NN"),
            ("第二导师工号", "TUTOR_NO2", "A20"),
            ("校外导师姓名", "TUTOR_OUTSIDE", "VA60"),
            ("最终指导容量", "CAPACITY", "I", "NN"),
            ("申报上限", "APPLY_LIMIT", "I"),
            ("发布状态", "PUB_STATUS", "A1", "NN", "1 草拟/2 待审/3 已发布"),
            ("限选范围", "SCOPE", "TXT"),
            ("申请时间", "APPLY_TIME", "DT"),
            ("审批单号", "APPROVAL_NO", "A30", "UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
        dict(code="THESIS_TOPIC_APPLY", name="选题申请", domain="BS", note="学生对课题的申请；一名学生可多次申请", attrs=[
            ("选题申请号", "NO", "A30", "PK"),
            ("申请时间", "APPLY_TIME", "DT", "NN"),
            ("状态", "STATUS", "A1", "NN", "1 待处理/2 选中/3 未选中/4 已撤回/5 已失效"),
            ("处理意见", "OPINION", "TXT"),
            ("处理时间", "HANDLE_TIME", "D"),
            ("撤回原因", "WITHDRAW_REASON", "TXT"),
        ]),
        dict(code="THESIS_PROJECT", name="毕设任务", domain="BS", note="学生选定题目后形成的一对一任务；阶段材料与总评成绩挂在它下面", attrs=[
            ("任务号", "NO", "A30", "PK"),
            ("任务状态", "STATUS", "A1", "NN", "1 进行中/2 已完成/3 已终止"),
            ("确认日期", "CONFIRM_DATE", "D"),
            ("总评成绩", "TOTAL_SCORE", "N5,1", "", "0~100，未录入为空"),
            ("等级", "GRADE_LEVEL", "VA10", "", "优/良/中/及格/不及格"),
            ("成绩录入时间", "SCORE_TIME", "DT"),
            ("成绩发布时间", "PUB_TIME", "DT", "", "为空即未发布"),
            ("更正原因", "CORRECT_REASON", "TXT"),
        ]),
        dict(code="THESIS_STAGE_REQ", name="毕设阶段要求", domain="BS", note="按届配置阶段与材料要求；阶段个数与顺序由本表决定", attrs=[
            ("届别", "GRAD_YEAR", "I", "PK"),
            ("阶段", "STAGE", "A1", "PK"),
            ("阶段名称", "STAGE_NAME", "VA20", "NN", "如开题/中期/预答辩/答辩，由各届自定"),
            ("阶段顺序", "STAGE_ORDER", "I", "NN"),
            ("材料类型", "MATERIAL_TYPE", "A1", "NN", "任务书/开题报告/中期检查/定稿论文/查重报告等"),
            ("提交主体", "SUBMIT_ROLE", "A1", "", "学生/教师"),
            ("开始日期", "START_DATE", "D"),
            ("截止日期", "END_DATE", "D"),
            ("必需标记", "REQUIRED_FLAG", "A1", "NN"),
            ("前置规则", "PRE_RULE", "TXT"),
        ]),
        dict(code="THESIS_MATERIAL", name="毕设阶段提交", domain="BS", note="一个任务在一个阶段只留最终版；弱实体（毕设任务＋阶段），审批状态在提交行上", attrs=[
            ("阶段", "STAGE", "A10", "PK", "所交材料的阶段，取自该届的阶段要求"),
            ("存储路径", "STORAGE_URI", "VA200"),
            ("提交时间", "SUBMIT_TIME", "DT"),
            ("审核结论", "AUDIT_RESULT", "A1", "", "已提交/通过/退回"),
            ("审核意见", "AUDIT_OPINION", "TXT"),
            ("审核人工号", "AUDITOR_NO", "A20"),
            ("审核时间", "AUDIT_TIME", "DT"),
            ("审批单号", "APPROVAL_NO", "A30", "UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
        dict(code="THESIS_CHANGE", name="毕设变更申请", domain="BS", note="题目/导师变更；保留原值与拟值，审批状态记在本单，审批环节另存毕设审批记录", attrs=[
            ("变更申请号", "NO", "A30", "PK"),
            ("变更类型", "TYPE", "A1", "NN", "题名修订/导师及课题调整"),
            ("原值快照", "OLD_VALUE", "TXT"),
            ("拟值快照", "NEW_VALUE", "TXT"),
            ("原因", "REASON", "TXT"),
            ("申请时间", "APPLY_TIME", "DT", "NN"),
            ("生效时间", "EFFECT_TIME", "DT"),
            ("审批单号", "APPROVAL_NO", "A30", "NN UQ", "一单一张，不建外键"),
            ("当前环节", "CURRENT_STEP", "A1", "NN", "1 院系岗初审/2 教务处岗终审"),
            ("审批状态", "APPROVAL_STATUS", "A1", "NN", "0 草稿/1 待审/2 审核中/3 通过/4 退回/5 归档"),
        ]),
    ],

    # ------------------------------------------------------------------
    # 联系：(源, 目标, 联系名, 基数)  →  基数按「左:右」读
    # 第五项 ident="to"：右边依赖左边（识别联系），右边的弱实体主键由左边迁移。
    # ------------------------------------------------------------------
    relationships=[
        # ---------- ① 组织与人员：R-OP-01～09 ----------
        ("COLLEGE", "MAJOR", "开设", "1:n"),
        ("MAJOR", "CLASS", "编班", "1:n"),
        ("COLLEGE", "TEACHER", "人事归属", "1:n"),
        ("COLLEGE", "TEACHER", "本科教学归属", "0..1:n"),
        ("TEACHER", "CLASS", "任辅导员", "0..1:n"),
        ("COLLEGE", "ADMIN", "任职", "1:n"),
        ("TEACHER", "TITLE_CHANGE", "履职", "1:n", True),
        ("TEACHER", "TEACHING_QUALIFICATION", "具备", "1:n", True),
        ("TEACHING_QUALIFICATION", "COURSE", "授权课程", "n:1"),

        # ---------- ⑤ 学籍：R-XJ-01～11 ----------
        ("STUDENT", "STUDENT_STATUS", "当前学籍", "1:1", True),
        ("STUDENT", "STATUS_CHANGE", "发生", "1:n"),
        ("STUDENT", "FAMILY", "附带", "1:n", True),
        ("STUDENT", "GRAD_AUDIT", "核算", "1:n", True),
        ("CHANGE_TYPE", "STATUS_CHANGE", "归类", "1:n"),
        ("CHANGE_TYPE", "CHANGE_RULE", "约束", "1:n", True),
        ("STUDENT_STATUS", "COLLEGE", "当前学院", "n:1"),
        ("STUDENT_STATUS", "MAJOR", "当前专业", "n:1"),
        ("STUDENT_STATUS", "CLASS", "当前班级", "n:1"),

        # ---------- ② 课程与选课：R-KC-01～25 ----------
        ("PROGRAM", "MAJOR", "适用", "m:n"),
        ("PROGRAM", "PROGRAM_ITEM", "构成", "1:n"),
        ("PROGRAM_ITEM", "COURSE", "对应", "n:1"),
        ("PROGRAM_ITEM", "STUDY_REQUIREMENT", "采用（修读要求）", "n:1"),
        ("PROGRAM_ITEM", "ASSESSMENT_TYPE", "采用（考核方式）", "n:1"),
        ("COURSE", "COLLEGE", "归口", "n:1"),
        ("COURSE", "COURSE", "先修", "m:n"),
        ("PLAN", "COURSE", "参照", "n:1"),
        ("PLAN", "TERM", "属于", "n:1"),
        ("PLAN", "COLLEGE", "开出", "n:1"),
        ("PLAN", "ASSESSMENT_TYPE", "采用（考核方式）", "n:1"),
        ("ADMIN", "PLAN", "编制", "1:n"),
        ("PLAN", "TEACHING_CLASS", "派生", "1:n"),
        ("TEACHING_CLASS", "TEACHER", "授课", "m:n"),
        ("TEACHING_CLASS", "CLASS", "合班", "m:n"),
        ("TEACHING_CLASS", "MAJOR", "限选", "m:n"),
        ("TERM", "TIMESLOT", "划分", "1:n", True),
        ("TERM", "ENROLLMENT_WINDOW", "组织", "1:n"),
        ("STUDENT", "ENROLLMENT", "选课", "1:n"),
        ("ENROLLMENT", "TEACHING_CLASS", "选入", "n:1"),
        ("ENROLLMENT", "ENROLLMENT_WINDOW", "参选", "n:1"),
        ("TEACHING_CLASS", "CLASS_SESSION", "编排", "1:n"),
        ("TEACHER", "CLASS_SESSION", "实际授课", "1:n"),
        ("ROOM", "CLASS_SESSION", "上课地点", "1:n"),
        ("CLASS_SESSION", "SCHEDULE_CHANGE", "原安排", "0..1:n"),
        ("TEACHER", "SCHEDULE_CHANGE", "调后任课", "0..1:n"),
        ("TEACHING_CLASS", "SCHEDULE_CHANGE", "发起调课", "1:n"),
        ("ENROLLMENT", "EXEMPTION_APPLY", "申请免听", "1:n"),

        # ---------- ③ 成绩：R-CJ-01～29 ----------
        ("TEACHING_CLASS", "GRADING_SCHEME", "配置计分方案", "1:0..1", True),
        ("GRADING_SCHEME", "GRADING_ITEM", "构成成绩项", "1:n"),
        ("ENROLLMENT", "GRADE_RECORD", "产生修读成绩", "1:n"),
        ("GRADE_RECORD", "GRADE_ITEM_SCORE", "记录成绩项得分", "1:n", True),
        ("GRADE_ITEM_SCORE", "GRADING_ITEM", "对应成绩项", "n:1", "from"),
        ("GRADE_RECORD", "GRADE_CHANGE", "被更正", "1:n"),
        ("GRADE_CHANGE", "GRADING_ITEM", "更正的成绩项", "n:0..1"),
        ("GRADE_RECORD", "GRADE_CHECK", "被查卷", "1:n"),
        ("GRADE_CHECK", "GRADING_ITEM", "核对成绩项", "0..n:0..1"),
        ("GRADE_CHECK", "GRADE_CHANGE", "提供改分依据", "0..1:0..n"),
        ("TEACHING_CLASS", "GRADE_REVIEW", "提交成绩审核", "1:n"),
        ("ENROLLMENT", "GRADE_REVIEW", "针对（个人补缓考）", "0..1:n"),
        ("TEACHING_CLASS", "PAPER_ANALYSIS", "附试卷分析", "1:0..1", True),
        ("GRADING_SCHEME", "GPA_RULE", "采用绩点规则", "0..n:1"),
        ("EXAM_DEFERRAL", "GRADE_RECORD", "支撑缓考标记", "0..1:0..n"),
        ("GRADE_CHANGE", "GRADE_CHANGE", "重提自旧单", "0..n:0..1"),
        ("TEACHER", "PAPER_ANALYSIS", "填写试卷分析", "1:0..n"),

        # ---------- ④ 考试：R-KS-01～12 ----------
        ("EXAM_SCHEDULE", "TEACHING_CLASS", "安排考试", "0..n:0..n"),
        ("EXAM_SCHEDULE", "EXAM_ROOM", "使用场地", "1:0..n", True),
        ("EXAM_ROOM", "ROOM", "对应地点", "0..n:1"),
        ("EXAM_ROOM", "TEACHER", "分配监考", "0..n:0..n"),
        ("EXAM_SCHEDULE", "EXAM_ASSIGNMENT", "确定考生", "1:n", True),
        ("ENROLLMENT", "EXAM_ASSIGNMENT", "应考修读", "1:n", True),
        ("EXAM_ROOM", "EXAM_ASSIGNMENT", "分室", "1:n"),
        ("EXAM_DEFERRAL", "EXAM_ASSIGNMENT", "后续考场", "0..1:0..1"),
        ("EXAM_SCHEDULE", "GRADE_RECORD", "成绩来源", "0..1:n"),
        ("EXAM_DEFERRAL", "ENROLLMENT", "缓考对应修读", "n:1"),
        ("EXAM_DEFERRAL", "EXAM_SCHEDULE", "缓考对应考试", "n:1"),
        ("EXAM_SCHEDULE", "EXAM_SCHEDULE", "替换旧安排", "0..n:0..1"),
        ("EXAM_DEFERRAL", "EXAM_DEFERRAL", "重提自旧申请", "0..n:0..1"),

        # ---------- ⑥ 资源与场地：R-ZY-01～07 ----------
        ("ROOM", "BUILDING", "坐落", "n:1", "from"),
        ("ROOM", "ROOM_TYPE", "属于", "n:1"),
        ("TERM", "ROOM_BOOKING", "借用学期", "1:n"),
        ("ROOM", "ROOM_BOOKING", "借用地点", "1:n"),
        ("ROOM", "SCHEDULE_CHANGE", "调至", "0..1:0..n"),

        # ---------- ⑨ 审批与审计：R-SP-01～08 ----------
        ("SCHEDULE_CHANGE", "COURSE_APPROVAL_STEP", "调课审批记录", "0..1:n"),
        ("EXEMPTION_APPLY", "COURSE_APPROVAL_STEP", "免听审批记录", "0..1:n"),
        ("ADMIN", "COURSE_APPROVAL_STEP", "审批", "1:n"),
        ("GRADE_CHANGE", "GRADE_APPROVAL_STEP", "改分审批记录", "0..1:n"),
        ("GRADE_CHECK", "GRADE_APPROVAL_STEP", "查卷审批记录", "0..1:n"),
        ("GRADE_REVIEW", "GRADE_APPROVAL_STEP", "成绩审核审批记录", "0..1:n"),
        ("ADMIN", "GRADE_APPROVAL_STEP", "审批", "1:n"),
        ("EXAM_DEFERRAL", "EXAM_APPROVAL_STEP", "缓考审批记录", "1:n"),
        ("ADMIN", "EXAM_APPROVAL_STEP", "审批", "1:n"),
        ("STATUS_CHANGE", "STATUS_APPROVAL_STEP", "学籍审批记录", "1:n"),
        ("ADMIN", "STATUS_APPROVAL_STEP", "审批", "1:n"),
        ("ROOM_BOOKING", "RESOURCE_APPROVAL_STEP", "借用审批记录", "1:n"),
        ("ADMIN", "RESOURCE_APPROVAL_STEP", "审批", "1:n"),
        ("THESIS_TOPIC", "THESIS_APPROVAL_STEP", "课题审批记录", "0..1:n"),
        ("THESIS_MATERIAL", "THESIS_APPROVAL_STEP", "材料审批记录", "0..1:n"),
        ("THESIS_CHANGE", "THESIS_APPROVAL_STEP", "变更审批记录", "0..1:n"),
        ("ADMIN", "THESIS_APPROVAL_STEP", "审批", "1:n"),

        # ---------- ⑧ 评教：R-PJ-01～04 ----------
        ("REVIEW_BATCH", "REVIEW_ITEM", "采用问卷指标", "1:n", True),
        ("REVIEW_BATCH", "REVIEW_RESULT", "组织", "1:n"),
        ("ENROLLMENT", "REVIEW_RESULT", "产生评教结果", "1:n", True),
        ("TEACHER", "REVIEW_RESULT", "被评教师", "1:n", True),

        # ---------- ⑦ 毕业设计：R-BS-01～17 ----------
        ("TEACHER", "THESIS_TOPIC", "申报课题", "1:n"),
        ("STUDENT", "THESIS_TOPIC_APPLY", "提出", "1:n"),
        ("THESIS_TOPIC", "THESIS_TOPIC_APPLY", "接收", "1:n"),
        ("STUDENT", "THESIS_PROJECT", "开展", "1:n"),
        ("THESIS_TOPIC", "THESIS_PROJECT", "采用", "1:0..n"),
        ("THESIS_TOPIC_APPLY", "THESIS_PROJECT", "确认形成", "1:0..1"),
        ("THESIS_STAGE_REQ", "THESIS_MATERIAL", "要求", "1:n"),
        ("THESIS_PROJECT", "THESIS_MATERIAL", "提交材料", "1:n", True),
        ("THESIS_PROJECT", "THESIS_CHANGE", "发生变更", "1:n"),

        # ---------- ③ 成绩：规则与档位（追加在末尾，不改变既有连线的序号） ----------
        ("GPA_RULE", "GPA_RULE_BAND", "分段", "1:n", True),
    ],

    # 多态弱引用：只写进报告，不生成联系对象（图上也画不出确定的线）
    weak_refs=[
        ("AUDIT_LOG", "STATUS_CHANGE", "操作日志按「对象类型＋对象标识」弱引用各业务单据，不建强联系（R-SP-09）"),
        ("ATTACHMENT", "EXEMPTION_APPLY", "附件按单据类型与审批单号逻辑引用业务单，不建强联系（R-KC-25）"),
    ],

    # ------------------------------------------------------------------
    # 图（11 张）：全局总览 + 与 8 张局部图对应的模块图
    # context 里的实体画成灰色引用框（共享实体只引用、不重复定义）
    # ------------------------------------------------------------------
    diagrams=[
        dict(code="D_OP", name="图 7-4 组织与人员", entities=[
            "COLLEGE", "MAJOR", "CLASS", "STUDENT", "TEACHER", "ADMIN",
            "TITLE_CHANGE", "TEACHING_QUALIFICATION"]),
        dict(code="D_KC_A", name="图 7-2 课程与选课", entities=[
            "PROGRAM", "PROGRAM_ITEM", "COURSE", "STUDY_REQUIREMENT", "ASSESSMENT_TYPE", "PLAN", "TEACHING_CLASS", "TERM"],
            context=["COLLEGE", "MAJOR", "CLASS", "TEACHER", "ADMIN"]),
        dict(code="D_KC_B", name="图 7-2 课程与选课（选课侧）", entities=[
            "ENROLLMENT", "CLASS_SESSION", "SCHEDULE_CHANGE", "EXEMPTION_APPLY", "ENROLLMENT_WINDOW",
            "TIMESLOT", "COURSE_APPROVAL_STEP"],
            context=["STUDENT", "TEACHER", "ADMIN", "TEACHING_CLASS", "TERM"]),
        dict(code="D_CJ", name="图 7-5 成绩", entities=[
            "GRADING_SCHEME", "GRADING_ITEM", "GRADE_RECORD", "GRADE_ITEM_SCORE", "GRADE_CHANGE", "GRADE_CHECK",
            "GRADE_REVIEW", "GRADE_APPROVAL_STEP", "PAPER_ANALYSIS", "GPA_RULE", "GPA_RULE_BAND"],
            context=["TEACHING_CLASS", "ENROLLMENT", "TEACHER", "EXAM_DEFERRAL", "ADMIN"]),
        dict(code="D_KS", name="图 7-6 考试", entities=[
            "EXAM_SCHEDULE", "EXAM_ROOM", "EXAM_ASSIGNMENT", "EXAM_DEFERRAL", "EXAM_APPROVAL_STEP"],
            context=["TEACHING_CLASS", "ROOM", "TEACHER", "ENROLLMENT", "ADMIN"]),
        dict(code="D_XJ", name="图 7-7 学籍", entities=[
            "STUDENT_STATUS", "STATUS_CHANGE", "STATUS_APPROVAL_STEP", "CHANGE_TYPE", "CHANGE_RULE", "FAMILY", "GRAD_AUDIT"],
            context=["STUDENT", "COLLEGE", "MAJOR", "CLASS", "ADMIN"]),
        dict(code="D_ZY", name="图 7-3 教室与借用", entities=[
            "BUILDING", "ROOM_TYPE", "ROOM", "ROOM_BOOKING", "RESOURCE_APPROVAL_STEP", "TIMESLOT"],
            context=["TEACHING_CLASS", "TEACHER", "CLASS", "ADMIN", "EXAM_SCHEDULE", "ENROLLMENT"]),
        dict(code="D_BS", name="图 7-8 毕业设计", entities=[
            "THESIS_TOPIC", "THESIS_TOPIC_APPLY", "THESIS_PROJECT", "THESIS_STAGE_REQ", "THESIS_MATERIAL",
            "THESIS_CHANGE", "THESIS_APPROVAL_STEP"],
            context=["STUDENT", "TEACHER", "ADMIN"]),
        dict(code="D_PJ", name="图 7-9a 评教", entities=[
            "REVIEW_BATCH", "REVIEW_ITEM", "REVIEW_RESULT"],
            context=["STUDENT", "TEACHING_CLASS", "TEACHER", "ENROLLMENT"]),
        dict(code="D_SP", name="图 7-9b 审批与审计", entities=[
            "COURSE_APPROVAL_STEP", "GRADE_APPROVAL_STEP", "EXAM_APPROVAL_STEP",
            "STATUS_APPROVAL_STEP", "RESOURCE_APPROVAL_STEP", "THESIS_APPROVAL_STEP", "AUDIT_LOG"],
            context=["SCHEDULE_CHANGE", "EXEMPTION_APPLY", "GRADE_CHANGE", "GRADE_CHECK", "GRADE_REVIEW",
                     "EXAM_DEFERRAL", "STATUS_CHANGE", "ROOM_BOOKING", "THESIS_TOPIC", "THESIS_MATERIAL",
                     "THESIS_CHANGE", "ADMIN"]),
    ],
)
