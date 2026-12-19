# -*- coding: utf-8 -*-
"""把物理模型与补充定义合成可执行的 MySQL 建库脚本。

输入：schema_from_pdm.json（模型）、column_meta.json（文档字段名）、overlay.py（补充定义）
输出：sql/01_schema.sql、sql/02_index.sql、build/_schema_report.txt
"""
import json
import re
from pathlib import Path

import overlay as ov

HERE = Path(__file__).resolve().parent
SQL = HERE.parent / "sql"

INT_TYPES = {"int", "integer", "bigint", "smallint", "tinyint"}


def load():
    schema = json.loads((HERE / "schema_from_pdm.json").read_text(encoding="utf-8"))
    meta_path = HERE / "column_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    return schema, meta


def codes_of(text):
    """把 "1 在读/2 休学" 拆成 ['1','2']。"""
    return re.findall(r"\d+", text)


def q(name):
    return f"`{name}`"


def esc(text):
    return text.replace("\\", "\\\\").replace("'", "''")


def auto_increment_targets(schema):
    """单列整数主键、且不是外键子端的列，由数据库自增。"""
    child_cols = set()
    for fk in schema["foreign_keys"]:
        for j in fk["joins"]:
            child_cols.add((fk["child_table"], j["child"]))
    targets = set()
    for t in schema["tables"]:
        pk = next((k for k in t["keys"] if k["id"] == t["pk"]), None)
        if not pk or len(pk["columns"]) != 1:
            continue
        col = next(c for c in t["columns"] if c["id"] == pk["columns"][0])
        base = col["type"].split("(")[0].strip().lower()
        if base in INT_TYPES and (t["code"], col["name"]) not in child_cols:
            targets.add((t["code"], col["name"]))
    return targets


def build_tables(schema, meta):
    autos = auto_increment_targets(schema)
    by_code = {t["code"]: t for t in schema["tables"]}
    problems = []

    blocks, ordered = [], []
    for domain, tables in ov.DOMAINS:
        present = [t for t in tables if t in by_code]
        missing = [t for t in tables if t not in by_code]
        for m in missing:
            problems.append(f"域「{domain}」列出的表 {m} 在模型中不存在")
        blocks.append(("-- " + "=" * 76 + f"\n-- {domain}（{len(present)} 张）\n-- " + "=" * 76, None))
        for code in present:
            ordered.append(code)
            blocks.append((None, by_code[code]))

    not_placed = [t["code"] for t in schema["tables"] if t["code"] not in ordered]
    for code in not_placed:
        problems.append(f"表 {code} 未列入任何域，已追加到脚本末尾")

    return blocks, ordered, not_placed, autos, problems


def emit_table(t, meta, autos):
    lines = [f"CREATE TABLE {q(t['code'])} ("]
    cols = []
    docmeta = meta.get(t["code"], {})

    pk = next((k for k in t["keys"] if k["id"] == t["pk"]), None)
    pk_cols = set(pk["columns"]) if pk else set()

    for c in t["columns"]:
        name = c["name"]
        key = (t["code"], name)
        typ = c["type"]
        if key in ov.TYPE_OVERRIDES:
            typ = ov.TYPE_OVERRIDES[key][0]
        parts = [q(name), typ]

        if key in ov.GENERATED:
            parts.append(f"GENERATED ALWAYS AS ({ov.GENERATED[key]}) STORED")
        elif key in autos:
            parts.append("NOT NULL AUTO_INCREMENT")
        else:
            if c["mandatory"] or c["id"] in pk_cols:
                parts.append("NOT NULL")
            if key in ov.DEFAULTS:
                parts.append(f"DEFAULT {ov.DEFAULTS[key]}")

        label = docmeta.get(name, {}).get("label")
        if label:
            parts.append(f"COMMENT '{esc(label)}'")
        cols.append("  " + " ".join(parts))

    for name, typ, extra, label in ov.AUDIT_COLUMNS:
        cols.append(f"  {q(name)} {typ} {extra} COMMENT '{label}'")

    lines.append(",\n".join(cols))

    if pk:
        pk_names = [next(c["name"] for c in t["columns"] if c["id"] == cid) for cid in pk["columns"]]
        lines.append(f"  , CONSTRAINT `PK_{t['code'].upper()}` PRIMARY KEY ({', '.join(q(n) for n in pk_names)})")

    for k in t["keys"]:
        if k["id"] == t["pk"]:
            continue
        names = [next(c["name"] for c in t["columns"] if c["id"] == cid) for cid in k["columns"]]
        lines.append(f"  , CONSTRAINT {q(k['name'])} UNIQUE ({', '.join(q(n) for n in names)})")

    for (tbl, col), text in ov.VALUES_DOC.items():
        if tbl != t["code"]:
            continue
        vals = ", ".join(f"'{v}'" for v in codes_of(text))
        lines.append(f"  , CONSTRAINT `CK_{tbl.upper()}_{col.upper()}` CHECK ({q(col)} IN ({vals}))")

    for (tbl, col), values in ov.VALUES_TEXT.items():
        if tbl != t["code"]:
            continue
        vals = ", ".join(f"'{esc(v)}'" for v in values)
        lines.append(f"  , CONSTRAINT `CK_{tbl.upper()}_{col.upper()}` CHECK ({q(col)} IN ({vals}))")

    for (tbl, col), expr in ov.RANGES_DOC.items():
        if tbl != t["code"]:
            continue
        lines.append(f"  , CONSTRAINT `CK_{tbl.upper()}_{col.upper()}` CHECK ({expr})")

    for tbl, cname, expr in getattr(ov, "TABLE_CHECKS", []):
        if tbl != t["code"]:
            continue
        lines.append(f"  , CONSTRAINT `{cname}` CHECK ({expr})")

    lines.append(f") ENGINE=InnoDB DEFAULT CHARSET={ov.CHARSET} COLLATE={ov.COLLATE} COMMENT='{esc(t['label'])}';")
    return "\n".join(lines)


