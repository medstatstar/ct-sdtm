#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""spec_excel.py -- 映射规格 Excel 往返 + 规格一致性检查（v1.4.2 D2/E1）

D2 双向往返（P21 spec workbook 模式）：
  export：references/mapping_spec.json → .xlsx（每域一 sheet，供人工审核/分发）
  import：.xlsx → mapping_spec.json（对接企业既有 EDC 规格流程）

E1 规格一致性检查（spec ↔ 域参考）：
  SPEC.DOMAIN    spec 中的域不在域参考内
  SPEC.VAR       spec 中的变量不在该域参考变量表内
  SPEC.ALIAS     变量的候选别名列表为空
  SPEC.CUSTOM    变量在域参考中标记为 custom（非 SDTMIG v3.4 标准变量）
  SPEC.MISSING   域参考中的 Req 变量未被 spec 覆盖（映射将缺必填来源）

Excel 结构（每域一 sheet）：
  列：SDTM_VAR | SDTM_LABEL | CORE | ROLE | ALIASES
  ALIASES 以分号分隔（如 "aeterm;term;event"）；首行表头固定。
  另有 `_meta` sheet 记录规范名/版本/描述。

用法：
  python scripts/spec_excel.py --export --out spec.xlsx
  python scripts/spec_excel.py --export --spec my_spec.json --out spec.xlsx
  python scripts/spec_excel.py --import spec.xlsx --out my_spec.json
  python scripts/spec_excel.py --lint                # 规格一致性检查
  python scripts/spec_excel.py --lint --spec my_spec.json
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
from _refs import ref_path
DOMAINS_DIR = ref_path('domains')  # 镜像单源化：coze 侧域参考唯一副本在 adapters/coze/references
DEFAULT_SPEC = os.path.join(SKILL_DIR, 'references', 'mapping_spec.json')

HEADERS = ['SDTM_VAR', 'SDTM_LABEL', 'CORE', 'ROLE', 'ALIASES']

# 源字段伪变量：映射器用它派生 SDTM 变量（如 SUBJID → USUBJID），
# 本身不是 SDTM 输出变量，故 SPEC.VAR 检查对它们豁免。
SOURCE_PSEUDO_VARS = {'SUBJID'}


def _load_domain_ref(dom):
    p = os.path.join(DOMAINS_DIR, dom.lower() + '.json')
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def _load_spec(spec_path=None):
    p = spec_path or DEFAULT_SPEC
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def _spec_rows(spec, domains):
    """把 spec 展平成 (header, rows) —— xlsx 与 CSV 降级两条路共用同一数据源。"""
    rows = []
    meta = spec.get('metadata', {})
    doms = domains or [d for d in spec if d != 'metadata']
    for dom in doms:
        block = spec.get(dom)
        if not isinstance(block, dict):
            continue
        ref = _load_domain_ref(dom) or {}
        ref_vars = {v['name']: v for v in ref.get('variables', [])}
        for var, aliases in block.items():
            rv = ref_vars.get(var, {})
            rows.append([dom, var,
                         rv.get('labelZh') or rv.get('label') or '',
                         rv.get('core', ''), rv.get('role', ''),
                         ';'.join(str(a) for a in (aliases or []))])
    return rows


def _export_csv(spec, out_csv, domains):
    """CSV 降级导出（openpyxl 不可用时）。列比 xlsx 多一个 DOMAIN 以承载多域。

    与 report_formatter 的降级策略同源：缺可选依赖时降级交付，不 500。
    """
    import csv as _csv
    header = ['DOMAIN'] + HEADERS
    with open(out_csv, 'w', encoding='utf-8-sig', newline='') as f:
        w = _csv.writer(f)
        w.writerow(header)
        w.writerows(_spec_rows(spec, domains))
    return out_csv


