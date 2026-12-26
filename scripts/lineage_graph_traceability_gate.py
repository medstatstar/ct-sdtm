#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端到端血缘图（SAP 要求 -> ADaM -> SDTM -> raw）与人工审批门核查（IMP-1225-01）。

源自 SAS Institute PharmaSUG 2026 DS-196《Friction to Flow》：
  - 每条 TLF 结局须经 ADaM -> SDTM -> raw 字段回溯到 SAP 需求条目，缺失任一层即未闭合；
  - 映射建议逐变量附置信度（High/Medium/Low）与状态，人工审批规格与 diff 后才可晋升生产；
  - 低置信度未审项不得进入生产，血缘边表中不得有孤立节点或环。

纯 stdlib；`--self-test` 输出 SELFTEST OK。
"""
import argparse
import json
import sys

LAYERS = ("tlf", "req", "adam", "sdtm", "raw")
CONFIDENCE = ("High", "Medium", "Low")
STATUS = ("approved", "pending_review")


def _has_cycle(edges):
    """Return True if directed edge list has a cycle."""
    graph = {}
    for e in edges:
        if not isinstance(e, (list, tuple)) or len(e) != 2:
            continue
        graph.setdefault(e[0], []).append(e[1])
    state = {}

    def dfs(n):
        state[n] = 1
        for m in graph.get(n, []):
            if state.get(m, 0) == 1:
                return True
            if state.get(m, 0) == 0 and dfs(m):
                return True
        state[n] = 2
        return False

    for n in list(graph):
        if state.get(n, 0) == 0 and dfs(n):
            return True
    return False


def check(config):
    issues = []
    lineage = config.get("lineage") or []
    if not lineage:
        issues.append("lineage_empty")

    promote = config.get("promote_to_production") is True
    reviewer = (config.get("reviewer") or "").strip()

    for i, item in enumerate(lineage):
        tag = item.get("tlf") or ("#%d" % i)
        for layer in LAYERS:
            val = item.get(layer)
            if isinstance(val, list):
                filled = any(str(x).strip() for x in val)
            else:
                filled = bool(str(val or "").strip())
            if not filled:
                issues.append("lineage_incomplete:%s:%s" % (tag, layer))
        conf = item.get("confidence")
        if conf not in CONFIDENCE:
            issues.append("confidence_missing:%s" % tag)
        status = item.get("status")
        if status not in STATUS:
            issues.append("status_invalid:%s" % tag)
        if promote:
            if status != "approved":
                issues.append("unapproved_promoted:%s" % tag)
            if conf == "Low":
                issues.append("low_confidence_promoted:%s" % tag)

    edges = config.get("edges") or []
    if edges:
        nodes = set()
        for e in edges:
            if not isinstance(e, (list, tuple)) or len(e) != 2:
                issues.append("edge_malformed")
                continue
            nodes.add(e[0])
            nodes.add(e[1])
        # 每个血缘条目的 adam/sdtm 节点必须出现在边表中（无孤立节点）
        for item in lineage:
            for layer in ("adam", "sdtm"):
                v = item.get(layer)
                vals = v if isinstance(v, list) else [v]
                for x in vals:
                    if str(x or "").strip() and str(x) not in nodes:
                        issues.append("isolated_node:%s" % x)
        if _has_cycle(edges):
            issues.append("lineage_cycle")

    if promote and not reviewer:
        issues.append("reviewer_missing")
    return (not issues), {"issues": issues}


def selftest():
    good = {
        "lineage": [
            {"tlf": "T-14.1", "req": "REQ-01", "adam": "ADSL.AGE",
             "sdtm": "DM.AGE", "raw": "DEMO.AGE", "confidence": "High", "status": "approved"},
            {"tlf": "T-14.2", "req": "REQ-02", "adam": "ADAE.AEDECOD",
             "sdtm": "AE.AEDECOD", "raw": "AE_FORM.TERM", "confidence": "Medium", "status": "approved"},
        ],
        "edges": [
            ["SAP:REQ-01", "ADSL.AGE"], ["ADSL.AGE", "DM.AGE"], ["DM.AGE", "raw:DEMO.AGE"],
            ["SAP:REQ-02", "ADAE.AEDECOD"], ["ADAE.AEDECOD", "AE.AEDECOD"], ["AE.AEDECOD", "raw:AE_FORM.TERM"],
        ],
        "promote_to_production": True,
        "reviewer": "biostat-lead",
    }
    ok, info = check(good)
    assert ok, info

    bad = json.loads(json.dumps(good))
    bad["lineage"][0]["sdtm"] = ""
    bad["lineage"][1]["confidence"] = "Low"
    bad["lineage"][1]["status"] = "pending_review"
    bad["edges"].append(["ADSL.AGE", "ADSL.AGE"])
    ok2, info2 = check(bad)
    assert not ok2, info2
    assert "lineage_incomplete:T-14.1:sdtm" in info2["issues"]
    assert "unapproved_promoted:T-14.2" in info2["issues"]
    assert "low_confidence_promoted:T-14.2" in info2["issues"]
    assert "lineage_cycle" in info2["issues"]

    bad2 = json.loads(json.dumps(good))
    bad2["edges"] = [e for e in bad2["edges"] if "ADAE.AEDECOD" not in e]
    bad2["reviewer"] = ""
    ok3, info3 = check(bad2)
    assert not ok3
    assert "isolated_node:ADAE.AEDECOD" in info3["issues"]
    assert "reviewer_missing" in info3["issues"]

    not_promoted = json.loads(json.dumps(bad))
    not_promoted["promote_to_production"] = False
    ok4, info4 = check(not_promoted)
    assert not ok4
    assert "unapproved_promoted:T-14.2" not in info4["issues"]
    print("SELFTEST OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="JSON config path")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        selftest()
        return
    if not a.input:
        ap.error("--input or --self-test required")
    ok, info = check(json.load(open(a.input, encoding="utf-8")))
    print(json.dumps({"ok": ok, **info}, ensure_ascii=False, indent=2))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
