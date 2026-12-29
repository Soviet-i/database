# -*- coding: utf-8 -*-
"""从设计说明书附录 C.2、C.5 抽取字段中文名与文档声明的类型、可空性。

生成 column_meta.json，供 gen_ddl.py 写 COMMENT 并做模型一致性核对。
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "历史资料/设计说明书-附录/附录C_关系模式与表结构明细.md"
OUT = Path(__file__).resolve().parent / "column_meta.json"

TITLE = re.compile(r"^\*\*附表 C-(\d+)　[^*]*`([a-z_]+)`\*\*")
FIELD_TABLES = set(range(2, 22)) | set(range(28, 38))


def main():
    lines = DOC.read_text(encoding="utf-8").splitlines()
    cur, in_fields = None, False
    meta = {}
    seen = set()
    for line in lines:
        if line.startswith(("## ", "**附表 C-")):
            cur, in_fields = None, False
            match = TITLE.match(line.strip())
            if match:
                number, cur = int(match.group(1)), match.group(2)
                if number in seen or cur in meta:
                    raise ValueError(f"附表 C-{number} 或表名 {cur} 重复")
                seen.add(number)
                meta[cur] = {}
            continue
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if "字段名称" in line:
            in_fields = True
            continue
        if set(line.replace("|", "").replace(" ", "")) <= set(":-"):
            continue
        if cur and in_fields and len(cells) == 7 and cells[2].startswith("`"):
            code = cells[2].strip("`")
            if code in meta[cur]:
                raise ValueError(f"附录字段重复 {cur}.{code}")
            meta[cur][code] = {
                "label": cells[1],
                "doc_type": cells[3].lower().replace(" ", ""),
                "nullable": cells[4] == "是",
                "key": cells[5],
                "note": cells[6],
            }
    missing = FIELD_TABLES - seen
    if missing:
        raise ValueError(f"附录字段表缺失或表题格式错误，表号 {sorted(missing)}")
    if not all(meta.values()):
        raise ValueError(f"附录 C.2、C.5 字段提取不完整，请检查 {DOC} 的表题与表头")
    OUT.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"抽取 {len(meta)} 张表、{sum(len(v) for v in meta.values())} 个字段注释")
    for t, cols in list(meta.items())[:3]:
        print(f"  {t}: {len(cols)} 列，示例 {list(cols.items())[:2]}")


if __name__ == "__main__":
    main()
