#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p21_check.py — Pinnacle 21 SDTM 机构级规则校验引擎 + Data Fitness Score
（《CT-SDTM 改进方案》S0-1 / S0-2 / S1-1 / S1-2 / S1-4）

定位（不偏离 ct-sdtm 框架）：
  本引擎是 ct-sdtm 校验层的**机构口径扩展轨**，与既有校验轨分工明确——
    · sdtm_build.validate_sdtm_gates / sdtm_validate.py：CG 自有规则（映射期 +
      数据集级，编号 CG.*， severity 四/五档）；
    · 本引擎：Pinnacle 21 公开规则（递交期，编号 SD*/CT*/DD*，带 FDA/PMDA/NMPA
      三机构 severity 与 Reject 阻断语义）+ 递交就绪度评分。
  两轨编号的对应关系登记在 references/rule_registry.json（S2-1），报告中
  P21 code 与 CG 编号并列，互不替代。

设计纪律（对齐方案第四/五章 + B 档红线）：
- 纯标准库 + 技能内既有模块复用（sdtm_build 域参考/日期判定、term_check CT
  字典、custom_rules.json 用户自定义 codelist）；零联网、确定性可复现。
- 规则数据来自本地静态快照 references/pinnacle21_validation_rules/SDTM.json
  （公开社区维护的 CDISC 校验规则，采集 2026-10-14，随包自包含；
  规则快照刷新由维护方在开发期执行，技能端不联网）。
- **数据驱动规则解释器**：从 P21 规则 message 提取语义模式（数据集缺失 /
  TS 参数缺失 / 条件必填 / 日期顺序 / ISO 8601 / 序号重复 / 受控术语 / 跨域
  一致性 …），在本地 CSV 上确定性执行；每条发现引用 P21 原始 code + message
  + 机构严重度（按 --market 裁剪）。
- **诚实披露覆盖率**：报告区分「已执行规则数」（解释器+本地数据可确定性执行）
  与「未执行规则数」（需外部词典 MedDRA/WHODrug、Define-XML 跨文件元数据或
  域特定语义，如实列出原因），不冒充覆盖。
- 不宣称「通过本引擎 = 通过监管」；P21 规则是 Certara 对 CDISC 标准的实现
  而非标准本身，凡引用其口径处标注来源与采集日期。

与方案模块表的适配说明（框架稳定性优先）：
- S1-1（TS/Trial Design 参数完整性）落于本引擎的 ts 类解释器，而非改动
  sdtm_build.py 主引擎（167KB 映射引擎不动，P21 规则统一收口在本轨）；
- S1-3（Define-XML 自校验）落于 scripts/define_self_check.py（define_xml_kit.py
  是 ct-base 同步闸门保护的共享件，叶子侧禁止本地改）；
- S1-2（跨域规则扩展）由本引擎 cross-field 类解释器覆盖 P21 语义（SD0064 等），
  与 CG.XREF.001-015 在注册表（S2-1）中双轨登记。

CLI:
  python scripts/p21_check.py --sdtm-dir out/sdtm --out out/p21_report.json
  python scripts/p21_check.py --sdtm-dir out/sdtm --market fda --out out/p21_report.md
  python scripts/p21_check.py --sdtm-dir out/sdtm --standard-version 3.4
  python scripts/p21_check.py --sdtm-dir out/sdtm --define-xml out/sdtm/define.xml
  python scripts/p21_check.py --sdtm-dir out/sdtm --datasets DM,AE,TS

退出码：0 = 未触发门禁；1 = 触发 --fail-on 阈值（默认 reject）；2 = 用法/输入错误。
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from _refs import ref_path
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
SKILL_ROOT = os.path.join(HERE, '..')
DEFAULT_RULES = os.path.join(SKILL_ROOT, 'references',
                             'pinnacle21_validation_rules', 'SDTM.json')
SNAPSHOT_DIR = os.path.join(SKILL_ROOT, 'references', 'pinnacle21_validation_rules')
SHA256SUMS = os.path.join(SNAPSHOT_DIR, 'SHA256SUMS')

RULE_SNAPSHOT_DATE = '2026-10-14'
RULE_SOURCE = ('Pinnacle 21 Community 公开验证规则（Certara 对 CDISC 标准的实现，'
               '非标准本身；快照采集 %s，随包自包含）' % RULE_SNAPSHOT_DATE)

VERSION = '1.0.0'

# 复用技能内既有模块（不重复造轮子）
# 镜像单源化：引擎脚本唯一副本在 adapters/coze/scripts，这里引导 sys.path
_COZE_SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             'adapters', 'coze', 'scripts')
if _COZE_SCRIPTS not in sys.path:
    sys.path.insert(0, _COZE_SCRIPTS)
from sdtm_build import (  # noqa: E402
    _load_domain_ref, _is_iso_dtc, _load_value_level_rules, _parse_codelist,
)
import term_check as tc  # noqa: E402

# ---------------------------------------------------------------- 常量
SEV_RANK = {'N/A': 0, 'Warning': 1, 'Error': 2, 'Reject': 3}
MARKET_KEY = {'fda': 'severity-fda', 'pmda': 'severity-pmda', 'nmpa': 'severity-nmpa'}
MARKETS = ('fda', 'pmda', 'nmpa')

# 就绪度评分权重（ct-sdtm 自研，口径参照 P21 Enterprise data fitness score
# 公开说明「基于 reject/error/warning 问题数与严重度加权」；按机构微调：
# PMDA 的 Reject 集更大故权重更高，NMPA 侧重 Error 清零）。
MARKET_WEIGHTS = {
    'fda': {'Reject': 10, 'Error': 3, 'Warning': 1},
    'pmda': {'Reject': 12, 'Error': 3, 'Warning': 1},
    'nmpa': {'Reject': 10, 'Error': 4, 'Warning': 1},
    'all': {'Reject': 10, 'Error': 3, 'Warning': 1},
}
PER_CODE_CAP = 20  # 单规则封顶扣分（防单一规则海量命中主导分数）

# 细类 kind → 中文名（27 类数据驱动解释器）
KIND_NAMES = {
    'missing-dataset': '数据集存在性',
    'missing-ts-param': 'TS 试验总结参数完整性',
    'missing-var-when': '条件变量存在性',
    'var-present-when-missing': '条件变量排斥性',
    'conditional-missing': '条件必填缺失',
    'dup-seq': '主键/序号唯一性',
    'date-order': '日期顺序',
    'iso8601': 'ISO 8601 日期格式',
    'multiple-ts-records': 'TS 参数记录唯一性',
    'null-required': 'Required 变量空值',
    'required-not-found': 'Required 变量缺失',
    'expected-not-found': 'Expected 变量缺失',
    'ct-value': '受控术语值域',
    'user-defined-ct': '用户自定义 codelist',
    'subject-not-in-dm': '跨域受试者一致性',
    'inconsistent-domain': 'DOMAIN 值一致性',
    'arm-scrnfail': 'ARM/ARMCD 一致性',
    'ae-serious': 'AE 严重事件限定词',
    'missing-define': 'define.xml 存在性',
    'negative': '负值检查',
    'not-numeric': '数值格式',
    'no-records': '空数据集',
    'study-day-zero': 'Study Day 零值',
    'range-lo-hi': '范围上下界',
    'baseline-flag': '基线标志记录',
    'var-not-in-model': '模型外变量',
    'incomplete-date': '日期完整性',
    'invalid-tsval-sstdtc': 'TSVAL 日期有效性',
}

# 细类 → 方案第五章七类检查器（语义大类）
KIND_TO_CATEGORY = {
    'missing-dataset': 'missing-entity', 'missing-ts-param': 'missing-entity',
    'missing-var-when': 'missing-entity', 'var-present-when-missing': 'missing-entity',
    'required-not-found': 'missing-entity', 'expected-not-found': 'missing-entity',
    'missing-define': 'missing-entity', 'var-not-in-model': 'missing-entity',
    'no-records': 'missing-entity',
    'null-required': 'null-check', 'conditional-missing': 'null-check',
    'ct-value': 'codelist-value', 'user-defined-ct': 'codelist-value',
    'date-order': 'date-order',
    'iso8601': 'date-format', 'incomplete-date': 'date-format',
    'invalid-tsval-sstdtc': 'date-format',
    'dup-seq': 'duplicate', 'multiple-ts-records': 'duplicate',
    'subject-not-in-dm': 'cross-field', 'inconsistent-domain': 'cross-field',
    'arm-scrnfail': 'cross-field', 'ae-serious': 'cross-field',
    'negative': 'cross-field', 'not-numeric': 'cross-field',
    'study-day-zero': 'cross-field', 'range-lo-hi': 'cross-field',
    'baseline-flag': 'cross-field',
}
CATEGORY_NAMES = {
    'missing-entity': '实体/变量存在性检查',
    'null-check': '关键变量空值检查',
    'codelist-value': '受控术语值域检查',
    'date-order': '日期顺序检查',
    'date-format': '日期格式检查',
    'duplicate': '主键唯一性检查',
    'cross-field': '跨字段/跨域一致性检查',
}

