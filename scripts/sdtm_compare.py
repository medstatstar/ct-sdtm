#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sdtm_compare.py -- SDTM 数据集版本对比（v1.4.2 F1，P21 Compare 模式）

用途：比较两次映射产出 / 两个 SDTM 版本的数据集差异，输出
      ① 列级差异（新增列 / 移除列 / 列顺序变化）
      ② 行级差异（新增行 / 删除行，按域键识别）
      ③ 值级差异（单元格 before → after，附归因线索）

域键识别：优先 USUBJID + <DOM>SEQ；无 SEQ 时回退 USUBJID + 全列匹配。

用法：
  python scripts/sdtm_compare.py --old old/sdtm_ae.csv --new new/sdtm_ae.csv
  python scripts/sdtm_compare.py --old a.csv --new b.csv --json   # 机器可读
  python scripts/sdtm_compare.py --old a.csv --new b.csv --report diff.md

零联网、零外部依赖（仅标准库 csv/json）。
"""
import argparse
import csv
import json
import os
import sys


def read_csv(path):
    """读 CSV → (header, rows[dict])，BOM 容忍。"""
    with open(path, encoding='utf-8-sig', newline='') as f:
        rd = csv.DictReader(f)
        header = [h.strip() for h in (rd.fieldnames or [])]
        rows = [{k.strip(): (v if v is not None else '') for k, v in r.items() if k}
                for r in rd]
    return header, rows


def guess_domain(path, header, rows=None):
    """推断域码：优先 DOMAIN 列实值 → 文件名最后一个 alpha 段（域码惯例在尾部）。"""
    if rows and 'DOMAIN' in header:
        for r in rows:
            v = str(r.get('DOMAIN', '') or '').strip().upper()
            if v:
                return v
    base = os.path.basename(path).lower()
    stem = base.rsplit('.', 1)[0]
    toks = [t for t in stem.replace('-', '_').split('_') if t]
    for t in reversed(toks):                     # 尾部优先：sdtm_ae / old_ae → AE
        if 2 <= len(t) <= 8 and t.isalpha() and t.upper() not in (
                'SDTM', 'CSV', 'RAW', 'OLD', 'NEW', 'V1', 'V2'):
            return t.upper()
    return ''


def row_key(row, domain, keys):
    """按域键构造行标识（缺失键回退全列指纹）。"""
    vals = [str(row.get(k, '')).strip() for k in keys]
    if all(vals):
        return '|'.join(vals)
    return '~' + '|'.join(str(row.get(h, '')) for h in sorted(row.keys()))


def compare(old_path, new_path, keys=None):
    """比较两个数据集，返回差异报告 dict。"""
    oh, orows = read_csv(old_path)
    nh, nrows = read_csv(new_path)
    domain = (guess_domain(new_path, nh, nrows) or guess_domain(old_path, oh, orows) or '')

    if not keys:
        # 候选行键：USUBJID + <DOM>SEQ；仅保留两侧实际存在的列
        cand = ['USUBJID']
        if domain and (domain + 'SEQ') in nh:
            cand.append(domain + 'SEQ')
        elif domain and (domain + 'SEQ') in oh:
            cand.append(domain + 'SEQ')
        else:
            seq_cols = [h for h in nh if h.endswith('SEQ')]
            if seq_cols:
                cand.append(seq_cols[0])
        keys = [k for k in cand if k in nh or k in oh] or ['USUBJID']
        if 'USUBJID' not in keys and 'USUBJID' in nh:
            keys.insert(0, 'USUBJID')

    cols_added = [h for h in nh if h not in oh]
    cols_removed = [h for h in oh if h not in nh]
    common = [h for h in nh if h in oh]
    order_changed = [h for h in nh if h in oh] != [h for h in oh if h in nh]

    omap = {row_key(r, domain, keys): r for r in orows}
    nmap = {row_key(r, domain, keys): r for r in nrows}
    added = [k for k in nmap if k not in omap]
    removed = [k for k in omap if k not in nmap]

    cell_changes = []
    for k in (k for k in nmap if k in omap):
        o, n = omap[k], nmap[k]
        for c in common:
            ov = str(o.get(c, '') or '').strip()
            nv = str(n.get(c, '') or '').strip()
            if ov != nv:
                cell_changes.append({'key': k, 'variable': c,
                                     'before': ov, 'after': nv})

    return {
        'old': os.path.basename(old_path),
        'new': os.path.basename(new_path),
        'domain': domain,
        'keys': keys,
        'summary': {
            'old_rows': len(orows), 'new_rows': len(nrows),
            'rows_added': len(added), 'rows_removed': len(removed),
            'cols_added': len(cols_added), 'cols_removed': len(cols_removed),
            'cells_changed': len(cell_changes),
            'identical': not (added or removed or cell_changes
                              or cols_added or cols_removed),
        },
        'columns': {'added': cols_added, 'removed': cols_removed,
                    'order_changed': order_changed},
        'rows': {'added': added[:200], 'removed': removed[:200]},
        'changes': cell_changes[:500],
    }


def render_markdown(diff):
    """差异报告 → Markdown。"""
    s = diff['summary']
    lines = ['# SDTM 数据集对比报告', '',
             '- 旧版本：`%s`' % diff['old'],
             '- 新版本：`%s`' % diff['new'],
             '- 域：**%s** ｜ 行键：%s' % (diff['domain'] or '-', ', '.join(diff['keys'])),
             '',
             '## 差异概览', '',
             '| 维度 | 数量 |', '|---|---|',
             '| 行数（旧 → 新） | %d → %d |' % (s['old_rows'], s['new_rows']),
             '| 新增行 | %d |' % s['rows_added'],
             '| 删除行 | %d |' % s['rows_removed'],
             '| 新增列 | %d |' % s['cols_added'],
             '| 移除列 | %d |' % s['cols_removed'],
             '| 值变更单元格 | %d |' % s['cells_changed'],
             '']
    if s['identical']:
        lines.append('**两个数据集完全一致（无差异）。**')
        return '\n'.join(lines)
    if diff['columns']['added'] or diff['columns']['removed']:
        lines += ['## 列级差异', '']
        if diff['columns']['added']:
            lines.append('- 新增列：%s' % ', '.join('`%s`' % c for c in diff['columns']['added']))
        if diff['columns']['removed']:
            lines.append('- 移除列：%s' % ', '.join('`%s`' % c for c in diff['columns']['removed']))
        if diff['columns']['order_changed']:
            lines.append('- 列顺序发生变化')
        lines.append('')
    if diff['changes']:
        lines += ['## 值级差异（前 50 条）', '',
                  '| 行键 | 变量 | 旧值 | 新值 |', '|---|---|---|---|']
        for c in diff['changes'][:50]:
            lines.append('| `%s` | %s | %s | %s |'
                         % (c['key'], c['variable'], c['before'] or '（空）',
                            c['after'] or '（空）'))
        lines.append('')
    return '\n'.join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="SDTM 数据集版本对比（零联网）")
    ap.add_argument('--old', required=True, help='旧版本数据集（CSV）')
    ap.add_argument('--new', required=True, help='新版本数据集（CSV）')
    ap.add_argument('--keys', help='行键变量（逗号分隔；缺省自动推断）')
    ap.add_argument('--json', action='store_true', help='输出 JSON 到 stdout')
    ap.add_argument('--report', help='输出 Markdown 报告到指定路径')
    args = ap.parse_args(argv)

    for p in (args.old, args.new):
        if not os.path.isfile(p):
            print('[sdtm-compare] 文件不存在: %s' % p, file=sys.stderr)
            return 2
    keys = [k.strip() for k in args.keys.split(',')] if args.keys else None
    diff = compare(args.old, args.new, keys=keys)

    if args.report:
        with open(args.report, 'w', encoding='utf-8') as f:
            f.write(render_markdown(diff) + '\n')
    if args.json:
        print(json.dumps(diff, ensure_ascii=False, indent=2))
    else:
        s = diff['summary']
        print('[sdtm-compare] %s ↔ %s' % (diff['old'], diff['new']))
        print('  行数 %d → %d ｜ 新增行 %d ｜ 删除行 %d ｜ 列变化 +%d/-%d ｜ 值变更 %d'
              % (s['old_rows'], s['new_rows'], s['rows_added'], s['rows_removed'],
                 s['cols_added'], s['cols_removed'], s['cells_changed']))
        if s['identical']:
            print('  结论：两个数据集完全一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())
