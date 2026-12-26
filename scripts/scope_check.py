#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scope_check.py — 三阶验证范围（U6）真引擎

背景（2026-10-23 ct-sdtm 工作台全功能审计 P0 修复）
──────────────────────────────────────────────────
工作台「合规检查」页的 v2.0 U6 三阶验证范围按钮（Dataset 内容 / Source 追溯 /
完整 Submission）此前**只切换说明文字**：前端 `wbCmScope` 从不进入请求载荷，
后端 `_handle_validate` 也没有 `scope` 入参——选"完整 Submission"与选
"Dataset 内容"得到完全相同的结果，属"标识了功能但未实现"。

本模块把三阶落成可执行检查。2026-11-27 完整迁移后，唯一调用方是 V2 原生引擎
`sdtm_engine_api.py`（经 `run_scope()` 聚合入口）；工作台不再持有本地 scope 计算。
纯标准库，零第三方依赖。

三阶语义
────────
- **dataset（Tier 1）**：已生成 dataset 的结构 / 取值 / 跨域一致性
  —— 由 `sdtm_validate.validate_dataset()` 承担，本模块不重复。
- **source（Tier 2）**：raw 记录 ↔ domain 记录的溯源核对
  （raw 行数 vs SDTM 行数、USUBJID 覆盖、reject / 筛选痕迹）。
- **submission（Tier 3）**：完整递交一致性
  （Define-XML ↔ dataset 列级核对 + 递交工件清单 XPT/Define-XML/aCRF/SDRG/Production/QC）。

用法
────
  from scope_check import run_scope, SCOPE_TIERS   # V2 引擎统一入口
  from scope_check import check_source_scope, check_submission_scope  # 单阶检查
