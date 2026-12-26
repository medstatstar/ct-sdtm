#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
report_formatter.py — 多格式诊断报告输出（Phase 4.2）

输入：issue 列表（dict 列表，至少含 rule_id / severity / message；
可选 domain / variable / row_no / usubjid）。
输出：HTML（自包含单文件）/ CSV / XLSX 三种格式。

设计：
- HTML：自包含（无外部依赖），含汇总表 + 明细表 + 按严重级染色；
- CSV：标准 RFC 4180，UTF-8-BOM 供 Excel 直接打开；
- XLSX：若 openpyxl 可用则生成，不可用则降级为 .csv 后缀警告。

用法：
  from report_formatter import format_report
  format_report(issues, '/tmp/report.html')
  format_report(issues, '/tmp/report.csv')
  format_report(issues, '/tmp/report.xlsx')
"""

import csv
import html
import os
import sys
from collections import Counter
from datetime import datetime


def _summary(issues):
    """按严重级 / 规则 / 域汇总。"""
    by_severity = Counter(i.get('severity', 'Unknown') for i in issues)
    by_rule = Counter(i.get('rule_id', '?') for i in issues)
    by_domain = Counter(i.get('domain', '(none)') for i in issues)
    return {
        'total': len(issues),
        'by_severity': dict(by_severity),
        'by_rule': dict(by_rule.most_common(20)),
        'by_domain': dict(by_domain.most_common(20)),
    }


# ─── HTML 报告 ────────────────────────────────────────────────────────────────

_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>SDTM 验证报告 — {studyid}</title>
<style>
:root {{ --bg: #ffffff; --fg: #1a1a1a; --muted: #6b7280; --border: #e5e7eb;
        --reject: #dc2626; --error: #ea580c; --warning: #d97706;
        --notice: #2563eb; --info: #6b7280; --row-alt: #f9fafb; }}
body {{ font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHe-serif;
        margin: 0; padding: 24px; background: var(--bg); color: var(--fg); }}
h1 {{ font-size: 20px; margin: 0 0 4px; }}
h2 {{ font-size: 15px; margin: 24px 0 8px; border-bottom: 1px solid var(--border);
       padding-bottom: 4px; }}
.meta {{ color: var(--muted); font-size: 12px; margin-bottom: 16px; }}
.cards {{ display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }}
.card {{ padding: 12px 16px; border: 1px solid var(--border); border-radius: 6px;
         min-width: 100px; text-align: center; }}
.card .n {{ font-size: 24px; font-weight: 600; }}
.card .l {{ font-size: 11px; color: var(--muted); }}
.sev-Reject {{ color: var(--reject); }} .sev-Error {{ color: var(--error); }}
.sev-Warning {{ color: var(--warning); }} .sev-Notice {{ color: var(--notice); }}
.sev-Info {{ color: var(--info); }}
table {{ border-collapse: collapse; width: 100%; font-size: 12px; }}
th, td {{ padding: 6px 8px; border-bottom: 1px solid var(--border); text-align: left;
          vertical-align: top; }}
th {{ background: var(--row-alt); font-weight: 600; position: sticky; top: 0; }}
tr:nth-child(even) {{ background: var(--row-alt); }}
.tag {{ display: inline-block; padding: 1px 6px; border-radius: 3px; font-size: 10px;
        font-weight: 600; color: white; }}
.tag-Reject {{ background: var(--reject); }} .tag-Error {{ background: var(--error); }}
.tag-Warning {{ background: var(--warning); }} .tag-Notice {{ background: var(--notice); }}
.tag-Info {{ background: var(--info); }}
.bar {{ height: 6px; border-radius: 3px; background: var(--border); display: flex; }}
.bar span {{ height: 100%; }}
</style>
</head>
<body>
<h1>SDTM 验证报告</h1>
<div class="meta">研究：<b>{studyid}</b> · 生成时间：{timestamp} · 规则引擎：ct-sdtm v4.x</div>

<div class="cards">
  <div class="card"><div class="n">{total}</div><div class="l">总问题数</div></div>
  <div class="card"><div class="n sev-Reject">{c_reject}</div><div class="l">Reject</div></div>
  <div class="card"><div class="n sev-Error">{c_error}</div><div class="l">Error</div></div>
  <div class="card"><div class="n sev-Warning">{c_warning}</div><div class="l">Warning</div></div>
  <div class="card"><div class="n sev-Notice">{c_notice}</div><div class="l">Notice</div></div>
</div>

<h2>明细（{rows_count} 条）</h2>
<table>
<thead><tr><th>#</th><th>Severity</th><th>Rule ID</th><th>Domain</th><th>Variable</th><th>Row</th><th>Message</th></tr></thead>
<tbody>
{rows_html}
</tbody>
</table>

<h2>按规则汇总（Top 20）</h2>
<table>
<thead><tr><th>Rule ID</th><th>Count</th><th>Severity</th></tr></thead>
<tbody>
{rule_summary_html}
</tbody>
</table>
</body>
</html>
"""


