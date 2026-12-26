#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
define_self_check.py — Define-XML 2.1 递交元数据自校验引擎（P21 DD/OD 规则归因）
（《CT-SDTM 改进方案》S1-3）

定位（不偏离 ct-sdtm 框架）：
  ct-sdtm 校验层三轨分工，本脚本是第三轨「元数据轨」：
    1) sdtm_build.validate_sdtm_gates：CG 自有规则（映射期，编号 CG.*）；
    2) p21_check.py：P21 SDTM 数据集规则（递交期，编号 SD*/CT*，--market 口径）
       + Data Fitness Score；
    3) 本脚本：P21 Define-XML 规则（递交期，编号 OD*/DD*）——校验 define.xml
       元数据文件本身；提供 --sdtm-dir 时联动做 define↔dataset 接口检查
       （SD0054/SD0055/SD0059/SD0060/SD0061/SD1063 + DD0136/DD0137）。
  三轨编号并列登记于 references/rule_registry.json（S2-1），互不替代。
  DD0101（define.xml 文件缺失）由 p21_check.py 的 missing-define 检查器在
  数据集侧执行，本脚本不重复。

与 ct-base 共享件的关系（同步闸门）：
  define_xml_kit.py 是 ct-base 字节级同步共享件（叶子侧禁止本地改），其
  validate_define_xml() 提供 DEFINE.* 内部规则（OID 唯一性/引用完整性/
  结构必填）。本脚本不改共享件，在其上加三层：
    Part A  P21 归因结构检查：对 Define-XML.json 快照 167 条规则中可本地
            确定性执行的 T1 子集逐条实现（重复/引用缺失/必填缺失/枚举值/
            键序列/标签比对等），每条发现引用 P21 原始 code + message +
            机构 severity（按 --market 裁剪）；
    Part B  共享件通道：validate_define_xml() 的 DEFINE.* issue 经映射表
            归因到 P21 code，与 Part A 已执行 code 按目标去重（互备不重报）；
    Part C  define↔dataset 交叉检查（--sdtm-dir 提供时；SD* 规则取自
            SDTM.json 快照，按同一 --market 口径裁剪）。

诚实披露覆盖率：
  executed（Part A/B/C 实际执行）vs unexecuted（需 XSD schema/外部词典/
  NCI ExtCodeID/MedDRA/CRF 页标注/ADaM arm 元数据/值级语义，分类列原因），
  不冒充覆盖。未执行规则不构成「通过」结论。

已知生成器偏差（自检会如实报告，非用户数据问题）：
  本技能 define.xml 由 ct-base 共享件 define_xml_kit 生成，与 P21 v2.1
  口径存在已知差距，自检命中时会在报告「已知生成器偏差」区分组说明：
    · DD0073 def:Origin Type='CRF' 为 v2.0 词汇（v2.1 要求 'Collected'）；
    · DD0055 SUPPAE 的 Class='SUPPLEMENTARY QUALIFIERS' 不在 GNRLOBSC；
    · DD0056 未生成 def:ArchiveLocationID/def:leaf（无 PDF 附件链）；
    · DD0068 datetime 变量携带 Length；
    · DD0106/0107/0108 DOMAIN/RDOMAIN/STUDYID 的 Origin 约定；
    · DD0137 SUPP* 的 ItemDef Description 直接写变量名（非标准英文标签）；
    · DD0020B/DD0109/OD0071 等完整清单见 KNOWN_GENERATOR_DEVIATIONS。
  修正需上游 ct-base 支持，叶子侧不私自改共享件。

CLI:
  python scripts/define_self_check.py --define-xml out/sdtm/define.xml
  python scripts/define_self_check.py --define-xml out/sdtm/define.xml \
      --sdtm-dir out/sdtm --market pmda --out out/define_report.md
  python scripts/define_self_check.py --define-xml ... --define-version 2-1