"""
from __future__ import annotations

import csv
import io
import os
import re

__all__ = ["SCOPE_TIERS", "check_source_scope", "check_submission_scope",
           "parse_csv_text", "scope_rank", "run_scope"]

# 三阶层级（rank 越大越严格；Tier N 隐含 Tier 1..N-1 全部执行）
SCOPE_TIERS = {"dataset": 1, "source": 2, "submission": 3}

SCOPE_LABELS = {
    "dataset": "Tier 1 · Dataset 内容",
    "source": "Tier 2 · Source 追溯",
    "submission": "Tier 3 · 完整 Submission",
}

_SEV = {"E": "Error", "W": "Warning", "N": "Notice"}


def scope_rank(scope):
    return SCOPE_TIERS.get(str(scope or "dataset").strip().lower(), 1)


def parse_csv_text(text):
    """CSV/TSV 文本 → (header, rows)。返回 (None, None) 表示空/无法解析。"""
    if not text or not text.strip():
        return None, None
    sample = text[:4096]
    dialect = "excel-tab" if sample.count("\t") > sample.count(",") else "excel"
    try:
        rdr = csv.reader(io.StringIO(text), dialect=dialect)
        rows = [r for r in rdr if any((c or "").strip() for c in r)]
    except Exception:  # noqa: BLE001
        return None, None
    if not rows:
        return None, None
    return [h.strip() for h in rows[0]], rows[1:]


def _mk(rule_id, domain, variable, severity, message, row=None, suggestion="", extra=None):
    issue = {"rule_id": rule_id, "domain": domain, "variable": variable,
             "severity": _SEV.get(severity, severity), "message": message,
             "suggestion": suggestion}
    if row is not None:
        issue["row"] = row
    if extra:
        issue.update(extra)
    return issue


def _upper(header):
    return [h.strip().upper() for h in header]


# ─────────────────────────── Tier 2 · Source 追溯 ───────────────────────────

# 常见的 reject / 筛选 / 状态类列名（用于判断 raw 是否携带处置语义）
_STATUS_HINTS = ("STATUS", "DISPOSITION", "REASON", "SCRFAIL", "SCRNFAIL",
                 "RANDDT", "EXCL", "EXCLSN", "WITHDRAW", "COMPLT", "DROP")


def check_source_scope(raw_csv, sdtm_csv, domain, studyid=""):
    """Tier 2：raw ↔ SDTM 溯源核对。

    返回 issues 列表（与 sdtm_validate 的 issue 形态一致）。
    raw_csv 缺失时返回一条 Notice 说明本阶需要 raw 数据，不抛异常。
    """
    domain = (domain or "").strip().upper()
    issues = []
    s_hdr, s_rows = parse_csv_text(sdtm_csv)
    if s_hdr is None:
        return [_mk("SCOPE.SRC.000", domain, "", "N",
                    "Tier 2 无法执行：SDTM 数据集为空或无法解析。")]

    if not raw_csv or not raw_csv.strip():
        return [_mk("SCOPE.SRC.001", domain, "", "N",
                    "Tier 2（Source 追溯）需要同时提供 raw 原始数据；"
                    "本次仅收到已转换的 SDTM 数据集，已跳过本阶核对。",
                    suggestion="在「合规检查」页上传对应的 raw CSV 后重跑，"
                               "即可执行记录数与受试者覆盖核对。")]

    r_hdr, r_rows = parse_csv_text(raw_csv)
    if r_hdr is None:
        return [_mk("SCOPE.SRC.002", domain, "", "W",
                    "Tier 2 无法执行：上传的 raw 数据为空或无法解析。")]

    s_up, r_up = _upper(s_hdr), _upper(r_hdr)

    # ① 记录数核对
    n_raw, n_sdtm = len(r_rows), len(s_rows)
    if n_raw and not n_sdtm:
        issues.append(_mk("SCOPE.SRC.010", domain, "", "E",
                          "raw 共 %d 条记录，但 SDTM %s 为 0 条——映射结果为空。"
                          % (n_raw, domain),
                          suggestion="检查映射规格与列别名，确认 raw 表头可被识别。"))
    elif n_sdtm > n_raw:
        issues.append(_mk("SCOPE.SRC.011", domain, "", "E",
                          "SDTM %s 记录数 %d 多于 raw 记录数 %d——存在无溯源记录。"
                          % (domain, n_sdtm, n_raw),
                          suggestion="排查是否重复映射或示例数据混入。"))
    elif n_sdtm < n_raw:
        lost = n_raw - n_sdtm
        # 若 raw 带状态类列，可归因于筛选/剔除，降为 Warning
        attributable = any(any(h in c for h in _STATUS_HINTS) for c in r_up)
        issues.append(_mk(
            "SCOPE.SRC.012", domain, "", "W" if attributable else "E",
            "SDTM %s 记录数 %d 少于 raw 记录数 %d（差 %d 条）%s。"
            % (domain, n_sdtm, n_raw, lost,
               "，raw 含状态/处置类列，差额可能来自筛选或剔除，需人工确认"
               if attributable else "，且 raw 无明显状态/筛选列，差额不可归因"),
            suggestion="确认差额记录被 reject 的原因，并在 SDRG 中记录 reject 逻辑。"))
    else:
        issues.append(_mk("SCOPE.SRC.013", domain, "", "N",
                          "记录数核对通过：raw %d 条 ↔ %s %d 条。"
                          % (n_raw, domain, n_sdtm)))

    # ② USUBJID 覆盖核对
    if "USUBJID" in s_up:
        su = _upper(s_hdr).index("USUBJID")
        s_subj = set((r[su] or "").strip() for r in s_rows if len(r) > su and (r[su] or "").strip())
        # raw 侧受试者列：优先 USUBJID，其次 SUBJID / 常见原始受试者列
        r_subj_col = None
        for cand in ("USUBJID", "SUBJID", "SUBJECT_ID", "SUBJECTID", "ID", "SITEID_SUBJID"):
            if cand in r_up:
                r_subj_col = r_up.index(cand)
                break
        if r_subj_col is not None:
            r_subj = set((r[r_subj_col] or "").strip() for r in r_rows
                         if len(r) > r_subj_col and (r[r_subj_col] or "").strip())
            missing = sorted(r_subj - s_subj)
            if missing:
                issues.append(_mk("SCOPE.SRC.020", domain, "USUBJID", "E",
                                  "raw 中 %d 个受试者在 SDTM %s 中缺失（如 %s）。"
                                  % (len(missing), domain, ", ".join(missing[:5])),
                                  suggestion="确认这些受试者被 reject 的原因并在 SDRG 记录。"))
            extra = sorted(s_subj - r_subj)
            if extra:
                issues.append(_mk("SCOPE.SRC.021", domain, "USUBJID", "W",
                                  "SDTM %s 中 %d 个 USUBJID 在 raw 中不存在（如 %s）。"
                                  % (domain, len(extra), ", ".join(extra[:5])),
                                  suggestion="排查 USUBJID 派生规则或混入其他数据集记录。"))
            if not missing and not extra:
                issues.append(_mk("SCOPE.SRC.022", domain, "USUBJID", "N",
                                  "受试者覆盖核对通过：raw %d 个受试者全部出现在 SDTM %s。"
                                  % (len(r_subj), domain)))
        else:
            issues.append(_mk("SCOPE.SRC.023", domain, "", "N",
                              "raw 中未识别到受试者列（USUBJID/SUBJID/subject_id），"
                              "已跳过受试者覆盖核对。"))

    # ③ STUDYID 一致性（raw 与 SDTM 都有时）
    if "STUDYID" in s_up and "STUDYID" in r_up:
        si = _upper(s_hdr).index("STUDYID")
        ri = _upper(r_hdr).index("STUDYID")
        s_st = set((r[si] or "").strip() for r in s_rows if len(r) > si and (r[si] or "").strip())
        r_st = set((r[ri] or "").strip() for r in r_rows if len(r) > ri and (r[ri] or "").strip())
        if s_st and r_st and not (s_st & r_st):
            issues.append(_mk("SCOPE.SRC.030", domain, "STUDYID", "E",
                              "STUDYID 不一致：raw=%s，SDTM=%s。"
                              % (sorted(r_st)[:3], sorted(s_st)[:3])))
    if studyid and "STUDYID" in s_up:
        si = _upper(s_hdr).index("STUDYID")
        s_st = set((r[si] or "").strip() for r in s_rows if len(r) > si and (r[si] or "").strip())
        if s_st and s_st != {studyid}:
            issues.append(_mk("SCOPE.SRC.031", domain, "STUDYID", "W",
                              "SDTM STUDYID 取值 %s 与请求的研究 ID %s 不一致。"
                              % (sorted(s_st)[:3], studyid)))
    return issues


# ─────────────────────── Tier 3 · 完整 Submission ───────────────────────

_SUBMISSION_ARTIFACTS = [
    ("XPT", "sdtm_<域>.xpt（SAS 传输数据集）"),
    ("Define-XML", "define.xml（Define-XML v2.1）"),
    ("aCRF", "注释 CRF（annotated CRF）"),
    ("SDRG", "Study Data Reviewer's Guide"),
    ("Production", "生产库导出（Production datasets）"),
    ("QC", "二次编程 QC 记录"),
]


def check_submission_scope(sdtm_csv, domain, define_xml="", artifacts=None):
    """Tier 3：递交一致性。

    - Define-XML ↔ dataset 列级核对（有 define_xml 时执行）
    - 递交工件清单（artifacts 为 {名称: bool} 的存在性声明；缺省只报清单本身）

    返回 (issues, checklist)；checklist 为 [{name, desc, present, note}]。
    """
    domain = (domain or "").strip().upper()
    issues = []
    checklist = []
    s_hdr, _ = parse_csv_text(sdtm_csv)
    if s_hdr is None:
        return ([_mk("SCOPE.SUB.000", domain, "", "N",
                     "Tier 3 无法执行：SDTM 数据集为空或无法解析。")], checklist)

    # ① 递交工件清单
    decl = {str(k).strip().lower(): bool(v) for k, v in (artifacts or {}).items()}
    for key, desc in _SUBMISSION_ARTIFACTS:
        present = decl.get(key.lower(), decl.get(key, False))
        checklist.append({"name": key, "desc": desc, "present": bool(present)})
        if not present:
            issues.append(_mk("SCOPE.SUB.010", domain, "", "N",
                              "递交工件「%s」未随本次请求提供（%s）。" % (key, desc),
                              suggestion="递交前确认该工件已生成并通过 QC。"))

    # ② Define-XML ↔ dataset 列级核对
    if not define_xml or not define_xml.strip():
        issues.append(_mk("SCOPE.SUB.020", domain, "", "N",
                          "Tier 3 未收到 define.xml，已跳过 Define ↔ dataset 列级核对。",
                          suggestion="上传 define.xml 后重跑，可核对 ItemDef 覆盖与变量顺序。"))
        return issues, checklist

    defined, parse_err = _parse_define_itemdefs(define_xml)
    if parse_err:
        issues.append(_mk("SCOPE.SUB.021", domain, "", "E",
                          "define.xml 解析失败：%s" % parse_err))
        return issues, checklist

    dom_defs = defined.get(domain)
    if dom_defs is None:
        # define.xml 未覆盖该域
        issues.append(_mk("SCOPE.SUB.022", domain, "", "E",
                          "define.xml 中未找到 %s 域的 ItemGroupDef/ItemDef 定义。" % domain,
                          suggestion="确认 define.xml 与数据集域一致，或补齐该域定义。"))
        return issues, checklist

    s_up = _upper(s_hdr)
    # 剔除内部哨兵键 __order__（仅用于变量顺序核对，不是真实变量）
    def_names = set(v for v in dom_defs.keys() if v != "__order__")
    s_set = set(v for v in s_up if v != "__order__")

    # STUDYID/DOMAIN 通常定义在 GlobalVariables / ItemGroupDef 级而非 ItemDef，
    # 故列级核对时豁免这两个键
    _EXEMPT = ("STUDYID", "DOMAIN")
    undef = sorted(v for v in s_set - def_names if v not in _EXEMPT)
    if undef:
        issues.append(_mk("SCOPE.SUB.030", domain, undef[0], "E",
                          "数据集含 %d 个变量未在 define.xml 中定义：%s"
                          % (len(undef), ", ".join(undef[:10])),
                          suggestion="补齐 ItemDef，或将非标准变量迁入 SUPPQUAL。"))

    missing = sorted(v for v in def_names - s_set)
    if missing:
        issues.append(_mk("SCOPE.SUB.031", domain, missing[0], "E",
                          "define.xml 定义了 %d 个 %s 域变量但数据集缺失：%s"
                          % (len(missing), domain, ", ".join(missing[:10])),
                          suggestion="补齐数据集列，或从 define.xml 移除未映射变量。"))

    if not undef and not missing:
        issues.append(_mk("SCOPE.SUB.032", domain, "", "N",
                          "Define ↔ dataset 列级核对通过：%s 域 %d 个变量双向一致。"
                          % (domain, len(s_set & def_names))))

    # ③ 变量顺序核对（define.xml 的 ItemRef 顺序 vs 数据集列顺序）
    order = dom_defs.get("__order__") or []
    common = [v for v in order if v in s_set]
    s_common = [v for v in s_up if v in set(order)]
    if len(common) > 1 and common != s_common:
        issues.append(_mk("SCOPE.SUB.033", domain, "", "W",
                          "变量顺序与 define.xml 的 ItemRef 顺序不一致"
                          "（define：%s …；数据集：%s …）"
                          % (", ".join(common[:6]), ", ".join(s_common[:6])),
                          suggestion="统一变量顺序，避免审阅时逐列比对困难。"))
    return issues, checklist


def _parse_define_itemdefs(define_xml):
    """从 Define-XML 文本解析 {域: {变量名: 属性, '__order__': [变量顺序]}}。

    命名空间无关（按 localname 访问）。返回 (dict, parse_error)。
    """
    import xml.etree.ElementTree as ET

    def _local(tag):
        return tag.rsplit("}", 1)[-1] if "}" in tag else tag

    try:
        root = ET.fromstring(define_xml)
    except Exception as e:  # noqa: BLE001
        return {}, "XML 解析失败：%s" % e

    out = {}
    # ItemGroupDef OID → Domain
    ig_domain = {}
    for el in root.iter():
        if _local(el.tag) != "ItemGroupDef":
            continue
        dom = el.attrib.get("Domain")
        oid = el.attrib.get("OID")
        if dom and oid:
            ig_domain[oid] = dom.strip().upper()

    # ItemDef OID → Name
    itemdef = {}
    for el in root.iter():
        if _local(el.tag) != "ItemDef":
            continue
        name = el.attrib.get("Name")
        if name:
            itemdef[el.attrib.get("OID")] = name.strip().upper()

    for el in root.iter():
        if _local(el.tag) != "ItemGroupDef":
            continue
        oid = el.attrib.get("OID")
        dom = (el.attrib.get("Domain") or "").strip().upper()
        if not dom or oid not in ig_domain:
            continue
        bucket = out.setdefault(dom, {})
        order = []
        for kid in el:
            if _local(kid.tag) != "ItemRef":
                continue
            io_oid = kid.attrib.get("ItemOID")
            nm = itemdef.get(io_oid)
            if nm:
                bucket[nm] = {"ItemOID": io_oid}
                order.append(nm)
        bucket["__order__"] = order
    return out, ""


# ───────────────────── V2 原生引擎统一入口 ─────────────────────

def run_scope(params):
    """三阶 scope 的服务端唯一实现（供 V2 原生引擎 run_envelope 调用）。

    2026-11-27 完整迁移：把工作台层 `_apply_scope()` 的 Tier2/3 追加逻辑上移到
    V2 引擎，工作台不再做任何本地 scope 计算。本函数保持与原工作台实现同语义：
    Tier2/3 各自的异常只记录到 scope_info，不阻断 Tier1 结果。

    入参 params:
        scope       dataset|source|submission（缺省 dataset）
        csv         SDTM 数据集文本（Tier2/3 均需要）
        raw_csv     raw 原始数据文本（Tier2 需要）
        domain      域代码
        studyid     研究 ID（可选，用于 STUDYID 一致性）
        define_xml  Define-XML 文本（Tier3 需要）
        artifacts   {名称: bool} 递交工件存在性声明（Tier3 可选）
        issues      Tier1 既有 issues（原样保留并追加本阶结果）

    返回: {"issues": [...], "scope": {tier, scope, label, tiers_run, ...}}
    """
    p = params if isinstance(params, dict) else {}
    issues = list(p.get("issues") or [])
    domain = str(p.get("domain") or "").strip().upper()
    sdtm_csv = str(p.get("csv") or "")
    scope = str(p.get("scope") or "dataset").strip().lower()
    rank = scope_rank(scope)
    info = {"tier": rank, "scope": scope,
            "label": SCOPE_LABELS.get(scope, SCOPE_LABELS["dataset"]),
            "tiers_run": [1]}
    if rank >= 2:
        try:
            src = check_source_scope(str(p.get("raw_csv") or ""), sdtm_csv, domain,
                                     studyid=str(p.get("studyid") or ""))
            issues.extend(src)
            info["tiers_run"].append(2)
            info["source_issues"] = len(src)
        except Exception as e:  # noqa: BLE001  与原工作台同口径：异常不阻断 Tier1
            info["source_error"] = "%s: %s" % (type(e).__name__, e)
    if rank >= 3:
        try:
            sub, checklist = check_submission_scope(
                sdtm_csv, domain, define_xml=str(p.get("define_xml") or ""),
                artifacts=p.get("artifacts") if isinstance(p.get("artifacts"), dict) else None)
            issues.extend(sub)
            info["tiers_run"].append(3)
            info["submission_issues"] = len(sub)
            info["submission_checklist"] = checklist
        except Exception as e:  # noqa: BLE001
            info["submission_error"] = "%s: %s" % (type(e).__name__, e)
    return {"issues": issues, "scope": info}