# 域类补充（域参考文件缺失时的回退；SDTMIG v3.4 分类）
_CLASS_SUPPLEMENT = {
    'FINDINGS ABOUT': {'FA', 'SR'},
    'RELATIONSHIP': {'RELREC', 'SUPPQUAL', 'RELSUB', 'RELSPEC'},
    'TRIAL DESIGN': {'TA', 'TE', 'TI', 'TM', 'TS', 'TV', 'TD'},
}

# DM 参考日期变量（跨域日期比较时按 USUBJID 取 DM 值）
DM_REF_DATE_VARS = {'RFSTDTC', 'RFENDTC', 'RFPENDTC', 'RFXSTDTC', 'RFXENDTC', 'DTHDTC'}

# AE 严重事件限定词（SD0009；SDTMIG v3.4 AE 域标准严重性限定变量）
AE_SERIOUS_QUALS = ('AESCONG', 'AESDISAB', 'AESDTH', 'AESHOSP', 'AESLIFE',
                    'AECONTRT', 'AESCAN', 'AESMIE', 'AESOD')

# 日期变量名判定（与 sdtm_validate.is_dtc_var 同构）
_RE_DTC_NAME = re.compile(r'^[A-Z]{2}(DTC|DT|DTM|DTIM)$')


# --------------------------------------------------------------------------- #
# 域类映射与规则作用域
# --------------------------------------------------------------------------- #
def build_domain_class_map():
    """从 references/domains/*.json 的 class 字段构建 域类→域代码集合 映射。"""
    m = defaultdict(set)
    ddir = ref_path('domains')
    try:
        names = os.listdir(ddir)
    except OSError:
        names = []
    for fn in names:
        if not fn.endswith('.json'):
            continue
        try:
            with open(os.path.join(ddir, fn), encoding='utf-8') as f:
                d = json.load(f)
        except Exception:
            continue
        cls = re.sub(r'\s+', ' ', str(d.get('class') or '')).strip().upper()
        dom = os.path.splitext(fn)[0].upper()
        if cls:
            m[cls].add(dom)
    for cls, doms in _CLASS_SUPPLEMENT.items():
        m[cls] |= doms
    return dict(m)


DOMAIN_CLASSES = build_domain_class_map()


def scope_matcher(domains_field):
    """P21 规则 domains 字段 → 数据集名判定函数。

    形态：'ALL' / 'ALL (-X, -Y)' / 'EVENTS, FINDINGS (-PT)' / 'DM, TA' /
    'FINDINGS ABOUT'。类名按 DOMAIN_CLASSES 展开，括号内 '-X' 为排除项。
    """
    f = (domains_field or 'ALL').strip()
    if f.upper().startswith('ALL'):
        excl = set()
        m = re.search(r'\(([^)]*)\)', f)
        if m:
            excl = {x.strip().lstrip('-').strip().upper()
                    for x in m.group(1).split(',') if x.strip()}
        return lambda ds: ds.upper() not in excl
    include = set()
    for part in f.split(','):
        part = part.strip()
        if not part:
            continue
        m = re.match(r'^([A-Za-z ]+?)(?:\s*\(([^)]*)\))?$', part)
        if not m:
            continue
        name = re.sub(r'\s+', ' ', m.group(1).strip()).upper()
        excl = {x.strip().lstrip('-').strip().upper()
                for x in (m.group(2) or '').split(',') if x.strip()}
        if name in DOMAIN_CLASSES:
            include |= (DOMAIN_CLASSES[name] - excl)
        elif name:
            include.add(name)
    return lambda ds: ds.upper() in include


# --------------------------------------------------------------------------- #
# 规则加载与解释
# --------------------------------------------------------------------------- #
def load_rules(path=DEFAULT_RULES):
    with open(path, encoding='utf-8') as f:
        return json.load(f).get('data', [])


def snapshot_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest().upper()


def verify_snapshot(rules_path):
    """快照完整性：与 SHA256SUMS 旁车文件比对（刷新后由 refresh 脚本更新）。

    返回 (ok, actual_hash, expected_hash|None)。无旁车文件时 expected=None
    （不阻断，仅记录）。
    """
    actual = snapshot_sha256(rules_path)
    expected = None
    if os.path.isfile(SHA256SUMS):
        try:
            with open(SHA256SUMS, encoding='utf-8') as f:
                for line in f:
                    parts = line.split()
                    if len(parts) == 2 and parts[1] == os.path.basename(rules_path):
                        expected = parts[0].upper()
                        break
        except Exception:
            expected = None
    return (expected is None or expected == actual), actual, expected


def rule_market_sev(rule, market):
    """规则在目标市场下的严重度；market='all' 取三机构最严。"""
    if market == 'all':
        sev = 'N/A'
        for k in MARKET_KEY.values():
            s = rule.get(k, 'N/A') or 'N/A'
            if SEV_RANK.get(s, 0) > SEV_RANK.get(sev, 0):
                sev = s
        return sev
    return rule.get(MARKET_KEY.get(market, 'severity-fda'), 'N/A') or 'N/A'


def rule_authorities(rule):
    return [m.upper() for m in MARKETS
            if (rule.get(MARKET_KEY[m], 'N/A') or 'N/A') != 'N/A']


def filter_rules(rules, market='all', standard_version=None):
    """按机构口径与标准版本过滤规则集（返回适用规则列表）。"""
    out = []
    for r in rules:
        sev = rule_market_sev(r, market)
        if sev == 'N/A':
            continue  # 该市场不适用
        if standard_version:
            key = 'standard-version-' + standard_version.replace('.', '-')
            if str(r.get(key, '')).lower() != 'true':
                continue
        out.append(r)
    return out


# ---- 数据驱动解释器：message → (kind, params) ------------------------------ #
_RE_MISSING_DATASET = re.compile(r'^Missing (\w+) dataset(?: when (\w+) dataset is present)?$')
_RE_MISSING_TS_PARAM = re.compile(r'^Missing (\w+) Trial Summary Parameter$')
_RE_MISSING_VAR_WHEN = re.compile(r'^Missing --(\w+) variable when --(\w+) variable is present$')
_RE_VAR_PRESENT_WHEN_MISSING = re.compile(
    r'^--(\w+) variable is present when --(\w+) variable is missing$')
_RE_DUP_SEQ = re.compile(r'^Duplicate value for --(\w+) variable$')
_RE_DATE_ORDER_1 = re.compile(r'^--(\w+) is after --(\w+)$')
_RE_DATE_ORDER_2 = re.compile(r'^(\w+) date is after (\w+)$')
_RE_DATE_ORDER_3 = re.compile(r'^--(\w+) date is after (\w+)$')
_RE_MULTIPLE_TS = re.compile(r'^Multiple (\w+) records$')
_RE_ARM = re.compile(r"^ARM is not '([^']+)' when ARMCD equals '([^']+)', or vice versa$")
_RE_NEGATIVE = re.compile(r'^Negative value for --(\w+)$')
_RE_NOT_NUMERIC = re.compile(r'^--(\w+) is not numeric value, when --(\w+) is populated$')
_RE_RANGE = re.compile(r'^Value for --(\w+) is less than value for --(\w+)$')
_RE_NULL_WHEN = re.compile(r'^--(\w+) is null when (.+)$')
_RE_MISSING_VALUES_WHEN = re.compile(r'^Missing values? for (.+?) when (.+)$')


def _parse_var_list(s):
    """'--A, --B and --C' / 'A' → ['A','B','C']（统一大写、去 -- 前缀）。"""
    out = []
    for p in re.split(r',|\band\b|\bor\b', s or ''):
        p = p.strip().lstrip('-').strip()
        if p:
            out.append(p.upper())
    return out


def _parse_condition(cond_part):
    """'--A, --B or --C is provided' / '--A=\'Y\'' / '--A is not null'
    → (vars, mode, value, combine)；无法解析返回 None。
    mode: 'nonempty'（provided/populated/not null）| 'empty'（not populated/is null）
          | 'eq'（=value）
    """
    cond_part = (cond_part or '').strip()
    m = re.search(r'\s+is\s+(not\s+)?(provided|populated|null)\s*$', cond_part)
    if m:
        neg, kind = bool(m.group(1)), m.group(2)
        if kind == 'null':
            mode = 'empty' if neg else 'nonempty'
        else:
            mode = 'empty' if neg else 'nonempty'
        var_part = cond_part[:m.start()]
        combine = 'or' if re.search(r'\bor\b', var_part) else 'and'
        return _parse_var_list(var_part), mode, None, combine
    m = re.search(r"='([^']*)'\s*$", cond_part)
    if m:
        var_part = cond_part[:m.start()]
        combine = 'or' if re.search(r'\bor\b', var_part) else 'and'
        return _parse_var_list(var_part), 'eq', m.group(1), combine
    return None


