#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reviewers_guide.py — SDRG/ADRG 草稿生成引擎（ct-sdtm U9 · v2.2.0）

定位：消费 U5 产物（define.xml + SDTM/ADaM 数据集）与 U7/U8 校验报告，按 PhUSE
模板生成 SDRG/ADRG **草稿框架**——能填则填、不确定一律 `[TBC]`、附统计编程审核清单。
**不定稿、不替代统计编程审核**（与 PhUSE 模板自身「须审阅后定稿」声明一致）。

设计纪律（ct-base §17 反幻觉落地）：
  1. **[TBC] 硬纪律**：填不了的一律输出 `**[TBC]** 原因`——禁止静默空白、禁止编造；
     每条 [TBC] 同步登记到审核清单（`ctx.tbc()` 单一出口，计数天然一致）；
  2. **确定性 + 零依赖**：纯标准库；xlsx/pdf 解析为可选依赖，缺失即降级 + [TBC] + 明示；
  3. **本地零联网**（B 档红线）：全部输入本地读取，define.xml 复用 U8 `parse_define`；
  4. **前置拒绝门**：define.xml 缺 ItemGroupDef/ItemDef（未定型）直接报错退出；
  5. **溯源**：模板骨架见 `references/phuse_{sdrg,adrg}_template.md`（含 PROVENANCE）；
     生成 manifest（输入 SHA256 + 引擎版本 + 时间戳）即 CDE 44 稽查轨迹等价物。

CLI：
    python scripts/reviewers_guide.py --doc-type sdrg|adrg --define define.xml \
      [--datasets out/sdtm] [--p21-report p21.json] [--p21-xlsx p21.xlsx] \
      [--protocol p.docx|.pdf|.md] [--sap s.docx|.md] [--sdtm-define sdtm_define.xml] \
      [--studyid ID] [--sponsor NAME] [--protocol-number NO] [--protocol-title TITLE] \
      [--compound NAME] --lang zh|en|both --out out/reviewguide

输出（--out 目录）：
    <DOC>_<lang>.md / .rtf                    草稿正文（中/英/双语双份）
    <DOC>_review_checklist_<lang>.md / .rtf   统计编程审核清单
    <DOC>_manifest.json                       生成 manifest（审计溯源）

