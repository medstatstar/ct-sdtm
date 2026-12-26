#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
variable_lineage.py -- ADaM <-> SDTM 变量级溯源（纯本地·零联网）

参考来源
--------
Appsilon/cdisc-case-3（2026-10-12）：以 ADaM 与 SDTM 之间的**变量级**溯源
（variable-level lineage）替代仅到数据集级的粗粒度映射——元数据形如
    variables: [{name: AGE, role: Analysis, source_domains: [DM]}]
并据此生成 `variable -> SDTM domain` 的溯源边（var-sdtm edges），用于：
  · define.xml / 审阅者指南中的变量来源说明（source / derivation 追溯）
  · 影响分析（某 SDTM 域变更会影响哪些 ADaM 变量）
  · 覆盖率度量（多少分析变量可追溯到具体 SDTM 源域）
本模块以纯 Python 标准库实现该结构的构建与静态检查，不依赖任何外部数据源、
不联网、无第三方依赖。

数据模型
--------
节点 node：{"id", "type", "label", ...}
   type="dataset"      数据集节点，id = 数据集名（如 "ADSL"）
   type="variable"     变量节点，id = "<数据集>.<变量名>"（如 "ADSL.AGE"），
                       附 dataset / role / source_domains（仅保留**有效**源域）
   type="sdtm_domain"  SDTM 域节点，id = "SDTM:<域名>"（如 "SDTM:DM"），同域去重
边 edge：{"source", "target", "type"}
   "dataset_has_variable"    数据集 -> 变量（归属边）
   "variable_source_domain"  SDTM 域 -> ADaM 变量（数据流向，即溯源边）

输入输出契约
------------
build_lineage(spec: dict) -> dict
  spec = {"dataset": "ADSL",
          "variables": [{"name": "AGE", "role": "Analysis",
                         "source_domains": ["DM"]}, ...]}
  （非 dict 的变量条目忽略；"dataset" 缺省为 "UNSPECIFIED"；role 缺省为
   "UNSPECIFIED"；source_domains 写成单个字符串时按单元素列表处理）
  返回 {"nodes": [...], "edges": [...], "missing_sources": [...], "coverage": float}
    nodes            1 个数据集节点 + n 个变量节点（按 spec 顺序）
                     + 被引用的**有效** SDTM 域节点（去重，按域名排序）
    edges            n 条 dataset_has_variable
                     + 每个「变量 × 有效源域」组合 1 条 variable_source_domain
    missing_sources  无任何有效源域的变量名（source_domains 为空，或全部域名
                     不在白名单），按 spec 中变量出现顺序保留、去重
    coverage         有 >=1 个有效源域的变量数 / 变量总数，保留 4 位小数；
                     变量列表为空时为 0.0
lint_lineage(spec: dict) -> list[dict]
  静态检查，按 spec 顺序返回（重复变量检查追加在末尾），每条形如
  {"code", "severity", "name", "message", ...}：
    ORPHAN_VARIABLE    WARNING  变量无 source_domains（孤儿变量，无法溯源）
    UNKNOWN_DOMAIN     ERROR    源域名不在 SDTM 域白名单（每个「变量-域名」一条，
                                附 domain 字段）
    DUPLICATE_VARIABLE ERROR    变量名重复出现（每个重复名一条，附 count 字段）
  域名白名单：SDTM / SDTMIG 常用域（见 SDTM_DOMAINS 常量），并接受 SDTM 规定的
    SUPP-- 前缀（SUPPDM / SUPPLB / SUPP--）与自定义域（Z 开头的 2~8 位大写字母
    或数字）。大小写不敏感，输出统一大写。

命令行用法
----------
  python scripts/variable_lineage.py --self-test
  python scripts/variable_lineage.py --spec lineage.json --out lineage_out.json
    （--out 省略时结果 JSON 打印到 stdout；摘要打印到 stderr）
    输出内容 = dataset + build_lineage(spec) 的全部字段 + lint（lint_lineage(spec)）
