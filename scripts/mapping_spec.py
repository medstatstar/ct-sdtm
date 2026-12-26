#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mapping_spec.py -- 声明式 CDISC 映射规格（spec）校验与骨架生成
                   （对标吸收：elong0527/yamaa「YAML for CDISC mapping」、
                    NovoNordisk-OpenSource/mighty.metadata「Manage CDISC ADaM
                    Dataset Specifications」）

来源：2026-10-06 ct-update 周检对标新增。**只吸收其"声明式规格"思想**
（把映射/派生/数据 schema 从代码里抽出来、用声明式文件描述并可被机器校验），
代码为 ct-* 家族自研，零外部依赖、纯本地。

为什么需要它
───────────
`sdtm_build.py --spec` 目前接受一份列映射 JSON，但这份 JSON **没有独立的
语法/语义校验入口**：写错了变量命名、漏了 Req 变量、source/derive 冲突，
只能等到跑映射时才炸，且报错信息分散。本脚本把 spec 变成**可被 lint 的
一等公民**，实现「先校验 spec，再跑映射」。

两种模式
───────
1. **lint（默认）**：校验一份已有 spec 是否符合规范 + 与 `references/domains/*.json`
   的一致性，输出 issues（JSON/Markdown）。
2. **emit（--emit）**：从 `references/domains/*.json` 生成 spec **骨架**，
   每个变量带 `source`/`derive`/`codelist` 占位，交人工填写后回喂 lint。
   ⚠️ 骨架中的 source/derive 一律留空并标 `"<待填写>"`——**绝不猜测映射来源**。

双模口径（S2-3 新增）
──────────────────
lint 的列级判定区分两种口径，互不覆盖：
· **CDISC 标准口径**（`mode: "cdisc-standard"`，默认）：变量/类型/受控术语
  一律对标 `references/domains/*.json`（即 SDTMIG 官方域定义）。
· **申办方自定义口径**（`mode: "sponsor-custom"`）：`sponsor_custom` 段登记的
  申办方自有变量/规则，只校验其**自身**完整性与来源标注（MS009/MS011），
  **不**因"不在参考域"报 MS006——合法自定义不误判为违规。

双形态规格（S2-3 新增）
────────────────────
· **机读形态**（默认）：stdout 输出纯 JSON（issue 带 `mode` 溯源字段），
  供 CI/管道消费；`--md` 另出逐条对照表。
· **人读形态**（`--render-human`）：stdout 输出面向审阅者的摘要 Markdown
  （结论先行 + 必改/建议分级），判定与机读完全一致。

检查面
─────
  MS001 var_name_invalid  变量名不符合 SDTM/ADaM 命名规范
  MS002 required_missing  参考域中的 Req（必填）变量未被 spec 覆盖
  MS003 source_derive_conflict  source 与 derive 同时存在或同时缺失
  MS004 type_invalid      类型非法或与参考域声明不一致
  MS005 codelist_missing  参考域要求受控术语但 spec 未给 codelist
  MS006 var_unknown       变量不在参考域变量表中
  MS007 domain_unknown    域名不在 references/domains/ 中
  MS008 meta_incomplete   spec._meta 门控字段缺失或非法（S2-3 新增）
  MS009 custom_undeclared 申办方自定义变量缺少 source 来源标注（S2-3 新增）
  MS010 ig_version_drift  spec 声明的 SDTMIG 版本与参考域登记版本不一致（S2-3 新增）
  MS011 custom_var_unknown 自定义规则引用的变量未在域中声明（S2-3 新增）

设计原则（ct-base §17 反幻觉护栏 + §5 安全模型）
────────────────────────────────────────────
· **绝不猜测**：emit 只拷参考域已有事实（变量名/标签/类型/core），
  source/derive 留占位符；lint 对缺失元信息的变量不做推测性判定。
· **确定性**：只依赖 stdlib；同一入参两次输出完全一致。
· **离线**：B 档·不出域·零联网。

