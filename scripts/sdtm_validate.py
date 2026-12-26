#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sdtm_validate.py -- 已转换 SDTM 数据集的独立合规检查 + 报告 + 自动修复

用途：用户上传/指向已完成 SDTM 转换的数据集（CSV/TSV/JSON；XPT/XLSX 需可选依赖），
引擎按 SDTMIG v3.4 域参考 + CORE 40 规则子集 + 受控术语 + 模型级规则执行合规检查，
输出带行号的 issue 明细与 Markdown 报告；可自动修复确定性缺陷（补 DOMAIN/STUDYID、
去首尾空白、日期归一化、中文取值→CDISC CT）生成修复版数据集与修复日志。

复用（不重复造轮子）：
  sdtm_build: _read_raw_file / core_check(CORE 40 规则) / validate_model_rules /
              _load_domain_ref / _is_iso_dtc / _is_blank
  term_check: BUILTIN_CODELISTS / _codelist_ok（受控术语字典与判定）

检查层（rule_id 前缀 CG.VAL.* 为本模块聚合层，其余沿用 CORE/CG.MODEL 原编号）：
  CG.VAL.REQ-MISSING   必需变量（core=Req）整列缺失（Error；DOMAIN/STUDYID 可自动补）
  CG.VAL.KEY-DUP       域键（domain keys）组合重复（Error）
  CG.VAL.EXTRA-VAR     非域参考内的额外变量（Info；SDTM 建议以 SUPPQUAL 承载）
  CG.VAL.DTC-FMT       --DTC/--DT/--DTM 非 ISO 8601（Error；无歧义格式可自动修）
  CG.VAL.CT            受控术语取值违规（Error；内置中文→CT 映射可自动修）
  CG.VAL.VL-CT        值级受控术语违规（Define 算子：ValueListDef，按 where 子句生效）
  CG.VAL.COL-ORDER    列相对顺序偏离域参考（Varorder 算子；Notice）
  CG.VAL.CROSS-DSET   跨数据集引用完整性（Lookup 算子；IDVARVAL↔父域--SEQ）
  CORE-001..040        sdtm_build.core_check 单域规则子集（结构/一致性）
  CG.MODEL.*           sdtm_build.validate_model_rules 模型级规则

用法：
  python sdtm_validate.py --input ae_sdtm.csv
  python sdtm_validate.py --input ae_sdtm.csv --domain AE --report report.md
  python sdtm_validate.py --input ae_sdtm.csv --fix ae_fixed.csv --studyid ST-WB --fix-log fixes.json
  python sdtm_validate.py --input ae_sdtm.csv --json

