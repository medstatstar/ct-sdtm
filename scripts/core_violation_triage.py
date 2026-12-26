#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""core_violation_triage.py —— SDTM 映射闭环验证的 CORE 违规分流器。

来源：PharmaSUG 2026 SS-261（TUM）closed-loop framework（IMP-1216-01）。
把 CDISC CORE 的原始违规清单变成可回馈给映射生成器的最小修订提示：
  1. 级联去重：同一根因（如 LBTESTCD 一个错）引发的多条推导违规合并为一组，
     避免把成串的衍生违规逐条塞进提示上下文（根因分流层）。
  2. 预期不符合分流：部分规则对特定研究设计本就会触发，应归入 cSDRG 文档而非改映射。
  3. 熔断隔离：连续 max_attempts 轮修正都失败的违规隔离转人工，防止死循环。
  4. 出口判定：converged / document_expected / needs_human / max_iterations。

纯标准库，可独立调用；`--self-test` 覆盖四条关键判据。
"""
import argparse
import json
import sys

# 常见 findings 域变量 → 根因变量归属（级联常由 TESTCD 一处错误向 TEST/单位/结果扩散）
_ROOT_HINTS = (
    ("TESTCD", "TESTCD"),
    ("LBTEST", "TESTCD"),
    ("LBORRESU", "TESTCD"),
    ("LBSTRESC", "TESTCD"),
    ("VSTEST", "TESTCD"),
    ("VSORRESU", "TESTCD"),
    ("EGTEST", "TESTCD"),
    ("TEST", "TESTCD"),
    ("DECOD", "DECOD"),
    ("EPOCH", "EPOCH"),
    ("DY", "DY"),
)


def infer_root(variable):
    """粗粒度归并：把同一域的测试码/单位/标签类变量归到同一根因族。"""
    v = str(variable or "").upper().lstrip("-").replace("--", "")
    for token, root in _ROOT_HINTS:
        if token in v:
            return root
    return v or "UNKNOWN"


def triage(violations, max_attempts=3):
    """按根因分组、去重级联、分流预期不符合、熔断隔离。

    violations: iterable of dict:
      {"rule_id": "CG...", "domain": "LB", "variable": "LBTESTCD",
       "attempt": 0, "expected": False, "message": "..."}
    返回 dict：
      {"groups": [...], "feedback": [...], "quarantined": [...],
       "expected_for_csdrg": [...], "next_attempts": {...}}
    """
    groups, expected_out, quarantined = {}, [], []
    for v in violations or []:
        dom = str(v.get("domain") or "").upper() or "??"
        var = str(v.get("variable") or "")
        root = v.get("root_cause") or (dom + ":" + infer_root(var))
        rec = {
            "rule_id": v.get("rule_id") or "",
            "domain": dom,
            "variable": var,
            "message": str(v.get("message") or "")[:240],
        }
        if v.get("expected"):
            expected_out.append(rec)
            continue
        g = groups.setdefault(root, {
            "root": root, "domain": dom, "variables": [], "rule_ids": [],
            "attempt": 0, "members": [],
        })
        if rec["variable"] and rec["variable"] not in g["variables"]:
            g["variables"].append(rec["variable"])
        if rec["rule_id"] and rec["rule_id"] not in g["rule_ids"]:
            g["rule_ids"].append(rec["rule_id"])
        g["attempt"] = max(g["attempt"], int(v.get("attempt") or 0))
        g["members"].append(rec)

    feedback, next_attempts = [], {}
    for root in sorted(groups):
        g = groups[root]
        if g["attempt"] >= max_attempts:
            quarantined.append({
                "root": root, "domain": g["domain"],
                "variables": g["variables"],
                "attempts": g["attempt"],
                "action": "quarantine_for_human_review",
            })
            continue
        next_attempts[root] = g["attempt"] + 1
        feedback.append({
            "root": root, "domain": g["domain"],
            "variables": g["variables"],
            "rule_ids": g["rule_ids"],
            "merged_violations": len(g["members"]),
            "instruction": "explain root cause then minimal mapping change",
        })
    # 只保留有内容的分组，便于回传
    out_groups = [groups[k] for k in sorted(groups)]
    return {
        "groups": out_groups,
        "feedback": feedback,
        "quarantined": quarantined,
        "expected_for_csdrg": expected_out,
        "next_attempts": next_attempts,
    }


def exit_decision(result, iteration, max_iterations):
    """三条出口条件（SS-261）：全通过 / 达上限 / 仅剩预期不符合。"""
    if not result.get("feedback") and not result.get("quarantined"):
        if result.get("expected_for_csdrg"):
            return "document_expected"
        return "converged"
    if result.get("quarantined") and not result.get("feedback"):
        return "needs_human"
    if iteration >= max_iterations:
        return "max_iterations"
    return "continue"


def _selftest():
    # 1) 级联去重：一个 LBTESTCD 错误扩散出 4 条 → 合并为 1 组
    vs = [
        {"rule_id": "C1", "domain": "LB", "variable": "LBTESTCD"},
        {"rule_id": "C2", "domain": "LB", "variable": "LBTEST"},
        {"rule_id": "C3", "domain": "LB", "variable": "LBORRESU"},
        {"rule_id": "C4", "domain": "LB", "variable": "LBSTRESC"},
    ]
    r = triage(vs)
    assert len(r["groups"]) == 1, r
    assert r["feedback"][0]["merged_violations"] == 4
    assert r["feedback"][0]["variables"] == ["LBTESTCD", "LBTEST", "LBORRESU", "LBSTRESC"]
    # 2) 预期不符合 → cSDRG，不进入修订回馈
    r2 = triage([{"rule_id": "E1", "domain": "DM", "variable": "AGE", "expected": True}])
    assert r2["feedback"] == [] and len(r2["expected_for_csdrg"]) == 1
    assert exit_decision(r2, 1, 5) == "document_expected"
    # 3) 熔断：达到 max_attempts 的组被隔离，不再回馈
    r3 = triage([{"rule_id": "X", "domain": "AE", "variable": "AEDECOD", "attempt": 3}], max_attempts=3)
    assert r3["feedback"] == [] and len(r3["quarantined"]) == 1
    assert exit_decision(r3, 1, 5) == "needs_human"
    # 4) 出口：全通过 → converged；有回馈未到上限 → continue；到上限 → max_iterations
    assert exit_decision(triage([]), 1, 5) == "converged"
    assert exit_decision(r, 1, 5) == "continue"
    assert exit_decision(r, 5, 5) == "max_iterations"
    assert r["next_attempts"]["LB:TESTCD"] == 1
    print("SELFTEST OK")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CDISC CORE violation triage (root-cause grouping + circuit breaker)")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--input", help="JSON file of violations")
    ap.add_argument("--max-attempts", type=int, default=3)
    args = ap.parse_args(argv)
    if args.self_test:
        _selftest()
        return 0
    if not args.input:
        ap.print_help()
        return 2
    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)
    res = triage(data, max_attempts=args.max_attempts)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