CLI
───
  python scripts/mapping_spec.py --spec spec/colmap.json
  python scripts/mapping_spec.py --spec spec/colmap.json --md issues.md --strict
  python scripts/mapping_spec.py --spec spec/colmap.json --render-human
  python scripts/mapping_spec.py --emit DM,AE --out spec/skeleton.json \
      --sdtmig-version 3.4

退出码：0 = 无 ERROR；1 = 存在 ERROR（或 --strict 下有 WARNING）；2 = 用法/输入错误。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

VAR_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,7}$")
VALID_TYPES = {"char", "num", "integer", "float", "date", "datetime", "time", "text"}
PLACEHOLDER = "<待填写>"

# ---- S2-3 spec-as-code：双模口径 / 版本门控 / 规则集溯源 ----
MODE_STD = "cdisc-standard"        # CDISC 标准口径（默认）
MODE_CUSTOM = "sponsor-custom"     # 申办方自定义口径
VALID_MODES = {MODE_STD, MODE_CUSTOM}
VALID_SDTMIG_VERSIONS = {"3.1.1", "3.1.2", "3.1.3", "3.1.4", "3.2.1", "3.2.2",
                         "3.3", "3.4"}
SPEC_META_REQUIRED = ("sdtmig_version", "spec_version", "mode")
VALID_SPEC_STATUS = {"draft", "review", "approved", "superseded"}
VALID_CUSTOM_SEVERITY = {"ERROR", "WARNING"}  # 即 SEV_ERROR/SEV_WARNING（定义于其后）
_IG_VER_RE = re.compile(r"v?(\d+\.\d+(?:\.\d+)?)")

SEV_ERROR = "ERROR"
SEV_WARN = "WARNING"

from _refs import ref_path
DEFAULT_REF_DIR = ref_path("domains")


def _rule_registry_generated_at() -> str:
    """读 references/rule_registry.json 的 generated_at 作为规则集版本溯源。

    文件缺失/解析失败返回空串（骨架记 "<未登记>"，绝不猜测）。
    """
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "..", "references", "rule_registry.json")
    try:
        with open(p, encoding="utf-8") as f:
            return str(json.load(f).get("metadata", {})
                       .get("generated_at") or "")
    except (OSError, json.JSONDecodeError):
        return ""

_I18N = {
    "zh": {"no_ref": "参考域目录不存在，域级比对已跳过（仅做命名/source-derive 校验）"},
    "en": {"no_ref": "Reference domain dir missing; domain-level comparison skipped"},
}


# ---------------------------------------------------------------- 参考域

def load_reference(domain: str, ref_dir: str) -> dict | None:
    """读 references/domains/<DOMAIN>.json；不存在返回 None。"""
    p = os.path.join(ref_dir, f"{domain.upper()}.json")
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _ref_vars(ref: dict | None) -> dict[str, dict]:
    if not ref:
        return {}
    out = {}
    for v in (ref.get("variables") or []):
        if isinstance(v, dict) and v.get("name"):
            out[str(v["name"]).upper()] = v
    return out


# ---------------------------------------------------------------- lint

def _ref_ig_version(ref: dict | None) -> str:
    """从参考域 JSON 提取登记的 SDTMIG 版本号（如 '3.4'；无则空串）。"""
    if not isinstance(ref, dict):
        return ""
    for key in ("sdtmig_version", "ig_version", "standard",
                "spec_version", "version"):
        val = str(ref.get(key) or "").strip()
        if val:
            m = _IG_VER_RE.search(val)
            if m:
                return m.group(1)
    return ""