# ─── D2 导出 ─────────────────────────────────────────────────────────────────
def export_spec(spec_path=None, out_xlsx=None, domains=None, allow_csv=True):
    """mapping_spec.json → Excel（每域一 sheet）。返回输出路径。

    v2.6.2（2026-10-23 工作台审计 P1 修复）：openpyxl 不可用时不再抛
    RuntimeError → 500，而是降级为 CSV（多一个 DOMAIN 列承载多域），
    返回路径的扩展名为 .csv，由调用方决定下载文件名。
    `allow_csv=False` 时保持原有"缺依赖即报错"语义（CLI 严格模式）。
    """
    spec = _load_spec(spec_path)
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
    except ImportError:
        if not allow_csv:
            raise RuntimeError('导出 Excel 需要 openpyxl（pip install openpyxl）')
        out = out_xlsx or os.path.join(os.getcwd(), 'mapping_spec.xlsx')
        root, _ = os.path.splitext(out)
        return _export_csv(spec, root + '.csv', domains)
    meta = spec.get('metadata', {})
    wb = Workbook()
    ws0 = wb.active
    ws0.title = '_meta'
    for i, (k, v) in enumerate((('name', meta.get('description', '')),
                                ('version', meta.get('version', '')),
                                ('usage', meta.get('usage', '')),
                                ('domains', ', '.join(d for d in spec if d != 'metadata'))), 1):
        ws0.cell(row=i, column=1, value=k).font = Font(bold=True)
        ws0.cell(row=i, column=2, value=v)
    ws0.column_dimensions['A'].width = 12
    ws0.column_dimensions['B'].width = 70

    hdr_fill = PatternFill(start_color='365F91', end_color='365F91', fill_type='solid')
    hdr_font = Font(color='FFFFFF', bold=True)
    doms = domains or [d for d in spec if d != 'metadata']
    for dom in doms:
        block = spec.get(dom)
        if not isinstance(block, dict):
            continue
        ws = wb.create_sheet(dom[:28])
        for c, h in enumerate(HEADERS, 1):
            cell = ws.cell(row=1, column=c, value=h)
            cell.fill = hdr_fill
            cell.font = hdr_font
        ref = _load_domain_ref(dom) or {}
        ref_vars = {v['name']: v for v in ref.get('variables', [])}
        for r, (var, aliases) in enumerate(block.items(), 2):
            rv = ref_vars.get(var, {})
            ws.cell(row=r, column=1, value=var)
            ws.cell(row=r, column=2, value=rv.get('labelZh') or rv.get('label') or '')
            ws.cell(row=r, column=3, value=rv.get('core', ''))
            ws.cell(row=r, column=4, value=rv.get('role', ''))
            ws.cell(row=r, column=5,
                    value=';'.join(str(a) for a in (aliases or [])))
        for col, w in zip('ABCDE', (14, 32, 8, 20, 46)):
            ws.column_dimensions[col].width = w
    out = out_xlsx or os.path.join(os.getcwd(), 'mapping_spec.xlsx')
    wb.save(out)
    return out


# ─── D2 导入 ─────────────────────────────────────────────────────────────────
def _import_csv(csv_path):
    """CSV 规格导入（本工作台降级导出的往返通道，或企业 EDC 导出的 CSV）。"""
    import csv as _csv
    with open(csv_path, encoding='utf-8-sig', newline='') as f:
        rows = [r for r in _csv.reader(f) if any((c or '').strip() for c in r)]
    if not rows:
        return {}
    header = [str(c or '').strip().upper() for c in rows[0]]
    if 'SDTM_VAR' not in header:
        return {}
    vi = header.index('SDTM_VAR')
    ai = header.index('ALIASES') if 'ALIASES' in header else None
    di = header.index('DOMAIN') if 'DOMAIN' in header else None
    spec = {}
    for r in rows[1:]:
        var = str(r[vi] or '').strip().upper()
        if not var:
            continue
        aliases = []
        if ai is not None and ai < len(r) and r[ai]:
            aliases = [a.strip() for a in str(r[ai]).split(';') if a.strip()]
        if di is not None and di < len(r) and str(r[di] or '').strip():
            dom = str(r[di]).strip().upper()
        else:
            dom = 'UNKNOWN'
        spec.setdefault(dom, {})[var] = aliases
    return spec