def emit_fks(schema):
    out, seen = [], {}
    for fk in schema["foreign_keys"]:
        parent, child = fk["parent_table"], fk["child_table"]
        parents = [j["parent"] for j in fk["joins"]]
        groups = [fk["joins"]] if len(set(parents)) == len(parents) else [[j] for j in fk["joins"]]
        for joins in groups:
            name = fk["name"]
            if name in seen:
                seen[name] += 1
                name = f"{name}_{seen[name]}"
            else:
                seen[name] = 1
            cols = ", ".join(q(j["child"]) for j in joins)
            refs = ", ".join(q(j["parent"]) for j in joins)
            out.append(
                f"ALTER TABLE {q(child)} ADD CONSTRAINT {q(name)} "
                f"FOREIGN KEY ({cols}) REFERENCES {q(parent)} ({refs}) ON DELETE RESTRICT ON UPDATE RESTRICT;"
            )
    return out


def audit(schema, meta, problems):
    """模型与文档的一致性核对，结果进报告。"""
    lines = []
    for extra in sorted(set(meta) - {t["code"] for t in schema["tables"]}):
        lines.append(f"文档表 {extra} 在物理模型中缺失")
    for t in schema["tables"]:
        docmeta = meta.get(t["code"], {})
        if not docmeta:
            continue
        model_cols = {c["name"]: c for c in t["columns"]}
        for missing in sorted(set(model_cols) - set(docmeta)):
            lines.append(f"{t['code']}.{missing}：核心表字段缺少附录 C.2 或 C.5 的字段定义")
        for name, d in docmeta.items():
            c = model_cols.get(name)
            if c is None:
                lines.append(f"{t['code']}.{name}：文档有、模型无")
                continue
            dt = c["type"].lower().replace(" ", "")
            if d["doc_type"] and d["doc_type"] != dt:
                lines.append(f"{t['code']}.{name}：文档 {d['doc_type']} / 模型 {dt}")
            if d["nullable"] == c["mandatory"]:
                lines.append(f"{t['code']}.{name}：可空性不一致，文档{'可空' if d['nullable'] else '非空'}、模型{'非空' if c['mandatory'] else '可空'}")
    return lines