def _lint_meta(spec: dict, issues: list[dict]) -> str:
    """MS008：spec._meta 门控校验，返回 spec 声明的 SDTMIG 版本（供 MS010）。

    门控必填（SPEC_META_REQUIRED）：sdtmig_version / spec_version / mode。
    · sdtmig_version 须在 VALID_SDTMIG_VERSIONS（否则 WARNING 提示更新版本表）。
    · mode 须在 VALID_MODES（双模口径声明）。
    · status（可选）若存在须在 VALID_SPEC_STATUS。
    """
    meta = spec.get("_meta") if isinstance(spec, dict) else None
    if not isinstance(meta, dict):
        issues.append({"code": "MS008", "severity": SEV_ERROR, "domain": "*",
                       "variable": None, "mode": MODE_STD,
                       "message": "spec 缺少 _meta 对象（S2-3 门控：须登记 "
                                  "sdtmig_version/spec_version/mode）"})
        return ""
    for key in SPEC_META_REQUIRED:
        if not str(meta.get(key) or "").strip():
            issues.append({"code": "MS008", "severity": SEV_ERROR, "domain": "*",
                           "variable": None, "mode": MODE_STD,
                           "message": f"_meta.{key} 缺失或为空（S2-3 门控必填）"})
    mode = str(meta.get("mode") or "").strip()
    if mode and mode not in VALID_MODES:
        issues.append({"code": "MS008", "severity": SEV_ERROR, "domain": "*",
                       "variable": None, "mode": MODE_STD,
                       "message": f"_meta.mode='{mode}' 非法"
                                  f"（允许 {sorted(VALID_MODES)}）"})
    status = str(meta.get("status") or "").strip()
    if status and status not in VALID_SPEC_STATUS:
        issues.append({"code": "MS008", "severity": SEV_WARN, "domain": "*",
                       "variable": None, "mode": MODE_STD,
                       "message": f"_meta.status='{status}' 非法"
                                  f"（允许 {sorted(VALID_SPEC_STATUS)}）"})
    declared_ig = str(meta.get("sdtmig_version") or "").strip()
    if declared_ig and declared_ig not in VALID_SDTMIG_VERSIONS:
        issues.append({"code": "MS008", "severity": SEV_WARN, "domain": "*",
                       "variable": None, "mode": MODE_STD,
                       "message": f"_meta.sdtmig_version='{declared_ig}' 不在已知 "
                                  f"SDTMIG 版本表 {sorted(VALID_SDTMIG_VERSIONS)}"
                                  f"（如确为新版请更新本表）"})
    return declared_ig


def _lint_sponsor_custom(spec: dict, domains: dict, issues: list[dict]) -> None:
    """MS009/MS011：申办方自定义口径（sponsor-custom）段校验。

    `spec['sponsor_custom']` 结构约定：
      {"<DOMAIN>": {"variables": [ {name, source, ...} ],
                    "rules":     [ {var, rule, severity?} ]}}
    · variables：自定义变量须带 source（来源标注）——**绝不猜测**（MS009）。
    · rules：自定义规则的 var 须已在该域 variables 声明（MS011）；
      severity 若存在须为 ERROR/WARNING。
    本口径**不**参考 references/domains/——申办方自有定义即权威，
    不因"不在参考域"报 MS006（避免合法自定义被误判）。
    """
    sc = spec.get("sponsor_custom") if isinstance(spec, dict) else None
    if not isinstance(sc, dict):
        return
    for dom in sorted(sc):
        body = sc[dom] if isinstance(sc[dom], dict) else {}
        declared: set[str] = set()
        dom_body = domains.get(dom) if isinstance(domains, dict) else None
        if isinstance(dom_body, dict):
            for v in (dom_body.get("variables") or []):
                if isinstance(v, dict) and v.get("name"):
                    declared.add(str(v["name"]).upper())
        for v in (body.get("variables") or []):
            if not isinstance(v, dict) or not v.get("name"):
                issues.append({"code": "MS009", "severity": SEV_ERROR,
                               "domain": dom, "variable": None,
                               "mode": MODE_CUSTOM,
                               "message": "sponsor_custom 自定义变量条目缺少 name"})
                continue
            nu = str(v["name"]).upper()
            src = str(v.get("source") or "").strip()
            if not src or src == PLACEHOLDER:
                issues.append({"code": "MS009", "severity": SEV_ERROR,
                               "domain": dom, "variable": nu,
                               "mode": MODE_CUSTOM,
                               "message": "自定义变量缺少 source 来源标注"
                                          "（sponsor-custom 口径强制，绝不猜测）"})
        for r in (body.get("rules") or []):
            if not isinstance(r, dict):
                issues.append({"code": "MS011", "severity": SEV_ERROR,
                               "domain": dom, "variable": None,
                               "mode": MODE_CUSTOM,
                               "message": "sponsor_custom.rules 条目不是 dict"})
                continue
            var = str(r.get("var") or "").strip().upper()
            sev = str(r.get("severity") or SEV_WARN).strip().upper()
            if sev not in VALID_CUSTOM_SEVERITY:
                issues.append({"code": "MS011", "severity": SEV_WARN,
                               "domain": dom, "variable": var or None,
                               "mode": MODE_CUSTOM,
                               "message": f"自定义规则 severity='{sev}' 非法"
                                          f"（允许 {sorted(VALID_CUSTOM_SEVERITY)}）"})
            if var and declared and var not in declared:
                issues.append({"code": "MS011", "severity": SEV_ERROR,
                               "domain": dom, "variable": var,
                               "mode": MODE_CUSTOM,
                               "message": "自定义规则引用的变量未在该域 "
                                          "variables 中声明"})