def interpret_rule(rule):
    """P21 规则 → (kind, params) 或 None（T2/T3，本地不可确定性强执行）。

    params 为各解释器的参数 dict；executor 按 kind 分派。
    """
    m = (rule.get('message') or '').strip()
    code = rule.get('code', '')
    if not m:
        return None

    x = _RE_MISSING_DATASET.match(m)
    if x:
        return ('missing-dataset', {'dataset': x.group(1).upper(),
                                    'cond_dataset': (x.group(2) or '').upper() or None})
    x = _RE_MISSING_TS_PARAM.match(m)
    if x:
        return ('missing-ts-param', {'param': x.group(1).upper()})
    x = _RE_MISSING_VAR_WHEN.match(m)
    if x:
        return ('missing-var-when', {'target': x.group(1).upper(),
                                     'trigger': x.group(2).upper()})
    x = _RE_VAR_PRESENT_WHEN_MISSING.match(m)
    if x:
        return ('var-present-when-missing', {'present': x.group(1).upper(),
                                             'missing': x.group(2).upper()})
    for rx in (_RE_DATE_ORDER_1, _RE_DATE_ORDER_2, _RE_DATE_ORDER_3):
        x = rx.match(m)
        if x:
            return ('date-order', {'first': x.group(1).upper(), 'second': x.group(2).upper()})
    if '8601' in m:
        return ('iso8601', {})
    x = _RE_MULTIPLE_TS.match(m)
    if x:
        return ('multiple-ts-records', {'param': x.group(1).upper()})
    if m == 'Null value in variable marked as Required':
        return ('null-required', {})
    if m == 'SDTM Required variable not found':
        return ('required-not-found', {})
    if m == 'SDTM Expected variable not found':
        return ('expected-not-found', {})
    if 'codelist' in m:
        if 'null flavor' in m:
            return None  # SD1297：需 ISO 21090 null flavor 完整清单（本地不携带）
        if 'user-defined' in m:
            if 'value-level' in m:
                return None  # SD1228：用户自定义值级 codelist 可扩展性未知
            return ('user-defined-ct', {})
        if 'value-level' in m and 'non-extensible' not in m:
            return None  # CT2005：值级可扩展 codelist 可扩展性未知，本地不执行
        return ('ct-value', {'value_level': 'value-level' in m,
                             'extensible': 'non-extensible' not in m})
    if m == 'Subject is not present in DM domain':
        return ('subject-not-in-dm', {})
    if m == 'Inconsistent value for DOMAIN':
        return ('inconsistent-domain', {})
    x = _RE_ARM.match(m)
    if x:
        return ('arm-scrnfail', {'arm': x.group(1), 'armcd': x.group(2)})
    if m.startswith('No qualifiers set'):
        return ('ae-serious', {})
    if m == 'Missing define.xml file':
        return ('missing-define', {})
    if 'Incomplete date' in m:
        return ('incomplete-date', {})
    if m == 'Invalid TSVAL value for SSTDTC':
        return ('invalid-tsval-sstdtc', {})
    x = _RE_NEGATIVE.match(m)
    if x:
        return ('negative', {'var': x.group(1).upper()})
    x = _RE_NOT_NUMERIC.match(m)
    if x:
        return ('not-numeric', {'var': x.group(1).upper(), 'trigger': x.group(2).upper()})
    if m == 'No records in data source':
        return ('no-records', {})
    if m == 'Value of Study Day variable equals 0':
        return ('study-day-zero', {})
    x = _RE_RANGE.match(m)
    if x:
        return ('range-lo-hi', {'hi': x.group(1).upper(), 'lo': x.group(2).upper()})
    if m == 'No baseline flag record in Domain for subject':
        return ('baseline-flag', {})
    if m == 'Variable appears in dataset, but is not in SDTM model':
        return ('var-not-in-model', {})
    # 条件必填（单一/多目标 × 单一/多条件，含值条件与 not null）
    x = _RE_MISSING_VALUES_WHEN.match(m)
    if x:
        cond = _parse_condition(x.group(2))
        if cond:
            cvars, mode, value, combine = cond
            return ('conditional-missing', {
                'targets': _parse_var_list(x.group(1)), 'cond_vars': cvars,
                'mode': mode, 'value': value, 'combine': combine})
    x = _RE_NULL_WHEN.match(m)
    if x:
        cond = _parse_condition(x.group(2))
        if cond:
            cvars, mode, value, combine = cond
            return ('conditional-missing', {
                'targets': [x.group(1).upper()], 'cond_vars': cvars,
                'mode': mode, 'value': value, 'combine': combine})
    return None


def unexecuted_reason(rule):
    m = (rule.get('message') or '')
    if 'MedDRA' in m or 'WHODrug' in m:
        return 'external-dictionary'
    if 'null flavor' in m:
        return 'null-flavor-list'
    if 'value-level condition occurs' in m and 'non-extensible' not in m:
        return 'value-level-extensibility'
    if 'define.xml' in m.lower() or 'Define.xml' in m:
        return 'define-xml-metadata'
    if 'Regulatory Expected' in m:
        return 'agency-specific-list'
    return 'domain-specific-semantics'


REASON_NOTES = {
    'external-dictionary': '需 MedDRA/WHODrug 外部词典（本地零联网不携带）',
    'null-flavor-list': '需 ISO 21090 null flavor 完整清单（本地不携带）',
    'value-level-extensibility': '值级可扩展 codelist 的可扩展性未知（ValueListDef 元数据在 define.xml）',
    'define-xml-metadata': '需 define.xml 跨文件元数据比对（见 define_self_check.py）',
    'agency-specific-list': '需机构特定 Expected 变量清单（本地域参考未含）',
    'domain-specific-semantics': '需域特定业务语义（本地参考数据不足以确定性判定）',
}


# --------------------------------------------------------------------------- #
# 数据集加载
# --------------------------------------------------------------------------- #
def _ds_name_from_file(fn):
    base = os.path.splitext(os.path.basename(fn))[0]
    if base.lower().startswith('sdtm_'):
        base = base[5:]
    return base.upper()


def load_datasets_dir(sdtm_dir):
    """读取 sdtm-dir 下所有 CSV（sdtm_*.csv / *.csv），返回 {DS:{columns,rows,path}}。"""
    datasets = {}
    if not os.path.isdir(sdtm_dir):
        return datasets
    for fn in sorted(os.listdir(sdtm_dir)):
        if fn.lower().startswith('sdtm_issues'):
            continue  # 工作产物（issue 清单），非 SDTM 数据集
        if not fn.lower().endswith('.csv'):
            continue
        ds = _ds_name_from_file(fn)
        path = os.path.join(sdtm_dir, fn)
        try:
            with open(path, encoding='utf-8-sig', newline='') as f:
                rd = csv.DictReader(f)
                cols = [c.strip() for c in (rd.fieldnames or [])]
                rows = [dict(r) for r in rd]
        except Exception:
            continue
        datasets[ds] = {'columns': cols, 'rows': rows, 'path': path}
    return datasets


def _is_blank(v):
    """严格空值判定（P21 口径：空字符串/None；NA 等 null flavor 不算空）。"""
    return v is None or str(v).strip() == ''


def _norm(v):
    return '' if v is None else str(v).strip()


def _normu(v):
    return _norm(v).upper()


def _is_date_var(name):
    return bool(_RE_DTC_NAME.match(name)) or name.endswith(('DTC', 'DT', 'DTM'))


def _date_key(v):
    """日期可比键：(year, month, day)；月/日缺省用 1。不可解析返回 None。"""
    s = _norm(v)
    m = re.match(r'^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?', s)
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2) or 1), int(m.group(3) or 1))


def _is_number(v):
    try:
        float(str(v).strip())
        return True
    except (TypeError, ValueError):
        return False


