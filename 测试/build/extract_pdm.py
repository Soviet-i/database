# -*- coding: utf-8 -*-
"""从 PowerDesigner 物理模型抽取表、列、键、外键，落成 schema_from_pdm.json。

只做读取与规范化，不加任何业务判断；补充定义（注释、CHECK、索引、生成列）
在 overlay.py 里维护，由 gen_ddl.py 合并。
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PDM_CANDIDATES = [
    ROOT / "历史资料/素材库/09_逻辑物理模型/模型/教务系统物理模型.pdm",
    ROOT / "历史资料/素材库/09_逻辑物理模型/build/试/out/教务系统物理模型.pdm",
]
OUT = Path(__file__).resolve().parent / "schema_from_pdm.json"

NS = {"o": "object", "a": "attribute", "c": "collection"}


def txt(node, path, default=""):
    e = node.find(path, NS)
    return e.text if e is not None and e.text is not None else default


def load(pdm_path):
    root = ET.parse(str(pdm_path)).getroot()
    model = root.find("o:RootObject", NS).find("c:Children", NS).find("o:Model", NS)

    tables, by_id = [], {}
    for t in model.find("c:Tables", NS).findall("o:Table", NS):
        tid = t.get("Id")
        cols = []
        for c in t.find("c:Columns", NS).findall("o:Column", NS):
            cols.append({
                "id": c.get("Id"),
                "name": txt(c, "a:Code") or txt(c, "a:Name"),
                "label": txt(c, "a:Name"),
                "type": txt(c, "a:DataType"),
                "mandatory": txt(c, "a:Column.Mandatory") == "1",
                "comment": txt(c, "a:Comment"),
            })
        keys = []
        for k in t.findall("c:Keys/o:Key", NS):
            refs = [x.get("Ref") for x in k.findall("c:Key.Columns/o:Column", NS)]
            keys.append({"id": k.get("Id"), "name": txt(k, "a:Code"), "columns": refs})
        pk_node = t.find("c:PrimaryKey/o:Key", NS)
        rec = {
            "id": tid,
            "code": txt(t, "a:Code"),
            "label": txt(t, "a:Name"),
            "comment": txt(t, "a:Comment"),
            "columns": cols,
            "keys": keys,
            "pk": pk_node.get("Ref") if pk_node is not None else None,
        }
        tables.append(rec)
        by_id[tid] = rec

    col_owner = {c["id"]: (t["code"], c["name"]) for t in tables for c in t["columns"]}

    fks = []
    for r in model.find("c:References", NS).findall("o:Reference", NS):
        parent = r.find("c:ParentTable/o:Table", NS).get("Ref")
        child = r.find("c:ChildTable/o:Table", NS).get("Ref")
        joins = []
        for j in r.findall("c:Joins/o:ReferenceJoin", NS):
            p = j.find("c:Object1/o:Column", NS).get("Ref")
            c = j.find("c:Object2/o:Column", NS).get("Ref")
            joins.append({"parent": col_owner.get(p, (None, None))[1], "child": col_owner.get(c, (None, None))[1]})
        fks.append({
            "name": txt(r, "a:Code"),
            "parent_table": by_id[parent]["code"],
            "child_table": by_id[child]["code"],
            "joins": joins,
            "delete": txt(r, "a:DeleteConstraint"),
        })

    return {"tables": tables, "foreign_keys": fks, "source": pdm_path.relative_to(ROOT).as_posix()}


def audit(schema):
    """体检：模型里缺什么、哪里不自洽。"""
    problems = []
    for t in schema["tables"]:
        names = [c["name"] for c in t["columns"]]
        if not t["pk"]:
            problems.append(f"表 {t['code']} 没有主键")
        pk = next((k for k in t["keys"] if k["id"] == t["pk"]), None)
        if pk:
            for cid in pk["columns"]:
                owner = next((c for c in t["columns"] if c["id"] == cid), None)
                if owner and not owner["mandatory"]:
                    problems.append(f"表 {t['code']} 主键列 {owner['name']} 未显式标非空，建表时由主键保证")
        if len(set(names)) != len(names):
            problems.append(f"表 {t['code']} 列名重复")
        # 审计时间列由生成器统一补齐，中文名称使用模型的 Name。
        if not t["label"]:
            problems.append(f"表 {t['code']} 无中文表名")
        for c in t["columns"]:
            if not c["type"]:
                problems.append(f"表 {t['code']}.{c['name']} 无数据类型")
    return problems


def main():
    pdm = next((p for p in PDM_CANDIDATES if p.exists()), None)
    if pdm is None:
        sys.exit("找不到物理模型 pdm")
    schema = load(pdm)
    OUT.write_text(json.dumps(schema, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"来源 {schema['source']}")
    print(f"表 {len(schema['tables'])} 张，列 {sum(len(t['columns']) for t in schema['tables'])} 个，外键 {len(schema['foreign_keys'])} 条")
    deletes = {}
    for fk in schema["foreign_keys"]:
        deletes[fk["delete"]] = deletes.get(fk["delete"], 0) + 1
    print("DeleteConstraint 分布:", deletes)
    problems = audit(schema)
    print(f"体检问题 {len(problems)} 条")
    for p in problems[:40]:
        print("  -", p)
    print(f"已写出 {OUT}")


if __name__ == "__main__":
    main()
