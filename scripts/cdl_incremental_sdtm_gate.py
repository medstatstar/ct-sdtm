#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""临床数据层（CDL）意图/执行分离、SDTM 增量转换与数据库锁状态机核查（IMP-1224-01）。

源自默沙东×AWS 临床数据层架构（AWS Architecture Blog 2026-12-17；PharmaSUG 2026）。
纯 stdlib；`--self-test` 输出 SELFTEST OK。
"""
import argparse
import json
import sys

CORE_LAYERS = (
    "spec_versioned",
    "capability_registry",
    "intent_execution_separated",
    "incremental_daily_sdtm",
    "end_to_end_traceability",
)
LOCK_STEPS = (
    "dataset_generation",
    "masking_policy_registration",
    "unblinding_check",
    "data_manager_release",
)
CODING_TIERS = ("exact_match", "synonym_match", "similarity_search", "human_review_fallback")


def check(config):
    issues = []
    layers = config.get("layers") or {}
    for key in CORE_LAYERS:
        if layers.get(key) is not True:
            issues.append("layer_missing:%s" % key)

    lock = config.get("database_lock") or {}
    for step in LOCK_STEPS:
        if lock.get(step) is not True:
            issues.append("lock_step_missing:%s" % step)
    if lock.get("shared_audit_trail") is not True:
        issues.append("lock_missing:shared_audit_trail")
    if lock.get("human_review_task_token") is not True:
        issues.append("lock_missing:human_review_task_token")

    coding = config.get("medical_coding") or {}
    for tier in CODING_TIERS:
        if coding.get(tier) is not True:
            issues.append("coding_tier_missing:%s" % tier)
    if coding.get("auto_code_rate") is not None and coding["auto_code_rate"] > 1:
        issues.append("auto_code_rate_out_of_range")

    sdtm = config.get("sdtm_engine") or {}
    for k in ("source_change_trigger", "domain_reconciliation", "spec_program_alignment"):
        if sdtm.get(k) is not True:
            issues.append("sdtm_engine_missing:%s" % k)
    return (not issues), {"issues": issues}


def selftest():
    good = {
        "layers": {k: True for k in CORE_LAYERS},
        "database_lock": {k: True for k in LOCK_STEPS} | {
            "shared_audit_trail": True,
            "human_review_task_token": True,
        },
        "medical_coding": {k: True for k in CODING_TIERS} | {"auto_code_rate": 0.70},
        "sdtm_engine": {
            "source_change_trigger": True,
            "domain_reconciliation": True,
            "spec_program_alignment": True,
        },
    }
    ok, info = check(good)
    assert ok, info
    bad = json.loads(json.dumps(good))
    bad["layers"]["intent_execution_separated"] = False
    bad["database_lock"]["unblinding_check"] = False
    bad["database_lock"]["shared_audit_trail"] = False
    bad["medical_coding"]["human_review_fallback"] = False
    bad["sdtm_engine"]["domain_reconciliation"] = False
    ok2, info2 = check(bad)
    assert not ok2, info2
    assert "layer_missing:intent_execution_separated" in info2["issues"]
    assert "lock_step_missing:unblinding_check" in info2["issues"]
    assert "lock_missing:shared_audit_trail" in info2["issues"]
    assert "coding_tier_missing:human_review_fallback" in info2["issues"]
    assert "sdtm_engine_missing:domain_reconciliation" in info2["issues"]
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