# --------------------------------------------------------------------------- #
# 执行上下文
# --------------------------------------------------------------------------- #
class _Ctx(object):
    """执行上下文：数据集、市场口径、define.xml 路径、自定义规则、引用缓存。"""

    def __init__(self, datasets, market, define_xml=None, custom_rules=None):
        self.datasets = datasets
        self.market = market
        self.define_xml = define_xml
        self.custom_rules = custom_rules or []
        self._ref_cache = {}
        self._scope_cache = {}
        self._dm_date_cache = None

    def ref(self, dom):
        if dom not in self._ref_cache:
            try:
                self._ref_cache[dom] = _load_domain_ref(dom) or {}
            except Exception:
                self._ref_cache[dom] = {}
        return self._ref_cache[dom]

    def ref_vars(self, dom):
        return self.ref(dom).get('variables') or []

    def scoped(self, rule):
        """规则适用的数据集迭代器（scope ∩ 实际数据集）。"""
        f = rule.get('domains') or 'ALL'
        if f not in self._scope_cache:
            self._scope_cache[f] = scope_matcher(f)
        match = self._scope_cache[f]
        for ds, obj in self.datasets.items():
            if match(ds):
                yield ds, obj

    def dm_date_map(self, var):
        """DM 参考日期变量 → {USUBJID: value}（跨域日期比较用，缓存 DM 行）。"""
        if self._dm_date_cache is None:
            self._dm_date_cache = {}
            dm = self.datasets.get('DM')
            if dm:
                for r in dm['rows']:
                    u = _normu(r.get('USUBJID'))
                    if u:
                        self._dm_date_cache[u] = r
        return {u: _norm(r.get(var)) for u, r in self._dm_date_cache.items()}


def _sample(rows, cols, n=5):
    out = []
    for r in rows[:n]:
        item = {}
        for c in cols:
            if c:
                item[c] = _norm(r.get(c))
        out.append(item)
    return out


def _mk_raw(dataset, variable, detail, examples=None, n_rows=0):
    return {'dataset': dataset, 'variable': variable, 'detail': detail,
            'examples': examples or [], 'n_rows': n_rows}


# --------------------------------------------------------------------------- #
# 解释器执行体（kind → fn(datasets_ctx, params, rule) → (findings, skip_reason)）
# --------------------------------------------------------------------------- #
def ex_missing_dataset(ctx, params, rule):
    ds = params['dataset']
    cond = params['cond_dataset']
    if cond and cond not in ctx.datasets:
        return [], None  # 条件域不存在，规则不适用
    if ds not in ctx.datasets:
        return [_mk_raw(ds, None, '数据集中缺少 %s 数据集（P21: %s）'
                        % (ds, rule.get('message')))], None
    return [], None


def ex_missing_ts_param(ctx, params, rule):
    ts = ctx.datasets.get('TS')
    if ts is None:
        return [], 'no-TS-dataset'
    param = params['param']
    have = {_normu(r.get('TSPARMCD')) for r in ts['rows']}
    if param not in have:
        return [_mk_raw('TS', 'TSPARMCD',
                        'TS 缺少试验总结参数 %s（TSPARMCD 无此值）' % param,
                        n_rows=1)], None
    return [], None


def ex_multiple_ts_records(ctx, params, rule):
    ts = ctx.datasets.get('TS')
    if ts is None:
        return [], 'no-TS-dataset'
    param = params['param']
    hits = [r for r in ts['rows'] if _normu(r.get('TSPARMCD')) == param]
    if len(hits) > 1:
        return [_mk_raw('TS', 'TSPARMCD',
                        'TS 参数 %s 出现 %d 条记录（试验总结参数应唯一）'
                        % (param, len(hits)), n_rows=len(hits))], None
    return [], None