def lint_spec(spec: dict, ref_dir: str, lang: str = "zh") -> dict:
    issues: list[dict] = []
    skipped: list[str] = []
    ref_ok = os.path.isdir(ref_dir)
    if not ref_ok:
        skipped.append(_I18N[lang]["no_ref"])

    domains = spec.get("domains") if isinstance(spec, dict) else None
    if not isinstance(domains, dict) or not domains:
        return {
            "tool": "mapping_spec.py", "verdict": "FAIL",
            "n_error": 1, "n_warning": 0, "by_code": {"MS000": 1},
            "issues": [{"code": "MS000", "severity": SEV_ERROR, "domain": "*",
                        "variable": None, "mode": MODE_STD,
                        "message": "spec 缺少 domains 对象或为空"}],
            "skipped": skipped, "summary": "spec 结构错误：缺少 domains",
        }

    # S2-3：spec 自身门控（MS008）+ 版本声明（供 MS010 漂移比对）
    declared_ig = _lint_meta(spec, issues)
    # S2-3：申办方自定义口径（MS009/MS011），独立于参考域比对
    _lint_sponsor_custom(spec, domains, issues)

    for dom in sorted(domains):
        body = domains[dom] or {}
        if not isinstance(body, dict):
            issues.append({"code": "MS000", "severity": SEV_ERROR, "domain": dom,
                           "variable": None, "mode": MODE_STD,
                           "message": "域对象不是 dict"})
            continue
        ref = load_reference(dom, ref_dir) if ref_ok else None
        rvars = _ref_vars(ref)

        if ref_ok and ref is None:
            issues.append({"code": "MS007", "severity": SEV_WARN, "domain": dom,
                           "variable": None, "mode": MODE_STD,
                           "message": f"域名不在 references/domains/ 中，无法做域级比对"})

        # MS010 SDTMIG 版本漂移：spec._meta 声明值 vs 参考域登记值
        if declared_ig and ref is not None:
            ref_ig = _ref_ig_version(ref)
            if ref_ig and ref_ig != declared_ig:
                issues.append({"code": "MS010", "severity": SEV_WARN,
                               "domain": dom, "variable": None,
                               "mode": MODE_STD,
                               "message": f"SDTMIG 版本漂移（spec 声明 "
                                          f"{declared_ig} / 参考域登记 "
                                          f"{ref_ig}）"})

        declared: set[str] = set()
        for v in (body.get("variables") or []):
            if not isinstance(v, dict):
                issues.append({"code": "MS000", "severity": SEV_ERROR, "domain": dom,
                               "variable": None, "mode": MODE_STD,
                               "message": "变量条目不是 dict"})
                continue
            name = str(v.get("name", "")).strip()
            if not name:
                issues.append({"code": "MS001", "severity": SEV_ERROR, "domain": dom,
                               "variable": None, "mode": MODE_STD,
                               "message": "变量缺少 name"})
                continue
            nu = name.upper()
            declared.add(nu)

            # MS001 命名规范
            if not VAR_NAME_RE.match(nu):
                issues.append({"code": "MS001", "severity": SEV_ERROR, "domain": dom,
                               "variable": nu, "mode": MODE_STD,
                               "message": f"变量名不符合规范（须 ^[A-Z][A-Z0-9_]{{0,7}}$）"})

            # MS003 source / derive 二选一
            # 占位符（emit 骨架写入的 "<待填写>"）视同"未填写"，否则骨架 lint 恒为
            # 通过、失去提醒价值（冒烟实测发现）。
            _src = str(v.get("source") or "").strip()
            _der = str(v.get("derive") or "").strip()
            has_src = bool(_src) and _src != PLACEHOLDER
            has_der = bool(_der) and _der != PLACEHOLDER
            if has_src and has_der:
                issues.append({"code": "MS003", "severity": SEV_ERROR, "domain": dom,
                               "variable": nu, "mode": MODE_STD,
                               "message": "source 与 derive 同时给出（二者互斥）"})
            elif not has_src and not has_der:
                issues.append({"code": "MS003", "severity": SEV_WARN, "domain": dom,
                               "variable": nu, "mode": MODE_STD,
                               "message": "source 与 derive 均未给出（无法判定取值来源）"})

            # MS004 类型
            t = str(v.get("type", "") or "").strip().lower()
            if t and t not in VALID_TYPES:
                issues.append({"code": "MS004", "severity": SEV_ERROR, "domain": dom,
                               "variable": nu, "mode": MODE_STD,
                               "message": f"类型 '{t}' 非法（允许 {sorted(VALID_TYPES)}）"})
            rt = str((rvars.get(nu) or {}).get("type", "") or "").strip().lower()
            if t and rt and rt in VALID_TYPES and t != rt:
                issues.append({"code": "MS004", "severity": SEV_WARN, "domain": dom,
                               "variable": nu, "mode": MODE_STD,
                               "message": f"类型与参考域不一致（spec={t}, 参考={rt}）"})

            # MS005 受控术语
            rv = rvars.get(nu) or {}
            needs_ct = bool(str(rv.get("ct", "") or "").strip()) or \
                bool(str(rv.get("codelist", "") or "").strip())
            if needs_ct and not str(v.get("codelist") or "").strip():
                issues.append({"code": "MS005", "severity": SEV_WARN, "domain": dom,
                               "variable": nu, "mode": MODE_STD,
                               "message": f"参考域要求受控术语"
                                          f"（{rv.get('codelist') or rv.get('ct')}）"
                                          f"但 spec 未给 codelist"})

            # MS006 未知变量
            if rvars and nu not in rvars:
                issues.append({"code": "MS006", "severity": SEV_WARN, "domain": dom,
                               "variable": nu, "mode": MODE_STD,
                               "message": "变量不在参考域变量表中"})

        # MS002 必填变量覆盖
        for rname, rv in sorted(rvars.items()):
            if str(rv.get("core", "")).strip().lower() in ("req", "required"):
                if rname not in declared:
                    issues.append({"code": "MS002", "severity": SEV_ERROR, "domain": dom,
                                   "variable": rname, "mode": MODE_STD,
                                   "message": "参考域标记为 Req 但 spec 未声明"})

    n_err = sum(1 for i in issues if i["severity"] == SEV_ERROR)
    n_warn = sum(1 for i in issues if i["severity"] == SEV_WARN)
    by_code: dict[str, int] = {}
    for i in issues:
        by_code[i["code"]] = by_code.get(i["code"], 0) + 1
    return {
        "tool": "mapping_spec.py",
        "scope": "声明式映射规格 lint（对标吸收 yamaa / mighty.metadata，自研实现）",
        "domains": sorted(domains),
        "n_error": n_err, "n_warning": n_warn, "by_code": by_code,
        "issues": issues, "skipped": skipped,
        "meta": spec.get("_meta") if isinstance(spec, dict) else None,
        "summary": f"spec 校验：{len(domains)} 个域 / ERROR {n_err} / WARNING {n_warn}",
        "verdict": "PASS" if n_err == 0 else "FAIL",
    }


