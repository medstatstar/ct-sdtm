#!/usr/bin/env python3
"""SDTM 规格阶段合成数据 + CORE 验证闭环静态核查（IMP-1221-01）。

依据 PharmaSUG 2026 SS-261：在规格阶段按映射生成含边界情形的合成 SDTM，
运行 CDISC CORE 校验，按违规根因去重分组并定向修订；级联失败断路器隔离转人工。
本模块只做规则/证据静态核查与判定，不连接外部 CORE 服务。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List, Tuple

REQUIRED_STAGES = (
    "metadata_extract",
    "mapping_generate",
    "synthetic_generate",
    "core_validate",
    "root_cause_triage",
    "targeted_revise",
)
BOUNDARY_CASES = ("missing", "out_of_range", "date_boundary", "unit_mismatch", "codelist_unknown")
BREAKER_MIN = 2


def check_closure(record: Dict[str, Any]) -> Dict[str, Any]:
    """核查一条规格验证记录是否构成完整闭环，返回判定与缺口。"""
    stages = set(record.get("stages", []))
    missing = [s for s in REQUIRED_STAGES if s not in stages]
    synth = record.get("synthetic", {}) or {}
    cases = set(synth.get("boundary_cases", []))
    case_gap = [c for c in BOUNDARY_CASES if c not in cases]
    core = record.get("core", {}) or {}
    core_ok = bool(core.get("executed")) and "violations" in core
    violations = core.get("violations", []) or []
    roots = [v.get("root_cause") for v in violations if isinstance(v, dict)]
    dedup = len(roots) == len(set(roots))
    revised = bool(record.get("targeted_revised"))
    breaker = int(record.get("consecutive_failures", 0))
    breaker_trip = breaker >= BREAKER_MIN and record.get("escalated_to_human") is True
    scope_declared = "define_xml_not_covered" in record
    ok = not missing and not case_gap and core_ok and dedup and revised and breaker_trip and scope_declared
    return {
        "ok": ok,
        "missing_stages": missing,
        "missing_boundary_cases": case_gap,
        "core_executed": core_ok,
        "root_causes_deduplicated": dedup,
        "root_cause_counts": dict(Counter(roots)),
        "targeted_revised": revised,
        "breaker_tripped": breaker_trip,
        "define_xml_scope_declared": scope_declared,
    }


def summarize(records: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    results = [check_closure(r) for r in records]
    return {
        "n": len(results),
        "closed": sum(1 for r in results if r["ok"]),
        "open": sum(1 for r in results if not r["ok"]),
        "details": results,
    }


def group_by_root(violations: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = defaultdict(list)
    for v in violations:
        if isinstance(v, dict):
            out[str(v.get("root_cause", "unknown"))].append(str(v.get("id", "")))
    return dict(out)


def self_test() -> None:
    good = {
        "stages": list(REQUIRED_STAGES),
        "synthetic": {"boundary_cases": list(BOUNDARY_CASES)},
        "core": {"executed": True, "violations": [{"id": "V1", "root_cause": "mapping"}, {"id": "V2", "root_cause": "ct"}]},
        "targeted_revised": True,
        "consecutive_failures": 2,
        "escalated_to_human": True,
        "define_xml_not_covered": True,
    }
    r = check_closure(good)
    assert r["ok"] is True, r
    bad = dict(good)
    bad["stages"] = ["metadata_extract", "mapping_generate"]
    bad["synthetic"] = {"boundary_cases": ["missing"]}
    bad["consecutive_failures"] = 0
    bad["escalated_to_human"] = False
    r2 = check_closure(bad)
    assert r2["ok"] is False and r2["missing_stages"] and r2["missing_boundary_cases"], r2
    s = summarize([good, bad])
    assert s["n"] == 2 and s["closed"] == 1 and s["open"] == 1, s
    g = group_by_root(good["core"]["violations"])
    assert set(g) == {"mapping", "ct"} and len(g["mapping"]) == 1, g
    print("SELFTEST OK")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--input", help="JSON 文件：记录数组")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.input:
        ap.error("需要 --input 或 --self-test")
    with open(args.input, encoding="utf-8") as fh:
        records = json.load(fh)
    if isinstance(records, dict):
        records = records.get("records", [])
    print(json.dumps(summarize(records), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