def _render_html(issues, studyid=''):
    """渲染 HTML 报告。"""
    summary = _summary(issues)
    sev_counts = summary['by_severity']
    rows_html = ''
    for i, issue in enumerate(issues, 1):
        sev = html.escape(issue.get('severity', 'Unknown'))
        rule_id = html.escape(issue.get('rule_id', '?'))
        domain = html.escape(issue.get('domain', ''))
        var = html.escape(issue.get('variable', ''))
        row_no = html.escape(str(issue.get('row_no', '')))
        msg = html.escape(issue.get('message', ''))
        rows_html += (
            f'<tr><td>{i}</td>'
            f'<td><span class="tag tag-{sev}">{sev}</span></td>'
            f'<td style="font-family:monospace;font-size:11px">{rule_id}</td>'
            f'<td>{domain}</td><td>{var}</td><td>{row_no}</td>'
            f'<td>{msg}</td></tr>\n'
        )
    if not rows_html:
        rows_html = '<tr><td colspan="7" style="text-align:center;color:#999">无问题</td></tr>'

    rule_summary_html = ''
    for rule_id, cnt in summary['by_rule'].items():
        # 取该 rule_id 第一条的 severity
        sev = next((i['severity'] for i in issues if i.get('rule_id') == rule_id), 'Unknown')
        rid = html.escape(rule_id)
        rule_summary_html += (
            f'<tr><td style="font-family:monospace;font-size:11px">{rid}</td>'
            f'<td>{cnt}</td><td><span class="tag tag-{html.escape(sev)}">{html.escape(sev)}</span></td></tr>\n'
        )

    return _HTML_TEMPLATE.format(
        studyid=html.escape(studyid),
        timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        total=summary['total'],
        c_reject=sev_counts.get('Reject', 0),
        c_error=sev_counts.get('Error', 0),
        c_warning=sev_counts.get('Warning', 0),
        c_notice=sev_counts.get('Notice', 0),
        c_info=sev_counts.get('Info', 0),
        rows_count=len(issues),
        rows_html=rows_html,
        rule_summary_html=rule_summary_html,
    )


# ─── CSV 报告 ─────────────────────────────────────────────────────────────────

def _render_csv(issues, out_path):
    """写 CSV（UTF-8 with BOM 供 Excel 友好打开）。"""
    fieldnames = ['severity', 'rule_id', 'domain', 'variable', 'row_no', 'message']
    with open(out_path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fieldnames,
                           extrasaction='ignore')
        w.writeheader()
        for issue in issues:
            row = {k: issue.get(k, '') for k in fieldnames}
            w.writerow(row)


# ─── XLSX 报告（降级：openpyxl 不可用时退 CSV）──────────────────────────────