def import_spec(xlsx_path, out_json=None, base_spec=None):
    """Excel / CSV → mapping_spec.json。返回 spec dict（同时写入 out_json）。

    v2.6.2（2026-10-23 工作台审计 P1 修复）：新增 CSV 通道——
      ① 文件是 ZIP（真 .xlsx）→ 走 openpyxl；
      ② 否则按 CSV 解析（含本工作台降级导出的 mapping_spec.csv 往返）。
    openpyxl 缺失且文件不是 CSV 时，报错信息明确指向"请改用 CSV 规格"。
    """
    spec = {'metadata': {'description': '由 spec_excel 导入',
                         'version': '1.0',
                         'usage': '通过 --spec 参数传入 sdtm_build.py，覆盖默认映射'}}
    if base_spec and os.path.isfile(base_spec):
        try:
            with open(base_spec, encoding='utf-8') as f:
                spec['metadata'] = json.load(f).get('metadata', spec['metadata'])
        except Exception:
            pass

    is_zip = False
    try:
        with open(xlsx_path, 'rb') as f:
            is_zip = f.read(2) == b'PK'
    except Exception:
        pass

    if not is_zip:
        csv_spec = _import_csv(xlsx_path)
        if not csv_spec:
            raise RuntimeError('无法解析该文件：既不是 Excel（xlsx），也不是带 SDTM_VAR 表头的 CSV 规格')
        spec.update(csv_spec)
        if out_json:
            with open(out_json, 'w', encoding='utf-8') as f:
                json.dump(spec, f, ensure_ascii=False, indent=2)
        return spec

    try:
        from openpyxl import load_workbook
    except ImportError:
        raise RuntimeError(
            '导入 Excel 需要 openpyxl（pip install openpyxl）；'
            '或在 openpyxl 不可用的环境下改用 CSV 规格（本工作台「导出」在缺依赖时会产出 mapping_spec.csv）')
    wb = load_workbook(xlsx_path, data_only=True)
    for name in wb.sheetnames:
        if name.startswith('_'):
            continue
        ws = wb[name]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        header = [str(c or '').strip().upper() for c in rows[0]]
        try:
            vi = header.index('SDTM_VAR')
        except ValueError:
            continue
        ai = header.index('ALIASES') if 'ALIASES' in header else None
        block = {}
        for r in rows[1:]:
            var = str(r[vi] or '').strip().upper()
            if not var:
                continue
            aliases = []
            if ai is not None and r[ai]:
                aliases = [a.strip() for a in str(r[ai]).split(';') if a.strip()]
            block[var] = aliases
        if block:
            spec[name.strip().upper()] = block
    if out_json:
        with open(out_json, 'w', encoding='utf-8') as f:
            json.dump(spec, f, ensure_ascii=False, indent=2)
    return spec


