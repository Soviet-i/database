# -*- coding: utf-8 -*-
"""重建一个测试库：建表、索引、视图、过程、触发器、基础数据、业务数据。

用法：python prepare_db.py [库名]
默认库名 edu_system；测试并行时可各自指定 edu_t1…edu_t6。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mysql_exec as m

SQL = Path(__file__).resolve().parent.parent / "sql"
ORDER = ["01_schema.sql", "02_index.sql", "03_view.sql", "04_proc.sql",
         "05_trigger.sql", "06_test_harness.sql", "07_grant.sql", "08_conc_harness.sql",
         "10_seed.sql", "11_scenario.sql"]


def main():
    db = sys.argv[1] if len(sys.argv) > 1 else m.DEFAULT_DB
    missing = [name for name in ORDER if not (SQL / name).is_file()]
    if missing:
        sys.exit(f"建库脚本缺失: {missing}")
    m.recreate(db)
    for name in ORDER:
        path = SQL / name
        ok, out = m.run_file(path, db=db)
        print(f"[{'OK' if ok else 'FAIL'}] {name}")
        if not ok:
            print(out[:4000])
            sys.exit(1)
    for table in ("college", "student", "teaching_class", "enrollment",
                  "grade_record", "review_answer"):
        print(f"  {table}: {m.scalar(f'SELECT COUNT(*) FROM {table}', db=db)}")
    print(f"库 {db} 就绪")


if __name__ == "__main__":
    main()