def _render_xlsx(issues, out_path):
    """写多 sheet XLSX（v1.4.2 C3，P21 Excel 报告模式）。

    sheet 结构：
      ① 汇总      — 严重级计数 + 按域分布
      ② 全部问题  — 明细表（严重级染色）
      ③ 按域分表  — 每域一张 sheet（P21 每域 tab 同构）
      ④ 规则统计  — 规则命中次数排行（P21 RuleMetrics 同构）
    openpyxl 不可用时降级为 CSV。
    """
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        csv_path = out_path.replace('.xlsx', '.csv')
        _render_csv(issues, csv_path)
        print(f"WARN: openpyxl 不可用，已降级输出 CSV: {csv_path}")
        return csv_path

    header_fill = PatternFill(start_color='365F91', end_color='365F91', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    sev_color = {
        'Reject': 'FFC7CE', 'Error': 'FFC7CE', 'Warning': 'FFEB9C',
        'Notice': 'BDD7EE', 'Info': 'F2F2F2',
    }
    headers = ['Severity', 'Rule ID', 'Domain', 'Variable', 'Row', 'Message']

    def _fill_table(ws, rows_issues):
        for col, h in enumerate(headers, 1):
            c = ws.cell(row=1, column=col, value=h)
            c.fill = header_fill
            c.font = header_font
        for i, issue in enumerate(rows_issues, 2):
            for col, key in enumerate(['severity', 'rule_id', 'domain', 'variable',
                                       'row_no', 'message'], 1):
                c = ws.cell(row=i, column=col, value=str(issue.get(key, '')))
                if col == 1:
                    fc = sev_color.get(issue.get('severity', ''), 'FFFFFF')
                    c.fill = PatternFill(start_color=fc, end_color=fc, fill_type='solid')
        for col in range(1, len(headers) + 1):
            max_len = max([len(str(ws.cell(row=r, column=col).value or ''))
                           for r in range(1, len(rows_issues) + 2)] or [10])
            ws.column_dimensions[chr(64 + col)].width = min(max_len + 2, 80)

    wb = Workbook()

    # ① 汇总
    ws0 = wb.active
    ws0.title = 'Summary'
    sev_counts = {}
    dom_counts = {}
    for it in issues:
        sev_counts[it.get('severity', '')] = sev_counts.get(it.get('severity', ''), 0) + 1
        dom_counts[it.get('domain', '')] = dom_counts.get(it.get('domain', ''), 0) + 1
    r = 1
    for label, val in (('Total issues', len(issues)),
                       ('Reject', sev_counts.get('Reject', 0)),
                       ('Error', sev_counts.get('Error', 0)),
                       ('Warning', sev_counts.get('Warning', 0)),
                       ('Notice', sev_counts.get('Notice', 0)),
                       ('Info', sev_counts.get('Info', 0))):
        ws0.cell(row=r, column=1, value=label).font = Font(bold=True)
        ws0.cell(row=r, column=2, value=val)
        r += 1
    r += 1
    ws0.cell(row=r, column=1, value='Domain').font = Font(bold=True)
    ws0.cell(row=r, column=2, value='Issues').font = Font(bold=True)
    for dom, n in sorted(dom_counts.items(), key=lambda kv: -kv[1]):
        r += 1
        ws0.cell(row=r, column=1, value=dom or '(none)')
        ws0.cell(row=r, column=2, value=n)
    ws0.column_dimensions['A'].width = 26
    ws0.column_dimensions['B'].width = 12

    # ② 全部问题
    _fill_table(wb.create_sheet('All Issues'), issues)

    # ③ 按域分表（P21 每域 tab 同构）
    by_dom = {}
    for it in issues:
        by_dom.setdefault(it.get('domain') or 'OTHER', []).append(it)
    for dom in sorted(by_dom):
        _fill_table(wb.create_sheet(str(dom)[:28] or 'OTHER'), by_dom[dom])

    # ④ 规则统计（P21 RuleMetrics 同构）
    ws3 = wb.create_sheet('Rule Stats')
    ws3.cell(row=1, column=1, value='Rule ID').font = header_font
    ws3.cell(row=1, column=2, value='Hits').font = header_font
    ws3.cell(row=1, column=3, value='Severity').font = header_font
    for c in range(1, 4):
        ws3.cell(row=1, column=c).fill = header_fill
    rule_counts = {}
    for it in issues:
        k = it.get('rule_id', '')
        rule_counts[k] = rule_counts.get(k, 0) + 1
    for i, (rid, n) in enumerate(sorted(rule_counts.items(), key=lambda kv: -kv[1]), 2):
        ws3.cell(row=i, column=1, value=rid)
        ws3.cell(row=i, column=2, value=n)
        sev = next((x.get('severity', '') for x in issues if x.get('rule_id') == rid), '')
        ws3.cell(row=i, column=3, value=sev)
    ws3.column_dimensions['A'].width = 20
    ws3.column_dimensions['B'].width = 8
    ws3.column_dimensions['C'].width = 12

    wb.save(out_path)
    return out_path


# ─── 公共入口 ─────────────────────────────────────────────────────────────────

def format_report(issues, out_path, studyid='', fmt=None):
    """多格式诊断报告输出。

    Args:
        issues: dict 列表（每条至少含 severity + rule_id + message）
        out_path: 输出路径（扩展名决定格式；.json → HTML）
        studyid: 研究 ID（仅 HTML 标题显示）
        fmt: 强制指定格式：'html' / 'csv' / 'xlsx'；不指定则从扩展名推断

    Returns:
        实际写入的文件路径。
    """
    if fmt is None:
        ext = os.path.splitext(out_path)[1].lower()
        fmt = {'html': 'html', 'htm': 'html', 'csv': 'csv',
               'xlsx': 'xlsx', 'json': 'html'}.get(ext, 'html')

    if fmt == 'html':
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(_render_html(issues, studyid))
        return out_path
    elif fmt == 'csv':
        _render_csv(issues, out_path)
        return out_path
    elif fmt == 'xlsx':
        return _render_xlsx(issues, out_path)
    else:
        raise ValueError(f"不支持的格式: {fmt}（支持 html/csv/xlsx）")


if __name__ == '__main__':
    # 自检示例
    sample = [
        {'severity': 'Reject', 'rule_id': 'CG.010', 'domain': 'DM',
         'variable': 'USUBJID', 'row_no': 2, 'message': 'USUBJID 缺失（必填）'},
        {'severity': 'Error', 'rule_id': 'CG.VAL.CT', 'domain': 'DM',
         'variable': 'SEX', 'row_no': 5, 'message': 'SEX=X 不在受控术语'},
        {'severity': 'Warning', 'rule_id': 'CG.031', 'domain': 'AE',
         'variable': 'AESEV', 'row_no': '', 'message': 'AESEV 建议填写'},
        {'severity': 'Notice', 'rule_id': 'CG.VAL.COL-ORDER', 'domain': 'DM',
         'variable': '', 'row_no': '', 'message': '列顺序偏离参考'},
    ]
    import tempfile
    tmp = tempfile.mkdtemp()
    for ext in ('html', 'csv', 'xlsx'):
        path = os.path.join(tmp, f'report.{ext}')
        result = format_report(sample, path, studyid='DEMO-001')
        print(f'{ext}: {result}')