"""
import argparse
import json
import re
import sys

__all__ = ["build_lineage", "lint_lineage", "is_valid_domain", "SDTM_DOMAINS"]

# SDTM / SDTMIG 常用域白名单（实用集合，非穷尽；Supp 与自定义域走规则判定）
SDTM_DOMAINS = frozenset({
    # 特殊用途 / 试验设计 / 关系
    "DM", "CO", "SE", "SV", "TA", "TE", "TI", "TS", "TV", "RELREC",
    # 事件类
    "AE", "CE", "DS", "HO", "MH", "DV",
    # 干预类
    "EX", "EC", "CM", "SU", "PR", "AG", "ML", "RP",
    # 发现类（常用）
    "LB", "VS", "EG", "PC", "PP", "QS", "RS", "SC", "SS", "TU", "TR", "IS",
    "MO", "MS", "NV", "OE", "PE", "DA", "DD", "CP", "CV", "FT", "MB", "MI",
    "BS", "BR", "GF", "MA", "RD", "SR", "FA", "IE", "MK", "TD", "PB",
})

_CUSTOM_DOMAIN_RE = re.compile(r"Z[A-Z0-9]{1,7}\Z")


def is_valid_domain(name):
    """域名是否在 SDTM 域白名单内（含 SUPP-- 前缀与 Z 开头自定义域）。"""
    if name is None:
        return False
    domain = str(name).strip().upper()
    if not domain:
        return False
    if domain in SDTM_DOMAINS:
        return True
    if domain.startswith("SUPP") and len(domain) > 4:
        return True
    return bool(_CUSTOM_DOMAIN_RE.match(domain))


def _norm(value):
    return str(value).strip() if value is not None else ""


def _entries(spec):
    """取出 spec 中的变量条目（仅保留 dict）。"""
    spec = spec or {}
    variables = spec.get("variables") or []
    if isinstance(variables, dict):
        variables = [{"name": k, "source_domains": v} for k, v in variables.items()]
    return [v for v in variables if isinstance(v, dict)]


def _sources(variable):
    """取出并清洗 source_domains（字符串按单元素处理），保持原顺序。"""
    raw = variable.get("source_domains")
    if raw is None:
        raw = variable.get("source_domain")
    if raw is None:
        raw = []
    if isinstance(raw, str):
        raw = [raw]
    out = []
    for item in raw:
        text = _norm(item)
        if text and text.upper() not in [seen.upper() for seen in out]:
            out.append(text)
    return out


def _valid_sources(variable):
    return [s.upper() for s in _sources(variable) if is_valid_domain(s)]


def build_lineage(spec):
    """由变量级元数据构建 ADaM <-> SDTM 溯源图。契约见模块 docstring。"""
    spec = spec or {}
    dataset = _norm(spec.get("dataset")) or "UNSPECIFIED"
    entries = _entries(spec)

    nodes = [{"id": dataset, "type": "dataset", "label": dataset}]
    edges = []
    missing_sources = []
    referenced = []
    covered = 0

    for idx, variable in enumerate(entries):
        name = _norm(variable.get("name"))
        role = _norm(variable.get("role")) or "UNSPECIFIED"
        valid = _valid_sources(variable)
        node_id = "%s.%s" % (dataset, name) if name else "%s.#%d" % (dataset, idx)

        nodes.append({
            "id": node_id,
            "type": "variable",
            "label": name,
            "dataset": dataset,
            "role": role,
            "source_domains": valid,
        })
        edges.append({"source": dataset, "target": node_id,
                      "type": "dataset_has_variable"})

        if valid:
            covered += 1
            for domain in valid:
                edges.append({"source": "SDTM:%s" % domain, "target": node_id,
                              "type": "variable_source_domain"})
                if domain not in referenced:
                    referenced.append(domain)
        elif name and name not in missing_sources:
            missing_sources.append(name)

    for domain in sorted(referenced):
        nodes.append({"id": "SDTM:%s" % domain, "type": "sdtm_domain", "label": domain})

    coverage = round(covered / len(entries), 4) if entries else 0.0
    return {
        "nodes": nodes,
        "edges": edges,
        "missing_sources": missing_sources,
        "coverage": coverage,
    }


def lint_lineage(spec):
    """静态检查变量级溯源元数据：孤儿变量 / 非法域名 / 重复变量名。"""
    entries = _entries(spec)
    issues = []

    for variable in entries:
        name = _norm(variable.get("name"))
        label = name or "<unnamed>"
        sources = _sources(variable)
        if not sources:
            issues.append({
                "code": "ORPHAN_VARIABLE",
                "severity": "WARNING",
                "name": name,
                "message": "变量 %s 无 source_domains，无法溯源到 SDTM" % label,
            })
            continue
        for source in sources:
            if not is_valid_domain(source):
                issues.append({
                    "code": "UNKNOWN_DOMAIN",
                    "severity": "ERROR",
                    "name": name,
                    "domain": source.upper(),
                    "message": "变量 %s 的源域 %s 不在 SDTM 域白名单" % (label, source.upper()),
                })

    counts = {}
    for variable in entries:
        name = _norm(variable.get("name"))
        counts[name] = counts.get(name, 0) + 1
    for name, count in counts.items():
        if count > 1:
            issues.append({
                "code": "DUPLICATE_VARIABLE",
                "severity": "ERROR",
                "name": name,
                "count": count,
                "message": "变量 %s 重复出现 %d 次" % (name or "<unnamed>", count),
            })

    return issues


# ---------------------------------------------------------------- 自测（simple / boundary / complex）

def _expect(cond, label):
    if not cond:
        raise AssertionError("expect failed: " + label)


def _node_ids(graph, node_type):
    return [n["id"] for n in graph["nodes"] if n["type"] == node_type]


def _case_simple():
    """单数据集、5 个变量、3 个源域：全量可溯源。"""
    spec = {
        "dataset": "ADAE",
        "variables": [
            {"name": "AGE", "role": "Analysis", "source_domains": ["DM"]},
            {"name": "SEX", "role": "Grouping", "source_domains": ["DM"]},
            {"name": "AEDECOD", "role": "Topic", "source_domains": ["AE"]},
            {"name": "ASTDT", "role": "Timing", "source_domains": ["AE"]},
            {"name": "TRTA", "role": "Grouping", "source_domains": ["EX"]},
        ],
    }
    graph = build_lineage(spec)
    _expect(graph["coverage"] == 1.0, "simple: coverage=1.0，实际 %r" % graph["coverage"])
    _expect(graph["missing_sources"] == [], "simple: 无 missing_sources")
    _expect(lint_lineage(spec) == [], "simple: lint 无问题，实际 %r" % (lint_lineage(spec),))
    _expect(_node_ids(graph, "dataset") == ["ADAE"], "simple: 数据集节点唯一")
    _expect(len(_node_ids(graph, "variable")) == 5, "simple: 5 个变量节点")
    _expect(_node_ids(graph, "sdtm_domain") == ["SDTM:AE", "SDTM:DM", "SDTM:EX"],
            "simple: SDTM 域节点去重且按域名排序")
    _expect(len(graph["nodes"]) == 9, "simple: 节点总数 9，实际 %d" % len(graph["nodes"]))
    _expect(len(graph["edges"]) == 10, "simple: 边数 10（5 归属 + 5 溯源），实际 %d"
            % len(graph["edges"]))
    _expect(sum(1 for e in graph["edges"] if e["type"] == "dataset_has_variable") == 5,
            "simple: 5 条 dataset_has_variable")
    _expect(sum(1 for e in graph["edges"] if e["type"] == "variable_source_domain") == 5,
            "simple: 5 条 variable_source_domain")
    src = [e["source"] for e in graph["edges"] if e["type"] == "variable_source_domain"]
    _expect(src == ["SDTM:DM", "SDTM:DM", "SDTM:AE", "SDTM:AE", "SDTM:EX"],
            "simple: 溯源边按变量顺序生成")
    print("PASS simple")


def _case_boundary():
    """边界：空变量列表、空 source_domains、SUPP 域、小写域名归一化、全非法域名。"""
    empty = {"dataset": "ADSL", "variables": []}
    graph = build_lineage(empty)
    _expect(graph["coverage"] == 0.0, "boundary: 空变量列表 coverage=0.0")
    _expect(len(graph["nodes"]) == 1 and graph["nodes"][0]["type"] == "dataset",
            "boundary: 仅数据集节点")
    _expect(graph["edges"] == [] and graph["missing_sources"] == [], "boundary: 无边无缺失")
    _expect(lint_lineage(empty) == [], "boundary: 空 spec lint 无问题")

    spec = {
        "dataset": "ADSL",
        "variables": [
            {"name": "NO_SRC", "role": "Analysis", "source_domains": []},
            {"name": "OK_SRC", "role": "Analysis", "source_domains": ["SUPPDM"]},
            {"name": "BAD_SRC", "role": "Analysis", "source_domains": ["XYZ"]},
            {"name": "LOWER", "role": "Analysis", "source_domains": ["dm"]},
        ],
    }
    graph = build_lineage(spec)
    _expect(graph["coverage"] == 0.5, "boundary: coverage=0.5，实际 %r" % graph["coverage"])
    _expect(graph["missing_sources"] == ["NO_SRC", "BAD_SRC"],
            "boundary: missing_sources 按变量顺序，实际 %r" % (graph["missing_sources"],))
    _expect(_node_ids(graph, "sdtm_domain") == ["SDTM:DM", "SDTM:SUPPDM"],
            "boundary: 仅有效域入图（XYZ 不入），实际 %r" % (_node_ids(graph, "sdtm_domain"),))
    _expect(len(graph["nodes"]) == 7, "boundary: 节点总数 7，实际 %d" % len(graph["nodes"]))
    _expect(len(graph["edges"]) == 6, "boundary: 边数 6，实际 %d" % len(graph["edges"]))
    lower = [n for n in graph["nodes"] if n.get("label") == "LOWER"][0]
    _expect(lower["source_domains"] == ["DM"], "boundary: 小写域名归一化，实际 %r"
            % (lower["source_domains"],))

    issues = lint_lineage(spec)
    codes = [i["code"] for i in issues]
    _expect(codes == ["ORPHAN_VARIABLE", "UNKNOWN_DOMAIN"],
            "boundary: lint 顺序与类型，实际 %r" % (codes,))
    _expect(issues[0]["severity"] == "WARNING", "boundary: 孤儿变量为 WARNING")
    _expect(issues[1]["domain"] == "XYZ", "boundary: 非法域名回带 domain 字段")
    _expect(issues[1]["severity"] == "ERROR", "boundary: 非法域名为 ERROR")
    _expect(is_valid_domain("SUPP--") and is_valid_domain("SUPPLB")
            and is_valid_domain("ZCUST"), "boundary: SUPP-- / SUPPLB / 自定义域合法")
    print("PASS boundary")


def _case_complex():
    """复合：重复变量、多源域、混合合法/非法域名、自定义域、SUPP 域、域节点去重。"""
    spec = {
        "dataset": "ADSL",
        "variables": [
            {"name": "AGE", "role": "Analysis", "source_domains": ["DM"]},
            {"name": "AGE", "role": "Analysis", "source_domains": ["DM"]},
            {"name": "TRTSDT", "role": "Timing", "source_domains": ["DM", "EX"]},
            {"name": "LBBASE", "role": "Analysis", "source_domains": ["LB", "QQ"]},
            {"name": "ZSCORE", "role": "Analysis", "source_domains": ["ZCUST"]},
            {"name": "SUPPV1", "role": "Analysis", "source_domains": ["SUPPVS"]},
            {"name": "BMI", "role": "Analysis", "source_domains": ["VS", "DM"]},
            {"name": "NOPE", "role": "Analysis", "source_domains": ["QQ", "XYZ"]},
        ],
    }
    graph = build_lineage(spec)
    _expect(graph["coverage"] == 0.875, "complex: coverage=0.875，实际 %r" % graph["coverage"])
    _expect(graph["missing_sources"] == ["NOPE"],
            "complex: 全非法源域的变量入 missing_sources，实际 %r"
            % (graph["missing_sources"],))
    _expect(_node_ids(graph, "sdtm_domain")
            == ["SDTM:DM", "SDTM:EX", "SDTM:LB", "SDTM:SUPPVS", "SDTM:VS", "SDTM:ZCUST"],
            "complex: 域节点去重并排序，实际 %r" % (_node_ids(graph, "sdtm_domain"),))
    _expect(len(graph["nodes"]) == 15, "complex: 节点总数 15，实际 %d" % len(graph["nodes"]))
    _expect(len(graph["edges"]) == 17, "complex: 边数 17（8 归属 + 9 溯源），实际 %d"
            % len(graph["edges"]))
    trtsdt = [e for e in graph["edges"]
              if e["type"] == "variable_source_domain" and e["target"] == "ADSL.TRTSDT"]
    _expect([e["source"] for e in trtsdt] == ["SDTM:DM", "SDTM:EX"],
            "complex: 多源域生成多条溯源边")

    issues = lint_lineage(spec)
    codes = [i["code"] for i in issues]
    _expect(sorted(set(codes)) == ["DUPLICATE_VARIABLE", "UNKNOWN_DOMAIN"],
            "complex: 仅重复变量与非法域名，实际 %r" % (sorted(set(codes)),))
    _expect(codes.count("UNKNOWN_DOMAIN") == 3, "complex: 3 条非法国域名（LBBASE/QQ、NOPE/QQ、NOPE/XYZ），实际 %d"
            % codes.count("UNKNOWN_DOMAIN"))
    dup = [i for i in issues if i["code"] == "DUPLICATE_VARIABLE"]
    _expect(len(dup) == 1 and dup[0]["name"] == "AGE" and dup[0]["count"] == 2,
            "complex: 重复变量按名聚合，实际 %r" % (dup,))
    _expect(codes[-1] == "DUPLICATE_VARIABLE", "complex: 重复变量检查追加在末尾")
    print("PASS complex")


def _run_self_test():
    _case_simple()
    _case_boundary()
    _case_complex()
    print("ALL PASS")
    return 0


# ---------------------------------------------------------------- CLI

def main(argv=None):
    parser = argparse.ArgumentParser(
        description="构建并静态检查 ADaM <-> SDTM 变量级溯源（纯本地）")
    parser.add_argument("--self-test", action="store_true",
                        help="运行内置自测（simple / boundary / complex）")
    parser.add_argument("--spec", help="变量级溯源元数据 JSON 文件")
    parser.add_argument("--out", help="输出溯源 JSON 文件；省略则打印到 stdout")
    parser.add_argument("--indent", type=int, default=2, help="JSON 缩进（默认 2）")
    args = parser.parse_args(argv)

    if args.self_test:
        return _run_self_test()
    if not args.spec:
        parser.error("非自测模式下需提供 --spec")

    with open(args.spec, "r", encoding="utf-8") as fh:
        spec = json.load(fh)
    if not isinstance(spec, dict):
        raise ValueError("%s: 期望形如 {\"dataset\":..., \"variables\":[...]} 的对象" % args.spec)

    result = {"dataset": _norm(spec.get("dataset")) or "UNSPECIFIED"}
    result.update(build_lineage(spec))
    result["lint"] = lint_lineage(spec)

    text = json.dumps(result, ensure_ascii=False, indent=args.indent)
    summary = ("dataset: %s | variables: %d | nodes: %d | edges: %d | coverage: %s | lint: %d"
               % (result["dataset"],
                  len(_entries(spec)),
                  len(result["nodes"]),
                  len(result["edges"]),
                  result["coverage"],
                  len(result["lint"])))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        sys.stderr.write("%s -> %s\n" % (summary, args.out))
    else:
        sys.stdout.write(text + "\n")
        sys.stderr.write(summary + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
