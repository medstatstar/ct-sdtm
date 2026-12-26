#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
t6_rules_designer.py -- 组织自定义校验规则「设计器」：定义 / 测试 / 发布（纯本地·零依赖·不出域）

用途
────
为 ct-sdtm 主题（theme T6, item [ct-sdtm/G]「引入 Rules Designer：可自建、测试并发布
组织自定义校验规则」）提供 **确定性、纯本地** 的规则设计器骨架：
  · 用一份 JSON 规则清单声明组织自定义校验规则（required / type / regex / allowed /
    range / cross_field 等类型）；
  · 对一份数据集（list[dict] 记录）运行这些规则，产出 findings；
  · 将规则「发布」为本地 JSON 文件（即持久化规则集，供流水线复用）。
本脚本不连接任何规则引擎服务、不联网，是 Rules Designer 的**确定性内核占位实现**。

参考来源（记录日期 2026-11-03）
────────────────────────────
对标发现 [ct-sdtm/G]：Rules Designer —— 自建、测试、发布组织自定义校验规则。

⚠️ 范围声明 / 反幻觉
────────────────────
1. 本脚本是**规则引擎内核**，规则语义（required/type/regex/allowed/range/cross_field）
   由本文件确定性实现；但「组织自定义规则的具体内容」由用户输入，本脚本不内置任何
   外部 CDISC 规则集（如需官方规则，须以 CDISC CORE / 组织 QRP 原文为准，verified:False）。
2. 「发布（publish）」在此仅指**把规则清单写入本地 JSON 文件**，不做任何 SkillHub /
   ClawHub / 网络发布（发布到外部平台超出离线范围，且不在此实现）。

输入输出契约
────────────
run_rules(rules: list[dict], dataset: list[dict]) -> dict
  rules：规则对象列表，每条含
    {"id":str, "type":str, "variable":str, "severity":str(默认 ERROR),
     "params":{...}, "message":str(可选)}
  支持 type：
    required    —— 变量必须存在且非空；params 无。
    type       —— params.types: 允许类型集合（str/int/float/bool）；期望列全部满足。
    regex      —— params.pattern: 变量取值匹配正则（字符串）。
    allowed    —— params.values: 受控术语允许集（大小写不敏感）。
    range      —— params.min/max: 数值范围（含端点）。
    cross_field—— params.expr-free: 仅支持简单算子，见 _check_cross_field（确定性）。
  dataset：记录列表（list[dict]）。
  返回 {"rules_run", "findings":[...], "by_severity":{...}, "passed"}。

design_template() -> list[dict]：返回一份可编辑的示例规则模板。
publish_rules(rules, out_path)：把规则清单写入本地 JSON 文件。

确定性：相同 rules + 相同 dataset → 完全相同输出。

示例
────
  python t6_rules_designer.py --self-test
  python t6_rules_designer.py --design > my_rules.json
  python t6_rules_designer.py --rules my_rules.json --data dm.json --out findings.json