退出码：0 成功；2 输入校验失败（如 define.xml 未定型）。
"""

import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from define_self_check import parse_define  # noqa: E402  （复用 U8 解析器，单一事实源）
import rtf_writer  # noqa: E402

SKILL_ROOT = os.path.dirname(HERE)
TEMPLATE_FILES = {
    'sdrg': os.path.join(SKILL_ROOT, 'references', 'phuse_sdrg_template.md'),
    'adrg': os.path.join(SKILL_ROOT, 'references', 'phuse_adrg_template.md'),
}

_ENGINE_VERSION = 'ct-sdtm reviewers_guide v2.2.0'
_MAX_FINDING_ROWS = 20      # 4.2/6.2 主要发现表行数上限
_MAX_KEYVAR_ROWS = 25       # 3.2 关键变量节选上限
_MAX_METHOD_ROWS = 20       # ADRG §4 MethodDef 节选上限
_MAX_CHECKLIST_FINDINGS = 30  # 审核清单 P21 条目上限
_P21_HEADER_SCAN_ROWS = 40  # 外部 P21 报告模糊表头识别扫描行数

# --------------------------------------------------------------------------- #
# 双语文案（确定性；language_policy：zh/en/both 三态）
# --------------------------------------------------------------------------- #

_L = {
    'draft_banner': {
        'zh': '**DRAFT – FOR STATISTICAL PROGRAMMER REVIEW** —— 本文件为草稿框架，'
              '非定稿；文中所有 [TBC] 项须由统计编程逐条确认/补写后方可删除。',
        'en': '**DRAFT – FOR STATISTICAL PROGRAMMER REVIEW** — draft framework, '
              'not final; every [TBC] item must be confirmed or authored by the '
              'statistical programmer before removal.'},
    'tbc_section_default': {
        'zh': '本节需统计编程依据方案/SAP 与数据实况撰写后定稿。',
        'en': 'This section must be authored by the statistical programmer based '
              'on the protocol/SAP and the actual data.'},
    'tbc_studyid': {'zh': 'STUDYID 未能确定（未提供 --studyid，且 define.xml/TS 中无研究标识）',
                    'en': 'STUDYID could not be determined (no --studyid given; no '
                          'study identifier in define.xml/TS)'},
    'tbc_protocol_no': {'zh': '方案编号未能从 Protocol 提取（可传 --protocol-number 显式指定）',
                        'en': 'Protocol number not extracted from Protocol (pass '
                              '--protocol-number to set explicitly)'},
    'tbc_protocol_title': {'zh': '方案名称未能从 Protocol 提取（可传 --protocol-title 显式指定）',
                           'en': 'Protocol title not extracted from Protocol (pass '
                                 '--protocol-title to set explicitly)'},
    'tbc_sponsor': {'zh': '申办方未提供（可传 --sponsor 显式指定）',
                    'en': 'Sponsor not provided (pass --sponsor to set explicitly)'},
    'tbc_compound': {'zh': '化合物/研究药物未提供（可传 --compound 显式指定）',
                     'en': 'Compound/investigational product not provided (pass '
                           '--compound to set explicitly)'},
    'tbc_standards': {'zh': 'define.xml 未声明 Standards，标准版本须人工核实',
                      'en': 'define.xml declares no Standards; standard versions '
                            'require manual confirmation'},
    'tbc_p21': {'zh': '未提供任何 P21 校验输入（--p21-report/--p21-xlsx），'
                      '本章须在运行 Pinnacle 21 后由统计编程补充',
                'en': 'No P21 validation input provided (--p21-report/--p21-xlsx); '
                      'this chapter must be completed by the statistical '
                      'programmer after running Pinnacle 21'},
    'tbc_p21_scope': {'zh': '须确认校验范围（规则集版本/目标市场口径）是否覆盖递交要求',
                      'en': 'Confirm the validation scope (rule set version / '
                            'target market) covers submission requirements'},
    'tbc_phase': {'zh': '研究期别未能从 Protocol 提取', 'en': 'Phase not extracted from Protocol'},
    'tbc_design': {'zh': '设计要素（随机/盲法/对照等）未能从 Protocol 提取',
                   'en': 'Design elements (randomization/blinding/control) not '
                         'extracted from Protocol'},
    'tbc_population': {'zh': '研究人群描述未能从 Protocol 提取',
                       'en': 'Study population description not extracted from Protocol'},
    'tbc_visit_schedule': {'zh': '访视计划未能获取（未提供 --datasets 或 TV 域不可读）',
                           'en': 'Visit schedule unavailable (no --datasets or TV '
                                 'domain unreadable)'},
    'tbc_n_subjects': {'zh': '受试者数未能统计（未提供 --datasets）',
                       'en': 'Subject count unavailable (no --datasets provided)'},
    'tbc_supp_qnam': {'zh': '各 SUPP 域 QNAM/QVAL 含义及与父域关系需逐域说明',
                      'en': 'QNAM/QVAL semantics and parent-domain linkage require '
                            'per-domain authoring'},
    'tbc_relrec': {'zh': 'RELREC 关联记录的用途与维护方式需人工说明',
                   'en': 'RELREC relationship purpose and maintenance require '
                         'manual authoring'},
    'tbc_populations': {'zh': '分析人群定义未能从 SAP 提取（ITT/PP/mITT/FAS/PPS/SS 等）',
                        'en': 'Analysis population definitions not extracted from SAP '
                              '(ITT/PP/mITT/FAS/PPS/SS etc.)'},
    'tbc_adam_creation': {'zh': '分析数据创建过程叙述与已知处理问题需人工撰写',
                          'en': 'Analysis data creation narrative and known '
                                'processing issues require manual authoring'},
    'tbc_adam_domain_sem': {'zh': '逐分析数据集的语义描述（参数/键变量/用途）需人工撰写',
                            'en': 'Per-dataset semantics (parameters/key variables/'
                                  'purpose) require manual authoring'},
    'tbc_programs': {'zh': '是否递交分析程序（SAS/R）及程序组织方式须申办方确认',
                     'en': 'Whether analysis programs (SAS/R) are submitted and how '
                           'they are organized requires sponsor confirmation'},
    'k_item': {'zh': '项', 'en': 'Item'},
    'k_value': {'zh': '值', 'en': 'Value'},
    'k_doc_type': {'zh': '文档类型', 'en': 'Document type'},
    'k_doc_status': {'zh': '文档状态', 'en': 'Document status'},
    'v_draft': {'zh': '0.1 草稿（DRAFT，非定稿）', 'en': '0.1 DRAFT (not final)'},
    'k_generated': {'zh': '生成时间', 'en': 'Generated at'},
    'k_engine': {'zh': '生成引擎', 'en': 'Engine'},
    'k_define': {'zh': '输入 define.xml', 'en': 'Input define.xml'},
    'k_protocol_no': {'zh': '方案编号', 'en': 'Protocol number'},
    'k_protocol_title': {'zh': '方案名称', 'en': 'Protocol title'},
    'k_sponsor': {'zh': '申办方', 'en': 'Sponsor'},
    'k_compound': {'zh': '化合物/研究药物', 'en': 'Compound / investigational product'},
    'k_p21_input': {'zh': 'P21 校验输入', 'en': 'P21 validation input'},
    'k_domain': {'zh': '数据集', 'en': 'Dataset'},
    'k_label': {'zh': '标签', 'en': 'Label'},
    'k_class': {'zh': '类', 'en': 'Class'},
    'k_structure': {'zh': '结构', 'en': 'Structure'},
    'k_nvars': {'zh': '变量数', 'en': '#Vars'},
    'k_nrows': {'zh': '记录数', 'en': '#Records'},
    'k_variable': {'zh': '变量', 'en': 'Variable'},
    'k_origin': {'zh': '来源（Origin）', 'en': 'Origin'},
    'k_method': {'zh': '派生（MethodDef）', 'en': 'Derivation (MethodDef)'},
    'k_key': {'zh': '键/标识', 'en': 'Key/Identifier'},
    'k_severity': {'zh': '严重级', 'en': 'Severity'},
    'k_count': {'zh': '数量', 'en': 'Count'},
    'k_rule': {'zh': '规则编号', 'en': 'Rule ID'},
    'k_detail': {'zh': '摘要', 'en': 'Detail'},
    'k_section': {'zh': '章节', 'en': 'Section'},
    'k_reason': {'zh': '待确认内容', 'en': 'Item to confirm'},
    'k_check': {'zh': '检查项', 'en': 'Check'},
    'k_note': {'zh': '说明', 'en': 'Note'},
    'k_standard': {'zh': '标准', 'en': 'Standard'},
    'k_version': {'zh': '版本', 'en': 'Version'},
    'k_tool': {'zh': '校验工具', 'en': 'Validation tool'},
    'k_snapshot': {'zh': '规则快照/口径', 'en': 'Rule snapshot / market'},
    'k_validation_date': {'zh': '校验日期', 'en': 'Validation date'},
    'lbl_by_class': {'zh': '按类统计的数据集：', 'en': 'Datasets by class:'},
    'lbl_by_structure': {'zh': '按结构统计：', 'en': 'By structure:'},
    'lbl_subjects': {'zh': '受试者数（DM 去重 USUBJID）：',
                     'en': 'Subjects (unique USUBJID in DM):'},
    'lbl_total_records': {'zh': '已提供数据集记录总数：',
                          'en': 'Total records across provided datasets:'},
    'lbl_visits': {'zh': '访视计划（取自 TV，前 %(n)d 项）：',
                   'en': 'Visit schedule (from TV, first %(n)d):'},
    'lbl_phase': {'zh': '期别 / Phase：', 'en': 'Phase:'},
    'lbl_design': {'zh': '设计要素 / Design：', 'en': 'Design elements:'},
    'lbl_population': {'zh': '研究人群 / Population：', 'en': 'Study population:'},
    'lbl_mdv': {'zh': 'MetaDataVersion OID = ', 'en': 'MetaDataVersion OID = '},
    'lbl_relrec_vars': {'zh': 'RELREC 变量：', 'en': 'RELREC variables:'},
    'lbl_methoddefs': {'zh': 'MethodDef 派生规则（节选）：',
                       'en': 'MethodDef derivations (excerpt):'},
    'lbl_no_methoddefs': {'zh': 'define.xml 未定义 MethodDef。',
                          'en': 'No MethodDef defined in define.xml.'},
    'lbl_adam_n': {'zh': 'define.xml 定义的 ADaM 数据集数：',
                   'en': 'ADaM datasets defined in define.xml:'},
    'k_status': {'zh': '状态', 'en': 'Status'},
    'lbl_p21_local': {'zh': '本地 P21 口径校验（ct-sdtm U7 p21_check，Pinnacle 21 '
                            'Community 规则本地实现）',
                      'en': 'Local P21-conformance validation (ct-sdtm U7 p21_check, '
                            'local implementation of Pinnacle 21 Community rules)'},
    'lbl_p21_external': {'zh': '外部 Pinnacle 21 导出报告（交叉验证）',
                         'en': 'External Pinnacle 21 exported report (cross-check)'},
    'lbl_p21_none': {'zh': '未提供', 'en': 'Not provided'},
    'purpose_intro': {
        'zh': '本文件为研究 {studyid} 的{std}数据集提供审阅说明，帮助监管审阅人理解'
              '数据组织方式、标准符合性与已知问题。本指南与 define.xml 配套使用：'
              'define.xml 提供机器可读的元数据，本指南提供人读的背景与判断。',
        'en': 'This document provides review guidance for the {std} datasets of '
              'study {studyid}, helping regulatory reviewers understand the data '
              'organization, standards conformance and known issues. It is used '
              'together with define.xml: define.xml provides machine-readable '
              'metadata; this guide provides the human-readable context.'},
    'no_supp': {'zh': 'define.xml 中未识别到 SUPP-- 数据集。',
                'en': 'No SUPP-- datasets identified in define.xml.'},
    'no_relrec': {'zh': 'define.xml 中未定义 RELREC 数据集。',
                  'en': 'No RELREC dataset defined in define.xml.'},
    'no_findings': {'zh': '本地 P21 口径校验未发现 Error/Warning 级问题。',
                    'en': 'Local P21-conformance validation found no Error/Warning '
                          'level issues.'},
    'datasets_note': {'zh': '记录数列仅在使用 --datasets 提供数据集目录时可得；'
                            '「—」表示未统计（不代表零记录）。',
                      'en': 'Record counts are available only when --datasets is '
                            'provided; "—" means not counted (not zero records).'},
    'checklist_title': {'zh': '{studyid} {doc} 审核清单（Review Checklist）',
                        'en': '{studyid} {doc} Review Checklist'},
    'checklist_intro': {
        'zh': '本清单汇总 SDRG/ADRG 草稿中全部需人工确认项：① [TBC] 待写项；'
              '② P21 Error/Warning 需人工判断项；③ 元数据与方案/数据一致性待核项；'
              '④ 缺失输入与缺失章节。**全部处理完毕前，本指南不得定稿。**',
        'en': 'This checklist consolidates every item requiring human confirmation '
              'in the SDRG/ADRG draft: (1) [TBC] items to author; (2) P21 '
              'Error/Warning items requiring judgment; (3) metadata vs '
              'protocol/data consistency items; (4) missing inputs and sections. '
              '**The guide must not be finalized until all items are resolved.**'},
    'chk_tbc': {'zh': '所有 [TBC] 项（共 {n} 项）', 'en': 'All [TBC] items ({n} total)'},
    'chk_p21': {'zh': 'P21 Error/Warning 需人工判断项（共 {n} 项）',
                'en': 'P21 Error/Warning items requiring judgment ({n} total)'},
    'chk_consistency': {'zh': '一致性待核项（共 {n} 项）',
                        'en': 'Consistency items to verify ({n} total)'},
    'chk_missing': {'zh': '缺失输入与缺失章节', 'en': 'Missing inputs and sections'},
    'chk_none': {'zh': '（无）', 'en': '(none)'},
    'note_no_p21_input': {
        'zh': '未提供 P21 校验输入：Data Conformance Summary 章为 [TBC]，'
              '须运行 Pinnacle 21（或 ct-sdtm U7 p21_check）后补充。',
        'en': 'No P21 validation input: the Data Conformance Summary chapter is '
              '[TBC]; run Pinnacle 21 (or ct-sdtm U7 p21_check) and complete it.'},
    'note_no_datasets': {
        'zh': '未提供数据集目录（--datasets）：记录数、受试者数、访视计划相关'
              '章节为 [TBC]。',
        'en': 'No datasets directory (--datasets): record counts, subject counts '
              'and visit schedule sections are [TBC].'},
    'note_no_protocol': {
        'zh': '未提供 Protocol：Protocol Description 章相关章节为 [TBC]。',
        'en': 'No Protocol provided: Protocol Description chapter sections are [TBC].'},
    'note_no_sap': {
        'zh': '未提供 SAP：分析人群（2.3）为 [TBC]。',
        'en': 'No SAP provided: Analysis Populations (2.3) is [TBC].'},
    'note_truncated': {'zh': '（表内仅列前 {n} 条，完整见 p21 报告）',
                       'en': '(table shows first {n} rows; see the p21 report for '
                             'the full list)'},
}

_DOC_LABELS = {
    'sdrg': {'zh': 'SDRG（SDTM 数据审阅说明）', 'en': "SDRG (Study Data Reviewer's Guide)"},
    'adrg': {'zh': 'ADRG（分析数据审阅说明）', 'en': "ADRG (Analysis Data Reviewer's Guide)"},
}
_STD_NAME = {'sdrg': 'SDTM', 'adrg': 'ADaM'}

_ACRONYMS = [
    ('CDISC', 'Clinical Data Interchange Standards Consortium', '临床数据交换标准协会'),
    ('SDTM', 'Study Data Tabulation Model', '研究数据列表模型'),
    ('SDTMIG', 'SDTM Implementation Guide', 'SDTM 实施指南'),
    ('ADaM', 'Analysis Data Model', '分析数据模型'),
    ('ADaMIG', 'ADaM Implementation Guide', 'ADaM 实施指南'),
    ('BDS', 'Basic Data Structure (ADaM)', '基本数据结构（ADaM）'),
    ('OCCDS', 'Occurrence Data Structure (ADaM)', '发生类数据结构（ADaM）'),
    ('CT', 'Controlled Terminology', '受控术语'),
    ('Define-XML', 'ODM-based dataset definition metadata standard',
     '基于 ODM 的数据集定义元数据标准'),
    ('P21', 'Pinnacle 21 validation software / Community rules (Certara)',
     'Pinnacle 21 验证软件 / Community 规则（Certara）'),
    ('SUPP--', 'Supplemental Qualifiers domain', '补充限定域'),
    ('RELREC', 'Related Records domain', '关联记录域'),
    ('CRF / eCRF', 'Case Report Form / electronic CRF', '病例报告表 / 电子病例报告表'),
    ('EDC', 'Electronic Data Capture', '电子数据采集'),
    ('TFL', 'Tables, Figures, Listings', '表格、图、列表'),
    ('CSR', 'Clinical Study Report', '临床研究报告'),
    ('USUBJID', 'Unique Subject Identifier', '受试者唯一标识'),
    ('ISO 8601', 'Date and time representation standard', '日期时间表示标准'),
    ('NMPA / FDA / PMDA', 'Regulatory authorities', '药品监管机构'),
    ('ALCOA++', 'Data integrity principles (CDE No.44)', '数据可靠性原则（CDE 44 号文）'),
]

# --------------------------------------------------------------------------- #
# 通用小工具
# --------------------------------------------------------------------------- #

def _sha256(path):
    h = hashlib.sha256()
    try:
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(65536), b''):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return ''


def _md_table(headers, rows):
    """markdown 管道表。单元格不得含 | 或换行（调用方保证）。"""
    out = ['| ' + ' | '.join(str(h) for h in headers) + ' |',
           '|' + '---|' * len(headers)]
    for r in rows:
        out.append('| ' + ' | '.join('' if c is None else str(c) for c in r) + ' |')
    return out


def _clip(s, n=120):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    return s if len(s) <= n else s[:n - 1] + '…'


# --------------------------------------------------------------------------- #
# 模板加载（运行时解析 references/phuse_*_template.md，单一事实源）
# --------------------------------------------------------------------------- #

_DIRECTIVE_RE = re.compile(r'<!--\s*(fill|title_zh|src):\s*(.*?)\s*-->')


def load_template(path):
    """解析 PhUSE 模板 md → 有序 Section 列表。

    每个 section：{level, title, fill, title_zh, src, container}。
    `##/###/####` 标题构成章节树；紧随的 HTML 注释为指令。
    container=True 表示该节含子节（自身不产内容）。
    """
    sections = []
    cur = None
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            m = re.match(r'^(#{2,4})\s+(.*)$', line)
            if m:
                cur = {'level': len(m.group(1)) - 1, 'title': m.group(2).strip(),
                       'fill': None, 'title_zh': None, 'src': None,
                       'container': False}
                sections.append(cur)
                continue
            if cur is not None:
                for d in _DIRECTIVE_RE.finditer(line):
                    k, v = d.group(1), d.group(2).strip()
                    if k == 'fill' and v and v != 'none':
                        cur['fill'] = v
                    elif k == 'title_zh':
                        cur['title_zh'] = v
                    elif k == 'src':
                        cur['src'] = v
    for i, sec in enumerate(sections):
        nxt = sections[i + 1] if i + 1 < len(sections) else None
        sec['container'] = bool(nxt and nxt['level'] > sec['level'])
    return sections


# --------------------------------------------------------------------------- #
# 输入加载器
# --------------------------------------------------------------------------- #

def load_datasets_stats(dirpath):
    """读取 SDTM/ADaM 数据集目录（CSV）→ {DOM: {vars, n_rows, file}} + 备注。"""
    stats, notes = {}, []
    if not dirpath:
        return stats, notes
    if not os.path.isdir(dirpath):
        return stats, ['数据集目录不存在：%s' % dirpath]
    for fn in sorted(os.listdir(dirpath)):
        low = fn.lower()
        path = os.path.join(dirpath, fn)
        if low.endswith(('.xpt', '.sas7bdat')):
            notes.append('%s 为 XPT/SAS 格式，记录数统计需 pyreadstat（可选依赖），已跳过' % fn)
            continue
        if low.endswith(('.xls', '.xlsx')):
            notes.append('%s 为 Excel 格式，记录数统计需 openpyxl（可选依赖），已跳过' % fn)
            continue
        if not low.endswith('.csv'):
            continue
        base = fn[:-4]
        if base.lower().startswith('sdtm_'):
            base = base[5:]
        dom = base.upper()
        if dom.startswith('SDTM_ISSUES') or dom == 'ISSUES':
            continue
        try:
            with open(path, 'r', newline='', encoding='utf-8-sig') as f:
                rdr = csv.reader(f)
                header = next(rdr, None) or []
                n = sum(1 for _ in rdr)
            stats[dom] = {'vars': header, 'n_rows': n, 'file': fn, '_path': path}
        except (OSError, csv.Error) as e:
            notes.append('%s 读取失败：%s' % (fn, e))
    return stats, notes


def load_p21_report(path):
    """加载本地 U7（p21_check.py render_json）输出。"""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        return None, 'P21 报告读取失败：%s' % e
    if not isinstance(data, dict) or 'findings' not in data:
        return None, 'P21 报告格式不符（缺少 findings 字段）：%s' % path
    return {'source': 'local-u7', 'findings': data.get('findings') or [],
            'summary': data.get('summary') or {},
            'coverage': data.get('coverage') or {},
            'meta': data.get('meta') or {}, 'path': path}, None


_P21_ALIASES = {
    'rule': ('rule id', 'ruleid', 'rule #', 'rule no', 'rule', 'id', '编号',
             '规则编号', '规则', '规则id'),
    'severity': ('severity', 'sev', '严重级', '严重程度', '级别', '等级'),
    'dataset': ('dataset', 'domain', '数据集', '域', 'sas dataset'),
    'variable': ('variable', 'var', '变量', 'sas variable'),
    'message': ('message', 'description', 'desc', '消息', '描述', '说明', 'issue'),
}


def _norm_sev(s):
    t = str(s or '').strip().lower()
    if t.startswith('reject') or t.startswith('拒绝'):
        return 'Reject'
    if t.startswith('error') or t.startswith('错误'):
        return 'Error'
    if t.startswith('warn') or t.startswith('警告'):
        return 'Warning'
    if t.startswith(('note', 'notice', 'info', '提示')):
        return 'Notice'
    return 'Unknown'


def _fuzzy_p21_header(rows):
    """前 _P21_HEADER_SCAN_ROWS 行模糊表头识别（多语言别名匹配）。

    返回 (colmap, header_row_idx)；colmap: {key: col_index}。识别失败返回 (None, -1)。
    """
    best, best_n, best_idx = None, 0, -1
    for ri in range(min(len(rows), _P21_HEADER_SCAN_ROWS)):
        row = rows[ri] or []
        colmap = {}
        for ci in range(min(len(row), 16)):
            cell = str(row[ci] or '').strip().lower()
            if not cell:
                continue
            for key, aliases in _P21_ALIASES.items():
                if key in colmap:
                    continue
                if cell in aliases or cell in [a.lower() for a in aliases]:
                    colmap[key] = ci
        n = len(colmap)
        if n >= 3 and ('rule' in colmap or 'message' in colmap) and n > best_n:
            best, best_n, best_idx = colmap, n, ri
    return best, best_idx


def load_p21_external(path):
    """解析真实 Pinnacle 21 导出报告（xlsx/csv）→ findings 列表 + 备注。

    xlsx 依赖 openpyxl（可选）；缺失则返回 (None, note) 由调用方降级 + [TBC]。
    """
    ext = os.path.splitext(path)[1].lower()
    rows = []
    if ext == '.csv':
        try:
            with open(path, 'r', newline='', encoding='utf-8-sig') as f:
                rows = [r for r in csv.reader(f)]
        except (OSError, csv.Error) as e:
            return None, '外部 P21 报告读取失败：%s' % e
    elif ext in ('.xlsx', '.xlsm'):
        try:
            import openpyxl  # 可选依赖
        except ImportError:
            return None, ('openpyxl 未安装（可选依赖），外部 P21 报告 %s 解析已跳过；'
                          '可改传 CSV 版报告' % os.path.basename(path))
        try:
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            ws = wb.active
            rows = [[c.value for c in row] for row in ws.iter_rows()]
            wb.close()
        except Exception as e:  # openpyxl 异常类型宽泛
            return None, '外部 P21 报告解析失败：%s' % e
    else:
        return None, '不支持的外部 P21 报告格式：%s（支持 .csv/.xlsx）' % ext

    colmap, hdr_idx = _fuzzy_p21_header(rows)
    if colmap is None:
        return None, ('外部 P21 报告表头识别失败（前 %d 行未找到规则编号/严重级/数据集'
                      '等列）：%s' % (_P21_HEADER_SCAN_ROWS, os.path.basename(path)))
    findings = []
    for row in rows[hdr_idx + 1:]:
        if not row or all(str(c or '').strip() == '' for c in row):
            continue

        def cell(key):
            ci = colmap.get(key)
            if ci is None or ci >= len(row):
                return ''
            return str(row[ci] or '').strip()

        rule, sev = cell('rule'), cell('severity')
        ds, var, msg = cell('dataset'), cell('variable'), cell('message')
        if not any((rule, sev, ds, var, msg)):
            continue
        findings.append({'code': rule, 'severity': _norm_sev(sev),
                         'dataset': ds, 'variable': var,
                         'detail': msg or '(no message)'})
    return {'source': 'external-xlsx', 'findings': findings,
            'summary': {}, 'coverage': {}, 'meta': {}, 'path': path}, None


def extract_docx_text(path):
    """stdlib zipfile + ElementTree 抽取 docx 文本（零依赖）。"""
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read('word/document.xml')
    except (OSError, zipfile.BadZipFile, KeyError) as e:
        return None, 'docx 读取失败：%s' % e
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        return None, 'docx XML 解析失败：%s' % e
    paras = []
    for p in root.iter():
        if p.tag.split('}')[-1] != 'p':
            continue
        texts = [t.text or '' for t in p.iter()
                 if t.tag.split('}')[-1] == 't']
        line = ''.join(texts).strip()
        if line:
            paras.append(line)
    return '\n'.join(paras), None


def extract_pdf_text(path):
    """pdf 文本抽取（可选依赖 pdfplumber → PyPDF2）。缺失返回 (None, note)。"""
    try:
        import pdfplumber  # 可选依赖
    except ImportError:
        pdfplumber = None
    if pdfplumber is not None:
        try:
            with pdfplumber.open(path) as pdf:
                return '\n'.join((pg.extract_text() or '') for pg in pdf.pages), None
        except Exception as e:
            return None, 'pdf 解析失败：%s' % e
    try:
        import PyPDF2  # 可选依赖（次选）
    except ImportError:
        return None, ('pdf 文本抽取需可选依赖 pdfplumber 或 PyPDF2，均未安装；'
                      '本节相关章节已按 [TBC] 处理')
    try:
        with open(path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            return '\n'.join((pg.extract_text() or '') for pg in reader.pages), None
    except Exception as e:
        return None, 'pdf 解析失败：%s' % e


def extract_text(path):
    """按扩展名分发文档文本抽取。返回 (text_or_None, note_or_None)。"""
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.md', '.txt', '.text'):
        try:
            with open(path, 'r', encoding='utf-8-sig') as f:
                return f.read(), None
        except OSError as e:
            return None, '读取失败：%s' % e
    if ext == '.docx':
        return extract_docx_text(path)
    if ext == '.pdf':
        return extract_pdf_text(path)
    return None, '不支持的文档格式：%s（支持 .md/.txt/.docx/.pdf）' % ext


_PHASE_RE = re.compile(r'(?i)\bphase\s*([0-9]{1}|[ivxIVX]{1,4})\b')
_PHASE_ZH_RE = re.compile(r'([IⅠⅡⅢⅣ1-4])\s*期')
_DESIGN_KWS = (
    ('randomized', '随机'), ('double-blind', '双盲'), ('single-blind', '单盲'),
    ('open-label', '开放标签'), ('placebo-controlled', '安慰剂对照'),
    ('active-controlled', '阳性对照'), ('parallel', '平行组'),
    ('crossover', '交叉设计'), ('single-arm', '单臂'),
    ('multi-center', '多中心'), ('multi-centre', '多中心'),
)
_POP_SENT_RE = re.compile(
    r'(?i)([^.\n]{0,140}(?:study population|target population|受试人群|研究人群|'
    r'入选标准|planned to be enrolled)[^.\n]{0,140})')
_ENDPOINT_SENT_RE = re.compile(
    r'(?i)([^.\n]{0,140}(?:primary endpoint|主要终点|primary objective|主要研究目的)'
    r'[^.\n]{0,140})')
_PROTO_NO_RE = re.compile(
    r'(?im)^[ \t>*-]*(?:protocol\s*(?:no\.?|number|编号)|方案编号)\s*[:：]\s*'
    r'([A-Za-z0-9][\w\-/\.]{2,30})')
_PROTO_TITLE_RE = re.compile(
    r'(?im)^[ \t>*-]*(?:protocol\s*title|study\s*title|方案名称|研究名称)\s*[:：]\s*'
    r'([^\n]{4,160})')


def mine_protocol(text):
    """Protocol 文本关键词提取（保守正则；未命中返回 None，由调用方走 [TBC]）。"""
    out = {'phase': None, 'design': [], 'population': None, 'endpoint': None,
           'number': None, 'title': None}
    if not text:
        return out
    m = _PHASE_RE.search(text)
    if m:
        out['phase'] = 'Phase ' + m.group(1).upper()
    else:
        m = _PHASE_ZH_RE.search(text)
        if m:
            out['phase'] = '%s 期' % m.group(1)
    low = text.lower()
    out['design'] = [zh for en, zh in _DESIGN_KWS if en in low]
    m = _POP_SENT_RE.search(text)
    if m:
        out['population'] = _clip(m.group(1), 200)
    m = _ENDPOINT_SENT_RE.search(text)
    if m:
        out['endpoint'] = _clip(m.group(1), 200)
    m = _PROTO_NO_RE.search(text)
    if m:
        out['number'] = m.group(1).strip(' .,;:')
    m = _PROTO_TITLE_RE.search(text)
    if m:
        out['title'] = _clip(m.group(1).strip(), 160)
    return out


_SAP_POP_ACRO = ('ITT', 'PP', 'mITT', 'FAS', 'PPS', 'SS', 'Safety', 'Enrolled')
_SAP_POP_RE = re.compile(
    r'(?i)([^.\n]{0,150}\b(ITT|mITT|FAS|PPS|per.protocol|safety population|'
    r'full analysis set|evaluable)\b[^.\n]{0,150})')


def mine_sap(text):
    """SAP 文本关键词提取：分析人群定义句（保守；未命中 → None）。"""
    out = {'populations': []}
    if not text:
        return out
    seen = set()
    for m in _SAP_POP_RE.finditer(text):
        sent = _clip(m.group(1), 220)
        key = sent[:40]
        if key not in seen:
            seen.add(key)
            out['populations'].append(sent)
        if len(out['populations']) >= 8:
            break
    return out


# --------------------------------------------------------------------------- #
# 生成上下文
# --------------------------------------------------------------------------- #

class _Ctx(object):
    """单语言文档生成上下文；所有 [TBC] 经 tbc() 单一出口（清单计数天然一致）。"""

    def __init__(self, lang, doc_type, model, datasets, p21, p21_ext, protocol,
                 sap, args, generated_at):
        self.lang = lang
        self.doc_type = doc_type
        self.model = model or {}
        self.datasets = datasets or {}
        self.p21 = p21            # 本地 U7 报告 dict 或 None
        self.p21_ext = p21_ext    # 外部 P21 报告 dict 或 None
        self.protocol = protocol or {}
        self.sap = sap or {}
        self.args = args
        self.generated_at = generated_at
        self.guide = []
        self.tbc_items = []
        self.consistency = []
        self.missing = []
        self.section = ''
        study_oids = self.model.get('study_oids') or []
        self.studyid = (args.studyid or _studyid_from_datasets(datasets)
                        or (study_oids[0] if study_oids else '') or '')
        self.doc_label = _DOC_LABELS[doc_type][lang]
        self.std = _STD_NAME[doc_type]

    # -- 基础输出 ---------------------------------------------------------- #
    def tr(self, key, **kw):
        entry = _L.get(key) or {}
        text = entry.get(self.lang) or entry.get('en') or key
        return text.format(**kw) if kw else text

    def out(self, text=''):
        self.guide.append(text)

    def out_lines(self, lines):
        self.guide.extend(lines)

    def tbc(self, key, **kw):
        """登记一条 [TBC]（审核清单 +1）并返回带标记文案。"""
        reason = self.tr(key, **kw)
        self.tbc_items.append({'section': self.section, 'reason': reason})
        return '**[TBC]** ' + reason

    # -- 便捷访问 ---------------------------------------------------------- #
    @property
    def igs(self):
        return self.model.get('igs') or []

    @property
    def itemdefs(self):
        return self.model.get('itemdefs') or {}

    @property
    def methods(self):
        return self.model.get('methods') or {}

    def _label_of(self, ig):
        desc = ig.get('desc') or {}
        if isinstance(desc, dict):
            txt = (desc.get('en') or desc.get('zh')
                   or next(iter(desc.values()), ''))
        else:  # 防御：list 形态
            txt = next((d for d in desc if d), '')
        return _clip(txt, 80) if txt else (
            ig.get('name') or ig.get('domain') or ig.get('sasname') or '')

    def _domain_of(self, ig):
        return (ig.get('domain') or ig.get('sasname') or '').upper()

    def _nrows(self, dom):
        st = self.datasets.get(dom)
        return st['n_rows'] if st else '—'

    def _findings_all(self):
        out = []
        if self.p21:
            out.extend(self.p21.get('findings') or [])
        if self.p21_ext:
            out.extend(self.p21_ext.get('findings') or [])
        return out


def _studyid_from_datasets(datasets):
    """从 TS/DM 数据集读取第一个非空 STUDYID 值（存在性兜底，不猜）。"""
    for dom in ('TS', 'DM'):
        st = datasets.get(dom)
        if not st:
            continue
        path = st.get('_path')
        if not path:
            continue
        vals = _distinct_col(path, 'STUDYID', cap=5)
        if vals:
            return vals[0]
    return ''


# --------------------------------------------------------------------------- #
# 填充器（FILLERS 注册表；key 与模板 md 的 <!-- fill: NAME --> 对应）
# --------------------------------------------------------------------------- #

def _fill_purpose(ctx, sec):
    ctx.out(ctx.tr('purpose_intro', studyid=ctx.studyid or '—', std=ctx.std))
    ctx.out('')
    rows = [[ctx.tr('k_item'), ctx.tr('k_value')]]
    rows.append([ctx.tr('k_doc_type'), ctx.doc_label])
    rows.append([ctx.tr('k_doc_status'), ctx.tr('v_draft')])
    rows.append([ctx.tr('k_generated'), ctx.generated_at])
    rows.append([ctx.tr('k_engine'), _ENGINE_VERSION])
    rows.append(['STUDYID', ctx.studyid or ctx.tbc('tbc_studyid')])
    rows.append([ctx.tr('k_protocol_no'),
                 ctx.args.protocol_number or ctx.protocol.get('number')
                 or ctx.tbc('tbc_protocol_no')])
    rows.append([ctx.tr('k_protocol_title'),
                 ctx.args.protocol_title or ctx.protocol.get('title')
                 or ctx.tbc('tbc_protocol_title')])
    rows.append([ctx.tr('k_sponsor'), ctx.args.sponsor or ctx.tbc('tbc_sponsor')])
    rows.append([ctx.tr('k_compound'), ctx.args.compound or ctx.tbc('tbc_compound')])
    ctx.out_lines(_md_table([ctx.tr('k_item'), ctx.tr('k_value')], rows[1:]))
    ctx.out('')


def _fill_acronyms(ctx, sec):
    idx = 2 if ctx.lang == 'zh' else 1
    rows = [[a[0], a[idx]] for a in _ACRONYMS]
    ctx.out_lines(_md_table([ctx.tr('k_item'), ctx.tr('k_value')], rows))
    ctx.out('')


def _fill_standards(ctx, sec):
    stds = ctx.model.get('standards') or []
    if not stds:
        ctx.out(ctx.tbc('tbc_standards'))
        ctx.out('')
        return
    rows = []
    for s in stds:
        rows.append([s.get('name') or '—', s.get('version') or ctx.tbc('tbc_standards'),
                     s.get('type') or '—', s.get('status') or '—'])
    if ctx.model.get('define_version'):
        rows.append(['Define-XML', ctx.model['define_version'], 'DefineVersion', '—'])
    ctx.out_lines(_md_table([ctx.tr('k_standard'), ctx.tr('k_version'),
                             ctx.tr('k_type'), ctx.tr('k_status')], rows))
    ctx.out('')
    mdv = ctx.model.get('mdv_oids') or []
    if mdv:
        ctx.out(ctx.tr('lbl_mdv') + mdv[0])
        ctx.out('')


def _fill_protocol_id(ctx, sec):
    rows = [
        [ctx.tr('k_protocol_no'),
         ctx.args.protocol_number or ctx.protocol.get('number')
         or ctx.tbc('tbc_protocol_no')],
        [ctx.tr('k_protocol_title'),
         ctx.args.protocol_title or ctx.protocol.get('title')
         or ctx.tbc('tbc_protocol_title')],
    ]
    ctx.out_lines(_md_table([ctx.tr('k_item'), ctx.tr('k_value')], rows))
    ctx.out('')


def _fill_protocol_design(ctx, sec):
    phase = ctx.protocol.get('phase')
    design = ctx.protocol.get('design') or []
    pop = ctx.protocol.get('population')
    ctx.out('- %s%s' % (ctx.tr('lbl_phase'),
                        phase or ctx.tbc('tbc_phase')))
    ctx.out('- %s%s'
            % (ctx.tr('lbl_design'), '；'.join(design) if design
               else ctx.tbc('tbc_design')))
    ctx.out('- %s%s'
            % (ctx.tr('lbl_population'), pop or ctx.tbc('tbc_population')))
    ctx.out('')


def _fill_protocol_design_adam(ctx, sec):
    _fill_protocol_design(ctx, sec)
    ctx.out('- %s %d' % (ctx.tr('lbl_adam_n'), len(ctx.igs)))
    ctx.out('- %s %s'
            % (ctx.tr('k_note'), ctx.tbc('tbc_section_default')))
    ctx.out('')


def _fill_trial_design(ctx, sec):
    td = [ig for ig in ctx.igs
          if 'trial design' in (ig.get('cls') or '').lower()]
    if td:
        rows = []
        for ig in td:
            rows.append([ctx._domain_of(ig), ctx._label_of(ig),
                         ig.get('structure') or '—', len(ig.get('itemrefs') or [])])
        ctx.out_lines(_md_table([ctx.tr('k_domain'), ctx.tr('k_label'),
                                 ctx.tr('k_structure'), ctx.tr('k_nvars')], rows))
        ctx.out('')
    else:
        ctx.out(ctx.tbc('tbc_section_default'))
        ctx.out('')
    tv = ctx.datasets.get('TV')
    if tv:
        visits = _distinct_col(os.path.join(ctx.args.datasets, tv['file']), 'VISIT')
        if visits:
            ctx.out(ctx.tr('lbl_visits', n=min(len(visits), 30))
                    + '；'.join(visits[:30]))
            ctx.out('')
            return
    ctx.out(ctx.tbc('tbc_visit_schedule'))
    ctx.out('')


def _distinct_col(csv_path, col, cap=200):
    try:
        with open(csv_path, 'r', newline='', encoding='utf-8-sig') as f:
            rdr = csv.DictReader(f)
            if not rdr.fieldnames or col not in rdr.fieldnames:
                return []
            vals, seen = [], set()
            for row in rdr:
                v = (row.get(col) or '').strip()
                if v and v not in seen:
                    seen.add(v)
                    vals.append(v)
                if len(vals) >= cap:
                    break
            return vals
    except (OSError, csv.Error):
        return []


def _fill_subject_overview(ctx, sec):
    cls_count, struct_count = {}, {}
    for ig in ctx.igs:
        c = ig.get('cls') or ('Unclassified' if ctx.lang == 'en' else '未分类')
        cls_count[c] = cls_count.get(c, 0) + 1
        s = ig.get('structure') or '—'
        struct_count[s] = struct_count.get(s, 0) + 1
    rows = [[c, n] for c, n in sorted(cls_count.items(), key=lambda kv: -kv[1])]
    ctx.out(ctx.tr('lbl_by_class'))
    ctx.out('')
    ctx.out_lines(_md_table([ctx.tr('k_class'), ctx.tr('k_count')], rows))
    ctx.out('')
    rows = [[s, n] for s, n in sorted(struct_count.items(), key=lambda kv: -kv[1])]
    ctx.out(ctx.tr('lbl_by_structure'))
    ctx.out('')
    ctx.out_lines(_md_table([ctx.tr('k_structure'), ctx.tr('k_count')], rows))
    ctx.out('')
    dm = ctx.datasets.get('DM')
    if dm:
        n_subj = _distinct_count(os.path.join(ctx.args.datasets, dm['file']),
                                 'USUBJID')
        n_rec = sum(st['n_rows'] for st in ctx.datasets.values())
        ctx.out('- %s **%d**' % (ctx.tr('lbl_subjects'), n_subj))
        ctx.out('- %s **%d**' % (ctx.tr('lbl_total_records'), n_rec))
    else:
        ctx.out('- %s %s' % (ctx.tr('lbl_subjects'),
                             ctx.tbc('tbc_n_subjects')))
    ctx.out('')


def _distinct_count(csv_path, col):
    try:
        with open(csv_path, 'r', newline='', encoding='utf-8-sig') as f:
            rdr = csv.DictReader(f)
            if not rdr.fieldnames or col not in rdr.fieldnames:
                return 0
            return len({(r.get(col) or '').strip() for r in rdr
                        if (r.get(col) or '').strip()})
    except (OSError, csv.Error):
        return 0


def _inventory_rows(ctx):
    rows = []
    for ig in ctx.igs:
        rows.append([ctx._domain_of(ig) or '—', ctx._label_of(ig),
                     ig.get('cls') or '—', ig.get('structure') or '—',
                     len(ig.get('itemrefs') or []),
                     ctx._nrows(ctx._domain_of(ig))])
    return rows


def _fill_dataset_inventory(ctx, sec):
    rows = _inventory_rows(ctx)
    ctx.out_lines(_md_table([ctx.tr('k_domain'), ctx.tr('k_label'),
                             ctx.tr('k_class'), ctx.tr('k_structure'),
                             ctx.tr('k_nvars'), ctx.tr('k_nrows')], rows))
    ctx.out('')
    ctx.out('> %s' % ctx.tr('datasets_note'))
    ctx.out('')


def _fill_key_variables(ctx, sec):
    rows = []
    for ig in ctx.igs:
        dom = ctx._domain_of(ig) or '—'
        refs = sorted(ig.get('itemrefs') or [],
                      key=lambda r: (int(r['keyseq']) if str(r.get('keyseq') or '').isdigit()
                                     else 999, r.get('order') or '0'))
        for ir in refs:
            itd = ctx.itemdefs.get(ir.get('itemoid')) or {}
            name = itd.get('name') or ir.get('itemoid') or '—'
            if not itd:  # ItemRef 指向缺失 ItemDef：不猜，标记待核
                rows.append([dom, name, '—', ctx.tbc('tbc_section_default'), '—'])
                continue
            key = ('Key %s' % ir['keyseq']) if ir.get('keyseq') else (
                'Req' if ir.get('mandatory') == 'Yes' else '—')
            origin = itd.get('origin_type') or '—'
            if itd.get('origin_source'):
                origin += ' / %s' % itd['origin_source']
            method_oid = ir.get('methodoid') or ''
            method = (ctx.methods.get(method_oid) or {}).get('name') or (
                method_oid or '—')
            rows.append([dom, name, key, origin, method])
            if len(rows) >= _MAX_KEYVAR_ROWS:
                break
        if len(rows) >= _MAX_KEYVAR_ROWS:
            break
    ctx.out_lines(_md_table([ctx.tr('k_domain'), ctx.tr('k_variable'),
                             ctx.tr('k_key'), ctx.tr('k_origin'),
                             ctx.tr('k_method')], rows))
    ctx.out('')
    ctx.out('> %s' % ('本节为节选（上限 %d 行）；完整变量清单见 define.xml。'
                      % _MAX_KEYVAR_ROWS if ctx.lang == 'zh' else
                      'Excerpt only (capped at %d rows); see define.xml for the '
                      'complete inventory.' % _MAX_KEYVAR_ROWS))
    ctx.out('')


def _p21_tool_rows(ctx):
    rows = []
    if ctx.p21:
        meta = ctx.p21.get('meta') or {}
        summ = ctx.p21.get('summary') or {}
        snap = '%s / market=%s' % (os.path.basename(ctx.p21.get('path') or ''),
                                   meta.get('market') or 'all')
        rows.append([ctx.tr('lbl_p21_local'), snap,
                     meta.get('generated_at') or ctx.tbc('tbc_p21_scope'),
                     'fitness=%s' % summ.get('fitness_score', '—')])
    else:
        rows.append([ctx.tr('lbl_p21_local'), ctx.tr('lbl_p21_none'), '—', '—'])
    if ctx.p21_ext:
        rows.append([ctx.tr('lbl_p21_external'),
                     os.path.basename(ctx.p21_ext.get('path') or ''),
                     '—', '%d findings' % len(ctx.p21_ext.get('findings') or [])])
    return rows


def _fill_conformance_inputs(ctx, sec):
    rows = _p21_tool_rows(ctx)
    define_path = ctx.args.define or ''
    rows.append([ctx.tr('k_define'),
                 '%s (sha256:%s)' % (os.path.basename(define_path),
                                     _sha256(define_path)[:12] or '—'),
                 '—', '—'])
    stds = ctx.model.get('standards') or []
    for s in stds:
        rows.append([ctx.tr('k_standard'),
                     '%s %s' % (s.get('name') or '—', s.get('version') or '—'),
                     '—', '—'])
    if not (ctx.p21 or ctx.p21_ext):
        ctx.missing.append(ctx.tr('note_no_p21_input'))
        ctx.out(ctx.tbc('tbc_p21'))
        ctx.out('')
    ctx.out_lines(_md_table([ctx.tr('k_item'), ctx.tr('k_value'),
                             ctx.tr('k_validation_date'), ctx.tr('k_note')], rows))
    ctx.out('')


def _fill_conformance_issues(ctx, sec):
    findings = ctx._findings_all()
    if not findings:
        ctx.out(ctx.tbc('tbc_p21'))
        ctx.out('')
        return
    by_sev = {}
    for f in findings:
        sev = f.get('severity') or 'Unknown'
        by_sev[sev] = by_sev.get(sev, 0) + 1
    order = ['Reject', 'Error', 'Warning', 'Notice', 'Unknown']
    rows = [[s, by_sev[s]] for s in order if s in by_sev]
    ctx.out_lines(_md_table([ctx.tr('k_severity'), ctx.tr('k_count')], rows))
    ctx.out('')
    ew = [f for f in findings if f.get('severity') in ('Reject', 'Error', 'Warning')]
    if not ew:
        ctx.out(ctx.tr('no_findings'))
        ctx.out('')
        ctx.out(ctx.tbc('tbc_p21_scope'))
        ctx.out('')
        return
    rows = []
    for f in ew[:_MAX_FINDING_ROWS]:
        rows.append([f.get('code') or '—', f.get('severity') or '—',
                     f.get('dataset') or '—', f.get('variable') or '—',
                     _clip(f.get('detail') or f.get('message'), 90)])
    ctx.out_lines(_md_table([ctx.tr('k_rule'), ctx.tr('k_severity'),
                             ctx.tr('k_domain'), ctx.tr('k_variable'),
                             ctx.tr('k_detail')], rows))
    ctx.out('')
    if len(ew) > _MAX_FINDING_ROWS:
        ctx.out('> %s' % ctx.tr('note_truncated', n=_MAX_FINDING_ROWS))
        ctx.out('')
    cov = (ctx.p21 or {}).get('coverage') or {}
    if cov.get('unexecuted_rules'):
        ctx.out('> %s' % ('未执行规则（需外部资源或域特定语义，已在本地报告中披露）：%d 条'
                          % cov['unexecuted_rules'] if ctx.lang == 'zh' else
                          'Unexecuted rules (require external resources or '
                          'domain-specific semantics; disclosed in the local '
                          'report): %d' % cov['unexecuted_rules']))
        ctx.out('')


def _fill_supp_datasets(ctx, sec):
    supps = [ig for ig in ctx.igs
             if ctx._domain_of(ig).startswith('SUPP')
             or (ig.get('is_non_standard') or '').lower() == 'yes']
    if not supps:
        ctx.out(ctx.tr('no_supp'))
        ctx.out('')
        return
    rows = []
    for ig in supps:
        dom = ctx._domain_of(ig)
        parent = dom[4:] if len(dom) > 4 else '—'
        rows.append([dom, parent, len(ig.get('itemrefs') or [])])
    ctx.out_lines(_md_table([ctx.tr('k_domain'), 'Parent', ctx.tr('k_nvars')], rows))
    ctx.out('')
    ctx.out(ctx.tbc('tbc_supp_qnam'))
    ctx.out('')


def _fill_relrec_records(ctx, sec):
    relrec = [ig for ig in ctx.igs if ctx._domain_of(ig) == 'RELREC']
    if not relrec:
        ctx.out(ctx.tr('no_relrec'))
        ctx.out('')
        ctx.out(ctx.tbc('tbc_relrec'))
        ctx.out('')
        return
    ig = relrec[0]
    vars_ = [(ctx.itemdefs.get(ir.get('itemoid')) or {}).get('name')
             or ir.get('itemoid') for ir in (ig.get('itemrefs') or [])]
    ctx.out(ctx.tr('lbl_relrec_vars') + ', '.join(vars_))
    ctx.out('')
    ctx.out(ctx.tbc('tbc_relrec'))
    ctx.out('')


def _fill_adam_source(ctx, sec):
    sdtm_define = ctx.args.sdtm_define
    rows = [
        [ctx.tr('k_define'), sdtm_define or ctx.tbc('tbc_section_default')],
        [ctx.tr('k_domain'), ctx.args.datasets or ctx.tbc('tbc_section_default')],
    ]
    ctx.out_lines(_md_table([ctx.tr('k_item'), ctx.tr('k_value')], rows))
    ctx.out('')
    ctx.out('> %s' % ('分析数据集均由上游 SDTM 数据集派生；逐变量追溯链见 ADaM '
                      'define.xml 的 def:Origin/MethodDef。' if ctx.lang == 'zh' else
                      'All analysis datasets are derived from upstream SDTM '
                      'datasets; per-variable traceability is in the ADaM '
                      'define.xml def:Origin/MethodDef.'))
    ctx.out('')


def _fill_analysis_populations(ctx, sec):
    pops = ctx.sap.get('populations') or []
    if not pops:
        ctx.out(ctx.tbc('tbc_populations'))
        ctx.out('')
        return
    for p in pops:
        ctx.out('- %s' % p)
    ctx.out('')


def _fill_adam_creation(ctx, sec):
    methods = ctx.methods
    if not methods:
        ctx.out(ctx.tr('lbl_no_methoddefs'))
        ctx.out('')
    else:
        rows = []
        for oid, m in list(methods.items())[:_MAX_METHOD_ROWS]:
            desc_map = m.get('desc') or {}
            if isinstance(desc_map, dict):
                dtxt = (desc_map.get('en') or desc_map.get('zh')
                        or next(iter(desc_map.values()), ''))
            else:  # 防御：list 形态
                dtxt = next((d for d in desc_map if d), '')
            rows.append([oid, m.get('name') or '—', m.get('type') or '—',
                         _clip(dtxt, 100)])
        ctx.out(ctx.tr('lbl_methoddefs'))
        ctx.out('')
        ctx.out_lines(_md_table(['MethodDef OID', ctx.tr('k_item'),
                                 ctx.tr('k_type'), ctx.tr('k_detail')], rows))
        ctx.out('')
        if len(methods) > _MAX_METHOD_ROWS:
            ctx.out('> %s' % ('派生规则节选（上限 %d 条），完整见 define.xml。'
                              % _MAX_METHOD_ROWS if ctx.lang == 'zh' else
                              'Derivation excerpt (capped at %d); see define.xml '
                              'for all.' % _MAX_METHOD_ROWS))
            ctx.out('')
    ctx.out(ctx.tbc('tbc_adam_creation'))
    ctx.out('')


def _fill_adam_datasets(ctx, sec):
    rows = _inventory_rows(ctx)
    ctx.out_lines(_md_table([ctx.tr('k_domain'), ctx.tr('k_label'),
                             ctx.tr('k_class'), ctx.tr('k_structure'),
                             ctx.tr('k_nvars'), ctx.tr('k_nrows')], rows))
    ctx.out('')
    ctx.out('> %s' % ctx.tr('datasets_note'))
    ctx.out('')
    ctx.out(ctx.tbc('tbc_adam_domain_sem'))
    ctx.out('')


FILLERS = {
    'purpose': _fill_purpose,
    'acronyms': _fill_acronyms,
    'standards': _fill_standards,
    'protocol_id': _fill_protocol_id,
    'protocol_design': _fill_protocol_design,
    'protocol_design_adam': _fill_protocol_design_adam,
    'trial_design': _fill_trial_design,
    'subject_overview': _fill_subject_overview,
    'dataset_inventory': _fill_dataset_inventory,
    'key_variables': _fill_key_variables,
    'conformance_inputs': _fill_conformance_inputs,
    'conformance_issues': _fill_conformance_issues,
    'supp_datasets': _fill_supp_datasets,
    'relrec_records': _fill_relrec_records,
    'adam_source': _fill_adam_source,
    'analysis_populations': _fill_analysis_populations,
    'adam_creation': _fill_adam_creation,
    'adam_datasets': _fill_adam_datasets,
}


# --------------------------------------------------------------------------- #
# 一致性检查（审核清单第 3 段）
# --------------------------------------------------------------------------- #

def _consistency_checks(ctx):
    items = []
    zh = ctx.lang == 'zh'
    stds = [s.get('name') or '' for s in (ctx.model.get('standards') or [])]
    is_adam_define = any('ADAM' in s.upper() for s in stds)
    is_sdtm_define = any('SDTM' in s.upper() for s in stds)
    if ctx.doc_type == 'sdrg' and is_adam_define and not is_sdtm_define:
        items.append(('define 标准与文档类型',
                      '输入 define.xml 声明 ADaM 标准（%s），与 --doc-type sdrg 不一致；'
                      'SDRG 应消费 SDTM define.xml。' % ', '.join(stds) if zh else
                      'Input define.xml declares ADaM standards (%s), inconsistent '
                      'with --doc-type sdrg; an SDRG consumes the SDTM define.xml.'
                      % ', '.join(stds)))
    if ctx.doc_type == 'adrg' and is_sdtm_define and not is_adam_define:
        items.append(('define 标准与文档类型',
                      '输入 define.xml 声明 SDTM 标准（%s），与 --doc-type adrg 不一致；'
                      'ADRG 应消费 ADaM define.xml（可用 --sdtm-define 指向 SDTM 定义）。'
                      % ', '.join(stds) if zh else
                      'Input define.xml declares SDTM standards (%s), inconsistent '
                      'with --doc-type adrg; an ADRG consumes the ADaM define.xml '
                      '(use --sdtm-define for the SDTM definition).' % ', '.join(stds)))
    if ctx.args.studyid and ctx.studyid and ctx.args.studyid != ctx.studyid:
        items.append(('STUDYID 口径',
                      '--studyid=%s 与 define.xml/数据集研究标识 %s 不一致。'
                      % (ctx.args.studyid, ctx.studyid) if zh else
                      '--studyid=%s differs from the define.xml/dataset identifier %s.'
                      % (ctx.args.studyid, ctx.studyid)))
    if ctx.datasets:
        missing = []
        for ig in ctx.igs:
            dom = ctx._domain_of(ig)
            if not dom or (ig.get('has_no_data') or '').lower() == 'yes':
                continue
            if dom not in ctx.datasets:
                missing.append(dom)
        if missing:
            shown = ', '.join(sorted(missing)[:10])
            more = ('等 %d 个域' % len(missing)) if len(missing) > 10 else ''
            items.append(('define 与数据集一致性',
                          'define.xml 定义但数据集目录缺失的域：%s%s（HasNoData 未标注）；'
                          '须核实是未提交数据还是元数据多余。' % (shown, more) if zh else
                          'Domains defined in define.xml but absent from the datasets '
                          'directory (HasNoData not set): %s%s; verify whether data '
                          'is missing or metadata is stale.' % (shown, more)))
    return items


# --------------------------------------------------------------------------- #
# 文档装配
# --------------------------------------------------------------------------- #

def build_doc_header(ctx):
    define_path = ctx.args.define or ''
    ctx.out('# %s %s' % (ctx.studyid or 'STUDY', ctx.doc_label))
    ctx.out('')
    ctx.out('> %s' % ctx.tr('draft_banner'))
    ctx.out('')
    rows = [
        [ctx.tr('k_doc_type'), ctx.doc_label],
        [ctx.tr('k_doc_status'), ctx.tr('v_draft')],
        [ctx.tr('k_generated'), ctx.generated_at],
        [ctx.tr('k_engine'), _ENGINE_VERSION],
        [ctx.tr('k_define'), '%s (sha256:%s)'
         % (define_path, _sha256(define_path)[:12] or '—')],
    ]
    ctx.out_lines(_md_table([ctx.tr('k_item'), ctx.tr('k_value')], rows))
    ctx.out('')


def build_document(ctx, sections):
    for sec in sections:
        title = sec['title_zh'] if (ctx.lang == 'zh' and sec['title_zh']) \
            else sec['title']
        ctx.out('#' * sec['level'] + ' ' + title)
        ctx.out('')
        ctx.section = sec['title']
        filler = FILLERS.get(sec['fill']) if sec['fill'] else None
        if filler is not None:
            filler(ctx, sec)
        elif not sec['container']:
            ctx.out(ctx.tbc('tbc_section_default'))
            ctx.out('')


def build_checklist(ctx):
    L = []
    L.append('# %s' % ctx.tr('checklist_title', studyid=ctx.studyid or 'STUDY',
                             doc=ctx.doc_label.split('（')[0].split(' (')[0]))
    L.append('')
    L.append('> %s' % ctx.tr('draft_banner'))
    L.append('')
    L.append(ctx.tr('checklist_intro'))
    L.append('')

    # 1. [TBC] 项
    L.append('## %s' % ctx.tr('chk_tbc', n=len(ctx.tbc_items)))
    L.append('')
    if ctx.tbc_items:
        rows = [[it['section'], it['reason']] for it in ctx.tbc_items]
        L.extend(_md_table([ctx.tr('k_section'), ctx.tr('k_reason')], rows))
    else:
        L.append(ctx.tr('chk_none'))
    L.append('')

    # 2. P21 Error/Warning 需人工判断项
    ew = [f for f in ctx._findings_all()
          if f.get('severity') in ('Reject', 'Error', 'Warning')]
    L.append('## %s' % ctx.tr('chk_p21', n=len(ew)))
    L.append('')
    if ew:
        rows = []
        for f in ew[:_MAX_CHECKLIST_FINDINGS]:
            rows.append([f.get('code') or '—', f.get('severity') or '—',
                         f.get('dataset') or '—', f.get('variable') or '—',
                         _clip(f.get('detail') or f.get('message'), 80)])
        L.extend(_md_table([ctx.tr('k_rule'), ctx.tr('k_severity'),
                            ctx.tr('k_domain'), ctx.tr('k_variable'),
                            ctx.tr('k_detail')], rows))
        L.append('')
        if len(ew) > _MAX_CHECKLIST_FINDINGS:
            L.append('> %s' % ctx.tr('note_truncated',
                                     n=_MAX_CHECKLIST_FINDINGS))
            L.append('')
    else:
        L.append(ctx.tr('chk_none') if ctx._findings_all()
                 else ctx.tr('note_no_p21_input'))
    L.append('')

    # 3. 一致性待核项
    cons = _consistency_checks(ctx)
    L.append('## %s' % ctx.tr('chk_consistency', n=len(cons)))
    L.append('')
    if cons:
        L.extend(_md_table([ctx.tr('k_check'), ctx.tr('k_note')],
                           [[c, n] for c, n in cons]))
    else:
        L.append(ctx.tr('chk_none'))
    L.append('')

    # 4. 缺失输入与缺失章节
    L.append('## %s' % ctx.tr('chk_missing'))
    L.append('')
    miss = list(ctx.missing)
    if not ctx.args.datasets:
        miss.append(ctx.tr('note_no_datasets'))
    if not ctx.args.protocol:
        miss.append(ctx.tr('note_no_protocol'))
    if ctx.doc_type == 'adrg' and not ctx.args.sap:
        miss.append(ctx.tr('note_no_sap'))
    tbc_sections = sorted({it['section'] for it in ctx.tbc_items})
    if tbc_sections:
        miss.append(('含 [TBC] 的章节（%d 个）：%s'
                     % (len(tbc_sections), '、'.join(tbc_sections))) if ctx.lang == 'zh'
                    else ('Sections containing [TBC] (%d): %s'
                          % (len(tbc_sections), ', '.join(tbc_sections))))
    if miss:
        for m in miss:
            L.append('- %s' % m)
    else:
        L.append(ctx.tr('chk_none'))
    L.append('')
    return '\n'.join(L)


def build_manifest(ctx_list, args, outputs):
    inputs = {}
    for key in ('define', 'datasets', 'p21_report', 'p21_xlsx', 'protocol',
                'sap', 'sdtm_define'):
        p = getattr(args, key, None)
        if p and os.path.isfile(p):
            inputs[key] = {'path': p, 'sha256': _sha256(p),
                           'bytes': os.path.getsize(p)}
    return {
        'meta': {
            'engine': _ENGINE_VERSION,
            'skill_version': '2.2.1',
            'doc_type': args.doc_type,
            'generated_at': ctx_list[0].generated_at if ctx_list else '',
        },
        'inputs': inputs,
        'outputs': outputs,
        'counts': {
            'sections': sum(len(c.guide_sections) for c in ctx_list),
            'tbc': sum(len(c.tbc_items) for c in ctx_list),
            'p21_findings': sum(len(c._findings_all()) for c in ctx_list),
        },
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _parse_args(argv):
    p = argparse.ArgumentParser(
        prog='reviewers_guide.py',
        description='SDRG/ADRG 草稿生成引擎（ct-sdtm U9 · PhUSE 模板 · [TBC] 硬纪律）')
    p.add_argument('--doc-type', required=True, choices=['sdrg', 'adrg'],
                   help='文档类型：sdrg（SDTM 数据审阅说明）/ adrg（分析数据审阅说明）')
    p.add_argument('--define', required=True,
                   help='define.xml（SDRG→SDTM 定义；ADRG→ADaM 定义）')
    p.add_argument('--datasets', default=None,
                   help='SDTM/ADaM 数据集目录（CSV，可选；用于记录数/受试者数/访视）')
    p.add_argument('--p21-report', default=None,
                   help='本地 U7 p21_check.py 的 JSON 报告（可选，Conformance 主输入）')
    p.add_argument('--p21-xlsx', default=None,
                   help='真实 Pinnacle 21 导出报告 xlsx/csv（可选，交叉验证）')
    p.add_argument('--protocol', default=None, help='Protocol 文档（.md/.txt/.docx/.pdf）')
    p.add_argument('--sap', default=None, help='SAP 文档（.md/.txt/.docx/.pdf）')
    p.add_argument('--sdtm-define', default=None,
                   help='ADRG 场景的上游 SDTM define.xml（1.4 节源数据声明）')
    p.add_argument('--studyid', default=None, help='研究编号（缺省从 define.xml/TS 推断）')
    p.add_argument('--sponsor', default=None)
    p.add_argument('--protocol-number', default=None)
    p.add_argument('--protocol-title', default=None)
    p.add_argument('--compound', default=None)
    p.add_argument('--lang', default='both', choices=['zh', 'en', 'both'],
                   help='输出语言（默认 both：中英双份）')
    p.add_argument('--out', required=True, help='输出目录')
    return p.parse_args(argv)


def main(argv=None):
    args = _parse_args(argv)
    generated_at = datetime.datetime.now().isoformat(timespec='seconds')

    # ---- 前置拒绝门：define.xml 必须已定型 -------------------------------- #
    if not os.path.isfile(args.define):
        sys.stderr.write('[reviewers_guide] define.xml 不存在：%s\n' % args.define)
        return 2
    model, perr = parse_define(args.define)
    if perr or not model:
        sys.stderr.write('[reviewers_guide] define.xml 解析失败：%s\n'
                         '（define.xml 未定型或损坏，须先修复后再生成审阅指南）\n'
                         % (perr or 'unknown'))
        return 2
    if not model.get('igs') or not model.get('itemdefs'):
        sys.stderr.write(
            '[reviewers_guide] define.xml 未定型：缺少 ItemGroupDef/ItemDef。\n'
            '审阅指南消费已定型的 define.xml；请先在 U5 生成完整定义后重试。\n')
        return 2

    # ---- 输入加载（全部本地，B 档零联网） --------------------------------- #
    datasets, ds_notes = load_datasets_stats(args.datasets)
    p21, p21_note = (None, None)
    if args.p21_report:
        p21, p21_note = load_p21_report(args.p21_report)
        if p21 is None:
            sys.stderr.write('[reviewers_guide] %s\n' % p21_note)
    p21_ext, p21x_note = (None, None)
    if args.p21_xlsx:
        p21_ext, p21x_note = load_p21_external(args.p21_xlsx)
        if p21_ext is None:
            sys.stderr.write('[reviewers_guide] %s\n' % p21x_note)
    protocol_text, proto_note = (None, None)
    if args.protocol:
        protocol_text, proto_note = extract_text(args.protocol)
        if protocol_text is None:
            sys.stderr.write('[reviewers_guide] %s\n' % proto_note)
    sap_text, sap_note = (None, None)
    if args.sap:
        sap_text, sap_note = extract_text(args.sap)
        if sap_text is None:
            sys.stderr.write('[reviewers_guide] %s\n' % sap_note)

    protocol = mine_protocol(protocol_text)
    sap = mine_sap(sap_text)

    tpl_path = TEMPLATE_FILES[args.doc_type]
    if not os.path.isfile(tpl_path):
        sys.stderr.write('[reviewers_guide] 模板缺失：%s\n' % tpl_path)
        return 2
    sections = load_template(tpl_path)
    if not sections:
        sys.stderr.write('[reviewers_guide] 模板无章节：%s\n' % tpl_path)
        return 2

    langs = ['zh', 'en'] if args.lang == 'both' else [args.lang]
    doc_tag = args.doc_type.upper()
    outputs = []
    ctx_list = []
    if not os.path.isdir(args.out):
        os.makedirs(args.out, exist_ok=True)

    for lang in langs:
        ctx = _Ctx(lang, args.doc_type, model, datasets, p21, p21_ext,
                   protocol, sap, args, generated_at)
        ctx.guide_sections = sections
        build_doc_header(ctx)
        build_document(ctx, sections)
        guide_md = '\n'.join(ctx.guide).rstrip() + '\n'
        checklist_md = build_checklist(ctx)

        stem = '%s_%s' % (doc_tag, lang)
        guide_md_path = os.path.join(args.out, stem + '.md')
        guide_rtf_path = os.path.join(args.out, stem + '.rtf')
        chk_md_path = os.path.join(args.out, stem + '_review_checklist.md')
        chk_rtf_path = os.path.join(args.out, stem + '_review_checklist.rtf')
        hdr = '%s %s - DRAFT FOR STATISTICAL PROGRAMMER REVIEW' % (
            ctx.studyid or 'STUDY', doc_tag)
        with open(guide_md_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(guide_md)
        with open(chk_md_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(checklist_md)
        rtf_writer.write_rtf(guide_md, guide_rtf_path, header=hdr)
        rtf_writer.write_rtf(checklist_md, chk_rtf_path, header=hdr)
        outputs.extend([os.path.basename(p) for p in
                        (guide_md_path, guide_rtf_path, chk_md_path, chk_rtf_path)])
        ctx_list.append(ctx)
        sys.stdout.write(
            '[reviewers_guide] %s lang=%s sections=%d tbc=%d p21_findings=%d\n'
            % (doc_tag, lang, len(sections), len(ctx.tbc_items),
               len(ctx._findings_all())))

    manifest = build_manifest(ctx_list, args, outputs)
    manifest_path = os.path.join(args.out, '%s_manifest.json' % doc_tag)
    with open(manifest_path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    outputs.append(os.path.basename(manifest_path))

    sys.stdout.write('[reviewers_guide] outputs -> %s\n' % args.out)
    for note in (ds_notes + [n for n in (p21_note, p21x_note, proto_note, sap_note)
                             if n]):
        sys.stdout.write('[reviewers_guide] note: %s\n' % note)
    return 0


if __name__ == '__main__':
    sys.exit(main())
