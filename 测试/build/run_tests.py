# -*- coding: utf-8 -*-
"""跑全部测试用例并生成测试结果报告。

流程：重建成 edu_system（可选）→ 依次执行 测试/用例/*.sql → 汇总 zz_case →
写出 测试/测试结果.md。任一无例外失败则退出码非零。
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mysql_exec as m

ROOT = HERE.parent
CASE_DIR = ROOT / "用例"
REPORT = ROOT / "测试结果.md"
JSON_OUT = HERE / "_test_result.json"


def cell(text):
    """表格单元格转义：实测值里会出现竖线（如 0/2/0|0/1/1），不转义会把表格撑破。"""
    return str(text).replace("|", "\\|").replace("\n", " ")

BIZ = [
    ("成绩", ["成绩-查学生某课成绩", "成绩-教师改分", "成绩-查教师课程全部成绩", "成绩-学生查学期成绩",
             "成绩-成绩分布", "成绩-专业年级不及格课程", "成绩-不及格学分", "成绩-专业选修学分",
             "成绩-超100分记录", "成绩-改分事务失败"]),
    ("课程", ["课程-教师调课", "课程-学生课表", "课程-教师课表", "课程-班级课表", "课程-教室课表",
             "课程-选修课名单", "课程-排课", "课程-开课情况统计", "课程-学生选课", "课程-调课统计",
             "课程-排课冲突", "课程-排课事务失败"]),
    ("毕设", ["毕设-学生选题", "毕设-教师出题", "毕设-未选题名单", "毕设-毕设90分以上"]),
    ("教室", ["教室-借用", "教室-空闲查询"]),
    ("考试", ["考试-安排考试", "考试-学生考表", "考试-教师考表", "考试-考试学生名单",
             "考试-缓考名单", "考试-排考事务失败"]),
    ("评教", ["评教-发起评教", "评教-课程详细结果", "评教-教师学期结果", "评教-学生评分",
             "评教-后10%名单"]),
]
CK_LIST = [f"C{i:02d}" for i in range(1, 30)]

# 独立于磁盘文件的用例基线。整份 SQL 文件缺失也要在报告里留下失败证据。
EXPECTED = {
    "成绩": [f"CJ-{i:02d}" for i in range(1, 25)],
    "课程": [f"KC-{i:02d}" for i in range(1, 27)],
    "考试": [f"KS-{i:02d}" for i in range(1, 11)],
    "评教": [f"PJ-{i:02d}" for i in range(1, 9)],
    "毕设": [f"BS-{i:02d}" for i in range(1, 7)],
    "教室": [f"JS-{i:02d}" for i in range(1, 4)],
    "约束边界": [f"YS-{i:02d}" for i in range(1, 19)],
    "综合验收": [f"YH-{i:02d}" for i in range(1, 30)],
    "审计回归": [f"FH-{i:02d}" for i in range(1, 34)],
    "并发": [f"HG-{i:02d}" for i in range(1, 9)],
    "权限": [f"QX-{i:02d}" for i in range(1, 14)],
}


def load_cases(db):
    rows = m.query("SELECT case_id, module, ck, biz, title, expected, actual, verdict "
                   "FROM zz_case ORDER BY module, case_id", db=db)
    keys = ["case_id", "module", "ck", "biz", "title", "expected", "actual", "verdict"]
    return [dict(zip(keys, r)) for r in rows]


def run_files(db):
    results = []
    for path in sorted(CASE_DIR.glob("*.sql")):
        ok, out = m.run_file(path, db=db)
        results.append((path.name, ok, out))
    return results


CASE_RE = re.compile(r"t_case\(\s*'([^']+)'")
ASSERT_RE = re.compile(r"p_assert\w*\(\s*'([^']+)'")


def stray_assertions():
    """断言写给了没登记的编号就只提示、不改结论，这种写法要当场报出来。"""
    registered, asserted = set(), {}
    for path in sorted(CASE_DIR.glob("*.sql")):
        text = path.read_text(encoding="utf-8")
        registered |= set(CASE_RE.findall(text))
        for cid in ASSERT_RE.findall(text):
            asserted.setdefault(cid, path.name)
    return {cid: src for cid, src in asserted.items() if cid not in registered}


def main():
    db = m.DEFAULT_DB
    skip_build = "--no-build" in sys.argv
    if not skip_build:
        import prepare_db
        sys.argv = ["prepare_db.py", db]
        prepare_db.main()
        print()
    else:
        m.execute("DROP TABLE IF EXISTS zz_case", db=db)
        ok, out = m.run_file(ROOT / "sql/06_test_harness.sql", db=db)
        print(f"[{'OK' if ok else 'FAIL'}] 06_test_harness.sql (重置用例表)")
        if not ok:
            sys.exit(out)
        ok, out = m.run_file(ROOT / "sql/08_conc_harness.sql", db=db)
        print(f"[{'OK' if ok else 'FAIL'}] 08_conc_harness.sql (重置并发登记表)")

        if not ok:
            sys.exit(out)

    file_results = run_files(db)
    for name, ok, out in file_results:
        print(f"[{'OK' if ok else 'ERR'}] {name}")
        if not ok:
            print("   " + out.replace("\n", "\n   ")[:1500])

    stray = stray_assertions()
    if stray:
        print()
        for cid, src in sorted(stray.items()):
            print(f"[WARN] {src} 的断言写给了未登记的编号 {cid}，这条断言不会改变结论")

    # 非功能两组由 Python 驱动：并发要多个会话同时发起，权限要换账号连库
    import run_concurrency
    import run_permission
    for label, mod in (("并发", run_concurrency), ("权限", run_permission)):
        print()
        try:
            mod.main()
        except Exception as exc:  # 运行器异常不能把整轮报告卡在上一轮的内容
            file_results.append((label, False, str(exc)))
            print(f"[ERR] {label}运行器异常：{exc}")
            print("   该组的用例会在报告里记为未执行")

    # 期望的用例清单：运行器没产出结论的，补一条失败，避免"少了用例还显示全绿"
    present = {r[0] for r in m.query("SELECT case_id FROM zz_case", db=db)}
    for module, ids in EXPECTED.items():
        for cid in ids:
            if cid not in present:
                m.execute(f"INSERT INTO zz_case (case_id, module, title, expected, actual, verdict) "
                          f"VALUES ('{cid}', '{module}', '未产出结论的用例', '', "
                          f"'运行器没有为这条用例留下结论', 'FAIL')", db=db)

    cases = load_cases(db)
    total = len(cases)
    passed = [c for c in cases if c["verdict"] == "PASS"]
    failed = [c for c in cases if c["verdict"] == "FAIL"]
    unlanded = [c for c in cases if c["verdict"] == "GAP"]
    pending = [c for c in cases if c["verdict"] not in ("PASS", "FAIL", "GAP")]

    by_module = {}
    for c in cases:
        by_module.setdefault(c["module"], []).append(c)

    covered_biz = {}
    for grp, items in BIZ:
        for item in items:
            covered_biz[item] = [c["case_id"] for c in cases if c["biz"] == item]
    covered_ck = {ck: [c["case_id"] for c in cases if c["ck"] == ck] for ck in CK_LIST}

    lines = []
    w = lines.append
    w("# 数据库测试结果")
    w("")
    w(f"测试时间：{datetime.now():%Y-%m-%d %H:%M}　数据库：`{db}`")
    w("")
    w("## 一、总体结果")
    w("")
    w(f"共执行 {total} 条用例，通过 {len(passed)} 条，失败 {len(failed)} 条，"
      f"未落地 {len(unlanded)} 条，未跑 {len(pending)} 条，"
      f"通过率 {len(passed) / total * 100:.1f}%"
      + ("（未落地条目见第四节）。" if unlanded else "。")
      if total else "本轮没有执行到任何用例。")
    w("")
    w("| 模块 | 用例数 | 通过 | 失败 | 未落地 | 未跑 |")
    w("| --- | --: | --: | --: | --: | --: |")
    for mod in sorted(by_module):
        cs = by_module[mod]
        w(f"| {mod} | {len(cs)} | {sum(1 for c in cs if c['verdict'] == 'PASS')} | "
          f"{sum(1 for c in cs if c['verdict'] == 'FAIL')} | "
          f"{sum(1 for c in cs if c['verdict'] == 'GAP')} | "
          f"{sum(1 for c in cs if c['verdict'] not in ('PASS', 'FAIL', 'GAP'))} |")
    w("")

    errors = [name for name, ok, _ in file_results if not ok]
    if errors or stray:
        w(f"本轮运行异常。脚本错误 {errors}，未登记断言 {list(stray)}。")
        w("")
    w("## 二、业务场景与断言")
    w("")
    w("表中结论对应已执行的断言。综合验收另覆盖两班分室、补缓考、合讲逐师评价、按周调课、借用审批和独立毕设学分。")
    w("")
    miss_biz = 0
    w("| 模块 | 检查的业务 | 对应用例 | 断言结果 |")
    w("| --- | --- | --- | --- |")
    for grp, items in BIZ:
        for item in items:
            ids = covered_biz[item]
            if ids:
                verdicts = [next(c["verdict"] for c in cases if c["case_id"] == i) for i in ids]
                if "FAIL" in verdicts:
                    state = "失败"
                elif all(v == "PASS" for v in verdicts):
                    state = "通过"
                elif "GAP" in verdicts:
                    state = "未落地"
                else:
                    state = "未跑"
                w(f"| {grp} | {item} | {'、'.join(ids)} | {state} |")
            else:
                miss_biz += 1
                w(f"| {grp} | {item} | — | 未覆盖 |")
    w("")
    w(f"关联业务条目 {sum(1 for i in covered_biz.values() if i)} / {len(covered_biz)} 条。")
    w("")

    w("## 三、完整性约束覆盖")
    w("")
    hit = [ck for ck in CK_LIST if covered_ck[ck]]
    w(f"表 6-3 的 29 条约束中，有 {len(hit)} 条关联了测试用例，具体子条件见明细。关联编号为 {'、'.join(hit)}。")
    w("")
    gaps = [ck for ck in CK_LIST if not covered_ck[ck]]
    if gaps:
        w(f"未直接命中的约束：{'、'.join(gaps)}。")
        w("")

    w("## 四、非功能测试")
    w("")
    nf = [c for c in cases if c["module"] in ("并发", "权限")]
    if nf:
        nf_pass = sum(1 for c in nf if c["verdict"] == "PASS")
        nf_gap = [c for c in nf if c["verdict"] == "GAP"]
        nf_fail = sum(1 for c in nf if c["verdict"] == "FAIL")
        w(f"并发与权限用例共 {len(nf)} 条，通过 {nf_pass} 条，未落地 {len(nf_gap)} 条，失败 {nf_fail} 条。"
          f"并发用例由多个会话在同一时刻发起同一业务，权限用例以 07_grant.sql 建出的业务账号连库、"
          f"按角色声明会话身份后执行；逐条明细在用例总表里。")
        w("")
        if nf_gap:
            w("未落地的条目，反映的是设计口径在库内没有兜住，不是用例本身写错：")
            w("")
            w("| 用例 | 标题 | 实测 |")
            w("| --- | --- | --- |")
            for c in nf_gap:
                w(f"| {c['case_id']} | {cell(c['title'])} | {cell(c['actual'])} |")
            w("")
    else:
        w("本轮没有执行并发与权限用例。")
        w("")

    if failed:
        w("## 五、失败明细")
        w("")
        w("| 用例 | 模块 | 标题 | 预期 | 实测 |")
        w("| --- | --- | --- | --- | --- |")
        for c in failed:
            w(f"| {c['case_id']} | {c['module']} | {cell(c['title'])} | {cell(c['expected'])} | {cell(c['actual'])} |")
        w("")
    if pending:
        w("## 六、未执行用例")
        w("")
        w("| 用例 | 模块 | 标题 |")
        w("| --- | --- | --- |")
        for c in pending:
            w(f"| {c['case_id']} | {c['module']} | {c['title']} |")
        w("")

    w("## 附：用例明细")
    w("")
    w("| 用例 | 模块 | 约束 | 业务 | 标题 | 预期 | 实测 | 结论 |")
    w("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for c in cases:
        w(f"| {c['case_id']} | {c['module']} | {c['ck']} | {c['biz']} | {cell(c['title'])} | "
          f"{cell(c['expected'])} | {cell(c['actual'])} | {c['verdict']} |")
    w("")

    REPORT.write_text("\n".join(lines), encoding="utf-8")
    JSON_OUT.write_text(json.dumps({
        "total": total, "passed": len(passed), "failed": len(failed),
        "unlanded": len(unlanded), "pending": len(pending),
        "biz_missing": miss_biz, "ck_hit": hit, "cases": cases,
        "file_errors": [{"file": n, "output": o[:2000]} for n, ok, o in file_results if not ok],
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    print()
    print(f"共 {total} 条：通过 {len(passed)}，失败 {len(failed)}，"
          f"未落地 {len(unlanded)}，未跑 {len(pending)}")
    print(f"业务条目覆盖 {sum(1 for i in covered_biz.values() if i)}/{len(covered_biz)}，"
          f"约束命中 {len(hit)}/{len(CK_LIST)}")
    print(f"报告已写出 {REPORT}")
    incomplete = errors or stray or failed or pending or unlanded or miss_biz or gaps
    sys.exit(1 if incomplete or not total else 0)


if __name__ == "__main__":
    main()