# ─── E1 规格一致性检查 ────────────────────────────────────────────────────────
def lint_spec(spec_path=None):
    """spec ↔ 域参考一致性检查，返回 issue 列表（dict）。"""
    spec = _load_spec(spec_path)
    issues = []
    for dom in [d for d in spec if d != 'metadata']:
        ref = _load_domain_ref(dom)
        if ref is None:
            issues.append({'rule_id': 'SPEC.DOMAIN', 'severity': 'Error',
                           'domain': dom, 'variable': '',
                           'message': 'spec 中的域 %s 不在域参考内' % dom,
                           'message_en': 'domain %s in spec is not in the domain reference' % dom})
            continue
        ref_vars = {v['name']: v for v in ref.get('variables', [])}
        block = spec.get(dom) or {}
        for var, aliases in block.items():
            if var not in ref_vars:
                if var in SOURCE_PSEUDO_VARS:
                    continue   # 源字段伪变量（如 SUBJID → USUBJID）豁免
                issues.append({'rule_id': 'SPEC.VAR', 'severity': 'Error',
                               'domain': dom, 'variable': var,
                               'message': '%s.%s 不在域参考变量表内（SDTMIG v3.4）' % (dom, var),
                               'message_en': '%s.%s is not in the domain reference variable list (SDTMIG v3.4)' % (dom, var)})
                continue
            if not aliases:
                issues.append({'rule_id': 'SPEC.ALIAS', 'severity': 'Warning',
                               'domain': dom, 'variable': var,
                               'message': '%s.%s 未提供任何候选 raw 别名' % (dom, var),
                               'message_en': '%s.%s has no candidate raw alias' % (dom, var)})
            if ref_vars[var].get('custom'):
                issues.append({'rule_id': 'SPEC.CUSTOM', 'severity': 'Notice',
                               'domain': dom, 'variable': var,
                               'message': '%s.%s 为非 SDTMIG v3.4 标准变量（custom），映射产出需 SUPPQUAL 承载' % (dom, var),
                               'message_en': '%s.%s is a non-SDTMIG v3.4 standard variable (custom); output should be carried in SUPPQUAL' % (dom, var)})
        # 未覆盖的 Req 变量（排除引擎生成变量：STUDYID/DOMAIN/USUBJID/--SEQ
        # 由映射引擎直接生成，本就不需要 raw 来源，故不属 spec 覆盖缺口）
        engine_vars = {'STUDYID', 'DOMAIN', 'USUBJID'}
        for v in ref.get('variables', []):
            nm = v['name']
            if v.get('core') != 'Req' or v.get('custom') or nm in block:
                continue
            if nm in engine_vars or nm.endswith('SEQ'):
                continue
            issues.append({'rule_id': 'SPEC.MISSING', 'severity': 'Warning',
                           'domain': dom, 'variable': nm,
                           'message': 'Req 变量 %s.%s 未被 spec 覆盖（映射将缺必填来源）' % (dom, nm),
                           'message_en': 'Required variable %s.%s is not covered by the spec (mapping will lack a required source)' % (dom, nm)})
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description="映射规格 Excel 往返 + 一致性检查（零联网）")
    ap.add_argument('--export', action='store_true', help='导出 spec → Excel')
    ap.add_argument('--import', dest='do_import', action='store_true', help='导入 Excel → spec')
    ap.add_argument('--lint', action='store_true', help='spec ↔ 域参考一致性检查')
    ap.add_argument('--spec', help='源 spec JSON（默认 references/mapping_spec.json）')
    ap.add_argument('--xlsx', help='导入时的 Excel 路径')
    ap.add_argument('--out', help='输出路径（导出 .xlsx / 导入 .json）')
    ap.add_argument('--domains', help='导出限定域（逗号分隔）')
    ap.add_argument('--json', action='store_true', help='lint 结果以 JSON 输出')
    args = ap.parse_args(argv)

    if args.export:
        doms = [d.strip().upper() for d in args.domains.split(',')] if args.domains else None
        p = export_spec(args.spec, args.out, doms)
        print('[spec-excel] 已导出: %s' % p)
        return 0

    if args.do_import:
        if not args.xlsx or not os.path.isfile(args.xlsx):
            print('[spec-excel] 需要 --xlsx 指向存在的 Excel 文件', file=sys.stderr)
            return 2
        spec = import_spec(args.xlsx, args.out, base_spec=args.spec)
        doms = [d for d in spec if d != 'metadata']
        print('[spec-excel] 已导入 %d 个域%s' % (len(doms), (' → ' + args.out) if args.out else ''))
        return 0

    if args.lint:
        issues = lint_spec(args.spec)
        if args.json:
            print(json.dumps(issues, ensure_ascii=False, indent=2))
        else:
            if not issues:
                print('[spec-excel] 规格一致性检查通过（无问题）')
                return 0
            for i in issues:
                print('%s %s %s: %s' % (i['severity'].upper(), i['rule_id'],
                                        ('%s.%s' % (i['domain'], i['variable'])).rstrip('.'),
                                        i['message']))
            print('[spec-excel] 共 %d 项' % len(issues))
        return 1 if any(i['severity'] in ('Error', 'Warning') for i in issues) else 0

    ap.print_help()
    return 0


if __name__ == '__main__':
    sys.exit(main())