退出码：0=完成；--self-test 通过打印 ALL PASS。非 0 仅用于运行错误。
纯 Python 标准库，零第三方依赖、零网络调用、零外部数据源。
"""
import argparse
import json
import os
import re
import sys

__all__ = ["run_rules", "design_template", "publish_rules", "main"]

RULE_VERSION = "1.0.0"


def _is_blank(v):
    return v is None or (isinstance(v, str) and not v.strip())


def _check_required(rule, rec, ctx):
    var = rule["variable"]
    if var not in ctx["vars"]:
        return [("变量 %s 不存在" % var, )]
    if _is_blank(rec.get(var)):
        return [("%s 取值为空" % var, )]
    return []


def _check_type(rule, rec, ctx):
    var = rule["variable"]
    if var not in ctx["vars"] or _is_blank(rec.get(var)):
        return []
    allowed = {t.lower() for t in (rule.get("params") or {}).get("types", [])}
    v = rec.get(var)
    actual = type(v).__name__.lower()
    # 数值归一：int/float 视为 num
    if isinstance(v, bool):
        actual = "bool"
    elif isinstance(v, (int, float)):
        actual = "num"
    ok = actual in allowed or ("num" in allowed and actual == "num") \
        or ("int" in allowed and isinstance(v, int) and not isinstance(v, bool)) \
        or ("float" in allowed and isinstance(v, float))
    if not ok:
        return [("%s 类型 %s 不在允许集 %s" % (var, actual, sorted(allowed)), )]
    return []


def _check_regex(rule, rec, ctx):
    var = rule["variable"]
    if var not in ctx["vars"] or _is_blank(rec.get(var)):
        return []
    pat = (rule.get("params") or {}).get("pattern")
    if not pat:
        return []
    if not re.search(pat, str(rec.get(var))):
        return [("%s=%r 不匹配正则 %s" % (var, rec.get(var), pat), )]
    return []


def _check_allowed(rule, rec, ctx):
    var = rule["variable"]
    if var not in ctx["vars"] or _is_blank(rec.get(var)):
        return []
    allowed = {str(x).upper() for x in (rule.get("params") or {}).get("values", [])}
    if str(rec.get(var)).strip().upper() not in allowed:
        return [("%s=%r 不在受控术语允许集 %s"
                 % (var, rec.get(var), sorted(allowed)), )]
    return []


def _check_range(rule, rec, ctx):
    var = rule["variable"]
    if var not in ctx["vars"] or _is_blank(rec.get(var)):
        return []
    try:
        num = float(rec.get(var))
    except (TypeError, ValueError):
        return [("%s=%r 非数值，无法做范围检查" % (var, rec.get(var)), )]
    p = rule.get("params") or {}
    lo = p.get("min")
    hi = p.get("max")
    if lo is not None and num < lo:
        return [("%s=%s 低于下限 %s" % (var, num, lo), )]
    if hi is not None and num > hi:
        return [("%s=%s 高于上限 %s" % (var, num, hi), )]
    return []


def _check_cross_field(rule, rec, ctx):
    """仅支持确定性、无环的简单算子：op ∈ {eq,ne,gt,ge,lt,le}，比较两变量。"""
    p = rule.get("params") or {}
    a, b, op = p.get("left"), p.get("right"), p.get("op")
    if not (a and b and op):
        return [("cross_field 规则缺少 left/right/op 参数", )]
    if a not in ctx["vars"] or b not in ctx["vars"]:
        return [("cross_field 引用未定义变量 %s/%s" % (a, b), )]
    va, vb = rec.get(a), rec.get(b)
    if _is_blank(va) or _is_blank(vb):
        return []
    # 尝试数值比较，否则字符串比较
    try:
        va2, vb2 = float(va), float(vb)
    except (TypeError, ValueError):
        va2, vb2 = str(va), str(vb)
    ok = {"eq": va2 == vb2, "ne": va2 != vb2, "gt": va2 > vb2,
          "ge": va2 >= vb2, "lt": va2 < vb2, "le": va2 <= vb2}.get(op, False)
    if not ok:
        return [("cross_field %s %s %s 不成立（%r %s %r）" % (a, op, b, va, op, vb), )]
    return []


_DISPATCH = {
    "required": _check_required,
    "type": _check_type,
    "regex": _check_regex,
    "allowed": _check_allowed,
    "range": _check_range,
    "cross_field": _check_cross_field,
}


def run_rules(rules, dataset):
    """对数据集运行自定义规则集，产出 findings。契约见模块 docstring。"""
    if not isinstance(dataset, list):
        dataset = []
    records = [r for r in dataset if isinstance(r, dict)]
    ctx = {
        "vars": set(),
        "count": len(records),
    }
    if records:
        for r in records:
            ctx["vars"].update(r.keys())

    findings = []
    for rule in rules or []:
        if not isinstance(rule, dict):
            continue
        rid = rule.get("id", "RULE?")
        rtype = (rule.get("type") or "").lower()
        sev = (rule.get("severity") or "ERROR").upper()
        fn = _DISPATCH.get(rtype)
        if fn is None:
            findings.append({"rule_id": rid, "type": rtype, "severity": "ERROR",
                             "variable": rule.get("variable"),
                             "message": "未知规则类型 %r" % rtype})
            continue
        for rec in records:
            for (msg,) in fn(rule, rec, ctx):
                findings.append({
                    "rule_id": rid, "type": rtype, "severity": sev,
                    "variable": rule.get("variable"),
                    "message": rule.get("message") or msg,
                })

    by_sev = {}
    for f in findings:
        by_sev[f["severity"]] = by_sev.get(f["severity"], 0) + 1
    return {
        "rules_run": sum(1 for r in (rules or []) if isinstance(r, dict)),
        "record_count": len(records),
        "findings": findings,
        "by_severity": by_sev,
        "passed": by_sev.get("ERROR", 0) == 0,
        "rule_version": RULE_VERSION,
    }


def design_template():
    """返回一份可编辑的组织自定义规则模板（示例）。"""
    return [
        {"id": "ORG-001", "type": "required", "variable": "USUBJID",
         "severity": "ERROR", "message": "USUBJID 必填"},
        {"id": "ORG-002", "type": "allowed", "variable": "SEX",
         "severity": "ERROR", "params": {"values": ["M", "F", "U"]},
         "message": "SEX 取值须在受控术语内"},
        {"id": "ORG-003", "type": "range", "variable": "AGE",
         "severity": "WARNING", "params": {"min": 0, "max": 120},
         "message": "AGE 应在 0-120 之间"},
        {"id": "ORG-004", "type": "regex", "variable": "USUBJID",
         "severity": "ERROR", "params": {"pattern": r"^[A-Z0-9\-]+$"},
         "message": "USUBJID 仅含大写字母/数字/连字符"},
        {"id": "ORG-005", "type": "cross_field", "variable": "AEENDTC",
         "severity": "WARNING",
         "params": {"left": "AEENDTC", "right": "AESTDTC", "op": "ge"},
         "message": "AE 结束日期不应早于开始日期"},
    ]


def publish_rules(rules, out_path):
    """把规则清单写入本地 JSON 文件（即「发布」为可复用规则集）。"""
    parent = os.path.dirname(os.path.abspath(out_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"rule_version": RULE_VERSION, "rules": rules},
                  f, ensure_ascii=False, indent=2)
    return out_path


# ══════════════════════════════════════════════════════════════════════════════
# 自检（simple / boundary / complex）
# ══════════════════════════════════════════════════════════════════════════════
def _assert(cond, label):
    if not cond:
        raise AssertionError("assert failed: " + label)


def _case_simple():
    """合规数据集：全部规则通过，0 findings。"""
    rules = design_template()
    data = [
        {"USUBJID": "01-001", "SEX": "M", "AGE": 45, "AESTDTC": "2026-01-01", "AEENDTC": "2026-01-05"},
        {"USUBJID": "01-002", "SEX": "F", "AGE": 52, "AESTDTC": "2026-02-01", "AEENDTC": "2026-02-03"},
    ]
    r = run_rules(rules, data)
    _assert(r["record_count"] == 2, "simple: 记录数")
    _assert(r["findings"] == [], "simple: 合规数据集应 0 findings，得 %s" % r["findings"])
    _assert(r["passed"] is True, "simple: 应 passed")
    print("PASS simple")


def _case_boundary():
    """边界：空规则 / 空数据集 → 无 findings；未知规则类型 → 自身报错。"""
    r = run_rules([], [{"USUBJID": "X"}])
    _assert(r["findings"] == [] and r["rules_run"] == 0, "boundary: 空规则")
    r2 = run_rules(design_template(), [])
    _assert(r2["record_count"] == 0 and r2["findings"] == [], "boundary: 空数据集")
    r3 = run_rules([{"id": "X", "type": "nonsense", "variable": "A"}], [{"A": 1}])
    _assert(any(f["message"].startswith("未知规则类型") for f in r3["findings"]),
            "boundary: 未知规则类型应报错")
    print("PASS boundary")


def _case_complex():
    """复合：多类违规 → 核对各类型命中与计数。"""
    rules = design_template()
    data = [
        {"USUBJID": "01-001", "SEX": "X", "AGE": 200, "AESTDTC": "2026-01-10", "AEENDTC": "2026-01-05"},
        {"USUBJID": "bad id", "SEX": "M", "AGE": 30, "AESTDTC": "2026-01-01", "AEENDTC": "2026-01-02"},
        {"SEX": "F", "AGE": 40, "AESTDTC": "2026-01-01", "AEENDTC": "2026-01-02"},  # 缺 USUBJID
    ]
    r = run_rules(rules, data)
    types = {f["type"] for f in r["findings"]}
    for expect in ("required", "allowed", "range", "regex", "cross_field"):
        _assert(expect in types, "complex: 应命中 %s，实际 %s" % (expect, types))
    _assert(r["passed"] is False, "complex: 含 ERROR 应不 passed")
    # 缺 USUBJID 应命中 required（第 3 条记录）
    req = [f for f in r["findings"] if f["type"] == "required"]
    _assert(len(req) == 1, "complex: required 仅 1 处命中，得 %d" % len(req))
    # 发布往返
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "rules.json")
        publish_rules(rules, p)
        with open(p, encoding="utf-8") as f:
            back = json.load(f)
        _assert(back["rules"] == rules, "complex: 发布往返不一致")
    print("PASS complex")


def _self_test():
    _case_simple()
    _case_boundary()
    _case_complex()
    print("ALL PASS")
    return 0


# ══════════════════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════════════════
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="组织自定义校验规则设计器（定义/测试/发布，纯本地）")
    ap.add_argument("--self-test", action="store_true", help="运行内置自检")
    ap.add_argument("--design", action="store_true",
                    help="打印一份可编辑的规则模板 JSON 到 stdout")
    ap.add_argument("--rules", help="规则 JSON 文件（含 rules 数组或规则数组）")
    ap.add_argument("--data", help="数据集 JSON 文件（list[dict]）")
    ap.add_argument("--out", help="运行结果 / 发布文件输出路径")
    ap.add_argument("--publish", action="store_true",
                    help="将 --rules 发布（写出）到 --out（仅本地 JSON，非网络发布）")
    args = ap.parse_args(argv)

    if args.self_test:
        return _self_test()
    if args.design:
        sys.stdout.write(json.dumps(design_template(), ensure_ascii=False, indent=2) + "\n")
        return 0

    if not args.rules:
        ap.error("需提供 --rules（或 --design / --self-test）")
    try:
        with open(args.rules, encoding="utf-8") as f:
            rj = json.load(f)
        rules = rj["rules"] if isinstance(rj, dict) and "rules" in rj else rj
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
        print("错误：读取规则失败：%s" % exc, file=sys.stderr)
        return 2

    if args.publish:
        if not args.out:
            ap.error("--publish 需配合 --out")
        publish_rules(rules, args.out)
        print("已发布规则到本地文件：%s" % args.out)
        return 0

    if not args.data:
        ap.error("运行规则需提供 --data")
    try:
        with open(args.data, encoding="utf-8") as f:
            dataset = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print("错误：读取数据失败：%s" % exc, file=sys.stderr)
        return 2

    result = run_rules(rules, dataset)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        parent = os.path.dirname(os.path.abspath(args.out))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("已写出结果：%s" % args.out)
    else:
        sys.stdout.write(text + "\n")
    print("规则 %d 条 / 记录 %d / findings %d（%s）"
          % (result["rules_run"], result["record_count"], len(result["findings"]),
             "PASSED" if result["passed"] else "FAILED"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