def ex_missing_var_when(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        if params['trigger'] in cols and params['target'] not in cols:
            out.append(_mk_raw(ds, params['target'],
                               '%s 存在时 %s 应同时存在（成对变量）'
                               % (params['trigger'], params['target'])))
    return out, None


def ex_var_present_when_missing(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        if params['missing'] not in cols and params['present'] in cols:
            out.append(_mk_raw(ds, params['present'],
                               '%s 缺失时 %s 不应出现（依赖变量排斥）'
                               % (params['missing'], params['present'])))
    return out, None


def _cond_true(row, ctx, params):
    """条件是否命中（combine: and/or）。"""
    results = []
    for cv in params['cond_vars']:
        v = _norm(row.get(cv))
        mode = params['mode']
        if mode == 'nonempty':
            results.append(v != '')
        elif mode == 'empty':
            results.append(v == '')
        else:  # eq
            results.append(v.upper() == (params['value'] or '').upper())
    if not results:
        return False
    return any(results) if params['combine'] == 'or' else all(results)


def ex_conditional_missing(ctx, params, rule):
    out = []
    targets = params['targets']
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        if not any(t in cols for t in targets):
            continue
        cond_cols = [c for c in params['cond_vars'] if c in cols]
        if not cond_cols:
            continue
        bad = []
        for i, r in enumerate(obj['rows'], 1):
            if not _cond_true(r, ctx, params):
                continue
            miss = [t for t in targets if t in cols and _is_blank(r.get(t))]
            if miss:
                bad.append((i, r, miss))
        if bad:
            first = bad[0][1]
            out.append(_mk_raw(
                ds, ','.join(targets),
                '条件命中（%s）但 %s 为空：%d 行'
                % ('/'.join('%s%s' % (c, {'nonempty': ' 非空', 'empty': ' 为空',
                                          'eq': '=' + str(params['value'])}[params['mode']])
                            for c in params['cond_vars']),
                   '/'.join(targets), len(bad)),
                examples=_sample([r for _, r, _ in bad[:5]],
                                 ['USUBJID'] + targets[:2] + params['cond_vars'][:1]),
                n_rows=len(bad)))
    return out, None


def ex_dup_seq(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        seq_cols = [c for c in cols if c.endswith('SEQ')]
        for sc in seq_cols:
            if 'USUBJID' not in cols:
                continue
            seen = Counter((_normu(r.get('USUBJID')), _norm(r.get(sc)))
                           for r in obj['rows'] if not _is_blank(r.get(sc)))
            dups = {k: n for k, n in seen.items() if n > 1}
            if dups:
                ex = [r for r in obj['rows']
                      if (_normu(r.get('USUBJID')), _norm(r.get(sc))) in dups][:5]
                out.append(_mk_raw(
                    ds, sc,
                    '%s 在 USUBJID 内出现重复值（%d 组重复，P21: %s）'
                    % (sc, len(dups), rule.get('message')),
                    examples=_sample(ex, ['USUBJID', sc]), n_rows=len(dups)))
    return out, None


def ex_date_order(ctx, params, rule):
    out = []
    a, b = params['first'], params['second']
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        if a not in cols:
            continue
        # 跨域：b 为 DM 参考变量时按 USUBJID 取 DM 值
        if b in DM_REF_DATE_VARS and ds != 'DM':
            dm_map = ctx.dm_date_map(b)
            if not dm_map:
                continue
            bad = []
            for r in obj['rows']:
                va, vb = _date_key(r.get(a)), _date_key(dm_map.get(_normu(r.get('USUBJID'))))
                if va and vb and va > vb:
                    bad.append(r)
            if bad:
                out.append(_mk_raw(
                    ds, a, '%s 晚于 DM.%s（%d 行）' % (a, b, len(bad)),
                    examples=_sample(bad, ['USUBJID', a]), n_rows=len(bad)))
            continue
        if b not in cols:
            continue
        bad = []
        for r in obj['rows']:
            va, vb = _date_key(r.get(a)), _date_key(r.get(b))
            if va and vb and va > vb:
                bad.append(r)
        if bad:
            out.append(_mk_raw(
                ds, '%s/%s' % (a, b), '%s 晚于 %s（%d 行）' % (a, b, len(bad)),
                examples=_sample(bad, ['USUBJID', a, b]), n_rows=len(bad)))
    return out, None


def ex_iso8601(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        dtc_cols = [c for c in obj['columns'] if _is_date_var(c)]
        for col in dtc_cols:
            bad = [r for r in obj['rows']
                   if not _is_blank(r.get(col)) and not _is_iso_dtc(r.get(col))]
            if bad:
                out.append(_mk_raw(
                    ds, col,
                    '%s 存在不符合 ISO 8601 的取值（%d 行）' % (col, len(bad)),
                    examples=_sample(bad, ['USUBJID', col]), n_rows=len(bad)))
    return out, None


def ex_null_required(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        reqs = [v['name'] for v in ctx.ref_vars(ds) if v.get('core') == 'Req']
        for v in reqs:
            if v not in set(obj['columns']):
                continue  # 整列缺失由 required-not-found（SD0056）报
            bad = [r for r in obj['rows'] if _is_blank(r.get(v))]
            if bad:
                out.append(_mk_raw(
                    ds, v, 'Required 变量 %s 存在空值（%d 行）' % (v, len(bad)),
                    examples=_sample(bad, ['USUBJID', v]), n_rows=len(bad)))
    return out, None


def ex_required_not_found(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        reqs = [v['name'] for v in ctx.ref_vars(ds) if v.get('core') == 'Req']
        miss = [v for v in reqs if v not in cols]
        if miss:
            out.append(_mk_raw(ds, ','.join(miss),
                               'SDTM Required 变量缺失：%s' % ', '.join(miss),
                               n_rows=len(miss)))
    return out, None


def ex_expected_not_found(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        exps = [v['name'] for v in ctx.ref_vars(ds) if v.get('core') == 'Exp']
        miss = [v for v in exps if v not in cols]
        if miss:
            out.append(_mk_raw(ds, ','.join(miss),
                               'SDTM Expected 变量缺失：%s' % ', '.join(miss),
                               n_rows=len(miss)))
    return out, None


def ex_var_not_in_model(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        ref = ctx.ref(ds)
        if not ref.get('variables'):
            continue  # 无域参考（自定义域），不判定
        known = {v['name'].upper() for v in ref['variables']}
        extra = [c for c in obj['columns'] if c and c.upper() not in known]
        if extra:
            out.append(_mk_raw(ds, ','.join(extra),
                               '变量不在 SDTM 模型内（应以 SUPPQUAL 承载）：%s'
                               % ', '.join(extra), n_rows=len(extra)))
    return out, None


# CT 检查跳过变量：DOMAIN 值一致性由 SD0004 精确覆盖；COUNTRY 本地清单为
# 30 国子集（不完整），参与判定会产生假阳性，故不执行（诚实披露）。
CT_SKIP_VARS = {'DOMAIN', 'COUNTRY'}

# P21 PMDA CT2001 notes 列出的 NY codelist 变量（SDTMIG v3.4；取值应 ∈ {Y, N}，
# 与 ct_codelists.json 的 CL.NY 同源）；*FL 后缀变量（--BLFL/--DRVFL/--LOBXFL
# 等）同属 NY codelist，按后缀并行覆盖。
NY_CODELIST_VARS = {'AESER', 'AESCONG', 'AESDISAB', 'AESDTH', 'AESHOSP',
                    'AESLIFE', 'AECONTRT', 'AESCAN', 'AESMIE', 'AESOD',
                    'IEORRES', 'IESTRESC'}


def ex_ct_value(ctx, params, rule):
    """受控术语值域检查（CT2001/2002 普通级 + CT2004 值级）。

    可扩展性归因（避免四条 CT 规则重复报告同一违规）：
    ct_codelists.json 的 extensibility 映射——closed/unknown → 非扩展
    （归因 CT2001/CT2004，从严）；extensible → 可扩展（归因 CT2002）。
    值级条件规则（CT2004）的 codelist 来自 value_level_rules.json 的显式
    清单（研究定义的封闭值集），按非扩展归因。
    """
    out = []
    want_ext = params.get('extensible', False)
    value_level = params.get('value_level', False)
    try:
        codelists, ext_status, _, _ = tc.load_ct_library()
    except Exception:
        codelists, ext_status = dict(tc.BUILTIN_CODELISTS), {}
    numeric_vars = codelists.get('_NUMERIC', set())
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        if not value_level:
            # 1) CT 库变量（按可扩展性归因到唯一 CT 规则）
            for var, cl in codelists.items():
                if var.startswith('_') or not cl or var in CT_SKIP_VARS:
                    continue
                if var not in cols:
                    continue
                var_ext = ext_status.get(var.upper()) == 'extensible'
                if var_ext != want_ext:
                    continue  # 归因到另一条 CT 规则（CT2001↔CT2002）
                numeric = var.upper() in numeric_vars
                bad = [r for r in obj['rows']
                       if not _is_blank(r.get(var))
                       and not tc._codelist_ok(r.get(var), cl, numeric)]
                if bad:
                    out.append(_mk_raw(
                        ds, var,
                        '%s 取值不在受控术语 %s 内（%d 行；%s codelist）'
                        % (var, var, len(bad),
                           '可扩展' if want_ext else '非扩展'),
                        examples=_sample(bad, ['USUBJID', var]), n_rows=len(bad)))
            # 2) NY codelist 标志变量（仅非扩展归因；可扩展归因下无 NY 变量）
            if not want_ext:
                ny_cols = ([c for c in cols if c.upper() in NY_CODELIST_VARS]
                           + [c for c in cols if c.endswith('FL') and len(c) >= 3
                              and c.upper() not in NY_CODELIST_VARS])
                for var in ny_cols:
                    bad = [r for r in obj['rows']
                           if not _is_blank(r.get(var))
                           and _normu(r.get(var)) not in ('Y', 'N')]
                    if bad:
                        out.append(_mk_raw(
                            ds, var,
                            '%s 取值应为 Y/N（NY codelist，%d 行）' % (var, len(bad)),
                            examples=_sample(bad, ['USUBJID', var]), n_rows=len(bad)))
        else:
            # 3) 值级条件（CT2004）：where 子句命中的值级 codelist
            vl = _load_value_level_rules(ds)
            for var, rules in (vl or {}).items():
                if var not in cols:
                    continue
                bad = []
                for r in obj['rows']:
                    v = _norm(r.get(var))
                    if not v:
                        continue
                    chosen = None
                    for ru in rules:
                        wvar, wval = ru.get('where_var', ''), str(ru.get('where_val', '*'))
                        if wval == '*':
                            chosen = chosen or ru
                        elif _normu(r.get(wvar)) == _normu(wval):
                            chosen = ru
                            break
                    if not chosen:
                        continue
                    clist = _parse_codelist(chosen.get('codelist', ''))
                    if not clist:
                        continue
                    if _normu(v) not in {_normu(c) for c in clist}:
                        bad.append((r, chosen))
                if bad:
                    first_r, first_c = bad[0]
                    out.append(_mk_raw(
                        ds, var,
                        '%s 在值级条件（%s=%s）下取值不在封闭值集内（%d 行）'
                        % (var, first_c.get('where_var', ''),
                           first_r.get(first_c.get('where_var', ''), ''), len(bad)),
                        examples=_sample([r for r, _ in bad[:5]],
                                         ['USUBJID', var]), n_rows=len(bad)))
    return out, None


def ex_user_defined_ct(ctx, params, rule):
    """SD0037/SD1228：用户自定义 codelist（custom_rules.json 的 match 类规则）。"""
    out = []
    if not ctx.custom_rules:
        return out, None
    for crule in ctx.custom_rules:
        if crule.get('check_type') != 'match':
            continue
        p = crule.get('params') or {}
        var = (p.get('var') or '').upper()
        values = {str(x).upper() for x in (p.get('values') or [])}
        dom = (p.get('domain') or '').upper()
        excl = {d.upper() for d in (p.get('exclude_domains') or [])}
        if not var or not values:
            continue
        for ds, obj in ctx.scoped(rule):
            if dom and ds != dom:
                continue
            if ds in excl or var not in set(obj['columns']):
                continue
            bad = [r for r in obj['rows']
                   if not _is_blank(r.get(var)) and _normu(r.get(var)) not in values]
            if bad:
                out.append(_mk_raw(
                    ds, var,
                    '%s 取值不在用户自定义 codelist 内（%d 行；自定义规则 %s）'
                    % (var, len(bad), crule.get('core_id')),
                    examples=_sample(bad, ['USUBJID', var]), n_rows=len(bad)))
    return out, None


def ex_subject_not_in_dm(ctx, params, rule):
    out = []
    dm = ctx.datasets.get('DM')
    if dm is None:
        return [], 'no-DM-dataset'
    dm_u = {_normu(r.get('USUBJID')) for r in dm['rows'] if _normu(r.get('USUBJID'))}
    for ds, obj in ctx.scoped(rule):
        if ds == 'DM' or 'USUBJID' not in set(obj['columns']):
            continue
        sub_u = {_normu(r.get('USUBJID')) for r in obj['rows'] if _normu(r.get('USUBJID'))}
        missing = sorted(sub_u - dm_u)
        if missing:
            out.append(_mk_raw(
                ds, 'USUBJID',
                '%d 个受试者不在 DM 域（PMDA Reject 口径）：%s%s'
                % (len(missing), ', '.join(missing[:5]),
                   ' …' if len(missing) > 5 else ''),
                n_rows=len(missing)))
    return out, None


def ex_inconsistent_domain(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        if 'DOMAIN' not in set(obj['columns']):
            continue
        bad = [r for r in obj['rows']
               if _normu(r.get('DOMAIN')) and _normu(r.get('DOMAIN')) != ds]
        if bad:
            out.append(_mk_raw(
                ds, 'DOMAIN',
                'DOMAIN 列取值与数据集名不一致（应为 %s，%d 行）' % (ds, len(bad)),
                examples=_sample(bad, ['USUBJID', 'DOMAIN']), n_rows=len(bad)))
    return out, None


def ex_arm_scrnfail(ctx, params, rule):
    out = []
    arm_v, armcd_v = params['arm'], params['armcd']
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        if 'ARM' not in cols or 'ARMCD' not in cols:
            continue
        bad = [r for r in obj['rows']
               if (_normu(r.get('ARMCD')) == armcd_v.upper())
               != (_normu(r.get('ARM')) == arm_v.upper())]
        if bad:
            out.append(_mk_raw(
                ds, 'ARM/ARMCD',
                "ARM='%s' 与 ARMCD='%s' 不一致（%d 行）" % (arm_v, armcd_v, len(bad)),
                examples=_sample(bad, ['USUBJID', 'ARM', 'ARMCD']), n_rows=len(bad)))
    return out, None


def ex_ae_serious(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        if 'AESER' not in cols:
            continue
        quals = [q for q in AE_SERIOUS_QUALS if q in cols]
        bad = []
        for r in obj['rows']:
            if _normu(r.get('AESER')) != 'Y':
                continue
            if not any(_normu(r.get(q)) == 'Y' for q in quals):
                bad.append(r)
        if bad:
            out.append(_mk_raw(
                ds, 'AESER',
                'AESER=Y 但无严重事件限定词为 Y（%d 行；%s）'
                % (len(bad),
                   '限定词：%s' % ','.join(quals) if quals
                   else '数据集无严重事件限定词列（AESCONG/AESDTH 等），严重事件无佐证'),
                examples=_sample(bad, ['USUBJID', 'AESER']), n_rows=len(bad)))
    return out, None


def ex_missing_define(ctx, params, rule):
    if not ctx.define_xml:
        return [], 'no-define-path'
    if not os.path.isfile(ctx.define_xml):
        return [_mk_raw('(submission)', 'define.xml',
                        'define.xml 文件缺失（FDA+PMDA Reject 口径）：%s'
                        % ctx.define_xml)], None
    return [], None


def ex_negative(ctx, params, rule):
    out = []
    var = params['var']
    for ds, obj in ctx.scoped(rule):
        if var not in set(obj['columns']):
            continue
        bad = [r for r in obj['rows']
               if not _is_blank(r.get(var)) and _is_number(r.get(var))
               and float(str(r.get(var)).strip()) < 0]
        if bad:
            out.append(_mk_raw(
                ds, var, '%s 存在负值（%d 行）' % (var, len(bad)),
                examples=_sample(bad, ['USUBJID', var]), n_rows=len(bad)))
    return out, None


def ex_not_numeric(ctx, params, rule):
    out = []
    var, trig = params['var'], params['trigger']
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        if var not in cols or trig not in cols:
            continue
        bad = [r for r in obj['rows']
               if not _is_blank(r.get(trig)) and not _is_blank(r.get(var))
               and not _is_number(r.get(var))]
        if bad:
            out.append(_mk_raw(
                ds, var, '%s 在 %s 有值时应为数值（%d 行非数值）'
                % (var, trig, len(bad)),
                examples=_sample(bad, ['USUBJID', var, trig]), n_rows=len(bad)))
    return out, None


def ex_no_records(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        if not obj['rows']:
            out.append(_mk_raw(ds, None, '数据集无记录（0 行）'))
    return out, None


def ex_study_day_zero(ctx, params, rule):
    out = []
    day_vars = ('DY', 'STDY', 'ENDY')
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        for v in day_vars:
            if v not in cols:
                continue
            bad = [r for r in obj['rows']
                   if not _is_blank(r.get(v)) and _is_number(r.get(v))
                   and float(str(r.get(v)).strip()) == 0]
            if bad:
                out.append(_mk_raw(
                    ds, v, '%s 取值为 0（Study Day 不应为 0，%d 行）' % (v, len(bad)),
                    examples=_sample(bad, ['USUBJID', v]), n_rows=len(bad)))
    return out, None


def ex_range_lo_hi(ctx, params, rule):
    out = []
    hi, lo = params['hi'], params['lo']
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        if hi not in cols or lo not in cols:
            continue
        bad = []
        for r in obj['rows']:
            vh, vl = _norm(r.get(hi)), _norm(r.get(lo))
            if vh and vl and _is_number(vh) and _is_number(vl) \
                    and float(vh) < float(vl):
                bad.append(r)
        if bad:
            out.append(_mk_raw(
                ds, '%s/%s' % (hi, lo),
                '%s 小于 %s（%d 行）' % (hi, lo, len(bad)),
                examples=_sample(bad, ['USUBJID', hi, lo]), n_rows=len(bad)))
    return out, None


def ex_baseline_flag(ctx, params, rule):
    out = []
    for ds, obj in ctx.scoped(rule):
        cols = set(obj['columns'])
        blfl = [c for c in cols if c.endswith('BLFL')]
        if not blfl or 'USUBJID' not in cols:
            continue
        with_bl = set()
        for r in obj['rows']:
            if any(_normu(r.get(c)) == 'Y' for c in blfl):
                with_bl.add(_normu(r.get('USUBJID')))
        all_u = {_normu(r.get('USUBJID')) for r in obj['rows'] if _normu(r.get('USUBJID'))}
        missing = sorted(all_u - with_bl)
        if missing:
            out.append(_mk_raw(
                ds, ','.join(blfl),
                '%d 个受试者无基线标志记录（BLFL=Y）' % len(missing),
                n_rows=len(missing)))
    return out, None


def ex_incomplete_date(ctx, params, rule):
    """SD2247A：TS 的 SSTDTC（研究开始日期）必须为完整 ISO 日期。"""
    ts = ctx.datasets.get('TS')
    if ts is None:
        return [], 'no-TS-dataset'
    bad = []
    for r in ts['rows']:
        if _normu(r.get('TSPARMCD')) != 'SSTDTC':
            continue
        v = _norm(r.get('TSVAL'))
        if v and not re.match(r'^\d{4}-\d{2}-\d{2}$', v):
            bad.append(r)
    if bad:
        return [_mk_raw('TS', 'TSVAL',
                        '研究开始日期 SSTDTC 不完整（应为 YYYY-MM-DD，%d 行）'
                        % len(bad),
                        examples=_sample(bad, ['TSPARMCD', 'TSVAL']),
                        n_rows=len(bad))], None
    return [], None


def ex_invalid_tsval_sstdtc(ctx, params, rule):
    """SD2247：TS 的 SSTDTC 的 TSVAL 必须为有效日期值。"""
    ts = ctx.datasets.get('TS')
    if ts is None:
        return [], 'no-TS-dataset'
    bad = []
    for r in ts['rows']:
        if _normu(r.get('TSPARMCD')) != 'SSTDTC':
            continue
        v = _norm(r.get('TSVAL'))
        if v and _date_key(v) is None:
            bad.append(r)
    if bad:
        return [_mk_raw('TS', 'TSVAL',
                        'SSTDTC 的 TSVAL 不是有效日期（%d 行）' % len(bad),
                        examples=_sample(bad, ['TSPARMCD', 'TSVAL']),
                        n_rows=len(bad))], None
    return [], None


EXECUTORS = {
    'missing-dataset': ex_missing_dataset,
    'missing-ts-param': ex_missing_ts_param,
    'multiple-ts-records': ex_multiple_ts_records,
    'missing-var-when': ex_missing_var_when,
    'var-present-when-missing': ex_var_present_when_missing,
    'conditional-missing': ex_conditional_missing,
    'dup-seq': ex_dup_seq,
    'date-order': ex_date_order,
    'iso8601': ex_iso8601,
    'null-required': ex_null_required,
    'required-not-found': ex_required_not_found,
    'expected-not-found': ex_expected_not_found,
    'var-not-in-model': ex_var_not_in_model,
    'ct-value': ex_ct_value,
    'user-defined-ct': ex_user_defined_ct,
    'subject-not-in-dm': ex_subject_not_in_dm,
    'inconsistent-domain': ex_inconsistent_domain,
    'arm-scrnfail': ex_arm_scrnfail,
    'ae-serious': ex_ae_serious,
    'missing-define': ex_missing_define,
    'negative': ex_negative,
    'not-numeric': ex_not_numeric,
    'no-records': ex_no_records,
    'study-day-zero': ex_study_day_zero,
    'range-lo-hi': ex_range_lo_hi,
    'baseline-flag': ex_baseline_flag,
    'incomplete-date': ex_incomplete_date,
    'invalid-tsval-sstdtc': ex_invalid_tsval_sstdtc,
}


# --------------------------------------------------------------------------- #
# 编排
# --------------------------------------------------------------------------- #
def load_custom_rules():
    path = os.path.join(SKILL_ROOT, 'references', 'custom_rules.json')
    try:
        with open(path, encoding='utf-8') as f:
            return (json.load(f) or {}).get('rules', [])
    except Exception:
        return []


def run_checks(datasets, rules, market='all', define_xml=None):
    """执行全部可解释规则，返回 (findings, coverage)。

    findings: list[dict]（每条带 P21 code/message/severity/机构 + 本地 detail）。
    coverage: dict（total/executed/skipped/unexecuted/by_kind，诚实披露）。
    """
    ctx = _Ctx(datasets, market, define_xml, load_custom_rules())
    findings = []
    executed_codes = set()
    skipped = []
    unexecuted = []
    kind_total = Counter()
    kind_exec = Counter()
    seq = 0

    for rule in rules:
        parsed = interpret_rule(rule)
        code = rule.get('code', '')
        if parsed is None:
            reason = unexecuted_reason(rule)
            unexecuted.append({'code': code, 'message': rule.get('message'),
                               'reason': reason})
            continue
        kind, params = parsed
        kind_total[kind] += 1
        ex = EXECUTORS.get(kind)
        if ex is None:  # 防御：解释器未注册执行体
            unexecuted.append({'code': code, 'message': rule.get('message'),
                               'reason': 'domain-specific-semantics'})
            continue
        try:
            raw, skip_reason = ex(ctx, params, rule)
        except Exception as e:  # 单规则失败不阻断整体（fail-soft + 披露）
            sys.stderr.write('[p21_check] 规则 %s 执行异常：%s\n' % (code, e))
            unexecuted.append({'code': code, 'message': rule.get('message'),
                               'reason': 'domain-specific-semantics'})
            continue
        if skip_reason:
            skipped.append({'code': code, 'message': rule.get('message'),
                            'reason': skip_reason})
            continue
        executed_codes.add(code)
        kind_exec[kind] += 1
        sev = rule_market_sev(rule, market)
        for f in raw:
            seq += 1
            findings.append({
                'id': 'P21-%03d' % seq,
                'code': code,
                'kind': kind,
                'kind_name': KIND_NAMES.get(kind, kind),
                'category': KIND_TO_CATEGORY.get(kind, 'cross-field'),
                'category_name': CATEGORY_NAMES.get(
                    KIND_TO_CATEGORY.get(kind, 'cross-field'), ''),
                'severity': sev,
                'authorities': rule_authorities(rule),
                'dataset': f['dataset'],
                'variable': f['variable'],
                'message': rule.get('message'),
                'detail': f['detail'],
                'n_rows': f['n_rows'],
                'examples': f['examples'],
                'rule_source': RULE_SOURCE,
            })

    coverage = {
        'total_rules': len(rules),
        'executed_rules': len(executed_codes),
        'skipped_no_data': skipped,
        'unexecuted_rules': len(unexecuted),
        'unexecuted_by_reason': dict(Counter(u['reason'] for u in unexecuted)),
        'unexecuted_sample': unexecuted[:20],
        'by_kind': {KIND_NAMES.get(k, k): {'total': kind_total.get(k, 0),
                                           'executed': kind_exec.get(k, 0)}
                    for k in KIND_NAMES},
        'unexecuted_note': ('未执行规则需外部资源或域特定语义：'
                            + '；'.join('%s（%d 条）' % (REASON_NOTES.get(r, r), n)
                                        for r, n in
                                        Counter(u['reason'] for u in unexecuted).items())),
    }
    return findings, coverage


def data_profile(datasets):
    """数据画像（独立于规则过滤，描述性统计）。"""
    numeric_vars = tc.BUILTIN_CODELISTS.get('_NUMERIC', set())
    prof = []
    for ds in sorted(datasets):
        obj = datasets[ds]
        ref_vars = []
        try:
            ref_vars = _load_domain_ref(ds).get('variables') or []
        except Exception:
            ref_vars = []
        reqs = [v['name'] for v in ref_vars if v.get('core') == 'Req']
        cols = set(obj['columns'])
        req_missing_cols = [v for v in reqs if v not in cols]
        req_null = {}
        for v in reqs:
            if v in cols:
                n = sum(1 for r in obj['rows'] if _is_blank(r.get(v)))
                if n:
                    req_null[v] = n
        date_bad = 0
        for c in obj['columns']:
            if _is_date_var(c):
                date_bad += sum(1 for r in obj['rows']
                                if not _is_blank(r.get(c)) and not _is_iso_dtc(r.get(c)))
        ct_bad = 0
        for var, cl in tc.BUILTIN_CODELISTS.items():
            if var.startswith('_') or not cl or var not in cols:
                continue
            numeric = var.upper() in numeric_vars
            ct_bad += sum(1 for r in obj['rows']
                          if not _is_blank(r.get(var))
                          and not tc._codelist_ok(r.get(var), cl, numeric))
        prof.append({
            'dataset': ds, 'records': len(obj['rows']),
            'variables': len(obj['columns']),
            'req_variables': len(reqs),
            'req_missing_columns': req_missing_cols,
            'req_null_counts': req_null,
            'date_non_iso': date_bad,
            'ct_violations': ct_bad,
        })
    return prof


# --------------------------------------------------------------------------- #
# Data Fitness Score（S0-2）
# --------------------------------------------------------------------------- #
def fitness_score(findings, market='all'):
    """就绪度评分：Reject/Error 硬扣分 + Warning 软扣分，单规则封顶。

    返回 (score, grade, grade_label, by_sev, per_code_deduction, blockers)。
    blockers: Reject 未清零或 Error>0 时的 EXECUTION BLOCKER 条目。
    """
    w = MARKET_WEIGHTS.get(market, MARKET_WEIGHTS['all'])
    by_sev = Counter(f['severity'] for f in findings)
    per_code = defaultdict(int)
    for f in findings:
        key = f.get('code') or f['id']
        per_code[key] += w.get(f['severity'], 0)
    capped = {k: min(PER_CODE_CAP, v) for k, v in per_code.items()}
    score = max(0, min(100, 100 - sum(capped.values())))

    if by_sev.get('Reject', 0) > 0:
        grade = 'D'
    elif score >= 90 and by_sev.get('Error', 0) == 0:
        grade = 'A'
    elif score >= 75:
        grade = 'B'
    elif score >= 60:
        grade = 'C'
    else:
        grade = 'D'

    grade_label = {
        'A': 'A（递交就绪）', 'B': 'B（小问题待清）',
        'C': 'C（需返工）', 'D': 'D（阻断）',
    }[grade]

    blockers = []
    if by_sev.get('Reject', 0) > 0 or by_sev.get('Error', 0) > 0:
        for f in findings:
            if f['severity'] in ('Reject', 'Error'):
                loc = f.get('dataset') or f.get('location') or ''
                if f.get('variable'):
                    loc += '.' + f['variable']
                blockers.append({'severity': f['severity'], 'code': f['code'],
                                 'location': loc, 'detail': f['detail']})
    return score, grade, grade_label, by_sev, capped, blockers


# --------------------------------------------------------------------------- #
# 渲染
# --------------------------------------------------------------------------- #
def render_json(findings, coverage, score_info, profile, meta):
    score, grade, grade_label, by_sev, _, blockers = score_info
    return json.dumps({
        'meta': meta,
        'summary': {
            'fitness_score': score, 'grade': grade, 'grade_label': grade_label,
            'by_severity': dict(by_sev),
            'executed_rules': coverage['executed_rules'],
            'total_rules': coverage['total_rules'],
            'skipped_no_data': len(coverage['skipped_no_data']),
            'unexecuted_rules': coverage['unexecuted_rules'],
            'execution_blockers': len(blockers),
        },
        'coverage': coverage,
        'data_profile': profile,
        'execution_blockers': blockers,
        'findings': findings,
    }, ensure_ascii=False, indent=2)


def render_markdown(findings, coverage, score_info, profile, meta):
    score, grade, grade_label, by_sev, _, blockers = score_info
    w = MARKET_WEIGHTS.get(meta.get('market', 'all'), MARKET_WEIGHTS['all'])
    L = []
    L.append('# Pinnacle 21 SDTM 校验报告')
    L.append('')
    L.append('- 生成时间：%s  ' % meta.get('generated_at', ''))
    L.append('- 目标市场：**%s**（severity 口径）  ' % meta.get('market', 'all'))
    L.append('- 标准版本：%s  ' % (meta.get('standard_version') or '不限（规则自带版本标记）'))
    L.append('- 规则来源：%s  ' % RULE_SOURCE)
    L.append('- 校验数据集：%s  ' % ', '.join(meta.get('datasets_checked', [])))
    if meta.get('snapshot_ok') is False:
        L.append('- ⚠️ **快照哈希与 SHA256SUMS 不一致，请核对规则文件完整性**')
    L.append('')

    L.append('## 递交就绪度评分（SDTM Data Fitness Score）')
    L.append('')
    L.append('**%d / 100 — %s**' % (score, grade_label))
    L.append('')
    L.append('> 评分模型为 ct-sdtm 自研，口径参照 Pinnacle 21 Enterprise data fitness '
             'score 公开说明（基于 reject/error/warning 问题数与严重度加权）；'
             '当前市场权重：Reject -%d / Error -%d / Warning -%d，单规则封顶 -%d。'
             % (w['Reject'], w['Error'], w['Warning'], PER_CODE_CAP))
    L.append('')
    L.append('| 严重度 | 数量 |')
    L.append('|---|---|')
    L.append('| Reject | %d |' % by_sev.get('Reject', 0))
    L.append('| Error | %d |' % by_sev.get('Error', 0))
    L.append('| Warning | %d |' % by_sev.get('Warning', 0))
    L.append('')

    if blockers:
        L.append('## ⛔ EXECUTION BLOCKER（未清零即阻断「进入递交准备」结论）')
        L.append('')
        L.append('| 严重度 | 规则 | 位置 | 说明 |')
        L.append('|---|---|---|---|')
        for b in blockers[:30]:
            L.append('| %s | %s | %s | %s |' % (
                b['severity'], b['code'], b['location'] or '—',
                (b['detail'] or '').replace('|', '\\|')[:80]))
        if len(blockers) > 30:
            L.append('')
            L.append('> 其余 %d 条阻断项见 JSON 输出。' % (len(blockers) - 30))
        L.append('')
    else:
        L.append('## ✅ 无 EXECUTION BLOCKER')
        L.append('')
        L.append('Reject 与 Error 均已清零，可进入递交准备（就绪度结论仅覆盖本引擎'
                 '已执行规则，详见下方覆盖率披露）。')
        L.append('')

    L.append('## 规则覆盖率（诚实披露）')
    L.append('')
    L.append('- 适用规则总数（经市场/版本过滤）：**%d** 条' % coverage['total_rules'])
    L.append('- 本引擎可确定性执行：**%d** 条' % coverage['executed_rules'])
    L.append('- 有解释器但缺数据未执行：**%d** 条%s' % (
        len(coverage['skipped_no_data']),
        '（如未提供 TS 数据集/define.xml）' if coverage['skipped_no_data'] else ''))
    L.append('- 未执行（T2/T3）：**%d** 条' % coverage['unexecuted_rules'])
    L.append('- %s' % coverage['unexecuted_note'])
    L.append('')
    L.append('### 各检查器执行情况')
    L.append('')
    L.append('| 检查器 | 适用规则 | 已执行 |')
    L.append('|---|---|---|')
    for name, d in coverage['by_kind'].items():
        if d['total']:
            L.append('| %s | %d | %d |' % (name, d['total'], d['executed']))
    L.append('')

    if profile:
        L.append('## 数据画像')
        L.append('')
        L.append('| 数据集 | 记录数 | 变量数 | Req 缺列 | Req 空值行 | 日期非 ISO | CT 违规行 |')
        L.append('|---|---|---|---|---|---|---|')
        for p in profile:
            L.append('| %s | %d | %d | %s | %s | %d | %d |' % (
                p['dataset'], p['records'], p['variables'],
                ','.join(p['req_missing_columns']) or '—',
                sum(p['req_null_counts'].values()) or '—',
                p['date_non_iso'], p['ct_violations']))
        L.append('')

    L.append('## 发现清单（%d 条）' % len(findings))
    L.append('')
    order = {'Reject': 0, 'Error': 1, 'Warning': 2, 'N/A': 3}
    for f in sorted(findings, key=lambda x: (order.get(x['severity'], 3),
                                             x['code'], x['id'])):
        loc = f['dataset'] or ''
        if f['variable']:
            loc += '.' + f['variable']
        L.append('### [%s] %s · %s' % (f['severity'], f['code'], loc))
        L.append('- 类别：%s / %s  ' % (f['category_name'], f['kind_name']))
        L.append('- 机构：%s  ' % (', '.join(f['authorities']) or '—'))
        L.append('- P21 规则：%s  ' % f['message'])
        L.append('- 本地判定：%s  ' % f['detail'])
        if f['examples']:
            L.append('- 样例：`%s`' % json.dumps(f['examples'][:3], ensure_ascii=False))
        L.append('')
    if not findings:
        L.append('_未检出机构级规则问题（就绪度结论仅覆盖已执行规则）。_')
        L.append('')

    L.append('---')
    L.append('> 本报告由 ct-sdtm p21_check.py 生成（%s）。P21 规则为 Certara 对 '
             'CDISC 标准的实现而非标准本身；未执行规则不构成「通过」结论。'
             '三层验证范围见 references/validation-scope.md。' % VERSION)
    return '\n'.join(L)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Pinnacle 21 SDTM 机构级规则校验 + 递交就绪度评分（零联网）')
    ap.add_argument('--sdtm-dir', required=True, help='SDTM CSV 输出目录')
    ap.add_argument('--market', default='all', choices=['fda', 'pmda', 'nmpa', 'all'],
                    help='目标监管市场 severity 口径（默认 all=三机构最严）')
    ap.add_argument('--standard-version', default=None,
                    choices=['3-2', '3-3', '3.4'],
                    help='按 SDTMIG 版本裁剪规则集（默认不限）')
    ap.add_argument('--rules', default=DEFAULT_RULES, help='P21 SDTM 规则 JSON 路径')
    ap.add_argument('--define-xml', default=None,
                    help='define.xml 路径（用于 DD0101 存在性校验）')
    ap.add_argument('--datasets', default=None,
                    help='仅校验指定数据集（逗号分隔，如 DM,AE,TS），默认全部')
    ap.add_argument('--out', default=None,
                    help='输出路径；.md 结尾输出 Markdown，否则 JSON')
    ap.add_argument('--fail-on', default='reject',
                    choices=['reject', 'error', 'warning', 'none'],
                    help='CI 门禁阈值（默认 reject；none=仅报告不失败）')
    args = ap.parse_args(argv)

    datasets = load_datasets_dir(args.sdtm_dir)
    if not datasets:
        sys.stderr.write('[p21_check] 警告：%s 未读取到任何 SDTM CSV 数据集\n'
                         % args.sdtm_dir)
    if args.datasets:
        keep = {d.strip().upper() for d in args.datasets.split(',') if d.strip()}
        datasets = {k: v for k, v in datasets.items() if k in keep}

    try:
        rules_all = load_rules(args.rules)
    except Exception as e:
        sys.stderr.write('[p21_check] 规则文件读取失败：%s\n' % e)
        return 2
    rules = filter_rules(rules_all, args.market, args.standard_version)

    ok, actual, expected = verify_snapshot(args.rules)
    if not ok:
        sys.stderr.write('[p21_check] ⚠️ 规则快照哈希与 SHA256SUMS 不一致'
                         '（actual=%s… expected=%s…），请核对文件完整性\n'
                         % (actual[:12], (expected or '')[:12]))

    findings, coverage = run_checks(datasets, rules, args.market, args.define_xml)
    score_info = fitness_score(findings, args.market)
    profile = data_profile(datasets)

    meta = {
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'market': args.market,
        'standard_version': args.standard_version,
        'rule_source': RULE_SOURCE,
        'rule_snapshot_date': RULE_SNAPSHOT_DATE,
        'rule_snapshot_sha256': actual,
        'snapshot_ok': ok,
        'engine': 'ct-sdtm p21_check.py %s' % VERSION,
        'datasets_checked': sorted(datasets.keys()),
    }

    report = render_json(findings, coverage, score_info, profile, meta)
    if args.out:
        if args.out.lower().endswith('.md'):
            text = render_markdown(findings, coverage, score_info, profile, meta)
        else:
            text = report
        outdir = os.path.dirname(os.path.abspath(args.out))
        if outdir:
            os.makedirs(outdir, exist_ok=True)
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(text)
        sys.stderr.write('[p21_check] 报告已写出：%s\n' % args.out)

    score, grade, grade_label, by_sev, _, blockers = score_info
    sys.stderr.write(
        '[p21_check] fitness score=%d/100 (%s) | Reject=%d Error=%d Warning=%d | '
        '规则执行 %d/%d（跳过 %d / 未执行 %d）\n'
        % (score, grade, by_sev.get('Reject', 0), by_sev.get('Error', 0),
           by_sev.get('Warning', 0), coverage['executed_rules'],
           coverage['total_rules'], len(coverage['skipped_no_data']),
           coverage['unexecuted_rules']))
    if args.out is None:
        print(report)

    gate = {'reject': 3, 'error': 2, 'warning': 1, 'none': -1}[args.fail_on]
    if gate < 0:
        return 0
    hit = any(SEV_RANK.get(f['severity'], 0) >= gate for f in findings)
    return 1 if hit else 0


if __name__ == '__main__':
    sys.exit(main())