# ---------------------------------------------------------------- emit 骨架

def emit_skeleton(domains: list[str], ref_dir: str,
                  sdtmig_version: str = "", ruleset_version: str = "") -> dict:
    """从参考域生成 spec 骨架。source/derive 留占位符，绝不猜测。

    S2-3：骨架带 `_meta`（sdtmig_version/spec_version/mode/规则集溯源）与空
    `sponsor_custom` 段——回喂 lint 时 MS008/MS009/MS011 门控即生效。
    """
    out: dict = {"_note": "骨架由 mapping_spec.py --emit 生成；source/derive 需人工填写，"
                          "填写后用 --spec 回喂 lint",
                 "_meta": {
                     "sdtmig_version": sdtmig_version or "<待填写>",
                     "spec_version": "0.1.0-draft",
                     "mode": MODE_STD,
                     "status": "draft",
                     "generator": "mapping_spec.py --emit",
                     "rule_registry_generated_at": ruleset_version or "<未登记>",
                 },
                 "sponsor_custom": {},
                 "domains": {}}
    for dom in domains:
        ref = load_reference(dom, ref_dir)
        if ref is None:
            out["domains"][dom.upper()] = {"_warning": "参考域文件不存在，未生成变量",
                                           "variables": []}
            continue
        vs = []
        for v in (ref.get("variables") or []):
            vs.append({
                "name": v.get("name"),
                "label": v.get("label", ""),
                "type": str(v.get("type", "") or "").lower() or PLACEHOLDER,
                "core": v.get("core", ""),
                "source": PLACEHOLDER,   # 绝不猜测来源字段
                "derive": "",            # 派生表达式，无则留空
                "codelist": (v.get("codelist") or v.get("ct") or ""),
            })
        out["domains"][dom.upper()] = {
            "class": ref.get("class", ""),
            "keys": ref.get("keys", []),
            "variables": vs,
        }
    return out


