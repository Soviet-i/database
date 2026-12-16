# -*- coding: utf-8 -*-
"""
CDM 引擎：把 model.py 中的模型规格编译为 PowerDesigner 16.x 概念数据模型
=====================================================================

职责边界
--------
* **模型内容全部写在 model.py 的 ``MODEL`` 字典里**（域、实体、属性、联系）；
* 本文件不含任何业务数据，只做四件事：校验 → 自动布局 → 写 .cdm → 写报告；
* 永远不要手改 .cdm：改 model.py，然后重跑 ``python build.py``。

规格里"不出现"的东西（都由本引擎自动生成）
------------------------------------------
* GUID / XML Id / 对象计数 / 图形坐标 / 图（diagram）成员与连线；
* 数据项（DataItem）代码 = ``实体代码_属性代码``，保证全模型唯一；
* 每张局部图自动带上"一跳邻居"作为灰色引用框，与报告里"共享实体只引用"一致。

输出
----
* ``<output>.cdm``     PowerDesigner 概念模型（可在 PD 里生成 LDM/PDM/DDL）
* ``_cdm_report.md``   实体/联系/图清单 + 校验结果（Markdown，可直接贴报告）
* ``_cdm_check.json``  机器可读的统计与问题列表（供 AI 自检）
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
PD_MODEL_TYPE = "{1E597170-9350-11D1-AB3C-0020AF71E433}"
UUID_NS = uuid.UUID("0f3c1e5a-2b47-4c9d-9a51-8e0b7c6d4f21")


def _i(name: str, default: int) -> int:
    """布局常量可用环境变量临时覆盖（做"宽松版"排版试验，不影响默认输出）。"""
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


BOX_W = _i("CDM_BOX_W", 6400)        # 实体框宽（1/100 mm）
LINE_H = _i("CDM_LINE_H", 360)       # 每条属性行高
BOX_MIN_H = _i("CDM_BOX_MIN_H", 1560)
GAP_X = _i("CDM_GAP_X", 1100)
GAP_Y = _i("CDM_GAP_Y", 1400)
PAD = _i("CDM_PAD", 1400)
MARGIN = _i("CDM_MARGIN", 1600)
PANEL_TITLE_H = 0


# ---------------------------------------------------------------------------
# 一、类型与基数的规范化
# ---------------------------------------------------------------------------
_ALIAS = {
    "TEXT": "TXT", "T": "TXT", "LONGTEXT": "TXT",
    "INT": "I", "INTEGER": "I",
    "DATE": "D",
    "DATETIME": "DT", "TIMESTAMP": "DT",
    "BOOL": "BL", "BOOLEAN": "BL",
    "DECIMAL": "N", "NUMERIC": "N", "NUMBER": "N",
    "MONEY": "MN",
    "VARCHAR": "VA", "VARCHAR2": "VA", "NVARCHAR": "VA",
    "CHAR": "A", "NCHAR": "A",
}
_RE_BARE = re.compile(r"^(TXT|JSON|I|D|DT|BL|TI|TM)$")
_RE_SIZED = re.compile(r"^([A-Z]+?)\s*\(?\s*(\d+)\s*(?:,\s*(\d+))?\s*\)?$")


def normalize_type(tok) -> tuple[str, int | None, int | None]:
    """把 ``A10`` / ``varchar(50)`` / ``decimal(8,2)`` / ``text`` 统一成 PD 类型串。"""
    raw = str(tok).strip()
    if not raw:
        raise ValueError("数据类型为空")
    up = re.sub(r"\s+", "", raw.upper())
    if up in _ALIAS:
        up = _ALIAS[up]
    if _RE_BARE.match(up):
        return up, None, None
    if up in ("A", "VA", "N", "MN"):
        return up, None, None
    m = _RE_SIZED.match(up)
    if m:
        base = _ALIAS.get(m.group(1), m.group(1))
        if base not in ("A", "VA", "N", "MN"):
            raise ValueError(f"无法识别的数据类型 {tok!r}")
        length = int(m.group(2))
        scale = int(m.group(3)) if m.group(3) else None
        typ = f"{base}{length}" + (f",{scale}" if scale is not None else "")
        return typ, length, scale
    raise ValueError(f"无法识别的数据类型 {tok!r}；可用：A10 / VA50 / TXT / I / TI / N4 / N8,2 / D / DT / TM / BL / MN8,2")


CARD_SIDES = {"1", "0..1", "n", "m", "0..n", "1..n", "0..m", "1..m"}
PD_CARD = {
    "1": "1,1", "0..1": "0,1",
    "n": "0,n", "m": "0,n", "0..n": "0,n", "0..m": "0,n",
    "1..n": "1,n", "1..m": "1,n",
}


def normalize_card(card: str) -> tuple[str, str]:
    """``1:n`` → (左 '1', 右 'n')；两端都必须在允许集合内。"""
    parts = [p.strip() for p in str(card).split(":")]
    if len(parts) != 2:
        raise ValueError(f"基数 {card!r} 必须形如 '1:n'、'1:1'、'0..1:n'")
    left, right = parts
    for side in (left, right):
        if side not in CARD_SIDES:
            raise ValueError(f"基数 {card!r} 中的 {side!r} 非法；可用：1 / 0..1 / n / 0..n / 1..n")
    return left, right


# ---------------------------------------------------------------------------
# 二、规格对象
# ---------------------------------------------------------------------------
@dataclass
class Attr:
    name: str
    code: str
    typ: str
    length: int | None = None
    precision: int | None = None
    pk: bool = False
    mandatory: bool = False
    unique: bool = False
    note: str = ""


@dataclass
class Entity:
    code: str
    name: str
    domain: str
    attrs: list[Attr]
    note: str = ""

    @property
    def pk_attrs(self) -> list[Attr]:
        return [a for a in self.attrs if a.pk]

    @property
    def uq_attrs(self) -> list[Attr]:
        return [a for a in self.attrs if a.unique and not a.pk]


@dataclass
class Rel:
    index: int
    a: str
    b: str
    name: str
    card: str
    left: str
    right: str
    ident: str | None = None      # None | "to"（后者依赖前者）| "from"（前者依赖后者）
    note: str = ""


@dataclass
class Domain:
    code: str
    name: str
    no: str = ""
    fill: str = "#EDEDED"
    panel: tuple[int, int] | None = None
    note: str = ""


@dataclass
class Model:
    name: str
    code: str
    comment: str
    output: str
    domains: list[Domain]
    entities: dict[str, Entity]
    order: list[str]
    rels: list[Rel]
    extra_diagrams: list[dict] = field(default_factory=list)
    auto_diagrams: bool = True
    weak_refs: list[tuple[str, str, str]] = field(default_factory=list)

    def domain_of(self, code: str) -> Domain:
        d = next((x for x in self.domains if x.code == code), None)
        if d is None:
            raise KeyError(code)
        return d


@dataclass
class Issue:
    level: str      # "error" | "warn" | "info"
    where: str
    message: str

    def __str__(self) -> str:
        mark = {"error": "[E]", "warn": "[W]", "info": "[i]"}[self.level]
        return f"{mark} {self.where}: {self.message}"


# ---------------------------------------------------------------------------
# 三、解析 MODEL 字典
# ---------------------------------------------------------------------------
MODEL_KEYS = {"name", "code", "comment", "output", "domains", "entities", "relationships", "diagrams",
              "auto_diagrams", "weak_refs"}
ENTITY_KEYS = {"code", "name", "domain", "attrs", "note"}
DOMAIN_KEYS = {"code", "name", "no", "fill", "panel", "note"}
REL_KEYS = {"a", "b", "name", "card", "ident", "note"}
ATTR_FLAGS = {"PK", "NN", "UQ", "NULL"}


def _warn_unknown(obj: dict, allowed: set[str], where: str, issues: list[Issue]) -> None:
    for key in obj:
        if key not in allowed:
            issues.append(Issue("warn", where, f"未知字段 {key!r}（已忽略），允许：{', '.join(sorted(allowed))}"))


def parse_attr(item, where: str) -> Attr:
    if isinstance(item, str):
        parts = [p.strip() for p in item.split("|")]
    elif isinstance(item, (tuple, list)):
        parts = ["" if p is None else str(p).strip() for p in item]
    else:
        raise ValueError(f"属性必须是元组或 '名称|代码|类型|标志' 字符串，收到 {type(item).__name__}")
    if len(parts) < 3:
        raise ValueError(f"属性至少要有 名称、代码、类型 三项，收到 {item!r}")
    name, code, typ = parts[0], parts[1], parts[2]
    if not name or not code:
        raise ValueError(f"属性名称/代码不能为空：{item!r}")
    flags = parts[3] if len(parts) > 3 else ""
    note = parts[4] if len(parts) > 4 else ""
    tokens = {t.upper() for t in re.split(r"[\s,]+", flags) if t}
    bad = tokens - ATTR_FLAGS
    if bad:
        raise ValueError(f"属性 {code} 的未知标志 {sorted(bad)}；可用：PK / NN / UQ")
    pd_type, length, precision = normalize_type(typ)
    pk = "PK" in tokens
    mandatory = pk or "NN" in tokens
    if "NULL" in tokens:
        mandatory = False
    return Attr(
        name=name, code=code, typ=pd_type, length=length, precision=precision,
        pk=pk, mandatory=mandatory, unique="UQ" in tokens, note=note,
    )


def normalize(spec: dict, issues: list[Issue]) -> Model:
    _warn_unknown(spec, MODEL_KEYS, "MODEL", issues)

    domains: list[Domain] = []
    for i, d in enumerate(spec.get("domains", [])):
        where = f"domains[{i}]"
        _warn_unknown(d, DOMAIN_KEYS, where, issues)
        panel = d.get("panel")
        if panel is not None:
            panel = (int(panel[0]), int(panel[1]))
        domains.append(Domain(
            code=str(d["code"]).strip(), name=str(d["name"]).strip(),
            no=str(d.get("no", "")).strip(), fill=str(d.get("fill", "#EDEDED")),
            panel=panel, note=str(d.get("note", "")),
        ))
    if not domains:
        issues.append(Issue("error", "MODEL", "至少声明一个 domain（域）"))
        domains = [Domain("ALL", "全部")]

    domain_codes = {d.code for d in domains}
    entities: dict[str, Entity] = {}
    order: list[str] = []
    by_name: dict[str, str] = {}
    for i, e in enumerate(spec.get("entities", [])):
        where = f"entities[{i}]"
        _warn_unknown(e, ENTITY_KEYS, where, issues)
        code = str(e["code"]).strip()
        name = str(e["name"]).strip()
        dom = str(e["domain"]).strip()
        where = f"实体 {code or name}"
        if dom not in domain_codes:
            issues.append(Issue("error", where, f"域 {dom!r} 未声明"))
        try:
            attrs = [parse_attr(a, where) for a in e.get("attrs", [])]
        except ValueError as exc:
            issues.append(Issue("error", where, str(exc)))
            attrs = []
        ent = Entity(code=code, name=name, domain=dom, attrs=attrs, note=str(e.get("note", "")))
        entities[code] = ent
        order.append(code)
        by_name[name] = code

    # 联系：端点允许写实体代码或实体名称
    def resolve(x: str, where: str) -> str:
        key = str(x).strip()
        if key in entities:
            return key
        if key in by_name:
            return by_name[key]
        issues.append(Issue("error", where, f"找不到实体 {key!r}"))
        return key

    rels: list[Rel] = []
    for i, r in enumerate(spec.get("relationships", [])):
        where = f"relationships[{i}]"
        if isinstance(r, (tuple, list)):
            if len(r) < 4:
                issues.append(Issue("error", where, "联系元组至少 4 项：(源, 目标, 联系名, 基数)"))
                continue
            r = dict(a=r[0], b=r[1], name=r[2], card=r[3], ident=(r[4] if len(r) > 4 else None))
        _warn_unknown(r, REL_KEYS, where, issues)
        a, b = resolve(r["a"], where), resolve(r["b"], where)
        name = str(r["name"]).strip()
        where = f"联系 {name or i}"
        try:
            left, right = normalize_card(r["card"])
        except ValueError as exc:
            issues.append(Issue("error", where, str(exc)))
            continue
        ident = r.get("ident")
        if ident in (True, "to", "b"):
            ident = "to"
        elif ident in ("from", "a"):
            ident = "from"
        elif ident in (False, None, ""):
            ident = None
        else:
            issues.append(Issue("warn", where, f"ident={ident!r} 无效，按 None 处理"))
            ident = None
        if a == b and ident:
            issues.append(Issue("error", where, "自反联系不能是识别联系"))
            ident = None
        rels.append(Rel(index=len(rels), a=a, b=b, name=name, card=f"{left}:{right}",
                        left=left, right=right, ident=ident, note=str(r.get("note", ""))))

    extra = list(spec.get("diagrams", []))
    weak_refs: list[tuple[str, str, str]] = []
    for i, w in enumerate(spec.get("weak_refs", [])):
        if len(w) < 2:
            issues.append(Issue("error", f"weak_refs[{i}]", "弱引用至少要有 (源, 目标)"))
            continue
        weak_refs.append((resolve(w[0], f"weak_refs[{i}]"), resolve(w[1], f"weak_refs[{i}]"),
                          str(w[2]) if len(w) > 2 else ""))
    if not entities:
        issues.append(Issue("error", "MODEL", "至少要声明一个实体"))
    return Model(
        name=str(spec.get("name", "概念数据模型")), code=str(spec.get("code", "CDM")),
        comment=str(spec.get("comment", "")), output=str(spec.get("output", "model.cdm")),
        domains=domains, entities=entities, order=order, rels=rels, extra_diagrams=extra,
        auto_diagrams=bool(spec.get("auto_diagrams", True)), weak_refs=weak_refs,
    )


# ---------------------------------------------------------------------------
# 四、校验 + 启发式 lint
# ---------------------------------------------------------------------------
RE_CODE = re.compile(r"^[A-Z][A-Z0-9_]{0,29}$")
RE_ENTITY_CODE = re.compile(r"^[A-Z][A-Z0-9_]{0,39}$")


def validate(model: Model) -> list[Issue]:
    issues: list[Issue] = []
    if not RE_CODE.match(model.code):
        issues.append(Issue("error", "MODEL", f"模型代码 {model.code!r} 必须是大写字母开头的 ASCII 标识（≤30 字符）"))

    seen_domain = set()
    for d in model.domains:
        if d.code in seen_domain:
            issues.append(Issue("error", f"域 {d.code}", "域代码重复"))
        seen_domain.add(d.code)
        if not d.name:
            issues.append(Issue("error", f"域 {d.code}", "域名称不能为空"))

    # 实体与属性
    seen_entity = set()
    for code in model.order:
        ent = model.entities[code]
        where = f"实体 {code}"
        if not RE_ENTITY_CODE.match(code):
            issues.append(Issue("error", where, "实体代码必须是大写字母开头的 ASCII 标识（A-Z0-9_，≤40 字符）"))
        if code in seen_entity:
            issues.append(Issue("error", where, "实体代码重复"))
        seen_entity.add(code)
        if not ent.name:
            issues.append(Issue("error", where, "实体名称不能为空"))
        if not ent.attrs:
            issues.append(Issue("error", where, "实体没有任何属性"))
            continue

        pk = ent.pk_attrs
        ident_parents = [r for r in model.rels
                         if (r.ident == "to" and r.b == code) or (r.ident == "from" and r.a == code)]
        if not pk and not ident_parents:
            issues.append(Issue("error", where, "缺少主标识（至少一个属性加 PK 标志）"))
        if not pk and ident_parents:
            issues.append(Issue("info", where,
                                f"弱实体：主键由识别联系从 {ident_parents[0].a if ident_parents[0].b == code else ident_parents[0].b} 迁移"))
        for a in pk:
            if not a.mandatory:
                issues.append(Issue("warn", f"{where}.{a.code}", "主标识属性应强制非空（PK 自动置 NN）"))

        codes, names = set(), set()
        for a in ent.attrs:
            if not RE_CODE.match(a.code):
                issues.append(Issue("error", f"{where}.{a.code}", "属性代码必须是大写 ASCII 标识（≤30 字符）"))
            if a.code in codes:
                issues.append(Issue("error", f"{where}.{a.code}", "同一实体内属性代码重复"))
            if a.name in names:
                issues.append(Issue("error", f"{where}.{a.name}", "同一实体内属性名称重复"))
            codes.add(a.code)
            names.add(a.name)
            issues += lint_attr(where, a)
        if len(ent.attrs) <= len(pk):
            issues.append(Issue("warn", where, "除主标识外没有任何业务属性"))

    # 联系
    pairs = set()
    for r in model.rels:
        where = f"联系 {r.name}"
        if r.a not in model.entities or r.b not in model.entities:
            continue
        key = (r.a, r.b, r.name)
        if key in pairs:
            issues.append(Issue("warn", where, "同一对实体之间存在同名联系"))
        pairs.add(key)
        if r.a == r.b:
            issues.append(Issue("info", where, "自反联系（如图纸要求可保留）"))
        if not r.name:
            issues.append(Issue("error", where, "联系名称不能为空"))
        if r.left == "m" or r.right == "m":
            issues.append(Issue("info", where, "m:n 联系在生成 PDM 时会自动实体化为中间表"))

    # 参照完整性启发式：子实体不要重复写父实体的外键列（按属性名称判断，避免 NO/ID 这类通用代码误报）
    for r in model.rels:
        if r.a == r.b:
            continue
        child = model.entities.get(r.b)
        parent = model.entities.get(r.a)
        if child is None or parent is None:
            continue
        parent_pk_names = {a.name for a in parent.pk_attrs}
        for a in child.attrs:
            if a.name in parent_pk_names:
                issues.append(Issue(
                    "warn", f"实体 {child.code}.{a.code}",
                    f"名称与联系「{r.name}」指向的 {r.a} 主标识同名，PD 生成 PDM 时可能重复迁移；"
                    "外键建议只由联系表达"))

    # 孤立实体
    linked = set()
    for r in model.rels:
        linked.update((r.a, r.b))
    for a, b, _note in model.weak_refs:
        linked.update((a, b))
    for code in model.order:
        if code not in linked:
            issues.append(Issue("warn", f"实体 {code}", "没有任何联系（孤立实体）"))
    for d in model.domains:
        n = sum(1 for c in model.order if model.entities[c].domain == d.code)
        if n == 0:
            issues.append(Issue("warn", f"域 {d.code}", "域内没有实体"))
    return issues


_LINT_RULES = [
    (re.compile(r"(日期|时间)$"), {"D", "DT"}, "看起来是时间，建议 D 或 DT"),
    (re.compile(r"(学分|学时|分数|得分|人数|容量|金额|周数|节次|序号|年级)$"), {"N", "I", "MN"}, "看起来是数值，建议 N/I/MN"),
    (re.compile(r"(标志|性别|状态|等级|类型)$"), {"A", "BL", "VA"}, "看起来是短码，建议 A1/A2 或 BL"),
    (re.compile(r"(名称|说明|原因|意见|内容|正文|摘要|快照|地址)$"), {"A", "VA", "TXT"}, "看起来是文本，建议 VA 或 TXT"),
]


def lint_attr(where: str, a: Attr) -> list[Issue]:
    base = re.match(r"^[A-Z]+", a.typ).group(0) if re.match(r"^[A-Z]+", a.typ) else a.typ
    out: list[Issue] = []
    for pattern, ok, hint in _LINT_RULES:
        if pattern.search(a.name) and base not in ok:
            out.append(Issue("info", f"{where}.{a.code}", f"{a.name} 的类型是 {a.typ}；{hint}"))
            break
    return out


# ---------------------------------------------------------------------------
# 五、图的规划（全局 + 每域一张，自动带一跳邻居）
# ---------------------------------------------------------------------------
@dataclass
class DiagramSpec:
    code: str
    name: str
    entities: list[str]
    rels: list[int]
    context: set[str] = field(default_factory=set)
    pk_only: bool = False          # 全局图只显示主标识，域图显示全部属性


def plan_diagrams(model: Model) -> list[DiagramSpec]:
    adjacency: dict[str, set[str]] = {c: set() for c in model.order}
    for r in model.rels:
        if r.a in adjacency and r.b in adjacency:
            adjacency[r.a].add(r.b)
            adjacency[r.b].add(r.a)

    diagrams: list[DiagramSpec] = [
        DiagramSpec("GLOBAL", "全局概念数据模型", list(model.order), [r.index for r in model.rels], pk_only=True)
    ]

    for d in (model.domains if model.auto_diagrams else []):
        own = [c for c in model.order if model.entities[c].domain == d.code]
        if not own:
            continue
        members = list(own)
        for c in own:
            for nb in sorted(adjacency[c]):
                if nb not in members:
                    members.append(nb)
        own_set = set(own)
        member_set = set(members)
        rels = [
            r.index for r in model.rels
            if r.a in member_set and r.b in member_set and (r.a in own_set or r.b in own_set)
        ]
        label = f"{d.no} {d.name}".strip()
        diagrams.append(DiagramSpec(
            code=f"D_{d.code}", name=f"{label} 局部概念模型",
            entities=members, rels=rels, context=member_set - own_set,
        ))

    # 显式追加的图：{code,name,entities:[...],context:[...]}；context 里的实体画成灰色引用框
    for extra in model.extra_diagrams:
        members = [c for c in extra.get("entities", []) if c in model.entities]
        ctx = {c for c in extra.get("context", []) if c in model.entities}
        for c in sorted(ctx, key=lambda x: model.order.index(x)):
            if c not in members:
                members.append(c)
        missing = ctx - set(members)
        rels = [r.index for r in model.rels if r.a in members and r.b in members]
        diagrams.append(DiagramSpec(
            code=str(extra.get("code", f"D_EXTRA{len(diagrams)}")),
            name=str(extra.get("name", "附加图")),
            entities=members, rels=rels, context=ctx - missing,
            pk_only=bool(extra.get("pk_only", False)),
        ))
    return diagrams


# ---------------------------------------------------------------------------
# 六、布局（确定性：同样的模型必得同样的坐标）
# ---------------------------------------------------------------------------
def box_h(ent: Entity, pk_only: bool = False) -> float:
    n = len(ent.pk_attrs) if pk_only else len(ent.attrs)
    return max(BOX_MIN_H, 760 + LINE_H * n + 240)


def box_size(ent: Entity, pk_only: bool = False) -> tuple[float, float]:
    return BOX_W, box_h(ent, pk_only)


@dataclass
class Layout:
    rects: dict[str, tuple[float, float, float, float]]
    routes: dict[int, list[tuple[float, float]]]
    paper: tuple[float, float]


def _route(ra, rb) -> list[tuple[float, float]]:
    """两框之间的正交折线：优先走横向，其次纵向；同轴时走直线；自反联系走右侧小回环。"""
    ax0, ay0, ax1, ay1 = ra
    bx0, by0, bx1, by1 = rb
    if (ax0, ay0, ax1, ay1) == (bx0, by0, bx1, by1):
        ymid = (ay0 + ay1) / 2
        return [(ax1, ymid - 300), (ax1 + 900, ymid - 300),
                (ax1 + 900, ymid + 300), (ax1, ymid + 300)]
    acx, acy = (ax0 + ax1) / 2, (ay0 + ay1) / 2
    bcx, bcy = (bx0 + bx1) / 2, (by0 + by1) / 2
    dx, dy = bcx - acx, bcy - acy

    if abs(dx) >= abs(dy):
        p1 = (ax1, acy) if dx >= 0 else (ax0, acy)
        p2 = (bx0, bcy) if dx >= 0 else (bx1, bcy)
        if abs(p1[1] - p2[1]) < 1:
            return [p1, p2]
        mx = (p1[0] + p2[0]) / 2
        return [p1, (mx, p1[1]), (mx, p2[1]), p2]

    p1 = (acx, ay1) if dy >= 0 else (acx, ay0)
    p2 = (bcx, by0) if dy >= 0 else (bcx, by1)
    if abs(p1[0] - p2[0]) < 1:
        return [p1, p2]
    my = (p1[1] + p2[1]) / 2
    return [p1, (p1[0], my), (p2[0], my), p2]


def _paper(rects) -> tuple[float, float]:
    if not rects:
        return 40000, 30000
    x1 = max(r[2] for r in rects.values()) + MARGIN
    y1 = max(r[3] for r in rects.values()) + MARGIN
    return max(40000, x1), max(30000, y1)


def layout_global(model: Model, spec: DiagramSpec) -> Layout:
    """3 列非均匀面板：每个域一块，面板内按网格排列。"""
    cols = 3
    panels = [(d, [c for c in spec.entities if model.entities[c].domain == d.code]) for d in model.domains]
    panels = [(d, members) for d, members in panels if members]

    # 面板格位：显式 panel 优先，其余按行优先填进空位
    explicit = [d.panel for d in model.domains if d.panel]
    cols = max(3, max((c for _r, c in explicit), default=0) + 1)
    rows = max(1, math.ceil(len(panels) / cols), max((r for r, _c in explicit), default=0) + 1)
    taken: dict[tuple[int, int], Domain] = {}
    pending: list[tuple[Domain, list[str]]] = []
    for d, members in panels:
        if d.panel and d.panel not in taken:
            taken[d.panel] = d
            pending.append((d, members))
        else:
            pending.append((d, members))
    free = [(r, c) for r in range(rows) for c in range(cols) if (r, c) not in taken]
    assigned: dict[str, tuple[int, int]] = {}
    for d, _members in pending:
        if d.panel and taken.get(d.panel) is d:
            assigned[d.code] = d.panel
        else:
            if not free:
                rows += 1
                free += [(rows - 1, c) for c in range(cols)]
            pos = free.pop(0)
            taken[pos] = d
            assigned[d.code] = pos

    # 面板尺寸
    pk_only = spec.pk_only
    panel_size: dict[str, tuple[float, float]] = {}
    sub_cols: dict[str, int] = {}
    for d, members in panels:
        n = len(members)
        sc = 1 if n == 1 else (2 if n <= 4 else 3)
        sub_cols[d.code] = sc
        bw, bh = 0.0, 0.0
        for c in members:
            w, h = box_size(model.entities[c], pk_only)
            bw, bh = max(bw, w), max(bh, h)
        rows_n = math.ceil(n / sc)
        panel_size[d.code] = (
            PAD * 2 + sc * bw + (sc - 1) * GAP_X + 600,
            PAD * 2 + rows_n * bh + (rows_n - 1) * GAP_Y + PANEL_TITLE_H,
        )

    col_w = [0.0] * cols
    row_h = [0.0] * rows
    for d, _m in panels:
        r, c = assigned[d.code]
        pw, ph = panel_size[d.code]
        col_w[c] = max(col_w[c], pw)
        row_h[r] = max(row_h[r], ph)

    col_x = [MARGIN]
    for c in range(cols - 1):
        col_x.append(col_x[-1] + col_w[c] + GAP_X)
    row_y = [MARGIN]
    for r in range(rows - 1):
        row_y.append(row_y[-1] + row_h[r] + GAP_Y)

    rects: dict[str, tuple[float, float, float, float]] = {}
    for d, members in panels:
        r, c = assigned[d.code]
        x0 = col_x[c] + PAD
        y0 = row_y[r] + PAD + PANEL_TITLE_H
        sc = sub_cols[d.code]
        bw = max(box_size(model.entities[m], pk_only)[0] for m in members)
        bh = max(box_size(model.entities[m], pk_only)[1] for m in members)
        for i, code in enumerate(members):
            cc, rr = i % sc, i // sc
            x = x0 + cc * (bw + GAP_X)
            y = y0 + rr * (bh + GAP_Y)
            w, h = box_size(model.entities[code], pk_only)
            rects[code] = (x, y, x + w, y + h)

    routes = {r.index: _route(rects[r.a], rects[r.b]) for r in model.rels
              if r.index in spec.rels and r.a in rects and r.b in rects}
    return Layout(rects=rects, routes=routes, paper=_paper(rects))


def layout_domain(model: Model, spec: DiagramSpec) -> Layout:
    """分层布局：按联系方向做最长路径分层，层内按模型声明顺序。"""
    nodes = spec.entities
    idx = {c: i for i, c in enumerate(nodes)}
    edges = []
    for ri in spec.rels:
        r = model.rels[ri]
        if r.a in idx and r.b in idx and r.a != r.b:
            edges.append((idx[r.a], idx[r.b]))

    n = len(nodes)
    rank = [0] * n
    for _ in range(n + 1):
        changed = False
        for a, b in edges:
            if rank[b] < rank[a] + 1 and rank[a] + 1 <= n:
                rank[b] = rank[a] + 1
                changed = True
        if not changed:
            break
    lo = min(rank) if rank else 0
    rank = [r - lo for r in rank]

    layers: dict[int, list[int]] = {}
    for i, r in enumerate(rank):
        layers.setdefault(r, []).append(i)
    layer_ids = sorted(layers)

    layer_w = {r: max(box_size(model.entities[nodes[i]])[0] for i in ids) for r, ids in layers.items()}
    layer_h = {r: max(box_size(model.entities[nodes[i]])[1] for i in ids) for r, ids in layers.items()}

    x_of: dict[int, float] = {}
    x = MARGIN
    for r in layer_ids:
        x_of[r] = x
        x += layer_w[r] + GAP_X * 1.4

    rects: dict[str, tuple[float, float, float, float]] = {}
    for r in layer_ids:
        y = MARGIN
        for i in layers[r]:
            code = nodes[i]
            w, h = box_size(model.entities[code])
            rects[code] = (x_of[r], y, x_of[r] + w, y + h)
            y += layer_h[r] + GAP_Y

    routes = {r.index: _route(rects[r.a], rects[r.b]) for r in model.rels
              if r.index in spec.rels and r.a in rects and r.b in rects}
    return Layout(rects=rects, routes=routes, paper=_paper(rects))


def layout_grid(model: Model, spec: DiagramSpec, cols: int | None = None) -> Layout:
    """模块图的网格布局：按连通度从高到低做 BFS 排序，再按行列摆开，留足间距。"""
    nodes = list(spec.entities)
    deg = {c: 0 for c in nodes}
    for ri in spec.rels:
        r = model.rels[ri]
        if r.a in deg and r.b in deg and r.a != r.b:
            deg[r.a] += 1
            deg[r.b] += 1
    order: list[str] = []
    seen: set[str] = set()
    for start in sorted(nodes, key=lambda c: -deg[c]):
        if start in seen:
            continue
        queue = [start]
        while queue:
            c = queue.pop(0)
            if c in seen:
                continue
            seen.add(c)
            order.append(c)
            queue.extend(sorted((n for n in nodes if n not in seen and
                                 any(model.rels[i].a == c and model.rels[i].b == n or
                                     model.rels[i].b == c and model.rels[i].a == n
                                     for i in spec.rels)), key=lambda x: -deg[x]))
    missing = [c for c in nodes if c not in seen]
    order += missing

    n = len(order)
    if cols is None:
        cols = max(2, min(5, round(math.sqrt(n * 1.35))))
    rows = math.ceil(n / cols)
    row_h = [0.0] * rows
    for i, c in enumerate(order):
        r = i // cols
        row_h[r] = max(row_h[r], box_size(model.entities[c])[1])

    row_y = [MARGIN]
    for r in range(rows - 1):
        row_y.append(row_y[-1] + row_h[r] + GAP_Y)

    rects: dict[str, tuple[float, float, float, float]] = {}
    for i, c in enumerate(order):
        r, cc = i // cols, i % cols
        w, h = box_size(model.entities[c])
        x = MARGIN + cc * (BOX_W + GAP_X)
        y = row_y[r]
        rects[c] = (x, y, x + w, y + h)

    routes = {r.index: _route(rects[r.a], rects[r.b]) for r in model.rels
              if r.index in spec.rels and r.a in rects and r.b in rects}
    return Layout(rects=rects, routes=routes, paper=_paper(rects))


def check_layouts(diagrams: list[DiagramSpec], layouts: dict[str, Layout]) -> list[Issue]:
    """几何自检：实体框不许重叠，框不许超出纸张。"""
    issues: list[Issue] = []
    for d in diagrams:
        lay = layouts[d.code]
        rects = [(c, r) for c, r in lay.rects.items()]
        for i in range(len(rects)):
            ci, ri = rects[i]
            if ri[2] > lay.paper[0] or ri[3] > lay.paper[1]:
                issues.append(Issue("warn", f"图 {d.code}", f"实体 {ci} 超出纸张范围"))
            for j in range(i + 1, len(rects)):
                cj, rj = rects[j]
                if ri[0] < rj[2] and rj[0] < ri[2] and ri[1] < rj[3] and rj[1] < ri[3]:
                    issues.append(Issue("warn", f"图 {d.code}", f"实体 {ci} 与 {cj} 的框重叠"))
    return issues


# ---------------------------------------------------------------------------
# 七、写 PowerDesigner CDM XML
# ---------------------------------------------------------------------------
def esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def oid(kind: str, key: str) -> str:
    return str(uuid.uuid5(UUID_NS, f"{kind}/{key}")).upper()


def hex_to_bgr(color: str) -> int:
    c = color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return b * 65536 + g * 256 + r


FONT_SYM = ("STRN 0 Microsoft YaHei,10,B\n"
            "DISPNAME 0 Microsoft YaHei,10,B\n"
            "Attributes 0 Microsoft YaHei,9,N\n"
            "EntityPrimaryAttribute 0 Microsoft YaHei,9,B\n"
            "Identifiers 0 Microsoft YaHei,9,N\n"
            "LABL 0 Microsoft YaHei,9,N")
FONT_REL = ("CENTER 0 Microsoft YaHei,8,N\n"
            "SOURCE 0 Microsoft YaHei,8,N\n"
            "DESTINATION 0 Microsoft YaHei,8,N")

# PD 图形显示偏好（由 PowerDesigner 自己生成后抽出，见 README）；缺失时 PD 用默认样式
PREFS_FILE = HERE / "display_prefs.txt"
PREFS = PREFS_FILE.read_text(encoding="utf-8").strip() if PREFS_FILE.exists() else ""


def display_prefs(pk_only: bool) -> str:
    """全局图只显示主标识；所有图显示联系基数（PD 默认不显示基数文字）。"""
    if not PREFS:
        return ""
    s = PREFS
    if pk_only:
        s = s.replace('&quot;All attributes&quot; CDMPENTALL', '&quot;Primary attributes&quot; CDMPENTPK')
    s = s.replace("Relationship.Entity1ToEntity2RoleCardinality=No",
                  "Relationship.Entity1ToEntity2RoleCardinality=Yes")
    s = s.replace("Relationship.Entity2ToEntity1RoleCardinality=No",
                  "Relationship.Entity2ToEntity1RoleCardinality=Yes")
    if "Relationship.Entity2ToEntity1RoleCardinality=" not in s:
        s = s.replace("Relationship.Entity2ToEntity1RoleDominant=",
                      "Relationship.Entity2ToEntity1RoleCardinality=Yes\nRelationship.Entity2ToEntity1RoleDominant=", 1)
    return s


def data_item_code(ent: Entity, a: Attr) -> str:
    return f"{ent.code}_{a.code}"


def inherited_keys(model: Model, code: str, _seen: set[str] | None = None) -> list[tuple[str, str]]:
    """弱实体由识别联系迁移来的主键列（可多级，按父→子顺序）。"""
    seen = set(_seen or ())
    if code in seen:
        return []
    seen.add(code)
    out: list[tuple[str, str]] = []
    for r in model.rels:
        parent = None
        if r.ident == "to" and r.b == code:
            parent = r.a
        elif r.ident == "from" and r.a == code:
            parent = r.b
        if parent and parent not in seen:
            for item in full_keys(model, parent, seen):
                if item not in out:
                    out.append(item)
    return out


def full_keys(model: Model, code: str, _seen: set[str] | None = None) -> list[tuple[str, str]]:
    """完整主键＝迁移来的父键＋自有 PK 列。"""
    keys = inherited_keys(model, code, set(_seen or ()))
    for a in model.entities[code].pk_attrs:
        if (a.name, a.code) not in keys:
            keys.append((a.name, a.code))
    return keys


def pk_label(model: Model, code: str) -> str:
    """报告/图里显示的主标识：完整主键，含迁移列时加『迁移』。"""
    ent = model.entities[code]
    keys = full_keys(model, code)
    if not keys:
        return "—"
    text = "、".join(n for n, _c in keys)
    return text + "（迁移）" if inherited_keys(model, code) else text


def write_cdm(model: Model, diagrams: list[DiagramSpec], layouts: dict[str, Layout]) -> str:
    L: list[str] = []
    n_attr = sum(len(e.attrs) for e in model.entities.values())
    symbols = sum(len(d.entities) + len(d.rels) for d in diagrams)
    objects = 2 + len(model.entities) + n_attr + len(model.rels) + len(model.entities) + n_attr + len(diagrams)

    L.append('<?xml version="1.0" encoding="UTF-8"?>')
    L.append(
        f'<?PowerDesigner AppLocale="UTF16" ID="{{{oid("model", model.code)}}}" '
        f'Label="{esc(model.name)}：{len(model.entities)} 个实体、{len(model.rels)} 条联系、{len(diagrams)} 张图。" '
        f'Name="{esc(model.name)}" Objects="{objects}" Symbols="{symbols}" '
        f'Type="{PD_MODEL_TYPE}" signature="CDM_DATA_MODEL_XML" version="16.5.0.3982"?>')
    L.append('<Model xmlns:a="attribute" xmlns:c="collection" xmlns:o="object">')
    L.append('<o:RootObject Id="o1">')
    L.append('<c:Children>')
    L.append('<o:Model Id="o2">')
    L.append(f'<a:ObjectID>{oid("model", model.code)}</a:ObjectID>')
    L.append(f'<a:Name>{esc(model.name)}</a:Name>')
    L.append(f'<a:Code>{esc(model.code)}</a:Code>')
    if model.comment:
        L.append(f'<a:Comment>{esc(model.comment)}</a:Comment>')

    # ---------------- 图 ----------------
    L.append('<c:ConceptualDiagrams>')
    for d in diagrams:
        lay = layouts[d.code]
        pw, ph = lay.paper
        L.append(f'<o:ConceptualDiagram Id="oDG_{d.code}">')
        L.append(f'<a:ObjectID>{oid("diagram", d.code)}</a:ObjectID>')
        L.append(f'<a:Name>{esc(d.name)}</a:Name>')
        L.append(f'<a:Code>{esc(d.code)}</a:Code>')
        prefs = display_prefs(d.pk_only)
        if prefs:
            L.append(f'<a:DisplayPreferences>{prefs}</a:DisplayPreferences>')
        L.append(f'<a:PaperSize>({pw:.0f},{ph:.0f})</a:PaperSize>')
        L.append('<a:PageMargins>((500,500),(500,500))</a:PageMargins>')
        L.append('<a:PageOrientation>0</a:PageOrientation>')
        L.append('<c:Symbols>')

        for ri in d.rels:
            r = model.rels[ri]
            pts = lay.routes.get(ri)
            if not pts:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            L.append(f'<o:RelationshipSymbol Id="oSR_{d.code}_{ri}">')
            L.append(f'<a:Rect>(({min(xs) - 60:.0f},{min(ys) - 60:.0f}),({max(xs) + 60:.0f},{max(ys) + 60:.0f}))</a:Rect>')
            L.append('<a:ListOfPoints>(' + ",".join(f"({p[0]:.0f},{p[1]:.0f})" for p in pts) + ')</a:ListOfPoints>')
            L.append('<a:CornerStyle>1</a:CornerStyle>')
            L.append('<a:LineColor>0</a:LineColor>')
            L.append('<a:ShadowColor>8421504</a:ShadowColor>')
            L.append(f'<a:FontList>{FONT_REL}</a:FontList>')
            L.append(f'<c:SourceSymbol><o:EntitySymbol Ref="oSE_{d.code}_{r.a}"/></c:SourceSymbol>')
            L.append(f'<c:DestinationSymbol><o:EntitySymbol Ref="oSE_{d.code}_{r.b}"/></c:DestinationSymbol>')
            L.append(f'<c:Object><o:Relationship Ref="oR_{ri}"/></c:Object>')
            L.append('</o:RelationshipSymbol>')

        for code in d.entities:
            ent = model.entities[code]
            x0, y0, x1, y1 = lay.rects[code]
            fill = "#F2F2F2" if code in d.context else model.domain_of(ent.domain).fill
            L.append(f'<o:EntitySymbol Id="oSE_{d.code}_{code}">')
            L.append('<a:IconMode>-1</a:IconMode>')
            L.append(f'<a:Rect>(({x0:.0f},{y0:.0f}),({x1:.0f},{y1:.0f}))</a:Rect>')
            L.append('<a:ShadowStyle>1</a:ShadowStyle>')
            L.append('<a:LineColor>0</a:LineColor>')
            L.append(f'<a:FillColor>{hex_to_bgr(fill)}</a:FillColor>')
            L.append('<a:ShadowColor>8421504</a:ShadowColor>')
            L.append(f'<a:FontList>{FONT_SYM}</a:FontList>')
            L.append(f'<c:Object><o:Entity Ref="oE_{code}"/></c:Object>')
            L.append('</o:EntitySymbol>')

        L.append('</c:Symbols>')
        L.append('</o:ConceptualDiagram>')
    L.append('</c:ConceptualDiagrams>')
    L.append(f'<c:DefaultDiagram><o:ConceptualDiagram Ref="oDG_{diagrams[0].code}"/></c:DefaultDiagram>')

    # ---------------- 实体 ----------------
    L.append('<c:Entities>')
    for code in model.order:
        ent = model.entities[code]
        L.append(f'<o:Entity Id="oE_{code}">')
        L.append(f'<a:ObjectID>{oid("entity", code)}</a:ObjectID>')
        L.append(f'<a:Name>{esc(ent.name)}</a:Name>')
        L.append(f'<a:Code>{esc(code)}</a:Code>')
        if ent.note:
            L.append(f'<a:Comment>{esc(ent.note)}</a:Comment>')

        L.append('<c:Identifiers>')
        if ent.pk_attrs:
            L.append(f'<o:Identifier Id="oI_{code}">')
            L.append(f'<a:ObjectID>{oid("idtf", code)}</a:ObjectID>')
            L.append(f'<a:Name>{esc(ent.name)}标识</a:Name>')
            L.append(f'<a:Code>IDTF_{code}</a:Code>')
            L.append('<c:Identifier.Attributes>')
            for a in ent.pk_attrs:
                L.append(f'<o:EntityAttribute Ref="oA_{code}_{a.code}"/>')
            L.append('</c:Identifier.Attributes>')
            L.append('</o:Identifier>')
        if ent.uq_attrs:
            L.append(f'<o:Identifier Id="oI2_{code}">')
            L.append(f'<a:ObjectID>{oid("idtf2", code)}</a:ObjectID>')
            L.append(f'<a:Name>{esc(ent.name)}唯一键</a:Name>')
            L.append(f'<a:Code>UK_{code}</a:Code>')
            L.append('<c:Identifier.Attributes>')
            for a in ent.uq_attrs:
                L.append(f'<o:EntityAttribute Ref="oA_{code}_{a.code}"/>')
            L.append('</c:Identifier.Attributes>')
            L.append('</o:Identifier>')
        L.append('</c:Identifiers>')
        if ent.pk_attrs:
            L.append(f'<c:PrimaryIdentifier><o:Identifier Ref="oI_{code}"/></c:PrimaryIdentifier>')

        L.append('<c:Attributes>')
        for a in ent.attrs:
            L.append(f'<o:EntityAttribute Id="oA_{code}_{a.code}">')
            L.append(f'<a:ObjectID>{oid("attr", f"{code}.{a.code}")}</a:ObjectID>')
            if a.mandatory:
                L.append('<a:BaseAttribute.Mandatory>1</a:BaseAttribute.Mandatory>')
            L.append(f'<c:DataItem><o:DataItem Ref="oD_{code}_{a.code}"/></c:DataItem>')
            L.append('</o:EntityAttribute>')
        L.append('</c:Attributes>')
        L.append('</o:Entity>')
    L.append('</c:Entities>')

    # ---------------- 联系 ----------------
    L.append('<c:Relationships>')
    for r in model.rels:
        L.append(f'<o:Relationship Id="oR_{r.index}">')
        L.append(f'<a:ObjectID>{oid("rel", f"{r.index}:{r.a}:{r.b}:{r.name}")}</a:ObjectID>')
        L.append(f'<a:Name>{esc(r.name)}</a:Name>')
        L.append(f'<a:Code>R{r.index + 1:03d}</a:Code>')
        if r.note:
            L.append(f'<a:Comment>{esc(r.note)}</a:Comment>')
        # 识别联系：PD 的 Entity1 对应 XML 的 c:Object2、Entity2 对应 c:Object1
        # （实测 PD 16.5 自己保存的最小探针模型：Entity1=父、Entity2=子 时写 DependentRole=B）
        # 所以这里 A/B 两个字母要按 Object2/Object1 的次序写，不能按 Object1/Object2 写。
        if r.ident == "to":            # B（Object2 → Entity1）依赖 A（Object1 → Entity2）
            L.append('<a:DominantRole>B</a:DominantRole>')
            L.append('<a:DependentRole>A</a:DependentRole>')
        elif r.ident == "from":        # A 依赖 B
            L.append('<a:DominantRole>A</a:DominantRole>')
            L.append('<a:DependentRole>B</a:DependentRole>')
        L.append(f'<a:Entity1ToEntity2RoleCardinality>{PD_CARD[r.right]}</a:Entity1ToEntity2RoleCardinality>')
        L.append(f'<a:Entity2ToEntity1RoleCardinality>{PD_CARD[r.left]}</a:Entity2ToEntity1RoleCardinality>')
        L.append(f'<c:Object1><o:Entity Ref="oE_{r.a}"/></c:Object1>')
        L.append(f'<c:Object2><o:Entity Ref="oE_{r.b}"/></c:Object2>')
        L.append('</o:Relationship>')
    L.append('</c:Relationships>')

    # ---------------- 数据项 ----------------
    L.append('<c:DataItems>')
    for code in model.order:
        ent = model.entities[code]
        for a in ent.attrs:
            L.append(f'<o:DataItem Id="oD_{code}_{a.code}">')
            L.append(f'<a:ObjectID>{oid("item", f"{code}.{a.code}")}</a:ObjectID>')
            L.append(f'<a:Name>{esc(a.name)}</a:Name>')
            L.append(f'<a:Code>{esc(data_item_code(ent, a))}</a:Code>')
            L.append(f'<a:DataType>{esc(a.typ)}</a:DataType>')
            if a.length is not None:
                L.append(f'<a:Length>{a.length}</a:Length>')
            if a.precision is not None:
                L.append(f'<a:Precision>{a.precision}</a:Precision>')
            if a.note:
                L.append(f'<a:Comment>{esc(a.note)}</a:Comment>')
            L.append('</o:DataItem>')
    L.append('</c:DataItems>')

    L.append('</o:Model>')
    L.append('</c:Children>')
    L.append('</o:RootObject>')
    L.append('</Model>')
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# 八、报告
# ---------------------------------------------------------------------------
def build_report(model: Model, diagrams: list[DiagramSpec], layouts: dict[str, Layout],
                 issues: list[Issue]) -> str:
    errors = [i for i in issues if i.level == "error"]
    warns = [i for i in issues if i.level == "warn"]
    n_attr = sum(len(e.attrs) for e in model.entities.values())
    out: list[str] = []
    out.append(f"# {model.name} · 生成报告\n")
    out.append("> 本文件由 `cdm/build.py` 自动生成，请勿手改；模型内容在 `cdm/model.py`。\n")
    out.append("## 1　规模\n")
    out.append(f"- 实体 **{len(model.entities)}** 个，属性 **{n_attr}** 个，联系 **{len(model.rels)}** 条，图 **{len(diagrams)}** 张")
    out.append(f"- 校验：{len(errors)} 个错误、{len(warns)} 个警告、{len(issues) - len(errors) - len(warns)} 条提示")
    out.append("")

    out.append("## 2　域分布\n")
    out.append("| 域 | 代码 | 实体数 | 域内联系 | 跨域联系 |")
    out.append("| --- | --- | --: | --: | --: |")
    dom_of = {c: model.entities[c].domain for c in model.order}
    for d in model.domains:
        own = [c for c in model.order if dom_of[c] == d.code]
        inner = sum(1 for r in model.rels if dom_of.get(r.a) == d.code and dom_of.get(r.b) == d.code)
        cross = sum(1 for r in model.rels if r.a in own and dom_of.get(r.b) != d.code)
        out.append(f"| {d.no} {d.name} | `{d.code}` | {len(own)} | {inner} | {cross} |")
    out.append("")

    out.append("## 3　实体\n")
    out.append("| 实体 | 代码 | 域 | 主标识 | 属性数 | 联系数 |")
    out.append("| --- | --- | :-: | --- | --: | --: |")
    deg = {c: 0 for c in model.order}
    for r in model.rels:
        deg[r.a] = deg.get(r.a, 0) + 1
        deg[r.b] = deg.get(r.b, 0) + 1
    for code in model.order:
        e = model.entities[code]
        pk = pk_label(model, code)
        out.append(f"| {e.name} | `{code}` | {e.domain} | {pk} | {len(e.attrs)} | {deg.get(code, 0)} |")
    out.append("")

    out.append("## 4　联系\n")
    out.append("| 联系 | 左端 | 右端 | 基数 | 识别联系 |")
    out.append("| --- | --- | --- | :-: | :-: |")
    for r in model.rels:
        left = model.entities[r.a].name if r.a in model.entities else r.a
        right = model.entities[r.b].name if r.b in model.entities else r.b
        mark = {"to": "右边依赖左边", "from": "左边依赖右边", None: ""}[r.ident]
        out.append(f"| {r.name} | {left} | {right} | {r.left}:{r.right} | {mark} |")
    out.append("")

    out.append("## 5　图\n")
    out.append("| 图 | 代码 | 实体符号 | 联系符号 | 纸张（1/100 mm） |")
    out.append("| --- | --- | --: | --: | --- |")
    for d in diagrams:
        pw, ph = layouts[d.code].paper
        out.append(f"| {d.name} | `{d.code}` | {len(d.entities)} | {len(d.rels)} | {pw:.0f} × {ph:.0f} |")
    out.append("")

    if issues:
        out.append("## 6　校验\n")
        for i in issues:
            out.append(f"- {i}")
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 九、入口
# ---------------------------------------------------------------------------
def load_model_module(path: Path):
    spec = importlib.util.spec_from_file_location("cdm_model", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"无法加载模型文件：{path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "MODEL"):
        raise SystemExit(f"{path} 里没有 MODEL 字典")
    return mod.MODEL


def build(spec: dict, base_dir: Path, out: str | None = None, report: bool = True,
          check_only: bool = False, quiet: bool = False, verbose: bool = False) -> int:
    issues: list[Issue] = []
    model = normalize(spec, issues)
    issues += validate(model)
    diagrams = plan_diagrams(model)
    _mode = os.environ.get("CDM_LAYOUT", "domain")
    def _lay(d):
        if d.code == "GLOBAL":
            return layout_global(model, d)
        return layout_grid(model, d) if _mode == "grid" else layout_domain(model, d)
    layouts = {d.code: _lay(d) for d in diagrams}
    issues += check_layouts(diagrams, layouts)

    errors = [i for i in issues if i.level == "error"]
    warns = [i for i in issues if i.level == "warn"]
    infos = [i for i in issues if i.level == "info"]
    if not quiet:
        shown = issues if verbose else (errors + warns)
        for i in shown:
            print(i)
        print(f"\n实体 {len(model.entities)} / 属性 {sum(len(e.attrs) for e in model.entities.values())} / "
              f"联系 {len(model.rels)} / 图 {len(diagrams)}  |  错误 {len(errors)}，警告 {len(warns)}"
              + (f"，提示 {len(infos)}（--verbose 查看）" if infos and not verbose else ""))
    if errors:
        print("\n有错误，未写出 .cdm。请先修 model.py。", file=sys.stderr)
        return 1
    if check_only:
        return 0

    out_path = (Path(out) if out else (base_dir / model.output)).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    xml = write_cdm(model, diagrams, layouts)
    try:
        out_path.write_text(xml, encoding="utf-8")
    except PermissionError:
        # 目标文件被其它程序占用（常见于 PowerDesigner 仍开着它）：写一个 .new 文件，不中断
        alt = out_path.with_name(out_path.stem + ".new" + out_path.suffix)
        alt.write_text(xml, encoding="utf-8")
        print(f"\n[!] {out_path.name} 正被其它程序占用，已写入 {alt.name}；"
              f"关闭占用它的程序后重跑本脚本，或手动改名覆盖。", file=sys.stderr)
        out_path = alt

    if report:
        base_dir = base_dir.resolve()
        (base_dir / "_cdm_report.md").write_text(
            build_report(model, diagrams, layouts, issues), encoding="utf-8")
        stats = {
            "entities": len(model.entities),
            "attributes": sum(len(e.attrs) for e in model.entities.values()),
            "relationships": len(model.rels),
            "diagrams": [{"code": d.code, "name": d.name, "entities": len(d.entities),
                          "relationships": len(d.rels)} for d in diagrams],
            "issues": [{"level": i.level, "where": i.where, "message": i.message} for i in issues],
        }
        (base_dir / "_cdm_check.json").write_text(
            json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")

    if not quiet:
        print(f"写出 {out_path}  ({out_path.stat().st_size} bytes)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="把 cdm/model.py 的模型规格编译成 PowerDesigner CDM")
    ap.add_argument("--model", default=str(HERE / "model.py"), help="模型文件（默认同目录 model.py）")
    ap.add_argument("--out", default=None, help="输出 .cdm 路径（默认按 MODEL.output）")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    ap.add_argument("--quiet", action="store_true", help="只输出错误")
    ap.add_argument("--verbose", action="store_true", help="连 info 级提示一起输出")
    args = ap.parse_args(argv)

    # 管道输出统一 UTF-8，避免 GBK 控制台把中文写成乱码
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

    model_path = Path(args.model).resolve()
    spec = load_model_module(model_path)
    return build(spec, model_path.parent, out=args.out, check_only=args.check,
                 quiet=args.quiet, verbose=args.verbose)


if __name__ == "__main__":
    raise SystemExit(main())