退出码：0 无 Error/Warning；1 存在 Error/Warning；2 输入错误（文件不存在/域无法识别）。
"""
import argparse
import csv
import json
import os
import re
import sys
import datetime

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# 镜像单源化：引擎脚本唯一副本在 adapters/coze/scripts，这里引导 sys.path
_COZE_SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             'adapters', 'coze', 'scripts')
if _COZE_SCRIPTS not in sys.path:
    sys.path.insert(0, _COZE_SCRIPTS)
from sdtm_build import (  # noqa: E402
    _read_raw_file, core_check, validate_model_rules, _load_domain_ref,
    _is_iso_dtc, _is_blank, _load_value_level_rules, _parse_codelist,
)
import term_check as tc  # noqa: E402
from _refs import ref_path  # noqa: E402

VERSION = "1.4.0"

# ---------------------------------------------------------------- 常量
# 中文取值 → CDISC CT（高频子集；按 (变量, 归一化原值) 索引）
ZH_CT_MAP = {
    ("SEX", "男"): "M", ("SEX", "女"): "F",
    ("RACE", "亚洲"): "ASIAN", ("RACE", "白人"): "WHITE",
    ("RACE", "黑人"): "BLACK OR AFRICAN AMERICAN",
    ("ETHNIC", "西班牙裔"): "HISPANIC OR LATINO",
    ("ETHNIC", "非西班牙裔"): "NOT HISPANIC OR LATINO",
    ("AEREL", "不相关"): "NOT RELATED",
    ("AEREL", "可能相关"): "POSSIBLY RELATED",
    ("AEREL", "肯定相关"): "RELATED",
    ("AEACN", "不停药"): "DOSE NOT CHANGED",
    ("AEACN", "暂停用药"): "DOSE INTERRUPTED",
    ("AEACN", "剂量减量"): "DOSE REDUCED",
    ("AEACN", "永久停药"): "DRUG WITHDRAWN",
    ("AEOUT", "已恢复"): "RECOVERED/RESOLVED",
    ("AEOUT", "未恢复"): "NOT RECOVERED/NOT RESOLVED",
    ("AESEV", "轻度"): "MILD", ("AESEV", "中度"): "MODERATE", ("AESEV", "重度"): "SEVERE",
    ("EXROUTE", "口服"): "ORAL",
    ("AESER", "是"): "Y", ("AESER", "否"): "N",
    ("NY", "是"): "Y", ("NY", "否"): "N",
    ("AGEU", "岁"): "YEARS", ("AGEU", "年"): "YEARS", ("AGEU", "月"): "MONTHS",
    ("AGEU", "天"): "DAYS", ("AGEU", "小时"): "HOURS",
}

# 无歧义日期归一化：YYYY/M/D、YYYY.MM.DD、YYYYMMDD → YYYY-MM-DD
_RE_D_SLASH = re.compile(r"^(\d{4})[/\.](\d{1,2})[/\.](\d{1,2})$")
_RE_D_COMPACT = re.compile(r"^(\d{4})(\d{2})(\d{2})$")


def _norm_val(v):
    s = "" if v is None else str(v)
    return s.strip()


def _norm_key(v):
    return _norm_val(v).upper()


def fix_iso_date(v):
    """无歧义日期归一化；不可修返回 None。"""
    s = _norm_val(v)
    if not s:
        return None
    m = _RE_D_SLASH.match(s)
    if m:
        return "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3)))
    m = _RE_D_COMPACT.match(s)
    if m:
        return "-".join(m.groups())
    return None


def is_dtc_var(name):
    return bool(re.match(r"^[A-Z]{2}(DTC|DT|DTM|DTIM)$", name)) or name.endswith("DTC") \
        or name.endswith("DT") or name.endswith("DTM")


def make_issue(rule_id, domain, variable, severity, message, row=None,
               usubjid="", suggestion="", fixable=False, message_en="",
               suggestion_en=""):
    return {
        "rule_id": rule_id, "domain": domain, "variable": variable,
        "severity": severity, "message": message, "row": row,
        "usubjid": usubjid, "suggestion": suggestion, "fixable": fixable,
        "message_en": message_en, "suggestion_en": suggestion_en,
    }


# ---------------------------------------------------------------- 域识别
def detect_domain(path, rows, explicit=None):
    """域识别：--domain > DOMAIN 列众数 > 文件名 stem 首段匹配域参考。"""
    if explicit:
        d = explicit.strip().upper()
        try:
            _load_domain_ref(d)
            return d, "explicit"
        except Exception:
            return None, "explicit(%s) 无域参考" % d
    if rows:
        vals = [_norm_key(r.get("DOMAIN")) for r in rows if _norm_key(r.get("DOMAIN"))]
        if vals:
            best, n = max(((v, vals.count(v)) for v in set(vals)), key=lambda x: x[1])
            if n >= max(1, len(vals) // 2):
                try:
                    _load_domain_ref(best)
                    return best, "DOMAIN column majority"
                except Exception:
                    pass
    stem = os.path.splitext(os.path.basename(path))[0]
    cand = re.split(r"[_\-.]", stem)[0].upper()
    try:
        _load_domain_ref(cand)
        return cand, "filename stem"
    except Exception:
        return None, "filename(%s)" % cand


# ---------------------------------------------------------------- 检查层
def check_req_vars(header, domain, studyid):
    ref = _load_domain_ref(domain)
    issues = []
    hset = {h.strip().upper() for h in header}
    for v in ref.get("variables", []):
        if v.get("core") == "Req" and v["name"] not in hset:
            fixable = v["name"] == "DOMAIN" or (v["name"] == "STUDYID" and bool(studyid))
            sug = ("自动补常量列 DOMAIN=%s" % domain) if v["name"] == "DOMAIN" \
                else (("自动补常量列 STUDYID=%s（--studyid）" % studyid) if v["name"] == "STUDYID"
                      else "需从源数据派生，无法自动修复")
            issues.append(make_issue("CG.VAL.REQ-MISSING", domain, v["name"], "Error",
                                     "必需变量 %s（%s）整列缺失" % (v["name"], v.get("label", "")),
                                     suggestion=sug, fixable=fixable,
                                     message_en="Required variable %s (%s) entirely missing"
                                                % (v["name"], v.get("label", ""))))
    return issues


def check_extra_vars(header, domain):
    ref = _load_domain_ref(domain)
    known = {v["name"].upper() for v in ref.get("variables", [])}
    extra = [h for h in header if h.strip() and h.strip().upper() not in known]
    if extra:
        return [make_issue("CG.VAL.EXTRA-VAR", domain, ",".join(extra), "Info",
                           "%d 个变量不在 %s 域参考内（%s）" % (len(extra), domain, ", ".join(extra[:8])),
                           suggestion="SDTM 惯例：非标准变量应以 SUPPQUAL 数据集承载",
                           message_en="%d variables not in %s domain reference (%s)"
                                      % (len(extra), domain, ", ".join(extra[:8])),
                           suggestion_en="SDTM convention: non-standard variables should be carried in a SUPPQUAL dataset")]
    return []


def check_keys(rows, header, domain):
    ref = _load_domain_ref(domain)
    keys = ref.get("keys") or []
    hset = {h.strip().upper() for h in header}
    if not keys or not all(k in hset for k in keys):
        return []
    issues = []
    seen = {}
    for i, r in enumerate(rows, start=1):
        kv = tuple(_norm_val(r.get(k)) for k in keys)
        if any(kv):
            seen.setdefault(kv, []).append(i)
    for kv, rs in seen.items():
        if len(rs) > 1:
            issues.append(make_issue(
                "CG.VAL.KEY-DUP", domain, ", ".join(keys), "Error",
                "键组合 %s 重复于数据行 %s（%d 行）" % (dict(zip(keys, kv)),
                                               ",".join(map(str, rs)), len(rs)),
                row=rs[0], suggestion="核对 --SEQ 序号是否遗漏/错位；键重复不可自动修复",
                message_en="Key combination %s duplicated at rows %s (%d rows)"
                           % (dict(zip(keys, kv)), ",".join(map(str, rs)), len(rs)),
                suggestion_en="Check whether --SEQ numbering is missing or misaligned; key duplication cannot be auto-fixed"))
    return issues


def check_dates(rows, header, domain):
    issues = []
    dtc_cols = [h for h in header if is_dtc_var(h.strip().upper())]
    for col in dtc_cols:
        for i, r in enumerate(rows, start=1):
            v = _norm_val(r.get(col))
            if not v or _is_iso_dtc(v):
                continue
            fixed = fix_iso_date(v)
            issues.append(make_issue(
                "CG.VAL.DTC-FMT", domain, col, "Error",
                "%s 取值 %r 不符合 ISO 8601（YYYY-MM-DD[Thh:mm[:ss]]，允许部分日期）" % (col, v),
                row=i, suggestion=("可自动归一为 %s" % fixed) if fixed else "格式无法无歧义自动归一，请人工核对",
                fixable=bool(fixed),
                message_en="%s value %r does not conform to ISO 8601 (YYYY-MM-DD[Thh:mm[:ss]], partial dates allowed)" % (col, v),
                suggestion_en=("Can be auto-normalized to %s" % fixed) if fixed else "Format cannot be unambiguously auto-normalized; manual review required"))
    return issues


def check_ct(rows, header, domain):
    issues = []
    hset = [h.strip().upper() for h in header]
    for var in dict.fromkeys(hset):
        cl = tc.BUILTIN_CODELISTS.get(var)
        if not cl:
            continue
        numeric = (var == "VISITNUM")
        cl_u = {_norm_key(c) for c in cl}
        for i, r in enumerate(rows, start=1):
            v = _norm_val(r.get(var))
            if not v:
                continue
            if _norm_key(v) in cl_u:
                continue
            mapped = ZH_CT_MAP.get((var, v)) or ZH_CT_MAP.get((var, _norm_key(v)))
            issues.append(make_issue(
                "CG.VAL.CT", domain, var, "Error",
                "%s 取值 %r 不在受控术语 %s 内（允许：%s）" % (var, v, var, "; ".join(cl[:6]) + ("…" if len(cl) > 6 else "")),
                row=i, suggestion=("可自动映射为 %r" % mapped) if mapped else "请核对术语字典或人工修正",
                fixable=bool(mapped),
                message_en="%s value %r not in controlled terminology %s (allowed: %s)"
                           % (var, v, var, "; ".join(cl[:6]) + ("…" if len(cl) > 6 else "")),
                suggestion_en=("Can be auto-mapped to %r" % mapped) if mapped else "Check the terminology dictionary or fix manually"))
    return issues


def check_value_level(rows, header, domain):
    """Define 算子（ValueListDef 等价）：值级受控术语按 where 子句生效。

    与 P21 Define 算子功能相同——同一结果变量的允许值集取决于另一分类变量的
    取值——但完全用 ct-sdtm 自有代码实现（不复用 P21 私有实现）。值级规则见
    references/value_level_rules.json（{domain: {variable: [{where_var,
    where_val, codelist, label}]}}）。codelist 为占位引用（如 (LAB_UNIT)）时按
    自由单位处理，不强制校验。where_val='*' 为通配默认规则，具体值优先。
    """
    issues = []
    vl = _load_value_level_rules(domain)
    if not vl:
        return issues
    hset = {h.strip().upper() for h in header}
    for var, rules in vl.items():
        if var not in hset:
            continue
        for i, r in enumerate(rows, start=1):
            v = _norm_val(r.get(var))
            if not v:
                continue
            # 选定 where 子句命中的规则：具体值优先于通配 '*'
            chosen = None
            for rule in rules:
                wvar = rule.get("where_var", "")
                wval = str(rule.get("where_val", "*"))
                if wval == "*":
                    if chosen is None:
                        chosen = rule
                else:
                    rv = _norm_key(r.get(wvar)) if wvar else ""
                    if rv == _norm_key(wval):
                        chosen = rule
                        break
            if chosen is None:
                continue
            clist = _parse_codelist(chosen.get("codelist", ""))
            if not clist:
                continue  # 占位自由单位（如 (LAB_UNIT)），不强制
            if _norm_key(v) in {_norm_key(c) for c in clist}:
                continue
            wvar = chosen.get("where_var", "")
            wval = r.get(wvar, "") if wvar else "*"
            issues.append(make_issue(
                "CG.VAL.VL-CT", domain, var, "Error",
                "%s（%s=%s）取值 %r 不在值级受控术语 %s 内（允许：%s）" % (
                    var, wvar, wval, v, var,
                    "; ".join(clist[:6]) + ("…" if len(clist) > 6 else "")),
                row=i,
                suggestion="请核对 Define-XML ValueListDef 值级术语或人工修正",
                fixable=False,
                message_en="%s (where %s=%s) value %r not in value-level controlled terminology %s (allowed: %s)"
                           % (var, wvar, wval, v, var, "; ".join(clist[:6]) + ("…" if len(clist) > 6 else "")),
                suggestion_en="Check the Define-XML ValueListDef value-level terminology or fix manually"))
    return issues


def check_var_order(header, domain):
    """Varorder 算子：数据集列相对顺序 vs 域参考变量顺序。

    与 P21 Varorder 算子功能相同——校验变量在数据集中出现顺序是否符合标准 /
    Define-XML 约定——但用 ct-sdtm 自有代码实现。SDTMIG 不强制列物理顺序，故
    偏离仅为 Warning；参考顺序取自域 JSON variables（SDTMIG v3.4 顺序）。
    """
    issues = []
    try:
        ref = _load_domain_ref(domain)
        ref_vars = [v.get("name") for v in ref.get("variables", []) if v.get("name")]
    except Exception:
        return issues
    if not ref_vars:
        return issues
    hup = [h.strip().upper() for h in header]
    present_ref = [rv for rv in ref_vars if rv in set(hup)]
    if len(present_ref) < 2:
        return issues
    actual = [rv for rv in hup if rv in set(present_ref)]
    if actual != present_ref:
        issues.append(make_issue(
            "CG.VAL.COL-ORDER", domain, ",".join(present_ref), "Notice",
            "%s 域列顺序与 SDTMIG 参考不一致：参考 %s；实际 %s" % (
                domain, ",".join(present_ref), ",".join(actual)),
            message_en="%s column order differs from SDTMIG reference: reference %s; actual %s"
                       % (domain, ",".join(present_ref), ",".join(actual))))
    return issues
    """加载域参考 metadata，返回 dict。"""
    base = ref_path('domains', f'{domain.lower()}.json')
    if os.path.exists(base):
        try:
            return json.load(open(base, encoding='utf-8'))
        except Exception:
            pass
    return {}


def check_properties(rows, header, domain):
    """Property 算子：数据集级属性校验（P21 Property 同构）。

    校验：记录数 > 0、SAS 域名唯一、变量数匹配域参考。
    """
    issues = []
    ref = _load_domain_ref(domain)
    expected_vars = [v['name'] for v in ref.get('variables', [])]
    header_set = {h.strip().upper() for h in header}

    # 1. 记录数 > 0
    if len(rows) == 0:
        issues.append(make_issue(
            "CG.PROP.001", domain, "", "Error",
            "%s 域数据集为空（0 条记录），无法通过 SDTMIG 验证" % domain,
            message_en="%s domain dataset is empty (0 records); SDTMIG validation cannot pass" % domain))

    # 2. 变量数匹配（仅在有域参考时检查）
    if expected_vars:
        exp_set = {v.upper() for v in expected_vars}
        missing_mandatory = [v for v in exp_set - header_set
                            if any(vv['name'] == v and vv.get('core') in ('Req', 'Required')
                                  for vv in ref.get('variables', []))]
        if missing_mandatory:
            issues.append(make_issue(
                "CG.PROP.002", domain, ",".join(missing_mandatory), "Warning",
                "%s 域缺少 %d 个 Required/Expected 变量：%s" % (
                    domain, len(missing_mandatory), ",".join(missing_mandatory)),
                message_en="%s domain missing %d Required/Expected variables: %s"
                           % (domain, len(missing_mandatory), ",".join(missing_mandatory))))

    # 3. SAS 域名唯一性（域参考 SASDatasetName 字段）
    sas_name = ref.get('SASDatasetName') or ref.get('name', domain)
    if sas_name and sas_name.upper() != domain.upper():
        issues.append(make_issue(
            "CG.PROP.003", domain, "", "Notice",
            "%s 域 SASDatasetName 建议为 %s（当前 %s）" % (domain, domain, sas_name),
            message_en="%s domain SASDatasetName should be %s (current %s)" % (domain, domain, sas_name)))

    return issues


def check_var_length(rows, header, domain):
    """Varlength 算子：变量值长度不超过域参考声明（P21 Varlength 同构）。"""
    issues = []
    ref = _load_domain_ref(domain)
    ref_vars = {v['name'].upper(): v for v in ref.get('variables', []) if 'length' in v}
    if not ref_vars:
        return issues

    for r in rows:
        for var, vmeta in ref_vars.items():
            val = r.get(var)
            if val is None:
                continue
            max_len = vmeta.get('length', 0)
            if max_len and len(str(val)) > max_len:
                issues.append(make_issue(
                    "CG.VARLEN.001", domain, var, "Warning",
                    "%s.%s 值长度 %d 超过域参考声明长度 %d：'%s'" % (
                        domain, var, len(str(val)), max_len, str(val)[:30]),
                    usubjid=r.get('USUBJID', ''),
                    message_en="%s.%s value length %d exceeds declared length %d in domain reference: '%s'"
                               % (domain, var, len(str(val)), max_len, str(val)[:30])))
    return issues


def check_cross_dataset(rows, header, domain, sibling_domains=None):
    """Lookup 算子：跨数据集引用完整性（P21 Lookup 同构）。

    校验 SUPPQUAL 域中 IDVARVAL 引用的变量值必须存在于父域（IDVAR 列）。
    sibling_domains: dict {domain_name: [rows]} — 同行数据集中其他域的数据。
    """
    issues = []
    if not sibling_domains:
        return issues

    # 仅对 SUPP<DOM> 域执行
    if not domain.upper().startswith('SUPP') or len(domain) <= 4:
        return issues

    parent_domain = domain[4:].upper()  # SUPPAE → AE
    parent_rows = sibling_domains.get(parent_domain)
    if not parent_rows:
        return issues

    # 收集父域所有 IDVARVAL 引用的 IDVAR 列值
    idvar_vals = set()
    for r in parent_rows:
        for k, v in r.items():
            if k.upper().endswith('SEQ') or k.upper() in ('USUBJID',):
                if v is not None:
                    idvar_vals.add(str(v).strip())

    # 检查 SUPPQUAL 的 IDVARVAL 是否存在于父域
    for r in rows:
        idvarval = r.get('IDVARVAL')
        idvar = r.get('IDVAR', '').strip().upper()
        if idvarval is None or str(idvarval).strip() == '':
            continue
        val_str = str(idvarval).strip()
        if val_str and val_str not in idvar_vals:
            issues.append(make_issue(
                "CG.VAL.CROSS-DSET", domain, "IDVARVAL", "Error",
                "%s.IDVARVAL='%s'（引用 %s 域 %s 列）在父域 %s 中不存在" % (
                    domain, val_str, parent_domain, idvar, parent_domain),
                usubjid=r.get('USUBJID', ''),
                suggestion="确认 SUPPQUAL 引用值在父域中存在（Lookup 算子：跨域引用完整性）",
                message_en="%s.IDVARVAL='%s' (referencing %s column of %s domain) not found in parent domain %s"
                           % (domain, val_str, parent_domain, idvar, parent_domain),
                suggestion_en="Confirm the SUPPQUAL referenced value exists in the parent domain (Lookup operator: cross-domain referential integrity)"))

    return issues


def validate_dataset(path, rows, header, domain, studyid=None, sibling_domains=None,
                     on_issue=None):
    """聚合全部检查层，返回 (issues, meta)。

    on_issue(list) 可选回调：每批检查完成后调用（流式诊断 API，对齐 P21
    Consumer<Diagnostic> 模式；不传时行为不变，向后兼容）。
    """
    issues = []
    def _run(batch):
        if batch:
            issues.extend(batch)
            if on_issue:
                on_issue(batch)
    _run(check_req_vars(header, domain, studyid))
    _run(check_keys(rows, header, domain))
    _run(check_dates(rows, header, domain))
    _run(check_ct(rows, header, domain))
    _run(check_extra_vars(header, domain))
    _run(check_value_level(rows, header, domain))
    _run(check_var_order(header, domain))
    _run(check_properties(rows, header, domain))
    _run(check_var_length(rows, header, domain))
    _run(check_cross_dataset(rows, header, domain, sibling_domains))
    # CORE 40 规则子集（复用映射引擎校验）
    core_rows = [{k.strip().upper(): v for k, v in r.items()} for r in rows]
    core_issues = list(core_check(core_rows, domain))
    if core_issues:
        for it in core_issues:
            issues.append(make_issue(it.get("rule_id", ""), domain,
                                     it.get("variable", ""), it.get("severity", "Warning"),
                                     it.get("message", ""), usubjid=it.get("usubjid", "")))
        if on_issue:
            on_issue([make_issue(it.get("rule_id", ""), domain,
                                  it.get("variable", ""), it.get("severity", "Warning"),
                                  it.get("message", ""), usubjid=it.get("usubjid", ""))
                     for it in core_issues])
    # 模型级规则（构造最小 summary）
    try:
        model_issues = list(validate_model_rules({domain: {"fields": [h.strip().upper() for h in header],
                                                           "rows_data": core_rows}}))
        if model_issues:
            for it in model_issues:
                issues.append(make_issue(it.get("rule_id", ""), domain,
                                         it.get("variable", ""), it.get("severity", "Warning"),
                                         it.get("message", "")))
            if on_issue:
                on_issue([make_issue(it.get("rule_id", ""), domain,
                                      it.get("variable", ""), it.get("severity", "Warning"),
                                      it.get("message", ""))
                         for it in model_issues])
    except Exception:
        pass
    meta = {
        "file": os.path.basename(path), "domain": domain,
        "rows": len(rows), "variables": len(header),
        "checked_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "engine": "ct-sdtm %s (CORE subset + CT + model rules)" % VERSION,
    }
    return issues, meta


# ---------------------------------------------------------------- 自动修复
def apply_fixes(rows, header, domain, studyid=None):
    """对确定性缺陷生成修复版数据集。返回 (fixed_rows, fixed_header, fixes)。"""
    hset = {h.strip().upper() for h in header}
    fixed_header = [h.strip() for h in header]
    add_cols = []
    if "DOMAIN" not in hset:
        add_cols.append("DOMAIN")
    if "STUDYID" not in hset and studyid:
        add_cols.append("STUDYID")
    fixed_header += add_cols

    dtc_cols = [h for h in fixed_header if is_dtc_var(h.strip().upper())]
    fixes = []

    def _rec(i, var, before, after, rule):
        fixes.append({"row": i, "variable": var, "before": before, "after": after, "rule_id": rule})

    fixed_rows = []
    for i, r in enumerate(rows, start=1):
        nr = {}
        for col in fixed_header:
            if col in add_cols:
                nr[col] = domain if col == "DOMAIN" else (studyid or "")
                if r.get(col):
                    nr[col] = _norm_val(r.get(col))
                continue
            v = r.get(col, "")
            s = _norm_val(v)
            up = col.strip().upper()
            if s != str(v):
                _rec(i, col, v, s, "CG.VAL.TRIM")
            if up in ("DOMAIN", "STUDYID") and s:
                continue  # 常量列已有值则不改
            if up == "DOMAIN" and not s:
                _rec(i, col, s, domain, "CORE-001")
                s = domain
            elif up == "STUDYID" and not s and studyid:
                _rec(i, col, s, studyid, "CORE-003")
                s = studyid
            if col in dtc_cols and s and not _is_iso_dtc(s):
                f = fix_iso_date(s)
                if f:
                    _rec(i, col, s, f, "CG.VAL.DTC-FMT")
                    s = f
            mapped = ZH_CT_MAP.get((up, s)) or ZH_CT_MAP.get((up, s.upper()))
            if mapped and mapped.upper() != s.upper():
                _rec(i, col, s, mapped, "CG.VAL.CT")
                s = mapped
            nr[col] = s
        fixed_rows.append(nr)
    return fixed_rows, fixed_header, fixes


def write_csv(path, rows, header):
    with open(path, "w", newline="", encoding="utf-8") as w:
        wcsv = csv.DictWriter(w, fieldnames=header, extrasaction="ignore")
        wcsv.writeheader()
        wcsv.writerows(rows)


# ---------------------------------------------------------------- 报告
def render_report(meta, issues, fixes, fix_path=None, max_rows=200):
    sev = {"Error": 0, "Warning": 0, "Info": 0}
    for it in issues:
        sev[it["severity"]] = sev.get(it["severity"], 0) + 1
    rule_counts = {}
    for it in issues:
        rule_counts[it["rule_id"]] = rule_counts.get(it["rule_id"], 0) + 1
    L = []
    L.append("# SDTM 合规检查报告")
    L.append("")
    L.append("| 项目 | 值 |")
    L.append("| --- | --- |")
    L.append("| 数据集 | %s |" % meta["file"])
    L.append("| 域 | %s |" % meta["domain"])
    L.append("| 行数 / 变量数 | %d / %d |" % (meta["rows"], meta["variables"]))
    L.append("| 检查引擎 | %s |" % meta["engine"])
    L.append("| 检查时间 | %s |" % meta["checked_at"])
    L.append("")
    L.append("## 摘要")
    L.append("")
    L.append("Error **%d** / Warning **%d** / Info **%d**；命中规则：%s" % (
        sev["Error"], sev["Warning"], sev["Info"],
        ", ".join("%s×%d" % (k, v) for k, v in sorted(rule_counts.items())) or "无"))
    L.append("")
    if issues:
        L.append("## Issues 明细（前 %d 条）" % max_rows)
        L.append("")
        L.append("| # | Rule | Variable | Row | Severity | Message | Suggestion | 可自动修 |")
        L.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for i, it in enumerate(issues[:max_rows], start=1):
            L.append("| %d | %s | %s | %s | %s | %s | %s | %s |" % (
                i, it["rule_id"], it["variable"], it["row"] if it["row"] else "—",
                it["severity"], it["message"].replace("|", "\\|"),
                (it["suggestion"] or "—").replace("|", "\\|"),
                "是" if it["fixable"] else "否"))
        if len(issues) > max_rows:
            L.append("")
            L.append("> 其余 %d 条 issue 略，完整清单见 --json 输出。" % (len(issues) - max_rows))
    else:
        L.append("## 摘要")
        L.append("")
        L.append("未发现违规。")
    if fix_path is not None:
        L.append("")
        L.append("## 自动修复")
        L.append("")
        L.append("修复输出：`%s`；共 %d 处修改。" % (os.path.basename(fix_path), len(fixes)))
        if fixes:
            L.append("")
            L.append("| Row | Variable | Before | After | Rule |")
            L.append("| --- | --- | --- | --- | --- |")
            for f in fixes[:100]:
                L.append("| %s | %s | %s | %s | %s |" % (
                    f["row"], f["variable"], f["before"], f["after"], f["rule_id"]))
    L.append("")
    L.append("> 未覆盖项：跨域关系（RELREC/SUPPQUAL）、XPT 变量标签、Define-XML 值级完整校验；")
    L.append("> XPT/SAS7BDAT 读取依赖可选包（pyreadstat）。修复仅处理确定性缺陷，键重复等结构性问题需人工处理。")
    L.append("> CORE-004/005 字段集来自 references/domains/<code>.json 权威变量表（v1.2.4 起 Req+Exp / 全集分离），如与最新 SDTMIG v3.4 增补有出入，以 CDISC Library 为准。")
    return "\n".join(L)


# ---------------------------------------------------------------- 主流程
# ---------------------------------------------------------------------------
# 可复现性自检（v2.4.0 P0-2，ct-base §22.3 / §22.2：重生成 diff 比对）
# ---------------------------------------------------------------------------
# 对标 synthsdtm check.R 的 reproducibility 校验思路：同输入（raw + 参数）重跑
# 构建 → 与现存产物逐文件逐 cell diff；确定性管线应逐字节一致（时间戳类副产物
# audit_trail.json / *_manifest* 不参与比对）。
def repro_check(raw_dir, out_dir, domains, studyid='STUDY-001',
                spec_path=None, max_diffs_per_file=20):
    """重跑构建并与 out_dir 现存 sdtm_*.csv 逐 cell 比对。

    返回 envelope：
      {reproducible, compared_files, identical, mismatched, missing, added,
       details: {file: {status, diff_count, diffs: [{row, variable, before, after}]}},
       meta: {raw_dir, domains, studyid, engine_version}}
    """
    import tempfile
    import shutil
    import sdtm_build

    def _snapshot(d):
        snap = {}
        if not os.path.isdir(d):
            return snap
        for fn in sorted(os.listdir(d)):
            if fn.startswith('sdtm_') and fn.endswith('.csv'):
                with open(os.path.join(d, fn), encoding='utf-8-sig', newline='') as f:
                    snap[fn] = list(csv.reader(f))
        return snap

    baseline = _snapshot(out_dir)
    if not baseline:
        return {'reproducible': False, 'error': 'out_dir 无现存 sdtm_*.csv 可比对',
                'meta': {'out_dir': out_dir}}

    tmp = tempfile.mkdtemp(prefix='ct_sdtm_repro_')
    try:
        doms = [d.strip().upper() for d in domains.split(',') if d.strip()]
        sdtm_build.build_sdtm(raw_dir, tmp, doms, studyid=studyid, spec_path=spec_path)
        rebuilt = _snapshot(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    details = {}
    identical, mismatched, missing, added = 0, 0, 0, 0
    for fn, base_rows in sorted(baseline.items()):
        if fn not in rebuilt:
            mismatched += 1
            details[fn] = {'status': 'missing_in_rebuild', 'diff_count': 0, 'diffs': []}
            continue
        new_rows = rebuilt[fn]
        diffs = []
        if len(base_rows) != len(new_rows):
            diffs.append({'row': '-', 'variable': '<rowcount>',
                          'before': len(base_rows), 'after': len(new_rows)})
        for ri, (brow, nrow) in enumerate(zip(base_rows, new_rows)):
            if brow == nrow:
                continue
            for ci, (bv, nv) in enumerate(zip(brow, nrow)):
                if bv != nv:
                    var = brow[0] if ci < len(brow) and ri == 0 else \
                          (base_rows[0][ci] if ci < len(base_rows[0]) else f'col{ci}')
                    # 行号偏移：ri=0 是表头行，数据行从 1 计
                    diffs.append({'row': ri, 'variable': var,
                                  'before': bv, 'after': nv})
                    if len(diffs) >= max_diffs_per_file:
                        break
            if len(diffs) >= max_diffs_per_file:
                break
        if diffs:
            mismatched += 1
            details[fn] = {'status': 'mismatched', 'diff_count': len(diffs), 'diffs': diffs}
        else:
            identical += 1
            details[fn] = {'status': 'identical', 'diff_count': 0, 'diffs': []}
    for fn in rebuilt:
        if fn not in baseline:
            added += 1
            details[fn] = {'status': 'added_in_rebuild', 'diff_count': 0, 'diffs': []}

    return {
        'reproducible': (mismatched == 0 and missing == 0 and added == 0),
        'compared_files': len(baseline),
        'identical': identical, 'mismatched': mismatched,
        'missing': missing, 'added': added,
        'details': details,
        'meta': {'raw_dir': raw_dir, 'domains': domains, 'studyid': studyid,
                 'engine_version': getattr(sdtm_build, '_ENGINE_VERSION', 'unknown'),
                 'note': '时间戳类副产物（audit_trail.json 等）不参与比对'},
    }


# ---------------------------------------------------------------- S-03: 域级 QC 清单自动生成
def _scan_sdtm_datasets(data_dir):
    """扫描 data/ 下 *.csv 文件，识别 SDTM 数据集与域。

    返回 [(domain, path, rows, columns, size_bytes)]。
    """
    import glob
    datasets = []
    for fp in sorted(glob.glob(os.path.join(data_dir, "*.csv"))):
        fn = os.path.basename(fp)
        # 排除 issues/manifest/traceability 等非数据集文件
        if any(fn.startswith(p) for p in ("issues_", "manifest_", "traceability_", "output_")):
            continue
        try:
            with open(fp, encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f)
                header = next(reader, [])
                rows = sum(1 for _ in reader)
            size = os.path.getsize(fp)
            # 推断域名：从文件名或 DOMAIN 列
            domain = None
            stem = os.path.splitext(fn)[0].upper()
            # 排除 SUPP* 前缀
            if stem.startswith("SUPP") and len(stem) > 4:
                domain = stem[4:].upper()
            elif stem.startswith("SDTM_") and len(stem) > 5:
                domain = stem[5:].upper()
            elif stem in ("DM", "AE", "VS", "LB", "DS", "EX", "CM", "SV", "MH", "EG",
                         "IE", "PE", "FA", "RS", "TR", "TU", "AP", "CE", "DD", "DV",
                         "EC", "IS", "LB", "MB", "MI", "MO", "MS", "PC", "PP", "QS",
                         "RP", "SC", "SS", "TA", "TE", "TI", "TS", "TX", "VS"):
                domain = stem
            else:
                # 从 DOMAIN 列推断
                if "DOMAIN" in header and header.index("DOMAIN") < len(header):
                    # 重新读第一行数据
                    with open(fp, encoding="utf-8-sig", newline="") as f:
                        rdr = csv.DictReader(f)
                        row = next(rdr, {})
                        domain = (row.get("DOMAIN") or "").strip().upper()
            if not domain:
                domain = stem
            datasets.append((domain, fp, rows, len(header), size))
        except Exception:
            datasets.append((stem, fp, 0, 0, 0))
    return datasets


def generate_qc_inventory(data_dir, domains_filter=None):
    """S-03: 域级 QC 清单（SIM-ONC-001 对标：qc_sdtm_domain_inventory.R）。

    返回 envelope dict：
      {data_dir, domains: [{domain, path, rows, columns, size_bytes}],
       summary: {total_datasets, total_rows, by_domain: {domain: {count, total_rows}}}}
    """
    datasets = _scan_sdtm_datasets(data_dir)
    if domains_filter:
        dset = {d.strip().upper() for d in domains_filter.split(",") if d.strip()}
        datasets = [(d, p, r, c, s) for d, p, r, c, s in datasets if d.upper() in dset]

    by_domain = {}
    total_rows = 0
    for domain, path, rows, cols, size in datasets:
        total_rows += rows
        if domain not in by_domain:
            by_domain[domain] = {"count": 0, "total_rows": 0}
        by_domain[domain]["count"] += 1
        by_domain[domain]["total_rows"] += rows

    return {
        "generator": "ct-sdtm S-03 qc-inventory (SIM-ONC-001 对标：qc_sdtm_domain_inventory.R)",
        "data_dir": data_dir,
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "domains": [{"domain": d, "path": os.path.relpath(p, data_dir),
                      "rows": r, "columns": c, "size_bytes": s}
                     for d, p, r, c, s in datasets],
        "summary": {
            "total_datasets": len(datasets),
            "total_rows": total_rows,
            "by_domain": by_domain,
        },
    }


def qc_inventory_to_markdown(env):
    """S-03: envelope → 人读 Markdown 报告"""
    L = ["# SDTM Domain Inventory QC / 域级 QC 清单", ""]
    L.append("- 数据目录：%s" % env["data_dir"])
    L.append("- 生成时间：%s" % env["generated_at"])
    L.append("")
    s = env["summary"]
    L.append("## 摘要")
    L.append("")
    L.append("- 数据集总数：**%d**" % s["total_datasets"])
    L.append("- 总记录数：**%d**" % s["total_rows"])
    L.append("")
    L.append("## 域清单")
    L.append("")
    L.append("| 域 | 文件 | 行数 | 列数 | 大小 |")
    L.append("|---|---|---|---|---|")
    for d in sorted(env["domains"], key=lambda x: x["domain"]):
        sz = d["size_bytes"]
        sz_str = "%d B" % sz if sz < 1024 else "%.1f KB" % (sz / 1024)
        L.append("| %s | %s | %d | %d | %s |" % (
            d["domain"], d["path"], d["rows"], d["columns"], sz_str))
    L.append("")
    L.append("> 本清单由 ct-sdtm S-03 自动生成，对标 SIM-ONC-001 的 qc_sdtm_domain_inventory.R。")
    return "\n".join(L)


# ---------------------------------------------------------------- S-04: 项目 closeout 文档
def generate_closeout_summary(data_dir, outputs_dir=None, logs_dir=None, reports_dir=None, studyid=None):
    """S-04: 项目 closeout 摘要草稿（SIM-ONC-001 对标：project_v1_closeout_summary.md）。

    扫描 data/ + outputs/ + logs/ + reports/ 自动填充，生成 closeout 摘要草稿。
    """
    if outputs_dir is None:
        outputs_dir = os.path.join(os.path.dirname(data_dir), "outputs")
    if logs_dir is None:
        logs_dir = os.path.join(os.path.dirname(data_dir), "logs")
    if reports_dir is None:
        reports_dir = os.path.join(os.path.dirname(data_dir), "reports")

    # 收集产物清单
    artifacts = []
    for label, d in [("data", data_dir), ("outputs", outputs_dir), ("logs", logs_dir), ("reports", reports_dir)]:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if fn.startswith(".") or fn.endswith(".bak"):
                continue
            fp = os.path.join(d, fn)
            if os.path.isfile(fp):
                artifacts.append({
                    "category": label,
                    "path": os.path.relpath(fp, os.path.dirname(data_dir)),
                    "size_bytes": os.path.getsize(fp),
                })

    # 推断 STUDYID
    if not studyid:
        dm_path = os.path.join(data_dir, "dm.csv") or os.path.join(data_dir, "DM.csv")
        for cand in (os.path.join(data_dir, "dm.csv"), os.path.join(data_dir, "DM.csv"),
                     os.path.join(data_dir, "sdtm_dm.csv")):
            if os.path.exists(cand):
                try:
                    with open(cand, encoding="utf-8-sig", newline="") as f:
                        reader = csv.reader(f)
                        header = next(reader, [])
                        if "STUDYID" in header:
                            col = header.index("STUDYID")
                            for row in reader:
                                if len(row) > col and row[col]:
                                    studyid = row[col]
                                    break
                except Exception:
                    pass
            if studyid:
                break

    # 统计域
    domains = []
    for fn in sorted(os.listdir(data_dir)) if os.path.isdir(data_dir) else []:
        if fn.endswith(".csv") and not any(fn.startswith(p) for p in ("issues_", "manifest_", "traceability_", "output_")):
            stem = os.path.splitext(fn)[0].upper()
            if stem in ("DM", "AE", "VS", "LB", "DS", "EX", "CM", "SV", "MH", "EG",
                       "IE", "PE", "FA", "RS", "TR", "TU", "CE", "DD", "DV",
                       "EC", "IS", "MB", "MI", "MO", "MS", "PC", "PP", "QS",
                       "RP", "SC", "SS", "TA", "TE", "TI", "TS", "TX"):
                domains.append(stem)

    L = ["# Project Closeout Summary / 项目收尾摘要（草稿）", ""]
    L.append("> 本 closeout 为自动生成草稿，需经 PI/统计师人工签收后方可归档。")
    L.append("")
    L.append("## 基本信息")
    L.append("")
    L.append("- 研究编号：%s" % (studyid or "[待填写]"))
    L.append("- 生成时间：%s" % datetime.datetime.now().isoformat(timespec="seconds"))
    if domains:
        L.append("- 域清单：%s" % ", ".join(sorted(domains)))
    L.append("")
    L.append("## 产物清单")
    L.append("")
    if artifacts:
        L.append("| 类别 | 文件 | 大小 |")
        L.append("|---|---|---|")
        for a in sorted(artifacts, key=lambda x: (x["category"], x["path"])):
            sz = a["size_bytes"]
            sz_str = "%d B" % sz if sz < 1024 else "%.1f KB" % (sz / 1024)
            L.append("| %s | %s | %s |" % (a["category"], a["path"], sz_str))
    else:
        L.append("> 无产物文件（data/ + outputs/ + logs/ + reports/ 均为空）。")
    L.append("")
    L.append("## 版本变更与签收")
    L.append("")
    L.append("> [TBC] 人工签收字段：签收人 / 签收日期 / 备注")
    L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="已转换 SDTM 数据集合规检查 + 报告 + 自动修复 + 可复现性自检（零联网）")
    ap.add_argument("--input", help="SDTM 数据集（CSV/TSV/JSON；XPT/XLSX 需可选依赖）")
    ap.add_argument("--domain", help="显式指定域代码（默认自动识别）")
    ap.add_argument("--studyid", help="补 STUDYID 常量列时使用")
    ap.add_argument("--json", action="store_true", help="输出 JSON 结果到 stdout")
    ap.add_argument("--report", help="输出 Markdown 报告到指定路径")
    ap.add_argument("--fix", help="输出自动修复版数据集（CSV）")
    ap.add_argument("--fix-log", help="输出修复日志（JSON）")
    ap.add_argument("--repro-check", action="store_true",
                    help="可复现性自检（v2.4.0 §22.3）：用 --raw-dir/--out-dir 重跑构建并与现存产物逐 cell diff")
    ap.add_argument("--raw-dir", help="--repro-check 用：raw 数据目录")
    ap.add_argument("--out-dir", help="--repro-check 用：现存构建产物目录")
    ap.add_argument("--repro-domains", default="",
                    help="--repro-check 用：逗号分隔域清单（缺省=自动扫描 out_dir 现存 sdtm_*.csv 推断）")
    ap.add_argument("--repro-report", help="--repro-check 用：diff envelope 输出路径（JSON）")
    ap.add_argument("--fail-on", choices=["reject", "error", "warning", "notice", "info", "none"],
                    default=None,
                    help="CI 门禁阈值（v1.4.2 F2）：达到该严重级即退出码 1；"
                         "none=从不失败（仅报告）；缺省沿用 error 档（含 reject/error/warning）")
    ap.add_argument("--check-custom-rules", action="store_true",
                    help="校验自定义规则包 references/custom_rules.json（schema + 算子）后退出")
    # S-03: 域级 QC 清单自动生成（SIM-ONC-001 对标：qc_sdtm_domain_inventory.R）
    ap.add_argument("--qc-inventory", action="store_true",
                    help="S-03: 扫描 data/ 目录下的 SDTM 数据集，自动生成域清单 QC 报告（Markdown + JSON envelope）")
    ap.add_argument("--qc-inventory-domains", default="",
                    help="S-03: --qc-inventory 用：逗号分隔域清单（缺省=自动扫描 data/ 下 *.csv 推断）")
    ap.add_argument("--qc-inventory-out", help="S-03: --qc-inventory 用：报告输出路径（默认 stdout）")
    ap.add_argument("--qc-inventory-json", help="S-03: --qc-inventory 用：JSON envelope 输出路径")
    # S-04: 项目 closeout 文档（SIM-ONC-001 对标：project_v1_closeout_summary.md）
    ap.add_argument("--closeout", action="store_true",
                    help="S-04: 生成项目 closeout 摘要草稿（扫描 data/ + outputs/ + logs/ + reports/ 自动填充）")
    ap.add_argument("--closeout-out", help="S-04: --closeout 用：报告输出路径（默认 stdout）")
    ap.add_argument("--closeout-studyid", default="", help="S-04: --closeout 用：研究编号（缺省从 data/ 下 DM.csv 推断）")
    args = ap.parse_args(argv)

    # 可复现性自检（P0-2）：独立分支，不与 --input 校验混用
    if args.repro_check:
        if not args.raw_dir or not args.out_dir:
            print("[sdtm-validate] --repro-check 需要 --raw-dir 与 --out-dir", file=sys.stderr)
            return 2
        if not os.path.isdir(args.raw_dir) or not os.path.isdir(args.out_dir):
            print("[sdtm-validate] --raw-dir / --out-dir 目录不存在", file=sys.stderr)
            return 2
        domains = args.repro_domains
        if not domains:
            # 自动推断：仅精确匹配 sdtm_<domain>.csv（单段小写 token；
            # 排除 sdtm_supp_*.csv / sdtm_issues.csv 等非数据集文件）
            auto = sorted({fn[5:-4].upper() for fn in os.listdir(args.out_dir)
                           if (fn.startswith('sdtm_') and fn.endswith('.csv')
                               and '_' not in fn[5:-4] and fn[5:-4] != 'issues')})
            domains = ','.join(auto)
            if not domains:
                print("[sdtm-validate] out_dir 无 sdtm_*.csv，无法推断域清单", file=sys.stderr)
                return 2
        studyid = args.studyid
        if not studyid:
            # 从现存产物自动读原构建的 STUDYID（重跑须同 studyid 才可比）
            for fn in sorted(os.listdir(args.out_dir)):
                if fn.startswith('sdtm_') and fn.endswith('.csv') and '_' not in fn[5:-4]:
                    with open(os.path.join(args.out_dir, fn), encoding='utf-8-sig', newline='') as f:
                        rdr = csv.reader(f)
                        header = next(rdr, [])
                        if 'STUDYID' in header:
                            col = header.index('STUDYID')
                            for row in rdr:
                                if len(row) > col and row[col]:
                                    studyid = row[col]
                                    break
                    if studyid:
                        break
        env = repro_check(args.raw_dir, args.out_dir, domains, studyid=studyid or 'STUDY-001')
        if args.repro_report:
            with open(args.repro_report, 'w', encoding='utf-8') as w:
                json.dump(env, w, ensure_ascii=False, indent=2)
        tag = 'PASS' if env.get('reproducible') else 'FAIL'
        print("[repro-check] %s | 比对 %d 个文件：identical=%d mismatched=%d added=%d" % (
            tag, env.get('compared_files', 0), env.get('identical', 0),
            env.get('mismatched', 0), env.get('added', 0)))
        for fn, d in sorted(env.get('details', {}).items()):
            if d['status'] != 'identical':
                print("  [%s] %s (diff=%d)" % (d['status'], fn, d['diff_count']))
                for diff in d['diffs'][:5]:
                    print("    row=%s %s: %r → %r" % (diff['row'], diff['variable'],
                                                      diff['before'], diff['after']))
        if args.repro_report:
            print("[repro-check] envelope 已写入 %s" % args.repro_report)
        return 0 if env.get('reproducible') else 1

    # S-03: 域级 QC 清单自动生成（SIM-ONC-001 对标：qc_sdtm_domain_inventory.R）
    if args.qc_inventory:
        data_dir = os.path.join(os.getcwd(), "data")
        if not os.path.isdir(data_dir):
            print("[sdtm-validate] data/ 目录不存在，无法生成 QC inventory", file=sys.stderr)
            return 2
        env = generate_qc_inventory(data_dir, domains_filter=args.qc_inventory_domains)
        md = qc_inventory_to_markdown(env)
        if args.qc_inventory_out:
            with open(args.qc_inventory_out, "w", encoding="utf-8") as w:
                w.write(md)
            print("[sdtm-validate] QC inventory -> %s" % args.qc_inventory_out)
        else:
            print(md)
        if args.qc_inventory_json:
            with open(args.qc_inventory_json, "w", encoding="utf-8") as w:
                json.dump(env, w, ensure_ascii=False, indent=2)
            print("[sdtm-validate] QC inventory JSON -> %s" % args.qc_inventory_json)
        return 0

    # S-04: 项目 closeout 文档（SIM-ONC-001 对标：project_v1_closeout_summary.md）
    if args.closeout:
        data_dir = os.path.join(os.getcwd(), "data")
        if not os.path.isdir(data_dir):
            print("[sdtm-validate] data/ 目录不存在，无法生成 closeout", file=sys.stderr)
            return 2
        md = generate_closeout_summary(data_dir, studyid=args.closeout_studyid)
        if args.closeout_out:
            with open(args.closeout_out, "w", encoding="utf-8") as w:
                w.write(md)
            print("[sdtm-validate] closeout -> %s" % args.closeout_out)
        else:
            print(md)
        return 0

    # 自定义规则包校验（v1.4.2 C1）：前置拦截配置缺陷
    if args.check_custom_rules:
        try:
            import sdtm_build
            errs = sdtm_build.validate_custom_rules()
        except Exception as e:
            print("[sdtm-validate] 规则包校验失败: %s" % e, file=sys.stderr)
            return 2
        rules = sdtm_build.load_custom_rules()
        if errs:
            print("[sdtm-validate] 自定义规则包校验未通过（%d 项）：" % len(errs))
            for e in errs:
                print("  - " + e)
            return 1
        print("[sdtm-validate] 自定义规则包校验通过（%d 条规则，算子与 schema 均合法）" % len(rules))
        return 0

    if not args.input:
        ap.error("需要 --input（或用 --check-custom-rules 校验规则包）")
    if not os.path.isfile(args.input):
        print("[sdtm-validate] 输入文件不存在: %s" % args.input, file=sys.stderr)
        return 2
    try:
        rows = _read_raw_file(args.input)
    except Exception as e:
        print("[sdtm-validate] 读取失败（XPT/XLSX 需安装 pyreadstat/pandas）: %s" % e, file=sys.stderr)
        return 2
    if not rows:
        print("[sdtm-validate] 数据集为空: %s" % args.input, file=sys.stderr)
        return 2
    header = list(rows[0].keys())
    domain, how = detect_domain(args.input, rows, args.domain)
    if not domain:
        print("[sdtm-validate] 无法识别域（%s）；请用 --domain 显式指定" % how, file=sys.stderr)
        return 2

    issues, meta = validate_dataset(args.input, rows, header, domain, studyid=args.studyid)
    meta["domain_detected_by"] = how

    fix_path = None
    fixes = []
    if args.fix:
        fixed_rows, fixed_header, fixes = apply_fixes(rows, header, domain, studyid=args.studyid)
        write_csv(args.fix, fixed_rows, fixed_header)
        fix_path = args.fix
        if args.fix_log:
            with open(args.fix_log, "w", encoding="utf-8") as w:
                json.dump({"meta": meta, "fix_count": len(fixes), "fixes": fixes},
                          w, ensure_ascii=False, indent=2)

    if args.report:
        with open(args.report, "w", encoding="utf-8") as w:
            w.write(render_report(meta, issues, fixes, fix_path=fix_path))

    if args.json:
        print(json.dumps({"meta": meta, "summary": {
            "reject": sum(1 for i in issues if i["severity"] == "Reject"),
            "error": sum(1 for i in issues if i["severity"] == "Error"),
            "warning": sum(1 for i in issues if i["severity"] == "Warning"),
            "notice": sum(1 for i in issues if i["severity"] == "Notice"),
            "info": sum(1 for i in issues if i["severity"] == "Info"),
        }, "issues": issues, "fixes": fixes}, ensure_ascii=False, indent=2))
    else:
        sev = {"Reject": 0, "Error": 0, "Warning": 0, "Notice": 0, "Info": 0}
        for it in issues:
            sev[it["severity"]] = sev.get(it["severity"], 0) + 1
        print("[sdtm-validate] %s | domain=%s(%s) rows=%d | Reject %d / Error %d / Warning %d / Notice %d / Info %d" % (
            meta["file"], domain, how, meta["rows"], sev["Reject"], sev["Error"], sev["Warning"], sev["Notice"], sev["Info"]))
        for it in issues[:20]:
            print("  [%s] %s %s row=%s: %s%s" % (
                it["severity"], it["rule_id"], it["variable"],
                it["row"] if it["row"] else "-", it["message"],
                (" → %s" % it["suggestion"]) if it["suggestion"] else ""))
        if len(issues) > 20:
            print("  … 其余 %d 条（--json / --report 查看全部）" % (len(issues) - 20))
        if fix_path:
            print("[sdtm-validate] 修复版已写入 %s（%d 处修改）" % (fix_path, len(fixes)))
        if args.report:
            print("[sdtm-validate] 报告已写入 %s" % args.report)

    # CI 门禁（v1.4.2 F2）：按阈值严重级决定退出码
    _RANK = {"Reject": 4, "Error": 3, "Warning": 2, "Notice": 1, "Info": 0}
    threshold = args.fail_on
    if threshold is None:
        gate = 2   # 缺省：Warning 及以上即失败（沿用历史行为）
    elif threshold == "none":
        gate = -1  # 从不失败
    else:
        gate = _RANK[threshold.capitalize()]
    if gate < 0:
        return 0
    return 1 if any(_RANK.get(i["severity"], 0) >= gate for i in issues) else 0


if __name__ == "__main__":
    sys.exit(main())