# ---------------------------------------------------------------- 报告

def to_markdown(rep: dict, lang: str = "zh") -> str:
    L = ["# 映射规格校验报告 / Mapping Spec Lint", ""]
    L.append(f"- 域数 / domains: {len(rep.get('domains', []))}")
    L.append(f"- ERROR: **{rep['n_error']}**　WARNING: {rep['n_warning']}")
    L.append(f"- 结论 / verdict: **{rep['verdict']}**")
    L.append("")
    if rep.get("by_code"):
        L += ["| 代码 | 数量 |", "|---|---|"]
        L += [f"| {k} | {v} |" for k, v in sorted(rep["by_code"].items())]
        L.append("")
    if rep.get("issues"):
        L += ["| 级别 | 代码 | 域 | 变量 | 说明 |", "|---|---|---|---|---|"]
        for i in rep["issues"]:
            L.append(f"| {i['severity']} | {i['code']} | {i['domain']} "
                     f"| {i['variable'] or '-'} | {i['message']} |")
        L.append("")
    if rep.get("skipped"):
        L += ["## 跳过项 / Skipped"] + [f"- {s}" for s in rep["skipped"]] + [""]
    return "\n".join(L)


# ---------------------------------------------------------------- 人读形态（S2-3）

def render_human(rep: dict, lang: str = "zh") -> str:
    """把 lint 报告渲染为面向审阅者的人读摘要（结论先行 + 分级处置）。

    与 to_markdown（逐条机读对照表）的区别：本函数按「结论 → 必改项 →
    建议项 → 跳过项 → 溯源」组织，供人工审阅 spec 时快速决策。
    判定结果与机读 JSON 完全一致（同一 lint_spec 输出，仅重组呈现）。
    """
    errs = [i for i in rep.get("issues", []) if i.get("severity") == SEV_ERROR]
    warns = [i for i in rep.get("issues", []) if i.get("severity") == SEV_WARN]
    verdict = rep.get("verdict", "?")
    verdict_zh = {"PASS": "通过", "FAIL": "不通过"}.get(verdict, verdict)
    L = ["# 映射规格审阅摘要（人读形态 / S2-3 render-human）", ""]
    L.append(f"**结论：{verdict_zh}**"
             f"（ERROR {len(errs)} / WARNING {len(warns)}）")
    L.append("")
    meta = rep.get("meta")
    if isinstance(meta, dict) and meta:
        L += ["## 规格溯源 / Spec Meta", "| 字段 | 值 |", "|---|---|"]
        for k in ("sdtmig_version", "spec_version", "mode", "status",
                  "rule_registry_generated_at"):
            if str(meta.get(k) or "").strip():
                L.append(f"| {k} | {meta.get(k)} |")
        L.append("")
    if errs:
        L += ["## 必改项 / Must-Fix", ""]
        for i in errs:
            var = f" [{i['variable']}]" if i.get("variable") else ""
            L.append(f"- **{i['code']}** {i.get('domain', '?')}{var}"
                     f"（{i.get('mode', MODE_STD)}）：{i.get('message', '')}")
        L.append("")
    if warns:
        L += ["## 建议项 / Advisory", ""]
        for i in warns:
            var = f" [{i['variable']}]" if i.get("variable") else ""
            L.append(f"- {i['code']} {i.get('domain', '?')}{var}"
                     f"（{i.get('mode', MODE_STD)}）：{i.get('message', '')}")
        L.append("")
    if not errs and not warns:
        L += ["未发现任何问题。spec 可直接进入映射阶段。", ""]
    if rep.get("skipped"):
        L += ["## 跳过项 / Skipped"] + [f"- {s}" for s in rep["skipped"]] + [""]
    L += ["---", "人读形态仅重组呈现；判定与机读 JSON 完全一致。"]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="声明式 CDISC 映射规格 lint / 骨架生成（对标 yamaa、mighty.metadata）")
    ap.add_argument("--spec", help="待校验的 spec JSON 路径")
    ap.add_argument("--emit", metavar="DM,AE", help="从参考域生成 spec 骨架（逗号分隔域名）")
    ap.add_argument("--out", help="--emit 的输出路径（默认打印到 stdout）")
    ap.add_argument("--md", help="lint 报告 Markdown 输出路径（机读对照表）")
    ap.add_argument("--render-human", action="store_true",
                    help="人读形态：stdout 输出审阅摘要 Markdown（S2-3）")
    ap.add_argument("--sdtmig-version", default="",
                    help="--emit 骨架登记的 SDTMIG 版本（如 3.4）")
    ap.add_argument("--ruleset-version", default="",
                    help="--emit 骨架登记的规则集版本"
                         "（默认取 references/rule_registry.json generated_at）")
    ap.add_argument("--ref-dir", default=DEFAULT_REF_DIR, help="参考域目录")
    ap.add_argument("--strict", action="store_true", help="WARNING 也视为失败")
    ap.add_argument("--lang", choices=["zh", "en"], default="zh")
    args = ap.parse_args(argv)

    if args.emit:
        doms = [d.strip() for d in args.emit.split(",") if d.strip()]
        rsv = args.ruleset_version or _rule_registry_generated_at()
        sk = emit_skeleton(doms, args.ref_dir,
                           sdtmig_version=args.sdtmig_version,
                           ruleset_version=rsv)
        txt = json.dumps(sk, ensure_ascii=False, indent=2)
        if args.out:
            os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
            open(args.out, "w", encoding="utf-8").write(txt)
            # 进度信息走 stderr，保持 stdout 为纯 JSON（便于管道/CI 重定向）
            print(f"OK 骨架已写入: {args.out}", file=sys.stderr)
        else:
            print(txt)
        return 0

    if not args.spec:
        ap.error("须提供 --spec（或改用 --emit 生成骨架）")
    try:
        spec = json.load(open(args.spec, encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERROR --spec 读取失败: {e}", file=sys.stderr)
        return 2

    rep = lint_spec(spec, args.ref_dir, args.lang)
    if args.md:
        os.makedirs(os.path.dirname(args.md) or ".", exist_ok=True)
        open(args.md, "w", encoding="utf-8").write(to_markdown(rep, args.lang))
        print(f"OK Markdown 报告: {args.md}", file=sys.stderr)
    if args.render_human:
        # S2-3 人读形态：stdout 出审阅摘要，机读 JSON 不混流
        print(render_human(rep, args.lang))
    else:
        print(json.dumps(rep, ensure_ascii=False, indent=2))

    if rep["n_error"] > 0:
        return 1
    if args.strict and rep["n_warning"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