退出码：0 = 未触发门禁；1 = 触发 --fail-on 阈值（默认 reject）；2 = 用法/输入错误。
"""
import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
SKILL_ROOT = os.path.join(HERE, '..')
from _refs import ref_path
DEFAULT_DEFINE_RULES = os.path.join(
    SKILL_ROOT, 'references', 'pinnacle21_validation_rules', 'Define-XML.json')
DEFAULT_SDTM_RULES = os.path.join(
    SKILL_ROOT, 'references', 'pinnacle21_validation_rules', 'SDTM.json')

VERSION = '1.0.0'

# 复用 p21_check 的市场口径/评分/快照校验体系（同一套 severity 语义）
from p21_check import (  # noqa: E402
    SEV_RANK, MARKETS, MARKET_WEIGHTS, PER_CODE_CAP, RULE_SOURCE,
    RULE_SNAPSHOT_DATE, rule_market_sev, rule_authorities, filter_rules,
    load_rules, verify_snapshot, fitness_score, load_datasets_dir,
    _is_blank, _norm, _normu, _is_number,
)
# 镜像单源化：引擎脚本唯一副本在 adapters/coze/scripts，这里引导 sys.path
_COZE_SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             'adapters', 'coze', 'scripts')
if _COZE_SCRIPTS not in sys.path:
    sys.path.insert(0, _COZE_SCRIPTS)
import define_xml_kit  # noqa: E402  ct-base 共享件（只读调用，不修改）
from sdtm_build import _load_domain_ref  # noqa: E402

XML_LANG = '{http://www.w3.org/XML/1998/namespace}lang'
XLINK_HREF = '{http://www.w3.org/1999/xlink}href'

# ---------------------------------------------------------------- 常量
# OD0075：Define-XML v2.1 + ISO 21090 合法 DataType（P21 OD0075 口径）
VALID_DATATYPES = {
    'text', 'integer', 'float', 'datetime', 'date', 'time',
    'partialDate', 'partialTime', 'partialDatetime', 'incompleteDatetime',
    'durationDateTime',
}
# DD0073：Define-XML v2.1 SDTM 合法 Origin Type（v2.0 的 CRF/eDT 不在其列）
VALID_ORIGIN_TYPES_V21 = {'Collected', 'Derived', 'Assigned', 'Protocol',
                          'Predecessor'}
VALID_ORIGIN_TYPES_V20 = {'CRF', 'Derived', 'Assigned', 'Protocol', 'eDT',
                          'Predecessor'}
# DD0055：GNRLOBSC（C103329）数据集 Class 值（Define-CT 2022-09-30）
VALID_CLASSES = {
    'ADAM OTHER', 'BASIC DATA STRUCTURE', 'DEVICE LEVEL ANALYSIS DATASET',
    'EVENTS', 'FINDINGS ABOUT', 'FINDINGS', 'INTERVENTIONS',
    'MEDICAL DEVICE BASIC DATA STRUCTURE',
    'MEDICAL DEVICE OCCURRENCE DATA STRUCTURE', 'OCCURRENCE DATA STRUCTURE',
    'RELATIONSHIP', 'SPECIAL PURPOSE', 'STUDY REFERENCE',
    'SUBJECT LEVEL ANALYSIS DATASET', 'TRIAL DESIGN',
}
# DD0021：STDNAM codelist（Define-CT）+ P21 明确列出的 v2.0/v1.0 历史值
VALID_STANDARD_NAMES = {
    'ADAMIG', 'ADAMIG-MD', 'BIMO', 'CDISC/NCI', 'SDTMIG', 'SDTMIG-AP',
    'SDTMIG-MD', 'SENDIG', 'SENDIG-AR', 'SENDIG-DART', 'SENDIG-GENETOX',
    'TIG-ADAM', 'TIG-SDTM', 'TIG-SEND',
    'SDTM-IG', 'SEND-IG', 'ADAM-IG',
    'CDISC SDTM', 'CDISC SEND', 'CDISC ADAM',
}
# DD0022：各 Standard Name 的合法 Version（P21 规则描述明文列出）
VALID_STANDARD_VERSIONS = {
    'SDTMIG': {'3.1.2', '3.1.3', '3.2', '3.3', '3.4'},
    'SDTM-IG': {'3.1.2', '3.1.3', '3.2', '3.3', '3.4'},
    'SENDIG': {'3.0', '3.1', '3.1.1'},
    'SEND-IG': {'3.0', '3.1', '3.1.1'},
    'SENDIG-AR': {'1.0'}, 'SEND-IG-AR': {'1.0'},
    'SENDIG-DART': {'1.1'}, 'SEND-IG-DART': {'1.1'},
    'SENDIG-GENETOX': {'1.0'}, 'SEND-IG-GENETOX': {'1.0'},
    'ADAMIG': {'1.0', '1.1', '1.2', '1.3'}, 'ADAM-IG': {'1.0', '1.1', '1.2', '1.3'},
    'BIMO': {'1.0', '2.0', '3.0'},
}
# DD0141：STDSTAT codelist
VALID_STD_STATUS = {'DRAFT', 'FINAL', 'PROVISIONAL'}
_SD_STD_NAMES = {'SDTMIG', 'SDTM-IG', 'SDTMIG-AP', 'SDTMIG-MD',
                 'SENDIG', 'SEND-IG', 'SENDIG-AR', 'SENDIG-DART',
                 'SENDIG-GENETOX'}
_ADAM_STD_NAMES = {'ADAMIG', 'ADAM-IG', 'ADAMIG-MD'}
_RE_DEFINE_VER = re.compile(r'^(2\.0\.0|2\.1\.\d+)$')
_RE_INT = re.compile(r'^-?\d+$')
_RE_LANG_TAG = re.compile(r'^[a-zA-Z]{1,8}(-[a-zA-Z0-9]{1,8})*$')
_RE_SAS_NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
_RE_SAS_FORMAT = re.compile(r'^\$?[A-Za-z_][A-Za-z0-9_]*\.?$')
_RE_DAY_VAR = re.compile(r'^(?:[A-Z0-9]+)?(?:DY|STDY|ENDY)$')

# 检查器细类 → 中文名（by_kind 覆盖率表）
DEFINE_KIND_NAMES = {
    'xml-wellformed': 'XML 良构与声明',
    'namespace': '命名空间引用',
    'oid-unique': 'OID 唯一性',
    'reference': '引用完整性',
    'required-attr': '必填属性完整性',
    'required-element': '必填元素完整性',
    'enum-value': '枚举值合法性',
    'duplicate-in-scope': '作用域内重复',
    'key-sequence': '键序列完整性',
    'label-match': '标签与 CDISC 标准一致',
    'origin-convention': 'Origin 约定',
    'define-dataset-interface': 'define↔dataset 接口',
    'shared-kit': '共享件通道（DEFINE.*）',
}


def _mk(code, dataset, variable, detail, n_rows=0, examples=None, dedup=None):
    return {'code': code, 'dataset': dataset, 'variable': variable or '',
            'detail': detail, 'n_rows': n_rows, 'examples': examples or [],
            'dedup_key': dedup or ('%s|%s|%s' % (code, dataset, variable))}


# ---------------------------------------------------------------- 模型解析
def _ln(tag):
    return tag.split('}', 1)[1] if '}' in tag else tag


def _attrs(elem):
    return {_ln(k): v for k, v in elem.attrib.items()}


def _kids(elem, name):
    return [c for c in elem if _ln(c.tag) == name]


def _kid(elem, name):
    ks = _kids(elem, name)
    return ks[0] if ks else None


def _desc_texts(elem):
    """Description/TranslatedText → {lang: text}（v2.x 标签载体）。"""
    out = {}
    for d in _kids(elem, 'Description'):
        for tt in _kids(d, 'TranslatedText'):
            out[tt.get(XML_LANG, '')] = (tt.text or '').strip()
    return out


def parse_define(xml_path):
    """解析 define.xml 为结构化模型。

    返回 (model, parse_error)。命名空间无关（按 localname 访问），兼容
    Define-XML 2.0/2.1 与 ODM 1.3.x。parse_error 非空时 model 为 None。
    """
    import xml.etree.ElementTree as ET
    try:
        with open(xml_path, 'rb') as f:
            head = f.read(128)
    except Exception as e:
        return None, '文件读取失败：%s' % e
    has_decl = head.lstrip(b'\xef\xbb\xbf').startswith(b'<?xml')
    try:
        tree = ET.parse(xml_path)
    except Exception as e:
        return None, str(e)
    root = tree.getroot()
    ratt = _attrs(root)

    # def 命名空间使用检测：ElementTree 的 attrib 不含 xmlns 声明，
    # 需扫描元素标签/属性键中是否出现 def 命名空间 URI
    def_ns_ok = False
    for _el in root.iter():
        if 'ns/def/v' in _el.tag or any('ns/def/v' in k for k in _el.attrib):
            def_ns_ok = True
            break

    model = {
        'path': xml_path,
        'root_tag': _ln(root.tag),
        'file_type': ratt.get('FileType', ''),
        'has_xml_decl': has_decl,
        'def_ns_ok': def_ns_ok,
        'creation_datetime': ratt.get('CreationDateTime', ''),
        'as_of': ratt.get('AsOfDate', ratt.get('AsOfDateTime', '')),
        'study_oids': [], 'mdv_oids': [], 'define_version': '',
        'standards': [], 'igs': [], 'itemdefs': {}, 'codelists': {},
        'methods': {}, 'vldefs': [], 'commentdefs': {},
        'leaves': [], 'whereclauses': [],
        'pi_stylesheets': [], 'subclasses': [],
        'oid_occ': {},
    }

    for st in root.iter():
        if _ln(st.tag) == 'Study':
            model['study_oids'].append(st.get('OID', ''))
        elif _ln(st.tag) == 'MetaDataVersion':
            a = _attrs(st)
            model['mdv_oids'].append(a.get('OID', ''))
            model['define_version'] = a.get('DefineVersion', '')
            for std_wrap in _kids(st, 'Standards'):
                for std in _kids(std_wrap, 'Standard'):
                    sa = _attrs(std)
                    model['standards'].append({
                        'oid': sa.get('OID', ''), 'name': sa.get('Name', ''),
                        'version': sa.get('Version', ''),
                        'type': sa.get('Type', ''),
                        'status': sa.get('Status', ''),
                        'publishingset': sa.get('PublishingSet', '')})

    # ItemGroupDef
    for ig in root.iter():
        if _ln(ig.tag) != 'ItemGroupDef':
            continue
        a = _attrs(ig)
        refs = []
        for ir in _kids(ig, 'ItemRef'):
            ra = _attrs(ir)
            refs.append({
                'itemoid': ra.get('ItemOID', ''),
                'order': ra.get('OrderNumber', ''),
                'mandatory': ra.get('Mandatory', ''),
                'keyseq': ra.get('KeySequence', ''),
                'role': ra.get('Role', ''),
                'methodoid': ra.get('MethodOID', ''),
                'vloid': ra.get('ValueListOID', ''),
                'wc_oid': ra.get('WhereClauseOID', ''),
            })
        model['igs'].append({
            'oid': a.get('OID', ''), 'name': a.get('Name', ''),
            'domain': a.get('Domain', ''), 'cls': a.get('Class', ''),
            'sasname': a.get('SASDatasetName', ''),
            'repeating': a.get('Repeating', ''),
            'isref': a.get('IsReferenceData', ''),
            'comment_oid': a.get('CommentOID', ''),
            'archive': a.get('ArchiveLocationID', ''),
            'has_no_data': a.get('HasNoData', ''),
            'is_non_standard': a.get('IsNonStandard', ''),
            'structure': a.get('Structure', ''),
            'standard_oid': a.get('StandardOID', ''),
            'subclass': a.get('SubClass', ''),
            'desc': _desc_texts(ig),
            'aliases': [{'context': _attrs(al).get('Context', ''),
                         'name': _attrs(al).get('Name', '')}
                        for al in _kids(ig, 'Alias')],
            'itemrefs': refs,
        })

    # ItemDef
    for it in root.iter():
        if _ln(it.tag) != 'ItemDef':
            continue
        a = _attrs(it)
        origin_el = None
        for c in it:
            if _ln(c.tag) == 'Origin':
                origin_el = c
                break
        clr = _kid(it, 'CodeListRef')
        model['oid_occ'].setdefault('ItemDef', []).append(a.get('OID', ''))
        model['itemdefs'][a.get('OID', '')] = {
            'oid': a.get('OID', ''), 'name': a.get('Name', ''),
            'datatype': a.get('DataType', ''),
            'length': a.get('Length', ''),
            'sigdigits': a.get('SignificantDigits', ''),
            'sasfield': a.get('SASFieldName', ''),
            'comment_oid': a.get('CommentOID', ''),
            'display_format': a.get('DisplayFormat',
                                    a.get('SASFormatName', '')),
            'is_non_standard': a.get('IsNonStandard', ''),
            'standard_oid': a.get('StandardOID', ''),
            'origin_type': (_attrs(origin_el).get('Type', '')
                            if origin_el is not None else ''),
            'origin_source': (_attrs(origin_el).get('Source', '')
                              if origin_el is not None else ''),
            'predecessor': _kid(it, 'Predecessor') is not None,
            'codelist_ref': (_attrs(clr).get('CodeListOID', '')
                             if clr is not None else ''),
            'vlrefs': [_attrs(v).get('ValueListOID', '')
                       for v in _kids(it, 'ValueListRef')],
            'desc': _desc_texts(it),
            'aliases': [{'context': _attrs(al).get('Context', ''),
                         'name': _attrs(al).get('Name', '')}
                        for al in _kids(it, 'Alias')],
        }

    # CodeList
    for cl in root.iter():
        if _ln(cl.tag) != 'CodeList':
            continue
        a = _attrs(cl)
        items = []
        for c in cl:
            cn = _ln(c.tag)
            if cn in ('CodeListItem', 'EnumeratedItem'):
                ca = _attrs(c)
                items.append({
                    'type': cn, 'coded': ca.get('CodedValue', ''),
                    'decode': (_kid(c, 'Decode').text or '').strip()
                    if _kid(c, 'Decode') is not None else None,
                    'order': ca.get('OrderNumber', ''),
                    'rank': ca.get('Rank', ''),
                    'ext': ca.get('ExtendedValue', ''),
                    'nci': '', 'aliases': []})
        model['oid_occ'].setdefault('CodeList', []).append(a.get('OID', ''))
        model['codelists'][a.get('OID', '')] = {
            'oid': a.get('OID', ''), 'name': a.get('Name', ''),
            'datatype': a.get('DataType', ''),
            'is_non_standard': a.get('IsNonStandard', ''),
            'standard_oid': a.get('StandardOID', ''),
            'dictionary': a.get('Dictionary', ''),
            'version': a.get('Version', ''),
            'external': _kid(cl, 'ExternalCodeList') is not None,
            'items': items,
            'aliases': [{'context': _attrs(al).get('Context', ''),
                         'name': _attrs(al).get('Name', '')}
                        for al in _kids(cl, 'Alias')],
        }

    # MethodDef / ValueListDef / CommentDef
    for md in root.iter():
        if _ln(md.tag) != 'MethodDef':
            continue
        a = _attrs(md)
        model['oid_occ'].setdefault('MethodDef', []).append(a.get('OID', ''))
        model['methods'][a.get('OID', '')] = {
            'oid': a.get('OID', ''), 'name': a.get('Name', ''),
            'type': a.get('Type', ''), 'desc': _desc_texts(md)}
    for vl in root.iter():
        if _ln(vl.tag) == 'ValueListDef':
            model['vldefs'].append(_attrs(vl).get('OID', ''))
    for cd in root.iter():
        if _ln(cd.tag) == 'CommentDef':
            model['oid_occ'].setdefault('CommentDef', []).append(
                _attrs(cd).get('OID', ''))
            model['commentdefs'][_attrs(cd).get('OID', '')] = {
                'desc': _desc_texts(cd)}
    # def:leaf（归档位置）
    for lf in root.iter():
        if _ln(lf.tag) == 'leaf':
            model['leaves'].append({'id': _attrs(lf).get('ID', ''),
                                    'href': lf.get(XLINK_HREF, '')})
    # WhereClauseDef（值级条件）
    for wc in root.iter():
        if _ln(wc.tag) != 'WhereClauseDef':
            continue
        wa = _attrs(wc)
        ranges = []
        for rc in wc.iter():
            if _ln(rc.tag) == 'RangeCheck':
                ra = _attrs(rc)
                cv = _kid(rc, 'CheckValue')
                ranges.append({
                    'itemoid': ra.get('ItemOID', ''),
                    'softhard': ra.get('SoftHard', ''),
                    'comparator': ra.get('Comparator', ''),
                    'assigned': (cv.text or '').strip() if cv is not None
                    and cv.text else ''})
        model['whereclauses'].append({
            'oid': wa.get('OID', ''), 'ranges': ranges,
            'rank': wa.get('Rank', '')})
    # def:Subclass
    for sc in root.iter():
        if _ln(sc.tag) == 'SubClass':
            model['subclasses'].append(_attrs(sc).get('Name', ''))
    # xml-stylesheet 处理指令（ElementTree 不保留 PI，读原文）
    try:
        with open(xml_path, encoding='utf-8', errors='replace') as f:
            txt = f.read()
        model['pi_stylesheets'] = re.findall(
            r"<\?xml-stylesheet[^>]*?href=['\"]([^'\"]+)['\"]", txt)
    except Exception:
        model['pi_stylesheets'] = []
    return model, None


# ---------------------------------------------------------------- Part A
def _std_names(model):
    return {s['name'] for s in model['standards']}


def _is_sdtm_submission(model):
    return bool(_std_names(model) & _SD_STD_NAMES)


def _is_adam_submission(model):
    return bool(_std_names(model) & _ADAM_STD_NAMES)


# ---- XML 良构/声明/根元素 ----
def chk_od0001(model, datasets):
    # 解析失败已在 run 层直接报告；解析成功即良构性通过
    return [], None


def chk_od0010(model, datasets):
    if model['has_xml_decl']:
        return [], None
    return [_mk('OD0010', '(define.xml)', '',
                '文件缺少 XML 声明（<?xml ... ?> 开头）')], None


def chk_od0012(model, datasets):
    if model['root_tag'] == 'ODM':
        return [], None
    return [_mk('OD0012', '(define.xml)', '',
                '根元素为 <%s>，Define.xml 要求根元素为 ODM' % model['root_tag'])], None


def chk_dd0002(model, datasets):
    if model['def_ns_ok']:
        return [], None
    return [_mk('DD0002', '(define.xml)', '',
                '根元素未声明 Define-XML def 命名空间'
                '（xmlns:def="http://www.cdisc.org/ns/def/v2.x"）')], None


def chk_dd0019(model, datasets):
    if not model['file_type'] or model['file_type'] == 'Snapshot':
        return [], None
    return [_mk('DD0019', '(define.xml)', 'FileType',
                'FileType=%r，递交级 define.xml 要求 Snapshot'
                % model['file_type'])], None


def chk_dd0020b(model, datasets):
    v = model['define_version']
    if not v:
        return [_mk('DD0020B', '(define.xml)', 'def:DefineVersion',
                    'MetaDataVersion 缺少 def:DefineVersion 属性')], None
    if _RE_DEFINE_VER.match(v):
        return [], None
    return [_mk('DD0020B', '(define.xml)', 'def:DefineVersion',
                'def:DefineVersion=%r 非法：v2.0 要求 2.0.0、v2.1 要求 '
                "'2.1.n'（n 为 schema 补丁号）" % v)], None


def chk_dd0021(model, datasets):
    out = []
    for s in model['standards']:
        if s['name'] and s['name'] not in VALID_STANDARD_NAMES:
            out.append(_mk('DD0021', '(define.xml)', 'def:Standard@Name',
                           'Standard Name=%r 不在 STDNAM codelist 合法值内'
                           % s['name']))
    return out, None


def chk_dd0022(model, datasets):
    out = []
    for s in model['standards']:
        allowed = VALID_STANDARD_VERSIONS.get(s['name'])
        if allowed is None or not s['version']:
            continue
        if s['version'] not in allowed:
            out.append(_mk(
                'DD0022', '(define.xml)', 'def:Standard@Version',
                'Standard %s Version=%r 非法（合法值：%s）'
                % (s['name'], s['version'], '/'.join(sorted(allowed)))))
    return out, None


def chk_dd0141(model, datasets):
    out = []
    for s in model['standards']:
        if s['status'] and s['status'] not in VALID_STD_STATUS:
            out.append(_mk('DD0141', '(define.xml)', 'def:Standard@Status',
                           'Status=%r 不在 STDSTAT codelist 合法值内'
                           '（DRAFT/FINAL/PROVISIONAL，大小写敏感）'
                           % s['status']))
    return out, None


def chk_dd0119(model, datasets):
    out = []
    for s in model['standards']:
        if s['type'] == 'CT' and not s['publishingset']:
            out.append(_mk('DD0119', '(define.xml)',
                           'def:Standard@PublishingSet',
                           "Type='CT' 的 Standard 缺少 PublishingSet 值"))
    return out, None


def chk_dd0150(model, datasets):
    if model['standards']:
        return [], None
    return [_mk('DD0150', '(define.xml)', 'def:Standards',
                '未声明任何 def:Standard（SDTMIG/SENDIG/ADaMIG 等）')], None


# ---- OID 唯一性 ----
def _occ_oids(model, elem, fallback):
    """按出现次数收集 OID（保留重复；旧模型无 oid_occ 时回退 dict keys）。"""
    return model.get('oid_occ', {}).get(elem) or fallback


def _dup_oid_check(oid_list, elem_name, code, cn_name):
    seen = {}
    out = []
    for oid in oid_list:
        if not oid:
            continue
        if oid in seen:
            out.append(_mk(code, '(define.xml)', elem_name + '@OID',
                           '%s OID 重复：%s' % (cn_name, oid),
                           dedup='%s|%s' % (code, oid)))
        seen[oid] = True
    return out


def chk_od0022(model, datasets):
    return _dup_oid_check(model['study_oids'], 'Study', 'OD0022', 'Study'), None


def chk_od0027(model, datasets):
    return _dup_oid_check(model['mdv_oids'], 'MetaDataVersion', 'OD0027',
                          'MetaDataVersion'), None


def chk_od0030(model, datasets):
    return _dup_oid_check([ig['oid'] for ig in model['igs']], 'ItemGroupDef',
                          'OD0030', 'ItemGroupDef'), None


def chk_od0031(model, datasets):
    return _dup_oid_check(
        _occ_oids(model, 'ItemDef', list(model['itemdefs'].keys())),
        'ItemDef', 'OD0031', 'ItemDef'), None


def chk_od0032(model, datasets):
    return _dup_oid_check(
        _occ_oids(model, 'CodeList', list(model['codelists'].keys())),
        'CodeList', 'OD0032', 'CodeList'), None


def chk_dd0013(model, datasets):
    return _dup_oid_check(
        _occ_oids(model, 'MethodDef', list(model['methods'].keys())),
        'MethodDef', 'DD0013', 'MethodDef'), None


def chk_dd0014(model, datasets):
    return _dup_oid_check(model['vldefs'], 'ValueListDef', 'DD0014',
                          'ValueListDef'), None


def chk_dd0083(model, datasets):
    return _dup_oid_check(
        _occ_oids(model, 'CommentDef', list(model['commentdefs'].keys())),
        'CommentDef', 'DD0083', 'CommentDef'), None


# ---- 引用完整性 ----
def chk_od0046(model, datasets):
    out = []
    for ig in model['igs']:
        for ir in ig['itemrefs']:
            if ir['itemoid'] and ir['itemoid'] not in model['itemdefs']:
                out.append(_mk('OD0046', ig['name'], ir['itemoid'],
                               'ItemRef 指向不存在的 ItemDef：ItemOID=%s'
                               % ir['itemoid'],
                               dedup='OD0046|%s' % ir['itemoid']))
    return out, None


def chk_dd0016(model, datasets):
    out = []
    for ig in model['igs']:
        for ir in ig['itemrefs']:
            if ir['methodoid'] and ir['methodoid'] not in model['methods']:
                out.append(_mk('DD0016', ig['name'], ir['itemoid'],
                               'ItemRef@MethodOID 指向不存在的 MethodDef：%s'
                               % ir['methodoid'],
                               dedup='DD0016|%s' % ir['methodoid']))
    return out, None


def chk_dd0017(model, datasets):
    out = []
    refs = []
    for ig in model['igs']:
        for ir in ig['itemrefs']:
            if ir['vloid']:
                refs.append((ig['name'], ir['itemoid'], ir['vloid']))
    for oid, itd in model['itemdefs'].items():
        for v in itd['vlrefs']:
            if v:
                refs.append(('(ItemDef %s)' % itd['name'], oid, v))
    for loc, var, v in refs:
        if v not in model['vldefs']:
            out.append(_mk('DD0017', loc, var,
                           '引用的 ValueListDef 不存在：ValueListOID=%s' % v,
                           dedup='DD0017|%s' % v))
    return out, None


def chk_od0048(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['codelist_ref'] and itd['codelist_ref'] not in model['codelists']:
            out.append(_mk('OD0048', '(define.xml)', itd['name'],
                           'CodeListRef 指向不存在的 CodeList：%s'
                           % itd['codelist_ref'],
                           dedup='OD0048|%s' % itd['codelist_ref']))
    return out, None


def chk_dd0071(model, datasets):
    out = []
    refs = []
    for ig in model['igs']:
        if ig['comment_oid']:
            refs.append((ig['name'], ig['comment_oid']))
    for oid, itd in model['itemdefs'].items():
        if itd['comment_oid']:
            refs.append(('(ItemDef %s)' % itd['name'], itd['comment_oid']))
    for loc, c in refs:
        if c not in model['commentdefs']:
            out.append(_mk('DD0071', loc, '',
                           'def:CommentOID 指向不存在的 CommentDef：%s' % c,
                           dedup='DD0071|%s' % c))
    return out, None


def chk_dd0018(model, datasets):
    """IG@def:ArchiveLocationID 必须命中某个 def:leaf@ID。"""
    leaf_ids = {lf['id'] for lf in model['leaves'] if lf['id']}
    out = []
    for ig in model['igs']:
        if ig['archive'] and ig['archive'] not in leaf_ids:
            out.append(_mk('DD0018', ig['name'], 'def:ArchiveLocationID',
                           'ArchiveLocationID=%s 无对应 def:leaf' % ig['archive'],
                           dedup='DD0018|%s' % ig['archive']))
    return out, None


def chk_dd0084(model, datasets):
    out = []
    base = os.path.dirname(os.path.abspath(model['path']))
    for lf in model['leaves']:
        if not lf['href']:
            continue
        p = lf['href'] if os.path.isabs(lf['href']) else os.path.join(base, lf['href'])
        if not os.path.isfile(p):
            out.append(_mk('DD0084', '(define.xml)', 'def:leaf@xlink:href',
                           'leaf 引用文件不存在：%s' % lf['href'],
                           dedup='DD0084|%s' % lf['href']))
    return out, None


def chk_dd0085(model, datasets):
    out = []
    base = os.path.dirname(os.path.abspath(model['path']))
    for href in model['pi_stylesheets']:
        p = href if os.path.isabs(href) else os.path.join(base, href)
        if not os.path.isfile(p):
            out.append(_mk('DD0085', '(define.xml)', 'xml-stylesheet',
                           '引用的样式表文件不存在：%s' % href,
                           dedup='DD0085|%s' % href))
    return out, None


def chk_dd0122(model, datasets):
    """IG/CodeList 的 def:StandardOID 必须命中已声明 def:Standard。"""
    std_oids = {s['oid'] for s in model['standards'] if s['oid']}
    out = []
    for ig in model['igs']:
        if ig['standard_oid'] and ig['standard_oid'] not in std_oids:
            out.append(_mk('DD0122', ig['name'], 'def:StandardOID',
                           '引用的 CDISC Standard 不存在：%s' % ig['standard_oid'],
                           dedup='DD0122|%s' % ig['standard_oid']))
    for oid, cl in model['codelists'].items():
        if cl['standard_oid'] and cl['standard_oid'] not in std_oids:
            out.append(_mk('DD0122', '(codelist %s)' % cl['name'],
                           'def:StandardOID',
                           '引用的 CDISC Standard 不存在：%s' % cl['standard_oid'],
                           dedup='DD0122|%s' % cl['standard_oid']))
    return out, None


# ---- ItemGroupDef 结构/必填 ----
def chk_od0041(model, datasets):
    out = []
    for ig in model['igs']:
        seen = set()
        for ir in ig['itemrefs']:
            if ir['itemoid'] and ir['itemoid'] in seen:
                out.append(_mk('OD0041', ig['name'], ir['itemoid'],
                               'ItemGroupDef 内 ItemRef ItemOID 重复：%s'
                               % ir['itemoid'],
                               dedup='OD0041|%s|%s' % (ig['oid'], ir['itemoid'])))
            seen.add(ir['itemoid'])
    return out, None


def chk_od0042(model, datasets):
    out = []
    for ig in model['igs']:
        seen = set()
        for ir in ig['itemrefs']:
            o = (ir['order'] or '').strip()
            if not o:
                continue
            if o in seen:
                out.append(_mk('OD0042', ig['name'], 'ItemRef@OrderNumber',
                               'OrderNumber 重复：%s' % o,
                               dedup='OD0042|%s|%s' % (ig['oid'], o)))
            seen.add(o)
    for oid, cl in model['codelists'].items():
        seen = set()
        for i in cl['items']:
            o = (i['order'] or '').strip()
            if not o:
                continue
            if o in seen:
                out.append(_mk('OD0042', '(codelist %s)' % cl['name'],
                               'CodeListItem@OrderNumber',
                               'OrderNumber 重复：%s' % o))
            seen.add(o)
    return out, None


def chk_dd0041(model, datasets):
    out = []
    for ig in model['igs']:
        seen = set()
        for ir in ig['itemrefs']:
            k = (ir['keyseq'] or '').strip()
            if not k:
                continue
            if k in seen:
                out.append(_mk('DD0041', ig['name'], 'ItemRef@KeySequence',
                               'KeySequence 重复：%s' % k,
                               dedup='DD0041|%s|%s' % (ig['oid'], k)))
            seen.add(k)
    return out, None


def chk_dd0040(model, datasets):
    out = []
    for ig in model['igs']:
        keys = [ir['keyseq'].strip() for ir in ig['itemrefs']
                if (ir['keyseq'] or '').strip()]
        if ig['itemrefs'] and not keys:
            out.append(_mk('DD0040', ig['name'], 'ItemRef@KeySequence',
                           '数据集未定义任何键变量（KeySequence 全空）'))
    return out, None


def chk_od0072(model, datasets):
    out = []
    for ig in model['igs']:
        if ig['repeating'] and ig['repeating'] not in ('Yes', 'No'):
            out.append(_mk('OD0072', ig['name'], '@Repeating',
                           'Repeating=%r 非法（应为 Yes/No）' % ig['repeating']))
    return out, None


def chk_od0073(model, datasets):
    out = []
    for ig in model['igs']:
        if ig['isref'] and ig['isref'] not in ('Yes', 'No'):
            out.append(_mk('OD0073', ig['name'], '@IsReferenceData',
                           'IsReferenceData=%r 非法（应为 Yes/No）' % ig['isref']))
    return out, None


def chk_dd0135(model, datasets):
    out = []
    for ig in model['igs']:
        if ig['isref'] == 'Yes' and ig['repeating'] != 'No':
            out.append(_mk('DD0135', ig['name'], '@Repeating/@IsReferenceData',
                           'IsReferenceData=Yes 时 Repeating 必须为 No'
                           '（当前 %r）' % ig['repeating']))
    return out, None


def chk_od0074(model, datasets):
    out = []
    for ig in model['igs']:
        for ir in ig['itemrefs']:
            if ir['mandatory'] and ir['mandatory'] not in ('Yes', 'No'):
                out.append(_mk('OD0074', ig['name'], ir['itemoid'],
                               'ItemRef@Mandatory=%r 非法（应为 Yes/No）'
                               % ir['mandatory']))
    return out, None


def chk_dd0045(model, datasets):
    if not _is_sdtm_submission(model):
        return [], 'not-sdtm-submission'
    out = []
    for ig in model['igs']:
        if not ig['domain'].strip():
            out.append(_mk('DD0045', ig['name'], 'def:Domain',
                           'SDTM 递交数据缺少 def:Domain 值'))
    return out, None


def chk_dd0046(model, datasets):
    if not _is_adam_submission(model):
        return [], 'not-adam-submission'
    out = []
    for ig in model['igs']:
        if ig['domain']:
            out.append(_mk('DD0046', ig['name'], 'def:Domain',
                           'ADaM 递交数据不得包含 def:Domain 属性'))
    return out, None


def chk_dd0047(model, datasets):
    out = []
    for ig in model['igs']:
        if not ig['sasname'].strip():
            out.append(_mk('DD0047', ig['name'], '@SASDatasetName',
                           '缺少 SASDatasetName 值'))
    return out, None


def chk_dd0048(model, datasets):
    out = []
    for ig in model['igs']:
        if ig['sasname'] and not _RE_SAS_NAME.match(ig['sasname']):
            out.append(_mk('DD0048', ig['name'], '@SASDatasetName',
                           'SASDatasetName=%r 不符合 SAS 命名规则'
                           '[A-Za-z_][A-Za-z0-9_]*' % ig['sasname']))
    return out, None


def chk_dd0049(model, datasets):
    if not _is_sdtm_submission(model):
        return [], 'not-sdtm-submission'
    out = []
    dom_count = Counter(ig['domain'] for ig in model['igs'] if ig['domain'])
    for ig in model['igs']:
        if ig['name'].startswith('SUPP'):
            continue  # SUPPQUAL 不在本规则范围
        if dom_count.get(ig['domain'], 0) > 1:
            continue  # 拆分数据集另按 DD0050/DD0063 处理
        if not (ig['name'] == ig['domain'] == ig['sasname']):
            out.append(_mk('DD0049', ig['name'], '@Name/@Domain/@SASDatasetName',
                           'Name=%r / Domain=%r / SASDatasetName=%r 不一致'
                           % (ig['name'], ig['domain'], ig['sasname'])))
    return out, None


def chk_dd0051(model, datasets):
    seen = {}
    out = []
    for ig in model['igs']:
        n = ig['sasname']
        if not n:
            continue
        if n in seen:
            out.append(_mk('DD0051', ig['name'], '@SASDatasetName',
                           'SASDatasetName 重复：%s（与 %s 冲突）'
                           % (n, seen[n]), dedup='DD0051|%s' % n))
        seen[n] = ig['name']
    return out, None


def chk_dd0054(model, datasets):
    out = []
    for ig in model['igs']:
        if not ig['cls'].strip():
            out.append(_mk('DD0054', ig['name'], 'def:Class',
                           '缺少 Class 值'))
    return out, None


def chk_dd0055(model, datasets):
    out = []
    for ig in model['igs']:
        if ig['cls'] and ig['cls'] not in VALID_CLASSES:
            out.append(_mk('DD0055', ig['name'], 'def:Class',
                           'Class=%r 不在 GNRLOBSC（C103329）codelist 内'
                           % ig['cls']))
    return out, None


def chk_dd0056(model, datasets):
    out = []
    for ig in model['igs']:
        if not ig['archive'].strip():
            out.append(_mk(
                'DD0056', ig['name'], 'def:ArchiveLocationID',
                '缺少 def:ArchiveLocationID（递交级 define.xml 要求每个'
                ' ItemGroupDef 标注归档位置，经 def:leaf 指向数据集 PDF；'
                '本技能生成器当前不产出 PDF 附件链，需补充或按机构要求豁免）'))
    return out, None


def chk_dd0057(model, datasets):
    out = []
    for ig in model['igs']:
        if not any(t.strip() for t in ig['desc'].values()):
            out.append(_mk('DD0057', ig['name'], 'odm:Description',
                           '数据集缺少 Description/TranslatedText'))
    for oid, md in model['methods'].items():
        if not any(t.strip() for t in md['desc'].values()):
            out.append(_mk('DD0057', '(MethodDef %s)' % md['name'],
                           'odm:Description', 'MethodDef 缺少 Description'))
    for oid, cd in model['commentdefs'].items():
        if not any(t.strip() for t in cd['desc'].values()):
            out.append(_mk('DD0057', '(CommentDef %s)' % oid,
                           'odm:Description', 'CommentDef 缺少 Description'))
    return out, None


def chk_dd0058(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if not any(t.strip() for t in itd['desc'].values()):
            out.append(_mk('DD0058', itd['name'], 'odm:Description',
                           '变量缺少 Description/TranslatedText（Label）'))
    return out, None


def chk_dd0062(model, datasets):
    """同一 Description 内 xml:lang 重复（按父元素归属）。"""
    import xml.etree.ElementTree as ET
    try:
        tree = ET.parse(model['path'])
    except Exception:
        return [], None
    parent = {c: p for p in tree.getroot().iter() for c in p}
    out = []
    for elem in tree.getroot().iter():
        if _ln(elem.tag) != 'Description':
            continue
        langs = [tt.get(XML_LANG, '') for tt in _kids(elem, 'TranslatedText')]
        dup = [l for l, n in Counter(langs).items() if n > 1]
        if not dup:
            continue
        owner = ''
        p = parent.get(elem)
        while p is not None:
            if _ln(p.tag) in ('ItemGroupDef', 'ItemDef', 'MethodDef',
                              'CommentDef', 'CodeList'):
                owner = _attrs(p).get('Name', _attrs(p).get('OID', ''))
                break
            p = parent.get(p)
        for l in dup:
            out.append(_mk('DD0062', owner or '(define.xml)', '',
                           '同一 Description 内 xml:lang 重复：%r' % l,
                           dedup='DD0062|%s|%s' % (owner, l)))
    return out, None


def chk_dd0063(model, datasets):
    """拆分数据集（同 Domain 同 Class 的多个 IG）必须提供 Alias。"""
    groups = Counter((ig['domain'], ig['cls']) for ig in model['igs'])
    out = []
    for ig in model['igs']:
        if groups[(ig['domain'], ig['cls'])] > 1 and not ig['aliases']:
            out.append(_mk('DD0063', ig['name'], 'odm:Alias',
                           '拆分数据集（Domain=%s Class=%s 多个 ItemGroupDef）'
                           '缺少 Alias 说明' % (ig['domain'], ig['cls'])))
    return out, None


def chk_dd0067(model, datasets):
    referenced = {ir['itemoid'] for ig in model['igs'] for ir in ig['itemrefs']}
    out = []
    for oid, itd in model['itemdefs'].items():
        if oid not in referenced:
            out.append(_mk('DD0067', '(define.xml)', itd['name'],
                           'ItemDef 未被任何 ItemRef 引用'))
    return out, None


def chk_dd0079(model, datasets):
    refd = set()
    for ig in model['igs']:
        if ig['comment_oid']:
            refd.add(ig['comment_oid'])
    for itd in model['itemdefs'].values():
        if itd['comment_oid']:
            refd.add(itd['comment_oid'])
    out = []
    for oid in model['commentdefs']:
        if oid not in refd:
            out.append(_mk('DD0079', '(define.xml)', oid,
                           'CommentDef 未被引用'))
    return out, None


def chk_dd0080(model, datasets):
    refd = {ir['methodoid'] for ig in model['igs'] for ir in ig['itemrefs']
            if ir['methodoid']}
    out = []
    for oid, md in model['methods'].items():
        if oid not in refd:
            out.append(_mk('DD0080', '(define.xml)', md['name'],
                           'MethodDef 未被引用'))
    return out, None


def chk_dd0081(model, datasets):
    refd = set()
    for ig in model['igs']:
        for ir in ig['itemrefs']:
            if ir['vloid']:
                refd.add(ir['vloid'])
    for itd in model['itemdefs'].values():
        refd.update(v for v in itd['vlrefs'] if v)
    out = []
    for oid in model['vldefs']:
        if oid not in refd:
            out.append(_mk('DD0081', '(define.xml)', oid,
                           'ValueListDef 未被引用'))
    return out, None


def chk_dd0082(model, datasets):
    refd = {itd['codelist_ref'] for itd in model['itemdefs'].values()
            if itd['codelist_ref']}
    out = []
    for oid, cl in model['codelists'].items():
        if oid not in refd:
            out.append(_mk('DD0082', '(define.xml)', cl['name'],
                           'CodeList 未被任何变量引用'))
    return out, None


def chk_dd0104(model, datasets):
    out = []
    for oid, md in model['methods'].items():
        if md['type'] and md['type'] not in ('Computation', 'Imputation'):
            out.append(_mk('DD0104', '(MethodDef %s)' % md['name'], '@Type',
                           'MethodDef Type=%r 非法（Computation/Imputation）'
                           % md['type']))
    return out, None


# ---- ItemDef 属性/必填 ----
def chk_od0075(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['datatype'] and itd['datatype'] not in VALID_DATATYPES:
            out.append(_mk('OD0075', itd['name'], '@DataType',
                           'DataType=%r 非法（合法值：%s）'
                           % (itd['datatype'], '/'.join(sorted(VALID_DATATYPES)))))
    return out, None


def chk_od0070(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['datatype'] in ('integer', 'float', 'text') and not itd['length'].strip():
            out.append(_mk('OD0070', itd['name'], '@Length',
                           'DataType=%s 缺少 Length 值' % itd['datatype']))
    return out, None


def chk_dd0068(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['length'].strip() and itd['datatype'] not in ('integer', 'float', 'text'):
            out.append(_mk('DD0068', itd['name'], '@Length',
                           'DataType=%s 不得携带 Length（当前 %r）'
                           % (itd['datatype'], itd['length'])))
    return out, None


def chk_od0071(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['datatype'] == 'float' and not itd['sigdigits'].strip():
            out.append(_mk('OD0071', itd['name'], '@SignificantDigits',
                           'float 变量缺少 SignificantDigits 值'))
    return out, None


def chk_dd0069(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['sigdigits'].strip() and itd['datatype'] != 'float':
            out.append(_mk('DD0069', itd['name'], '@SignificantDigits',
                           'DataType=%s 不得携带 SignificantDigits'
                           % itd['datatype']))
    return out, None


def chk_dd0070(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if not itd['sasfield'].strip():
            out.append(_mk('DD0070', itd['name'], '@SASFieldName',
                           '缺少 SASFieldName 值'))
    return out, None


def chk_dd0072(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if not itd['origin_type'].strip():
            out.append(_mk('DD0072', itd['name'], 'def:Origin',
                           '缺少 def:Origin（Type）'))
    return out, None


def chk_dd0073(model, datasets):
    dv = model['define_version']
    if dv.startswith('2.0'):
        valid = VALID_ORIGIN_TYPES_V20
        ver_note = 'v2.0'
    else:
        valid = VALID_ORIGIN_TYPES_V21
        ver_note = 'v2.1'
    out = []
    for oid, itd in model['itemdefs'].items():
        t = itd['origin_type']
        if t and t not in valid:
            out.append(_mk('DD0073', itd['name'], 'def:Origin@Type',
                           'Origin Type=%r 非法（Define-XML %s SDTM 合法值：%s）'
                           % (t, ver_note, '/'.join(sorted(valid)))))
    return out, None


def chk_dd0042(model, datasets):
    out = []
    for ig in model['igs']:
        for ir in ig['itemrefs']:
            itd = model['itemdefs'].get(ir['itemoid'])
            if itd and itd['origin_type'] == 'Derived' and not ir['methodoid']:
                out.append(_mk('DD0042', ig['name'], itd['name'],
                               'Origin=Derived 的变量未引用 MethodDef'
                               '（ItemRef@MethodOID 缺失）'))
    return out, None


def chk_dd0061(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['origin_type'] == 'Predecessor' and not itd['predecessor']:
            out.append(_mk('DD0061', itd['name'], 'def:Predecessor',
                           'Origin=Predecessor 缺少 Predecessor 说明'))
    return out, None


def chk_dd0076(model, datasets):
    out = []
    for cl in model['codelists'].values():
        ranks = [i['rank'] for i in cl['items'] if i['rank']]
        if ranks and len(ranks) != len(cl['items']):
            out.append(_mk('DD0076', '(codelist %s)' % cl['name'], '@Rank',
                           'CodeListItem Rank 部分缺失（%d/%d）'
                           % (len(ranks), len(cl['items']))))
    return out, None


def chk_dd0077(model, datasets):
    out = []
    for cl in model['codelists'].values():
        orders = [i['order'] for i in cl['items'] if i['order']]
        if orders and len(orders) != len(cl['items']):
            out.append(_mk('DD0077', '(codelist %s)' % cl['name'],
                           '@OrderNumber',
                           'CodeListItem OrderNumber 部分缺失（%d/%d）'
                           % (len(orders), len(cl['items']))))
    return out, None


# ---- CodeList 检查 ----
def chk_od0076(model, datasets):
    out = []
    for oid, cl in model['codelists'].items():
        if cl['datatype'] and cl['datatype'] not in ('text', 'integer', 'float'):
            out.append(_mk('OD0076', '(codelist %s)' % cl['name'], '@DataType',
                           'CodeList DataType=%r 非法（text/integer/float）'
                           % cl['datatype']))
    return out, None


def chk_od0077(model, datasets):
    out = []
    for oid, cl in model['codelists'].items():
        dt = cl['datatype']
        for i in cl['items']:
            v = i['coded']
            if not v:
                continue
            if dt == 'integer' and not re.match(r'^-?\d+$', v):
                out.append(_mk('OD0077', '(codelist %s)' % cl['name'],
                               'CodedValue', 'Term %r 与 CodeList DataType'
                               '=integer 不匹配' % v))
            elif dt == 'float':
                try:
                    float(v)
                except ValueError:
                    out.append(_mk('OD0077', '(codelist %s)' % cl['name'],
                                   'CodedValue', 'Term %r 与 CodeList DataType'
                                   '=float 不匹配' % v))
    return out, None


def chk_od0079(model, datasets):
    out = []
    for oid, cl in model['codelists'].items():
        seen = set()
        for i in cl['items']:
            v = i['coded']
            if not v:
                continue
            if v in seen:
                out.append(_mk('OD0079', '(codelist %s)' % cl['name'],
                               'CodedValue', 'Codelist Term 重复：%s' % v,
                               dedup='OD0079|%s|%s' % (cl['name'], v)))
            seen.add(v)
    return out, None


def chk_od0081(model, datasets):
    out = []
    for oid, cl in model['codelists'].items():
        if not cl['items'] and not cl['external']:
            out.append(_mk('OD0081', '(codelist %s)' % cl['name'], '',
                           'CodeList 为空（无 Term 且非 ExternalCodeList）'))
    return out, None


def chk_od0082(model, datasets):
    out = []
    for oid, cl in model['codelists'].items():
        types = {i['type'] for i in cl['items']}
        if 'CodeListItem' in types and 'EnumeratedItem' in types:
            out.append(_mk('OD0082', '(codelist %s)' % cl['name'], '',
                           'CodeListItem 与 EnumeratedItem 混用'))
    return out, None


def chk_dd0131(model, datasets):
    seen = {}
    out = []
    for oid, cl in model['codelists'].items():
        n = cl['name']
        if not n:
            continue
        if n in seen:
            out.append(_mk('DD0131', '(codelist %s)' % n, '@Name',
                           'CodeList Name 重复：%s' % n, dedup='DD0131|%s' % n))
        seen[n] = oid
    return out, None


def _ct_name_set():
    """本地 CT 库已知 codelist 名集合（变量名口径，DD0128/DD0126 用）。"""
    import term_check as _tc
    names = set(_tc.BUILTIN_CODELISTS.keys())
    try:
        lib, _ext, _av, _uv = _tc.load_ct_library()
        names |= set(lib.keys())
    except Exception:
        pass
    return names


def chk_dd0128(model, datasets):
    """非标准 codelist（名不在本地 CT 库且无 StandardOID）必须标 IsNonStandard。"""
    ct_names = _ct_name_set()
    out = []
    for oid, cl in model['codelists'].items():
        if cl['standard_oid'] or cl['name'] in ct_names:
            continue  # 标准 codelist：不适用
        if not cl['is_non_standard'].strip():
            out.append(_mk('DD0128', '(codelist %s)' % cl['name'],
                           'def:IsNonStandard',
                           '非标准 codelist 缺少 IsNonStandard=Yes'))
    return out, None


def chk_dd0126(model, datasets):
    ct_names = _ct_name_set()
    out = []
    for oid, cl in model['codelists'].items():
        if cl['is_non_standard'] and (cl['standard_oid']
                                      or cl['name'] in ct_names):
            out.append(_mk('DD0126', '(codelist %s)' % cl['name'],
                           'def:IsNonStandard',
                           '标准 codelist 不得标注 IsNonStandard'))
    return out, None


def chk_dd0130(model, datasets):
    out = []
    for oid, cl in model['codelists'].items():
        v = cl['is_non_standard']
        if v and v != 'Yes':
            out.append(_mk('DD0130', '(codelist %s)' % cl['name'],
                           'def:IsNonStandard',
                           'IsNonStandard=%r 非法（必须为 Yes）' % v))
    return out, None


def chk_dd0121(model, datasets):
    """非标准数据集（域名不在本地域参考且无 StandardOID）必须标 IsNonStandard。"""
    std_doms = set()
    try:
        refs_dir = ref_path('domains')
        for fn in os.listdir(refs_dir):
            if fn.endswith('.json'):
                std_doms.add(fn[:-5].upper())
    except Exception:
        pass
    out = []
    for ig in model['igs']:
        dom = ig['domain'] or ig['name']
        base = dom[4:] if dom.startswith('SUPP') and len(dom) > 4 else dom
        if ig['standard_oid'] or base in std_doms:
            continue
        if not ig['is_non_standard'].strip():
            out.append(_mk('DD0121', ig['name'], 'def:IsNonStandard',
                           '非标准数据集缺少 IsNonStandard=Yes'))
    return out, None


def chk_dd0024(model, datasets):
    """非扩展 CDISC codelist 的 Term 必须是 CDISC CT 子集（按名匹配本地 CT 库）。"""
    import term_check as _tc
    ct, ext, _av, _uv = _tc.load_ct_library()
    out = []
    for oid, cl in model['codelists'].items():
        allowed = ct.get(cl['name'])
        if allowed is None:
            continue  # 名不匹配本地 CT 库的 codelist：不本地判定（见覆盖率披露）
        if ext.get(cl['name'].upper()) != 'closed':
            continue  # 可扩展/未知：不适用本规则
        bad = [i['coded'] for i in cl['items']
               if i['coded'] and i['coded'] not in allowed]
        if bad:
            out.append(_mk('DD0024', '(codelist %s)' % cl['name'], 'Term',
                           '非扩展 CDISC codelist 含非 CT 术语：%s'
                           % ', '.join(bad[:8])))
    return out, None


def chk_dd0147(model, datasets):
    """WhereClauseDef AssignedValue 必须在其关联 codelist 内（按名匹配）。"""
    import term_check as _tc
    ct, _ext, _av, _uv = _tc.load_ct_library()
    out = []
    for wc in model['whereclauses']:
        for rg in wc['ranges']:
            if not rg['assigned']:
                continue
            itd = None
            for oid, v in model['itemdefs'].items():
                if v['name'] == rg['itemoid'] or oid == rg['itemoid']:
                    itd = v
                    break
            if not itd or not itd['codelist_ref']:
                continue
            cl = model['codelists'].get(itd['codelist_ref'])
            if not cl:
                continue
            allowed = ct.get(cl['name'])
            if allowed is not None and rg['assigned'] not in allowed:
                out.append(_mk('DD0147', cl['name'], rg['itemoid'],
                               'AssignedValue=%r 不在 codelist %s 内'
                               % (rg['assigned'], cl['name'])))
    return out, None


def chk_dd0145(model, datasets):
    out = []
    for wc in model['whereclauses']:
        for rg in wc['ranges']:
            itd = None
            for oid, v in model['itemdefs'].items():
                if v['name'] == rg['itemoid'] or oid == rg['itemoid']:
                    itd = v
                    break
            if not itd or not rg['assigned']:
                continue
            dt = itd['datatype']
            v = rg['assigned']
            ok = True
            if dt == 'integer':
                ok = bool(re.match(r'^-?\d+$', v))
            elif dt == 'float':
                try:
                    float(v)
                except ValueError:
                    ok = False
            if not ok:
                out.append(_mk('DD0145', itd['name'], 'AssignedValue',
                               'AssignedValue=%r 与 DataType=%s 不匹配'
                               % (v, dt)))
    return out, None


def chk_dd0146(model, datasets):
    out = []
    for wc in model['whereclauses']:
        for rg in wc['ranges']:
            itd = None
            for oid, v in model['itemdefs'].items():
                if v['name'] == rg['itemoid'] or oid == rg['itemoid']:
                    itd = v
                    break
            if not itd or not rg['assigned']:
                continue
            try:
                ln = int(itd['length'])
            except (TypeError, ValueError):
                continue
            if ln and len(rg['assigned']) > ln:
                out.append(_mk('DD0146', itd['name'], 'AssignedValue',
                               'AssignedValue 长度 %d 超过变量 Length=%d'
                               % (len(rg['assigned']), ln)))
    return out, None


def chk_dd0044(model, datasets):
    out = []
    for wc in model['whereclauses']:
        for rg in wc['ranges']:
            if rg['softhard'] and rg['softhard'] not in ('Soft', 'Hard'):
                out.append(_mk('DD0044', wc['oid'], 'RangeCheck@SoftHard',
                               'SoftHard=%r 非法（Soft/Hard）' % rg['softhard']))
    return out, None


def chk_dd0140(model, datasets):
    # def:Subclass 合法值来自 CDISC/NCI subclass codelists（本地不携带全集），
    # 仅校验非空
    out = []
    for sc in model['subclasses']:
        if not sc.strip():
            out.append(_mk('DD0140', '(define.xml)', 'def:SubClass@Name',
                           'SubClass Name 为空'))
    return out, None


# ---- Origin 约定（DD0105-0110）----
def chk_dd0105(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        n = itd['name'].upper()
        if _RE_DAY_VAR.match(n) and len(n) > 2 and itd['origin_type'] \
                and itd['origin_type'] != 'Derived':
            out.append(_mk('DD0105', '(define.xml)', itd['name'],
                           'Study Day 变量 Origin=%r，应为 Derived'
                           % itd['origin_type']))
    return out, None


def chk_dd0106(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['name'].upper() == 'DOMAIN' and itd['origin_type'] \
                and itd['origin_type'] != 'Assigned':
            out.append(_mk('DD0106', '(define.xml)', itd['name'],
                           'DOMAIN Origin=%r，SDTMIG 约定为 Assigned'
                           % itd['origin_type']))
    return out, None


def chk_dd0107(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['name'].upper() == 'RDOMAIN' and itd['origin_type'] \
                and itd['origin_type'] != 'Assigned':
            out.append(_mk('DD0107', '(define.xml)', itd['name'],
                           'RDOMAIN Origin=%r，SDTMIG 约定为 Assigned'
                           % itd['origin_type']))
    return out, None


def chk_dd0108(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        if itd['name'].upper() == 'STUDYID' and itd['origin_type'] \
                and itd['origin_type'] != 'Protocol':
            out.append(_mk('DD0108', '(define.xml)', itd['name'],
                           'STUDYID Origin=%r，SDTMIG 约定为 Protocol'
                           % itd['origin_type']))
    return out, None


def chk_dd0109(model, datasets):
    out = []
    origins = {itd['origin_type'] for itd in model['itemdefs'].values()
               if itd['name'].upper() == 'USUBJID' and itd['origin_type']}
    if len(origins) > 1:
        out.append(_mk('DD0109', '(define.xml)', 'USUBJID',
                       'USUBJID Origin 跨数据集不一致：%s'
                       % ', '.join(sorted(origins))))
    return out, None


def chk_dd0110(model, datasets):
    out = []
    origins = {itd['origin_type'] for itd in model['itemdefs'].values()
               if itd['name'].upper() == 'VISITNUM' and itd['origin_type']}
    if len(origins) > 1:
        out.append(_mk('DD0110', '(define.xml)', 'VISITNUM',
                       'VISITNUM Origin 跨数据集不一致：%s'
                       % ', '.join(sorted(origins))))
    return out, None


# ---- 其他属性格式 ----
def chk_od0013(model, datasets):
    out = []
    for ig in model['igs']:
        for ir in ig['itemrefs']:
            for attr in ('order', 'keyseq'):
                v = (ir[attr] or '').strip()
                if v and not _RE_INT.match(v):
                    out.append(_mk('OD0013', ig['name'], ir['itemoid'],
                                   'ItemRef@%s=%r 非整数' % (attr, v)))
    for oid, itd in model['itemdefs'].items():
        for attr in ('length', 'sigdigits'):
            v = (itd[attr] or '').strip()
            if v and not _RE_INT.match(v):
                out.append(_mk('OD0013', itd['name'], '@%s' % attr,
                               '%s=%r 非整数' % (attr, v)))
    return out, None


def chk_od0017(model, datasets):
    out = []
    v = model['creation_datetime']
    if v and not re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}', v):
        out.append(_mk('OD0017', '(define.xml)', '@CreationDateTime',
                       'CreationDateTime=%r 不符合 datetime 格式' % v))
    return out, None


def chk_od0019(model, datasets):
    out = []
    for oid, itd in model['itemdefs'].items():
        v = itd['display_format']
        if v and not _RE_SAS_FORMAT.match(v):
            out.append(_mk('OD0019', itd['name'], '@SASFormatName',
                           'SASFormatName=%r 不符合 SAS 格式命名' % v))
    return out, None


def chk_od0021(model, datasets):
    import xml.etree.ElementTree as ET
    out = []
    try:
        tree = ET.parse(model['path'])
    except Exception:
        return [], None
    for elem in tree.getroot().iter():
        lang = elem.get(XML_LANG)
        if lang and not _RE_LANG_TAG.match(lang):
            out.append(_mk('OD0021', '(define.xml)', 'xml:lang',
                           'xml:lang=%r 不符合 RFC 3066 语言标签格式' % lang))
    return out, None


# ---------------------------------------------------------------- Part C
def chk_sd0054(model, datasets):
    """define.xml 中的变量在数据集里不存在。"""
    if not datasets:
        return [], 'no-sdtm-dir'
    ig_by_ds = {}
    for ig in model['igs']:
        ig_by_ds[ig['name'].replace('_', '').upper()] = ig
    out = []
    for ds, obj in datasets.items():
        ig = ig_by_ds.get(ds.replace('_', '').upper())
        if not ig:
            continue
        cols = {c.upper() for c in obj['columns']}
        for ir in ig['itemrefs']:
            itd = model['itemdefs'].get(ir['itemoid'])
            if not itd:
                continue
            if itd['name'].upper() not in cols:
                out.append(_mk('SD0054', ig['name'], itd['name'],
                               'define.xml 变量在数据集 %s 中不存在' % ds,
                               dedup='SD0054|%s|%s' % (ig['name'], itd['name'])))
    return out, None


def chk_sd0060(model, datasets):
    """数据集中的变量在 define.xml 里不存在。"""
    if not datasets:
        return [], 'no-sdtm-dir'
    ig_by_ds = {}
    for ig in model['igs']:
        ig_by_ds[ig['name'].replace('_', '').upper()] = ig
    out = []
    for ds, obj in datasets.items():
        ig = ig_by_ds.get(ds.replace('_', '').upper())
        if not ig:
            continue
        define_vars = {model['itemdefs'][ir['itemoid']]['name'].upper()
                       for ir in ig['itemrefs'] if ir['itemoid'] in model['itemdefs']}
        for c in obj['columns']:
            if c.upper() not in define_vars:
                out.append(_mk('SD0060', ds, c,
                               '数据集变量在 define.xml 中不存在',
                               dedup='SD0060|%s|%s' % (ds, c)))
    return out, None


def chk_sd0061(model, datasets):
    """define.xml 引用了域，但数据集缺失。"""
    if not datasets:
        return [], 'no-sdtm-dir'
    have = {d.replace('_', '').upper() for d in datasets}
    out = []
    for ig in model['igs']:
        if ig['name'].replace('_', '').upper() not in have:
            out.append(_mk('SD0061', ig['name'], '',
                           'define.xml 引用了域 %s，但数据集文件缺失' % ig['name']))
    return out, None


def chk_sd1063(model, datasets):
    """数据集存在，但 define.xml 未登记。"""
    if not datasets:
        return [], 'no-sdtm-dir'
    have = {ig['name'].replace('_', '').upper() for ig in model['igs']}
    out = []
    for ds in datasets:
        if ds.replace('_', '').upper() not in have:
            out.append(_mk('SD1063', ds, '',
                           '数据集未在 define.xml 中登记'))
    return out, None


def chk_sd0055(model, datasets):
    """SDTM 模型变量类型 vs 数据集实际值（数值型变量出现非数值）。"""
    if not datasets:
        return [], 'no-sdtm-dir'
    out = []
    for ds, obj in datasets.items():
        dom = ds.replace('_', '').upper()
        base = dom[4:] if dom.startswith('SUPP') and len(dom) > 4 else dom
        try:
            ref = _load_domain_ref(base)
        except Exception:
            ref = {}
        num_vars = {v['name'] for v in (ref.get('variables') or [])
                    if str(v.get('type', '')).lower().startswith('num')}
        if not num_vars:
            continue
        cols = {c.upper(): c for c in obj['columns']}
        bad = {}
        for v in num_vars:
            c = cols.get(v.upper())
            if not c:
                continue
            n = sum(1 for r in obj['rows']
                    if not _is_blank(r.get(c)) and not _is_number(r.get(c)))
            if n:
                bad[v] = n
        for v, n in sorted(bad.items()):
            out.append(_mk('SD0055', ds, v,
                           'SDTM 模型数值型变量出现非数值（%d 行）' % n))
    return out, None


def chk_sd0059(model, datasets):
    """define.xml 变量类型 vs 数据集实际值（数值型声明出现非数值）。"""
    if not datasets:
        return [], 'no-sdtm-dir'
    ig_by_ds = {}
    for ig in model['igs']:
        ig_by_ds[ig['name'].replace('_', '').upper()] = ig
    out = []
    for ds, obj in datasets.items():
        ig = ig_by_ds.get(ds.replace('_', '').upper())
        if not ig:
            continue
        cols = {c.upper(): c for c in obj['columns']}
        for ir in ig['itemrefs']:
            itd = model['itemdefs'].get(ir['itemoid'])
            if not itd or itd['datatype'] not in ('integer', 'float'):
                continue
            c = cols.get(itd['name'].upper())
            if not c:
                continue
            n = sum(1 for r in obj['rows']
                    if not _is_blank(r.get(c)) and not _is_number(r.get(c)))
            if n:
                out.append(_mk('SD0059', ds, itd['name'],
                               'define.xml 声明 %s，数据集出现非数值（%d 行）'
                               % (itd['datatype'], n)))
    return out, None


def chk_dd0136(model, datasets):
    """数据集英文 Description 须与 CDISC 标准一致（本地域参考 name_en）。"""
    out = []
    for ig in model['igs']:
        if ig['name'].startswith('SUPP'):
            continue  # SUPPQUAL 无标准数据集标签，不适用本规则
        dom = ig['domain'] or ig['name']
        try:
            ref = _load_domain_ref(dom)
        except Exception:
            continue
        std_label = (ref.get('name_en') or '').strip()
        en = (ig['desc'].get('en') or '').strip()
        if std_label and en and en != std_label:
            out.append(_mk('DD0136', ig['name'], 'odm:Description',
                           '数据集英文标签 %r 与 CDISC 标准 %r 不一致'
                           % (en, std_label)))
    return out, None


def chk_dd0137(model, datasets):
    """变量英文 Description 须与 CDISC 标准一致（本地域参考 label）。"""
    out = []
    refs = {}
    for ig in model['igs']:
        dom = ig['domain'] or ig['name']
        base = dom[4:] if dom.startswith('SUPP') and len(dom) > 4 else dom
        if base not in refs:
            try:
                refs[base] = _load_domain_ref(base)
            except Exception:
                refs[base] = {}
    label_map = {}
    for base, ref in refs.items():
        for v in (ref.get('variables') or []):
            label_map[v['name'].upper()] = (v.get('label') or '').strip()
    for oid, itd in model['itemdefs'].items():
        std = label_map.get(itd['name'].upper())
        en = (itd['desc'].get('en') or '').strip()
        if std and en and en != std:
            out.append(_mk('DD0137', '(define.xml)', itd['name'],
                           '变量英文标签 %r 与 CDISC 标准 %r 不一致'
                           % (en, std)))
    return out, None


def chk_dd0124(model, datasets):
    """有 CT 要求的标准变量必须引用 codelist（本地域参考 codelist 字段）。"""
    out = []
    refs = {}
    for ig in model['igs']:
        dom = ig['domain'] or ig['name']
        base = dom[4:] if dom.startswith('SUPP') and len(dom) > 4 else dom
        if base not in refs:
            try:
                refs[base] = _load_domain_ref(base)
            except Exception:
                refs[base] = {}
    need = {}
    for base, ref in refs.items():
        for v in (ref.get('variables') or []):
            cl_name = (v.get('codelist') or '').strip()
            # 括号标注（如 (ARMCD)）= 无标准 codelist 要求，跳过
            if cl_name and not cl_name.startswith('('):
                need[v['name'].upper()] = cl_name
    for oid, itd in model['itemdefs'].items():
        req = need.get(itd['name'].upper())
        if req and not itd['codelist_ref']:
            out.append(_mk('DD0124', '(define.xml)', itd['name'],
                           '标准要求 codelist %s，但 ItemDef 未引用 CodeList'
                           % req))
    return out, None


# Part A 注册表（顺序即报告呈现顺序）
PART_A_CHECKS = [
    ('OD0001', 'xml-wellformed', chk_od0001),
    ('OD0010', 'xml-wellformed', chk_od0010),
    ('OD0012', 'xml-wellformed', chk_od0012),
    ('DD0002', 'namespace', chk_dd0002),
    ('DD0019', 'enum-value', chk_dd0019),
    ('DD0020B', 'enum-value', chk_dd0020b),
    ('DD0021', 'enum-value', chk_dd0021),
    ('DD0022', 'enum-value', chk_dd0022),
    ('DD0141', 'enum-value', chk_dd0141),
    ('DD0119', 'required-attr', chk_dd0119),
    ('DD0150', 'required-element', chk_dd0150),
    ('OD0022', 'oid-unique', chk_od0022),
    ('OD0027', 'oid-unique', chk_od0027),
    ('OD0030', 'oid-unique', chk_od0030),
    ('OD0031', 'oid-unique', chk_od0031),
    ('OD0032', 'oid-unique', chk_od0032),
    ('DD0013', 'oid-unique', chk_dd0013),
    ('DD0014', 'oid-unique', chk_dd0014),
    ('DD0083', 'oid-unique', chk_dd0083),
    ('OD0046', 'reference', chk_od0046),
    ('DD0016', 'reference', chk_dd0016),
    ('DD0017', 'reference', chk_dd0017),
    ('OD0048', 'reference', chk_od0048),
    ('DD0071', 'reference', chk_dd0071),
    ('DD0018', 'reference', chk_dd0018),
    ('DD0084', 'reference', chk_dd0084),
    ('DD0085', 'reference', chk_dd0085),
    ('DD0122', 'reference', chk_dd0122),
    ('OD0041', 'duplicate-in-scope', chk_od0041),
    ('OD0042', 'duplicate-in-scope', chk_od0042),
    ('DD0041', 'duplicate-in-scope', chk_dd0041),
    ('DD0131', 'duplicate-in-scope', chk_dd0131),
    ('DD0040', 'key-sequence', chk_dd0040),
    ('OD0072', 'enum-value', chk_od0072),
    ('OD0073', 'enum-value', chk_od0073),
    ('DD0135', 'enum-value', chk_dd0135),
    ('OD0074', 'enum-value', chk_od0074),
    ('DD0045', 'required-attr', chk_dd0045),
    ('DD0046', 'required-attr', chk_dd0046),
    ('DD0047', 'required-attr', chk_dd0047),
    ('DD0048', 'enum-value', chk_dd0048),
    ('DD0049', 'enum-value', chk_dd0049),
    ('DD0051', 'duplicate-in-scope', chk_dd0051),
    ('DD0054', 'required-attr', chk_dd0054),
    ('DD0055', 'enum-value', chk_dd0055),
    ('DD0056', 'required-attr', chk_dd0056),
    ('DD0057', 'required-element', chk_dd0057),
    ('DD0058', 'required-element', chk_dd0058),
    ('DD0062', 'duplicate-in-scope', chk_dd0062),
    ('DD0063', 'required-element', chk_dd0063),
    ('DD0067', 'reference', chk_dd0067),
    ('DD0079', 'reference', chk_dd0079),
    ('DD0080', 'reference', chk_dd0080),
    ('DD0081', 'reference', chk_dd0081),
    ('DD0082', 'reference', chk_dd0082),
    ('DD0104', 'enum-value', chk_dd0104),
    ('OD0075', 'enum-value', chk_od0075),
    ('OD0070', 'required-attr', chk_od0070),
    ('DD0068', 'enum-value', chk_dd0068),
    ('OD0071', 'required-attr', chk_od0071),
    ('DD0069', 'enum-value', chk_dd0069),
    ('DD0070', 'required-attr', chk_dd0070),
    ('DD0072', 'required-attr', chk_dd0072),
    ('DD0073', 'enum-value', chk_dd0073),
    ('DD0042', 'reference', chk_dd0042),
    ('DD0061', 'required-element', chk_dd0061),
    ('DD0076', 'required-attr', chk_dd0076),
    ('DD0077', 'required-attr', chk_dd0077),
    ('OD0076', 'enum-value', chk_od0076),
    ('OD0077', 'enum-value', chk_od0077),
    ('OD0079', 'duplicate-in-scope', chk_od0079),
    ('OD0081', 'required-element', chk_od0081),
    ('OD0082', 'required-element', chk_od0082),
    ('DD0128', 'required-attr', chk_dd0128),
    ('DD0126', 'enum-value', chk_dd0126),
    ('DD0130', 'enum-value', chk_dd0130),
    ('DD0121', 'required-attr', chk_dd0121),
    ('DD0024', 'enum-value', chk_dd0024),
    ('DD0147', 'enum-value', chk_dd0147),
    ('DD0145', 'enum-value', chk_dd0145),
    ('DD0146', 'enum-value', chk_dd0146),
    ('DD0044', 'enum-value', chk_dd0044),
    ('DD0140', 'required-attr', chk_dd0140),
    ('DD0105', 'origin-convention', chk_dd0105),
    ('DD0106', 'origin-convention', chk_dd0106),
    ('DD0107', 'origin-convention', chk_dd0107),
    ('DD0108', 'origin-convention', chk_dd0108),
    ('DD0109', 'origin-convention', chk_dd0109),
    ('DD0110', 'origin-convention', chk_dd0110),
    ('OD0013', 'enum-value', chk_od0013),
    ('OD0017', 'enum-value', chk_od0017),
    ('OD0019', 'enum-value', chk_od0019),
    ('OD0021', 'enum-value', chk_od0021),
    ('DD0124', 'reference', chk_dd0124),
    ('DD0136', 'label-match', chk_dd0136),
    ('DD0137', 'label-match', chk_dd0137),
]

# Part C 注册表（需 --sdtm-dir；SD* 规则取自 SDTM.json 快照）
PART_C_CHECKS = [
    ('SD0054', 'define-dataset-interface', chk_sd0054),
    ('SD0055', 'define-dataset-interface', chk_sd0055),
    ('SD0059', 'define-dataset-interface', chk_sd0059),
    ('SD0060', 'define-dataset-interface', chk_sd0060),
    ('SD0061', 'define-dataset-interface', chk_sd0061),
    ('SD1063', 'define-dataset-interface', chk_sd1063),
]
PART_C_CODES = {c for c, _, _ in PART_C_CHECKS}

# Part B：共享件 DEFINE.* → P21 code 映射（None = 保留内部编号）
KIT_RULE_MAP = {
    'DEFINE.PARSE.001': 'OD0001',
    'DEFINE.LINK.004': None,
    'DEFINE.LINK.006': None,
    'DEFINE.STRUCT.001': 'DD0006',
    'DEFINE.ATTR.001': 'DD0003',
    'DEFINE.ATTR.002': 'DD0003',
}
# DEFINE.OID.001 / DEFINE.LINK.001-003/005 按目标动态映射
_KIT_OID_TAG_MAP = {
    'odm:Study': 'OD0022', 'odm:MetaDataVersion': 'OD0027',
    'odm:ItemGroupDef': 'OD0030', 'odm:ItemDef': 'OD0031',
    'odm:CodeList': 'OD0032', 'odm:MethodDef': 'DD0013',
    'def:ValueListDef': 'DD0014', 'def:CommentDef': 'DD0083',
}
_KIT_LINK_MAP = {'DEFINE.LINK.001': 'OD0046', 'DEFINE.LINK.002': 'DD0016',
                 'DEFINE.LINK.003': 'DD0017', 'DEFINE.LINK.005': 'OD0048'}

# 未执行规则原因表（P21 快照 167 条中本地不可确定性执行的部分）
UNEXECUTED_REASONS = {
    'xsd-schema': '需 Define-XML XSD schema 校验（本地不携带 schema 文件）',
    'external-dictionary': '需 MedDRA/WHODrug 外部词典（本地零联网不携带）',
    'nci-extcodeid': '需 CDISC CT 的 NCI ExtCodeID 映射（本地 CT 库不含 NCI 码）',
    'cdisc-ct-full': '需 CDISC 完整 CT 版本库比对（本地为 SDTMIG 3.4 子集）',
    'external-catalog': '需监管机构标准目录在线核验（本地零联网）',
    'crf-annotation': '需注释 CRF（acrf.pdf）页标注信息',
    'value-level-semantics': '需值级元数据语义（QVAL/WhereClause 条件推导）',
    'adam-analysis-metadata': 'ADaM arm:Analysis* 元数据（SDTM define 不适用）',
    'covered-by-specific': 'P21 通用兜底规则，其实例由专项检查器覆盖',
    'legacy-version': 'Define-XML v1.0/v2.0 历史属性（v2.1 已废除）',
    'split-dataset-semantics': '拆分数据集业务语义（需申办方拆分约定）',
    'domain-specific-semantics': '需域特定业务语义（本地参考数据不足以确定性判定）',
}
# 显式归因表（未实现 code → reason）；未列出的走启发式 fallback
_UNEXPLICIT = {
    'DD0001': 'xsd-schema', 'DD0004': 'xsd-schema', 'DD0007': 'xsd-schema',
    'DD0008': 'xsd-schema', 'DD0010': 'xsd-schema', 'DD0011': 'xsd-schema',
    'DD0003': 'covered-by-specific', 'DD0006': 'covered-by-specific',
    'DD0025': 'external-dictionary', 'DD0112': 'external-dictionary',
    'DD0113': 'external-dictionary',
    'DD0028': 'nci-extcodeid', 'DD0029': 'nci-extcodeid',
    'DD0030': 'nci-extcodeid', 'DD0031': 'nci-extcodeid',
    'DD0032': 'nci-extcodeid', 'DD0033': 'nci-extcodeid',
    'DD0034': 'nci-extcodeid', 'DD0127': 'nci-extcodeid',
    'DD0132': 'nci-extcodeid', 'DD0129': 'nci-extcodeid',
    'DD0035': 'crf-annotation', 'DD0037': 'crf-annotation',
    'DD0111': 'crf-annotation', 'DD0075': 'crf-annotation',
    'DD0102': 'crf-annotation', 'DD0103': 'crf-annotation',
    'DD0038': 'value-level-semantics', 'DD0074': 'value-level-semantics',
    'DD0123': 'value-level-semantics', 'DD0116': 'value-level-semantics',
    'DD0149': 'value-level-semantics', 'DD0151': 'value-level-semantics',
    'DD0152': 'value-level-semantics',
    'DD0050': 'split-dataset-semantics', 'DD0052': 'split-dataset-semantics',
    'DD0114': 'split-dataset-semantics', 'DD0115': 'split-dataset-semantics',
    'DD0087': 'adam-analysis-metadata', 'DD0088': 'adam-analysis-metadata',
    'DD0089': 'adam-analysis-metadata', 'DD0090': 'adam-analysis-metadata',
    'DD0091': 'adam-analysis-metadata', 'DD0092': 'adam-analysis-metadata',
    'DD0093': 'adam-analysis-metadata', 'DD0094': 'adam-analysis-metadata',
    'DD0095': 'adam-analysis-metadata', 'DD0096': 'adam-analysis-metadata',
    'DD0097': 'adam-analysis-metadata', 'DD0098': 'adam-analysis-metadata',
    'DD0099': 'adam-analysis-metadata', 'DD0100': 'adam-analysis-metadata',
    'DD0117': 'adam-analysis-metadata',
    'DD0138': 'external-catalog', 'DD0125': 'external-catalog',
    'DD0139': 'external-catalog', 'DD0053': 'legacy-version',
    'DD0078': 'crf-annotation', 'DD0084': 'crf-annotation',
    'DD0101': 'domain-specific-semantics',
    'DD0148': 'domain-specific-semantics',
    'DD0036': 'domain-specific-semantics', 'DD0039': 'domain-specific-semantics',
    'DD0043': 'domain-specific-semantics',
    'DD0060': 'domain-specific-semantics', 'DD0065': 'domain-specific-semantics',
    'DD0066': 'domain-specific-semantics',
}


def unexecuted_reason_for(rule):
    code = rule.get('code', '')
    if code in _UNEXPLICIT:
        return _UNEXPLICIT[code]
    m = (rule.get('message') or '')
    d = (rule.get('description') or '')
    if 'MedDRA' in m or 'MedDRA' in d or 'WHODrug' in m:
        return 'external-dictionary'
    if 'NCI' in m or 'NCI' in d:
        return 'nci-extcodeid'
    if 'arm:' in m or 'Analysis' in m or 'Result' in m:
        return 'adam-analysis-metadata'
    if 'schema' in m.lower() or 'schema' in d.lower():
        return 'xsd-schema'
    return 'domain-specific-semantics'


# 已知生成器偏差（命中时在报告中分组说明）
KNOWN_GENERATOR_DEVIATIONS = {
    'DD0073': ('ct-base 共享件 define_xml_kit 按 Define-XML v2.0 词汇写 '
               "def:Origin Type='CRF'；v2.1 要求 'Collected'。需上游修订。"),
    'DD0055': ("ct-base 共享件写 Class='SUPPLEMENTARY QUALIFIERS'，不在 "
               'Define-CT GNRLOBSC（C103329）内；SUPPQUAL 标准 Class 为 '
               'RELATIONSHIP。需上游修订。'),
    'DD0056': ('本技能 define.xml 生成器不产出 def:leaf/ArchiveLocation'
               '（无数据集 PDF 附件链）；递交前需补充归档位置或按机构要求豁免。'),
    'DD0068': ('生成器为 datetime 变量携带 Length；P21 要求非 integer/float/'
               'text 类型 Length 必须为空。'),
    'DD0106': ('生成器按域参考写 DOMAIN Origin=Derived；SDTMIG 约定为 '
               'Assigned（域参考数据口径，非用户数据问题）。'),
    'DD0107': ('生成器按域参考写 RDOMAIN Origin=CRF；SDTMIG 约定为 Assigned。'),
    'DD0108': ('生成器按域参考写 STUDYID Origin=CRF；SDTMIG 约定为 Protocol。'),
    'DD0141': ("生成器写 def:Standard Status='Final'；STDSTAT codelist 要求 "
               "大写 'FINAL'（大小写敏感）。"),
    'DD0020B': ("生成器写 def:DefineVersion='2.1'；P21 要求 '2.1.n'。"
                'sdtm_build 上游待修订为 2.1.0'),
    'DD0109': ('SUPPAE 的 USUBJID Origin=CRF，与其他域 Derived 不一致；'
               '生成器对 SUPP 限定词变量统一按 CRF 处理。'),
    'OD0071': ('生成器为 float 变量（如 AGE）未写 SignificantDigits；'
               'P21 要求 float 必须标注。'),
    'DD0137': ('生成器为 SUPP* 的 ItemDef Description 直接写变量名'
               '（如 SUPPAE.STUDYID/USUBJID），未取域参考的英文'
               '标签。'),
}


# ---------------------------------------------------------------- 编排
def run_define_checks(model, parse_error, datasets, market, define_version,
                      rules, sdtm_rules):
    """执行 Part A/B/C，返回 (findings, coverage, parts_summary)。

    rules：Define-XML.json 适用规则（市场/版本过滤后）；
    sdtm_rules：Part C 接口检查用的 SDTM.json 规则子集（同市场过滤）。
    """
    rules_by_code = {r['code']: r for r in rules}
    for r in sdtm_rules:
        rules_by_code.setdefault(r['code'], r)
    executed = {}          # code -> kind
    skipped = []           # [{code, reason}]
    findings = []
    seen_dedup = set()
    seq = [0]

    def _emit(raws):
        for raw in raws:
            key = raw.get('dedup_key')
            if key and key in seen_dedup:
                continue
            if key:
                seen_dedup.add(key)
            rule = rules_by_code.get(raw['code'])
            if rule is None:
                continue  # 快照中无此 code（不应发生）
            seq[0] += 1
            sev = rule_market_sev(rule, market)
            findings.append({
                'id': 'DEF-%03d' % seq[0],
                'code': raw['code'],
                'kind': executed.get(raw['code'], 'shared-kit'),
                'kind_name': DEFINE_KIND_NAMES.get(
                    executed.get(raw['code'], 'shared-kit'), ''),
                'severity': sev,
                'authorities': rule_authorities(rule),
                'dataset': raw['dataset'],
                'variable': raw['variable'],
                'message': rule.get('message'),
                'detail': raw['detail'],
                'n_rows': raw.get('n_rows', 0),
                'examples': raw.get('examples', []),
                'rule_source': RULE_SOURCE,
            })

    parts = {'part_a': {'executed': 0, 'findings': 0},
             'part_b': {'executed': 0, 'findings': 0},
             'part_c': {'executed': 0, 'findings': 0}}

    # ---- 解析失败：仅 OD0001 ----
    if model is None:
        rule = rules_by_code.get('OD0001')
        if rule is not None:
            seq[0] += 1
            findings.append({
                'id': 'DEF-001', 'code': 'OD0001',
                'kind': 'xml-wellformed', 'kind_name': 'XML 良构与声明',
                'severity': rule_market_sev(rule, market),
                'authorities': rule_authorities(rule),
                'dataset': '(define.xml)', 'variable': '',
                'message': rule.get('message'),
                'detail': 'XML 解析失败：%s' % (parse_error or '未知错误'),
                'n_rows': 0, 'examples': [], 'rule_source': RULE_SOURCE})
            executed['OD0001'] = 'xml-wellformed'
        total = len(rules) + len(sdtm_rules)
        coverage = {
            'total_rules': total,
            'executed_rules': 1,
            'skipped_no_data': [],
            'unexecuted_rules': max(0, total - 1),
            'unexecuted_by_reason': {'xsd-schema': max(0, total - 1)},
            'unexecuted_note': 'define.xml 解析失败，仅执行 OD0001',
            'by_kind': {},
        }
        return findings, coverage, parts

    # ---- Part A ----
    for code, kind, fn in PART_A_CHECKS:
        if code not in rules_by_code:
            skipped.append({'code': code, 'reason': 'market-not-applicable'})
            continue
        try:
            raws, skip_reason = fn(model, datasets)
        except Exception as e:
            sys.stderr.write('[define_self_check] 检查器 %s 执行异常：%s\n'
                             % (code, e))
            skipped.append({'code': code, 'reason': 'checker-error: %s' % e})
            continue
        if skip_reason:
            skipped.append({'code': code, 'reason': skip_reason})
            continue
        executed[code] = kind
        parts['part_a']['executed'] += 1
        before = len(findings)
        _emit(raws)
        parts['part_a']['findings'] += len(findings) - before

    # ---- Part B：共享件通道 ----
    kit_issues = []
    try:
        kit_issues = define_xml_kit.validate_define_xml(model['path']) or []
    except Exception as e:
        sys.stderr.write('[define_self_check] 共享件校验异常：%s\n' % e)
    part_b_extra = []
    for issue in kit_issues:
        rid = issue.get('rule_id', '')
        msg = issue.get('message', '')
        code = KIT_RULE_MAP.get(rid)
        target = ''
        if rid == 'DEFINE.OID.001':
            m = re.search(r'（(\S+?) 与', msg)
            tag = m.group(1) if m else ''
            code = _KIT_OID_TAG_MAP.get(tag)
            m2 = re.search(r'OID 重复：(\S+?)（', msg)
            target = m2.group(1) if m2 else ''
        elif rid in _KIT_LINK_MAP:
            code = _KIT_LINK_MAP[rid]
            m = re.search(r'[=：]\s*([A-Za-z0-9._-]+)\s*$', msg)
            target = m.group(1) if m else ''
        if code is None or code not in rules_by_code:
            # 无 P21 对应的内部规则：保留 DEFINE.* 编号披露（不计入 P21 覆盖率）
            part_b_extra.append({'rule_id': rid, 'severity': issue.get('severity'),
                                 'message': msg})
            continue
        if code in executed and ('%s|%s' % (code, target)) in seen_dedup:
            continue  # Part A 已报同一目标
        if code in executed and not target:
            continue  # Part A 已执行同类检查（无精确目标可去重）
        executed[code] = 'shared-kit'
        parts['part_b']['executed'] += 1
        before = len(findings)
        _emit([{'code': code, 'dataset': '(define.xml)', 'variable': '',
                'detail': '[共享件通道] %s：%s' % (rid, msg),
                'n_rows': 0, 'examples': [],
                'dedup_key': '%s|%s' % (code, target) if target else None}])
        parts['part_b']['findings'] += len(findings) - before
    parts['part_b']['kit_only_issues'] = part_b_extra

    # ---- Part C：define↔dataset 接口 ----
    for code, kind, fn in PART_C_CHECKS:
        if code not in rules_by_code:
            skipped.append({'code': code, 'reason': 'market-not-applicable'})
            continue
        try:
            raws, skip_reason = fn(model, datasets)
        except Exception as e:
            sys.stderr.write('[define_self_check] 检查器 %s 执行异常：%s\n'
                             % (code, e))
            skipped.append({'code': code, 'reason': 'checker-error: %s' % e})
            continue
        if skip_reason:
            skipped.append({'code': code, 'reason': skip_reason})
            continue
        executed[code] = kind
        parts['part_c']['executed'] += 1
        before = len(findings)
        _emit(raws)
        parts['part_c']['findings'] += len(findings) - before

    # ---- 覆盖率 ----
    all_rules = list(rules) + list(sdtm_rules)
    unexecuted = []
    for r in all_rules:
        if r['code'] in executed:
            continue
        unexecuted.append({'code': r['code'], 'message': r.get('message'),
                           'reason': unexecuted_reason_for(r)})
    reason_counter = Counter(u['reason'] for u in unexecuted)
    coverage = {
        'total_rules': len(all_rules),
        'executed_rules': len(executed),
        'skipped_no_data': skipped,
        'unexecuted_rules': len(unexecuted),
        'unexecuted_by_reason': dict(reason_counter),
        'unexecuted_sample': unexecuted[:25],
        'unexecuted_note': ('未执行规则需外部资源或域特定语义：'
                            + '；'.join('%s（%d 条）'
                                        % (UNEXECUTED_REASONS.get(k, k), n)
                                        for k, n in reason_counter.items())),
        'by_kind': {DEFINE_KIND_NAMES.get(k, k):
                    {'total': sum(1 for c, kk, _ in
                                  PART_A_CHECKS + PART_C_CHECKS if kk == k),
                     'executed': sum(1 for c, kk in executed.items() if kk == k)}
                    for k in DEFINE_KIND_NAMES},
    }
    return findings, coverage, parts


# ---------------------------------------------------------------- 渲染
def render_json(findings, coverage, score_info, meta, parts):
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
        'parts': parts,
        'execution_blockers': blockers,
        'findings': findings,
    }, ensure_ascii=False, indent=2)


def render_markdown(findings, coverage, score_info, meta, parts):
    score, grade, grade_label, by_sev, _, blockers = score_info
    L = []
    L.append('# Define-XML 自校验报告（P21 DD/OD 规则归因）')
    L.append('')
    L.append('- 生成时间：%s  ' % meta.get('generated_at', ''))
    L.append('- define.xml：%s  ' % meta.get('define_xml', ''))
    L.append('- 目标市场：**%s**（severity 口径）  ' % meta.get('market', 'all'))
    L.append('- Define-XML 版本过滤：%s  '
             % (meta.get('define_version') or '不限（规则自带版本标记）'))
    L.append('- 规则来源：%s  ' % RULE_SOURCE)
    L.append('- 校验引擎：ct-sdtm define_self_check.py %s  ' % VERSION)
    if meta.get('sdtm_dir'):
        L.append('- 联动数据集目录：%s（%d 个 CSV）  '
                 % (meta['sdtm_dir'], meta.get('n_datasets', 0)))
    if meta.get('snapshot_ok') is False:
        L.append('- ⚠️ **规则快照哈希与 SHA256SUMS 不一致，请核对文件完整性**')
    if meta.get('market') in ('fda', 'nmpa'):
        L.append('- ℹ️ 本快照中 Define-XML 规则的 FDA/NMPA severity 均为 N/A'
                 '（P21 Community 规则集仅对 PMDA 标注 Define 规则严重度）；'
                 '当前市场口径下无可执行规则，如需校验请用 --market all 或 pmda')
    L.append('')

    L.append('## 递交就绪度评分（复用 p21_check 评分模型）')
    L.append('')
    L.append('**%d / 100 — %s**' % (score, grade_label))
    L.append('')
    L.append('> 评分模型为 ct-sdtm 自研（口径参照 Pinnacle 21 Enterprise '
             'data fitness score 公开说明）；当前市场权重：Reject -%d / '
             'Error -%d / Warning -%d，单规则封顶 -%d。'
             % (MARKET_WEIGHTS.get(meta.get('market', 'all'),
                                   MARKET_WEIGHTS['all'])['Reject'],
                MARKET_WEIGHTS.get(meta.get('market', 'all'),
                                   MARKET_WEIGHTS['all'])['Error'],
                MARKET_WEIGHTS.get(meta.get('market', 'all'),
                                   MARKET_WEIGHTS['all'])['Warning'],
                PER_CODE_CAP))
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
        L.append('Reject 与 Error 均已清零，可进入递交准备（就绪度结论仅覆盖'
                 '本引擎已执行规则，详见下方覆盖率披露）。')
        L.append('')

    # 已知生成器偏差分组
    dev_codes = [c for c in KNOWN_GENERATOR_DEVIATIONS
                 if any(f['code'] == c for f in findings)]
    if dev_codes:
        L.append('## 🔧 已知生成器偏差（ct-base 共享件口径，非用户数据问题）')
        L.append('')
        for c in dev_codes:
            n = sum(1 for f in findings if f['code'] == c)
            L.append('- **%s**（命中 %d 处）：%s'
                     % (c, n, KNOWN_GENERATOR_DEVIATIONS[c]))
        L.append('')
        L.append('> 上述项为 ct-sdtm define.xml 生成器与 P21 v2.1 口径的已知'
                 '差距，修正需上游 ct-base define_xml_kit 支持（同步闸门保护，'
                 '叶子侧不私自修改）；仍计入就绪度评分（诚实口径）。')
        L.append('')

    L.append('## 规则覆盖率（诚实披露）')
    L.append('')
    L.append('- 适用规则总数（经市场/版本过滤，含 Part C 接口规则）：**%d** 条'
             % coverage['total_rules'])
    L.append('- 本引擎可确定性执行：**%d** 条' % coverage['executed_rules'])
    L.append('- 有检查器但不适用未执行：**%d** 条%s' % (
        len(coverage['skipped_no_data']),
        '（如非 SDTM 递交/未提供 --sdtm-dir/市场不适用）'
        if coverage['skipped_no_data'] else ''))
    L.append('- 未执行（需外部资源/域特定语义）：**%d** 条'
             % coverage['unexecuted_rules'])
    L.append('- %s' % coverage['unexecuted_note'])
    L.append('')
    L.append('| 通道 | 执行规则数 | 发现数 |')
    L.append('|---|---|---|')
    L.append('| Part A P21 归因结构检查 | %d | %d |'
             % (parts['part_a']['executed'], parts['part_a']['findings']))
    L.append('| Part B 共享件通道（DEFINE.* 归因） | %d | %d |'
             % (parts['part_b']['executed'], parts['part_b']['findings']))
    L.append('| Part C define↔dataset 接口 | %d | %d |'
             % (parts['part_c']['executed'], parts['part_c']['findings']))
    L.append('')

    if findings:
        L.append('## 发现清单（%d 条）' % len(findings))
        L.append('')
        order = {'Reject': 0, 'Error': 1, 'Warning': 2, 'N/A': 3}
        for f in sorted(findings, key=lambda x: (order.get(x['severity'], 3),
                                                 x['code'], x['id'])):
            loc = f['dataset'] or ''
            if f['variable']:
                loc += '.' + f['variable']
            L.append('### [%s] %s · %s' % (f['severity'], f['code'], loc))
            L.append('- 类别：%s  ' % f['kind_name'])
            L.append('- 机构：%s  ' % (', '.join(f['authorities']) or '—'))
            L.append('- P21 规则：%s  ' % f['message'])
            L.append('- 本地判定：%s  ' % f['detail'])
            L.append('')
    else:
        L.append('## 发现清单')
        L.append('')
        L.append('_未检出机构级 Define-XML 规则问题（就绪度结论仅覆盖已执行'
                 '规则，未执行规则见覆盖率披露）。_')
        L.append('')

    if parts['part_b'].get('kit_only_issues'):
        L.append('## 共享件通道内部规则（无 P21 对应 code，原样披露）')
        L.append('')
        for it in parts['part_b']['kit_only_issues'][:20]:
            L.append('- [%s] %s：%s' % (it['severity'], it['rule_id'],
                                        it['message']))
        L.append('')

    L.append('---')
    L.append('> 本报告由 ct-sdtm define_self_check.py %s 生成。P21 规则为 '
             'Certara 对 CDISC 标准的实现而非标准本身；未执行规则不构成'
             '「通过」结论。三层验证范围见 references/validation-scope.md。'
             % VERSION)
    return '\n'.join(L)


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Define-XML 2.1 递交元数据自校验（P21 DD/OD 规则归因，零联网）')
    ap.add_argument('--define-xml', required=True, help='define.xml 文件路径')
    ap.add_argument('--sdtm-dir', default=None,
                    help='SDTM CSV 输出目录（提供时联动 define↔dataset 接口检查）')
    ap.add_argument('--market', default='all', choices=['fda', 'pmda', 'nmpa', 'all'],
                    help='目标监管市场 severity 口径（默认 all=三机构最严）')
    ap.add_argument('--define-version', default=None, choices=['2-0', '2-1'],
                    help='按 Define-XML 版本裁剪规则集（默认不限）')
    ap.add_argument('--rules', default=DEFAULT_DEFINE_RULES,
                    help='P21 Define-XML 规则 JSON 路径')
    ap.add_argument('--out', default=None,
                    help='输出路径；.md 结尾输出 Markdown，否则 JSON')
    ap.add_argument('--fail-on', default='reject',
                    choices=['reject', 'error', 'warning', 'none'],
                    help='CI 门禁阈值（默认 reject；none=仅报告不失败）')
    args = ap.parse_args(argv)

    try:
        rules_all = load_rules(args.rules)
    except Exception as e:
        sys.stderr.write('[define_self_check] 规则文件读取失败：%s\n' % e)
        return 2
    rules = filter_rules(rules_all, args.market, args.define_version)

    # Part C 接口规则：SDTM.json 快照中 SD0054/0055/0059/0060/0061/1063
    sdtm_rules = []
    try:
        sdtm_all = load_rules(DEFAULT_SDTM_RULES)
        sdtm_rules = [r for r in filter_rules(sdtm_all, args.market)
                      if r['code'] in PART_C_CODES]
    except Exception as e:
        sys.stderr.write('[define_self_check] SDTM 规则文件读取失败：%s\n' % e)

    ok, actual, expected = verify_snapshot(args.rules)
    if not ok:
        sys.stderr.write('[define_self_check] ⚠️ 规则快照哈希与 SHA256SUMS '
                         '不一致（actual=%s… expected=%s…）\n'
                         % (actual[:12], (expected or '')[:12]))

    model = None
    parse_error = None
    if not os.path.isfile(args.define_xml):
        parse_error = '文件不存在：%s' % args.define_xml
    else:
        model, parse_error = parse_define(args.define_xml)

    datasets = {}
    if args.sdtm_dir:
        datasets = load_datasets_dir(args.sdtm_dir)
        # sdtm_issues.csv 等工作产物会被加载为幻影域 ISSUES，剔除
        datasets = {k: v for k, v in datasets.items()
                    if k.upper() not in ('ISSUES',)}
        if not datasets:
            sys.stderr.write('[define_self_check] 警告：%s 未读取到任何 '
                             'SDTM CSV 数据集\n' % args.sdtm_dir)

    findings, coverage, parts = run_define_checks(
        model, parse_error, datasets, args.market, args.define_version,
        rules, sdtm_rules)
    score_info = fitness_score(findings, args.market)

    meta = {
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'define_xml': args.define_xml,
        'market': args.market,
        'define_version': args.define_version,
        'rule_source': RULE_SOURCE,
        'rule_snapshot_date': RULE_SNAPSHOT_DATE,
        'rule_snapshot_sha256': actual,
        'snapshot_ok': ok,
        'engine': 'ct-sdtm define_self_check.py %s' % VERSION,
        'sdtm_dir': args.sdtm_dir,
        'n_datasets': len(datasets),
        'datasets_checked': sorted(datasets.keys()),
    }

    report = render_json(findings, coverage, score_info, meta, parts)
    if args.out:
        if args.out.lower().endswith('.md'):
            text = render_markdown(findings, coverage, score_info, meta, parts)
        else:
            text = report
        outdir = os.path.dirname(os.path.abspath(args.out))
        if outdir:
            os.makedirs(outdir, exist_ok=True)
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(text)
        sys.stderr.write('[define_self_check] 报告已写出：%s\n' % args.out)

    score, grade, grade_label, by_sev, _, blockers = score_info
    sys.stderr.write(
        '[define_self_check] fitness score=%d/100 (%s) | Reject=%d Error=%d '
        'Warning=%d | 规则执行 %d/%d（跳过 %d / 未执行 %d）\n'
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