def main():
    schema, meta = load()
    SQL.mkdir(parents=True, exist_ok=True)
    blocks, ordered, not_placed, autos, problems = build_tables(schema, meta)

    if not meta:
        raise ValueError("建表前请先提取设计附录 C.2、C.5")
    errors = problems + audit(schema, meta, problems)
    if errors:
        raise ValueError("\n".join(errors))

    head = [
        "-- 高校教务管理系统 建库脚本",
        f"-- 由 build/gen_ddl.py 从物理模型（{Path(schema['source']).name}）与补充定义生成，请勿手工修改",
        f"-- 共 {len(schema['tables'])} 张表、{sum(len(t['columns']) for t in schema['tables'])} 个模型列，另加 created_at 与 updated_at",
        f"-- 目标 MySQL 8.0，{ov.CHARSET} / {ov.COLLATE}，全部 InnoDB",
        "",
        "SET NAMES utf8mb4;",
        "SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION';",
        "SET FOREIGN_KEY_CHECKS = 0;",
        "",
    ]
    drops = ["DROP TABLE IF EXISTS `timeslot_occupancy`;"] + [f"DROP TABLE IF EXISTS {q(t['code'])};" for t in reversed(schema["tables"])]
    body = ["", f"-- 建表：按九个域分块，共 {len(ordered) + len(not_placed)} 张", ""]
    for head_text, table in blocks:
        if head_text:
            body.append(head_text)
            body.append("")
        else:
            body.append(emit_table(table, meta, autos))
            body.append("")

    body.append("-- " + "=" * 76)
    body.append(f"-- 外键约束（{len(schema['foreign_keys'])} 条引用）")
    body.append("-- " + "=" * 76)
    body.append("")
    body.extend(emit_fks(schema))
    body.append("")
    body.append("SET FOREIGN_KEY_CHECKS = 1;")

    (SQL / "01_schema.sql").write_text("\n".join(head + drops + body) + "\n", encoding="utf-8")

    idx = [
        "-- 索引设计（表 6-8）",
        "-- 第 4、7 条由候选键生成唯一键，已随建表脚本建立，此处是其余 16 条",
        "SET NAMES utf8mb4;",
        "",
    ]
    for table, name, cols, uniq, why in ov.INDEXES:
        idx.append(f"-- {why}")
        idx.append(f"CREATE {'UNIQUE ' if uniq else ''}INDEX {q(name)} ON {q(table)} ({cols});")
        idx.append("")
    (SQL / "02_index.sql").write_text("\n".join(idx), encoding="utf-8")

    report = []
    report.append(f"表 {len(schema['tables'])}，列 {sum(len(t['columns']) for t in schema['tables'])}，外键 {len(schema['foreign_keys'])}")
    report.append(f"自增主键 {len(autos)} 个")
    report.append("")
    report.append("== 结构问题 ==")
    report.extend(problems or ["无"])
    report.append("")
    report.append("== 模型与文档不一致 ==")
    report.extend(audit(schema, meta, problems) or ["无"])
    undocumented = []
    for t in schema["tables"]:
        for c in t["columns"]:
            key = (t["code"], c["name"])
            if key in ov.VALUES_DOC or key in ov.VALUES_TEXT or key in ov.TRIGGER_CHECKED:
                continue
            if c["type"].lower() in ("char(1)", "char(10)") and _is_domain_col(c["name"]):
                undocumented.append(f"{t['code']}.{c['name']} ({c['type']})")
    report.append("")
    report.append(f"== 文档未定义值域的编码列（{len(undocumented)}）==")
    report.extend(undocumented)
    (HERE / "_schema_report.txt").write_text("\n".join(report), encoding="utf-8")

    print(f"表 {len(ordered) + len(not_placed)} 张，外键 {len(schema['foreign_keys'])} 条，自增主键 {len(autos)} 个")
    print(f"结构问题 {len(problems)}，文档不一致 {len(audit(schema, meta, problems))}，未定义值域 {len(undocumented)}")
    print("已写出 sql/01_schema.sql、sql/02_index.sql、build/_schema_report.txt")


def _is_domain_col(col):
    """判断一列是否属于"取值受控的编码列"，业务码与外键列不算。"""
    if col.endswith("_code") or col.endswith("_no"):
        return False
    return col not in {"academic_year", "effect_year", "version_no", "relation", "id_type",
                       "id_no", "source_ip", "storage_uri", "value_range", "slot_type",
                       "teach_mode", "entry_mode", "rounding_rule",
                       "band_name", "grade_level", "stage", "material_type", "doc_type",
                       "item_type", "invigilator_role", "teach_role", "prereq_type",
                       "applicant_type", "obj_type", "effect_rule", "type", "source",
                       "title", "post", "category", "discipline", "campus", "degree_type",
                       "education", "degree", "employ_status", "name", "short_name",
                       "group_name"}


if __name__ == "__main__":
    main()
