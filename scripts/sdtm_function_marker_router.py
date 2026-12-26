#!/usr/bin/env python3
"""SDTM 编程确定性优先分流（Function Marker）静态核查（IMP-1221-03）。

依据 PharmaSUG China 2026 AA203（康方生物）：USUBJID/SEQ/DY 等跨 Domain
标准逻辑用已验证 Function Marker，仅 study-specific 语义逻辑交 LLM；
生成前建立 Code Plan + Domain Dependency Graph，执行后 Log Checker 自动纠错。
"""
from __future__ import annotations

import argparse
import json
from typing import Any, Dict, List, Set

STANDARD_MARKERS = {
    "@assign_usubjid", "@assign_seq", "@assign_studyid", "@assign_dy",
    "@derive_duration", "@assign_datetime", "@map_codelist",
}
REQUIRED_PLAN = ("code_plan", "domain_dependency", "boilerplate_merge", "executed", "log_checked")


def classify(marker: str) -> str:
    """返回 deterministic / llm / unknown。"""
    if marker in STANDARD_MARKERS:
        return "deterministic"
    if marker.startswith("@") or marker.startswith("llm:"):
        return "llm"
    return "unknown"


def check_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    present = set(plan.get("stages", []))
    missing = [s for s in REQUIRED_PLAN if s not in present]
    rules: List[Dict[str, Any]] = plan.get("rules", []) or []
    misrouted = []
    for r in rules:
        if not isinstance(r, dict):
            continue
        m = str(r.get("marker", ""))
        kind = classify(m)
        declared = r.get("route")
        if declared != kind:
            misrouted.append({"marker": m, "declared": declared, "expected": kind})
    deps = plan.get("domain_dependency_edges", []) or []
    cycles = _has_cycle(deps)
    log_ok = bool(plan.get("log_checked")) and not plan.get("unresolved_log_errors")
    ok = not missing and not misrouted and not cycles and log_ok
    return {
        "ok": ok,
        "missing_stages": missing,
        "misrouted": misrouted,
        "dependency_cycle": cycles,
        "log_check_passed": log_ok,
        "deterministic_count": sum(1 for r in rules if isinstance(r, dict) and classify(str(r.get("marker", ""))) == "deterministic"),
        "llm_count": sum(1 for r in rules if isinstance(r, dict) and classify(str(r.get("marker", ""))) == "llm"),
    }


def _has_cycle(edges: List[Any]) -> bool:
    graph: Dict[str, Set[str]] = {}
    for e in edges:
        if not isinstance(e, (list, tuple)) or len(e) != 2:
            continue
        a, b = str(e[0]), str(e[1])
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set())
    visiting: Set[str] = set()
    visited: Set[str] = set()

    def dfs(n: str) -> bool:
        if n in visiting:
            return True
        if n in visited:
            return False
        visiting.add(n)
        for m in graph.get(n, ()):
            if dfs(m):
                return True
        visiting.discard(n)
        visited.add(n)
        return False

    return any(dfs(n) for n in graph)


def self_test() -> None:
    assert classify("@assign_usubjid") == "deterministic"
    assert classify("@custom_rule") == "llm"
    assert classify("plain_text") == "unknown"
    good = {
        "stages": list(REQUIRED_PLAN),
        "rules": [{"marker": "@assign_usubjid", "route": "deterministic"}, {"marker": "llm:derive_rule", "route": "llm"}],
        "domain_dependency_edges": [["DM", "SV"], ["SV", "VS"]],
        "log_checked": True,
        "unresolved_log_errors": False,
    }
    r = check_plan(good)
    assert r["ok"] is True and r["deterministic_count"] == 1 and r["llm_count"] == 1, r
    bad = dict(good)
    bad["rules"] = [{"marker": "@assign_usubjid", "route": "llm"}]
    bad["domain_dependency_edges"] = [["DM", "SV"], ["SV", "DM"]]
    bad["unresolved_log_errors"] = True
    r2 = check_plan(bad)
    assert r2["ok"] is False and r2["misrouted"] and r2["dependency_cycle"], r2
    print("SELFTEST OK")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--input", help="JSON 文件：计划记录或数组")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.input:
        ap.error("需要 --input 或 --self-test")
    with open(args.input, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):
        out = [check_plan(d) for d in data]
    else:
        out = check_plan(data)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
