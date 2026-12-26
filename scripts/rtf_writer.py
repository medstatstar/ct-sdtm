#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rtf_writer.py — 确定性 Markdown 子集 → RTF 转换器（ct-sdtm U9 支撑件）

定位：SDRG/ADRG 草稿与统计编程审核清单的 RTF 输出（eCTD Module 5.3.5 审阅指南的常规载体）。
家族风格：纯 Python 标准库、零外部依赖、确定性输出、可回归测试。

设计约束（v2.2.0 新增）：
  1. **ASCII 安全**：输出文件仅含 ASCII 字节。所有非 ASCII 字符按 RTF 规范转
     ``\\uNNNN?``（Unicode 码位 >32767 时取负值），规避严格 RTF 阅读器中文乱码；
  2. **CJK 字体组**：连续 CJK 字符包 ``{\\f1 ...}``（fonttbl f1 = SimSun, \\fcharset134），
     与 ASCII 字体（f0 Times New Roman）分run切换，保证中文在 Word/WPS 的字形覆盖；
  3. **md 子集**：标题（#..####）、段落、引用行（>）、无序/有序列表、管道表格、
     粗体（**）、行内代码（`）、分隔线（---）；未识别行按段落文本直出，不静默丢弃；
  4. **页眉**：``--header`` / ``md_to_rtf(header=...)``，用于常驻
     「DRAFT – FOR STATISTICAL PROGRAMMER REVIEW」草稿免责横幅。

用法：
    python scripts/rtf_writer.py input.md -o output.rtf [--header "DRAFT ..."]

API：
    md_to_rtf(md_text, header=None) -> str   # 返回 ASCII RTF 文本
"""

import argparse
import os
import re
import sys

# --------------------------------------------------------------------------- #
# RTF 原语：转义 + CJK run 分割
# --------------------------------------------------------------------------- #

def _esc(s):
    """RTF 控制字符转义 + 非 ASCII → \\uNNNN? （>32767 取负值，符合 RTF 规范）。"""
    out = []
    for ch in s:
        o = ord(ch)
        if ch in '\\{}':
            out.append('\\' + ch)
        elif o < 0x80:
            out.append(ch)
        elif o <= 0x7FFF:
            out.append('\\u%d?' % o)
        else:
            out.append('\\u%d?' % (o - 0x10000))
    return ''.join(out)


def _is_cjk(ch):
    """CJK 统一表意文字 + 兼容表意 + 全角形式 + CJK 标点 + 扩展 A/B。"""
    o = ord(ch)
    return (0x2E80 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF
            or 0xFF00 <= o <= 0xFFEF or 0x3000 <= o <= 0x303F
            or 0xFE30 <= o <= 0xFE4F or 0x3400 <= o <= 0x4DBF
            or 0x20000 <= o <= 0x2FA1F)


def _emit_run(s, cjk):
    esc = _esc(s)
    return '{\\f1 ' + esc + '}' if cjk else esc


def _rtf_runs(text):
    """按 script 切 run：ASCII/其他 → f0；CJK → f1 字体组。"""
    out, buf, cur = [], [], None
    for ch in text:
        cjk = _is_cjk(ch)
        if cur is None or cjk == cur:
            buf.append(ch)
            cur = cjk
        else:
            out.append(_emit_run(''.join(buf), cur))
            buf, cur = [ch], cjk
    if buf:
        out.append(_emit_run(''.join(buf), cur))
    return ''.join(out)


_INLINE_RE = re.compile(r'(\*\*.+?\*\*|`.+?`)')


def _emit_inline(text):
    """行内 md：**粗体** / `行内代码`；其余原样（经 _rtf_runs）。"""
    parts = []
    for tok in _INLINE_RE.split(text):
        if not tok:
            continue
        if tok.startswith('**') and tok.endswith('**') and len(tok) > 4:
            parts.append('{\\b ' + _rtf_runs(tok[2:-2]) + '}')
        elif tok.startswith('`') and tok.endswith('`') and len(tok) > 2:
            parts.append('{\\f2 ' + _rtf_runs(tok[1:-1]) + '}')
        else:
            parts.append(_rtf_runs(tok))
    return ''.join(parts)


# --------------------------------------------------------------------------- #
# 块级渲染
# --------------------------------------------------------------------------- #

_H_STYLE = {
    1: ('\\sb360\\sa120', '\\fs36'),
    2: ('\\sb300\\sa100', '\\fs32'),
    3: ('\\sb240\\sa80', '\\fs28'),
    4: ('\\sb200\\sa60', '\\fs26'),
}


def _disp_len(s):
    """显示宽度（CJK 记 2）。用于表格列宽分配。"""
    return sum(2 if _is_cjk(c) else 1 for c in s)


def _render_heading(level, text):
    sp, fs = _H_STYLE.get(level, _H_STYLE[4])
    return '\\pard%s%s\\b %s\\par' % (sp, fs, _emit_inline(text))


def _render_para(text, indent=False):
    pre = '\\pard\\li720 ' if indent else '\\pard '
    return '%s%s\\par' % (pre, _emit_inline(text))


def _render_bullet(text):
    return '\\pard\\li360\\fi-360 \\u8226?\\tab %s\\par' % _emit_inline(text)


def _render_ordered(n, text):
    return '\\pard\\li360\\fi-360 %d.\\tab %s\\par' % (n, _emit_inline(text))


def _render_hr():
    return '\\pard\\brdrb\\brdrs\\brdrw10\\brsp20\\par'


def _render_table(rows, has_header):
    """最小可用 RTF 表格：\\trowd + \\cellx 定界 + \\intbl/\\cell/\\row。"""
    ncol = max(len(r) for r in rows)
    weights = []
    for c in range(ncol):
        w = max((_disp_len(r[c]) for r in rows if c < len(r)), default=4)
        weights.append(max(4.0, float(w)))
    total = sum(weights)
    usable = 11400  # twips（12240 页宽 - 左右边距）
    widths = [max(900, int(usable * w / total)) for w in weights]
    out = []
    for ri, r in enumerate(rows):
        x = 0
        cellx = []
        for w in widths:
            x += w
            cellx.append('\\cellx%d' % x)
        out.append('\\trowd\\trgaph108\\trleft-108' + ''.join(cellx))
        bold = '\\b ' if (has_header and ri == 0) else ''
        for c in range(ncol):
            txt = r[c] if c < len(r) else ''
            out.append('\\pard\\intbl%s%s\\cell' % (bold, _emit_inline(txt)))
        out.append('\\row')
    return '\n'.join(out)


def _split_row(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]


_TABLE_SEP_RE = re.compile(r'^\s*\|?[\s:|-]+\|[\s:|-]*$')


def _parse_blocks(lines):
    """md 行 → 块列表。块 = ('h', level, text) | ('p', text) | ('quote', text)
    | ('li', text) | ('ol', n, text) | ('table', rows, has_header) | ('hr',)"""
    blocks = []
    para = []

    def flush_para():
        if para:
            blocks.append(('p', ' '.join(para)))
            del para[:]

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].rstrip()
        s = line.strip()
        if not s:
            flush_para()
            i += 1
            continue
        m = re.match(r'^(#{1,4})\s+(.*)$', s)
        if m:
            flush_para()
            blocks.append(('h', len(m.group(1)), m.group(2).strip()))
            i += 1
            continue
        if s.startswith('|') and i + 1 < n and _TABLE_SEP_RE.match(lines[i + 1]):
            flush_para()
            rows = [_split_row(s)]
            has_header = True
            i += 2
            while i < n and lines[i].strip().startswith('|'):
                rows.append(_split_row(lines[i].strip()))
                i += 1
            blocks.append(('table', rows, has_header))
            continue
        if s.startswith('|'):
            # 无分隔行的裸表格：同样收集（本引擎生成的表必带分隔行，防御性路径）
            flush_para()
            rows = [_split_row(s)]
            i += 1
            while i < n and lines[i].strip().startswith('|'):
                rows.append(_split_row(lines[i].strip()))
                i += 1
            blocks.append(('table', rows, False))
            continue
        m = re.match(r'^[-*+]\s+(.*)$', s)
        if m:
            flush_para()
            blocks.append(('li', m.group(1).strip()))
            i += 1
            continue
        m = re.match(r'^(\d+)[.)]\s+(.*)$', s)
        if m:
            flush_para()
            blocks.append(('ol', int(m.group(1)), m.group(2).strip()))
            i += 1
            continue
        if re.match(r'^(-{3,}|\*{3,}|_{3,})$', s):
            flush_para()
            blocks.append(('hr',))
            i += 1
            continue
        if s.startswith('>'):
            flush_para()
            blocks.append(('quote', s.lstrip('>').strip()))
            i += 1
            continue
        para.append(s)
        i += 1
    flush_para()
    return blocks


def _render_block(b):
    kind = b[0]
    if kind == 'h':
        return _render_heading(b[1], b[2])
    if kind == 'p':
        return _render_para(b[1])
    if kind == 'quote':
        return _render_para(b[1], indent=True)
    if kind == 'li':
        return _render_bullet(b[1])
    if kind == 'ol':
        return _render_ordered(b[1], b[2])
    if kind == 'table':
        return _render_table(b[1], b[2])
    if kind == 'hr':
        return _render_hr()
    return ''  # 不可达


# --------------------------------------------------------------------------- #
# 文档装配
# --------------------------------------------------------------------------- #

_FONTTBL = ('{\\fonttbl'
            '{\\f0\\froman Times New Roman;}'
            '{\\f1\\fcharset134 SimSun;}'
            '{\\f2\\fmodern Courier New;}}')


def md_to_rtf(md_text, header=None):
    """Markdown 子集 → RTF 文本（纯 ASCII）。header 非空时写入 RTF 页眉。"""
    blocks = _parse_blocks(md_text.split('\n'))
    body = '\n'.join(_render_block(b) for b in blocks)
    hdr = ''
    if header:
        hdr = '{\\header \\pard\\qr ' + _emit_inline(header) + '\\par}'
    return ('{\\rtf1\\ansi\\ansicpg936\\uc1\\deff0'
            + _FONTTBL
            + hdr
            + '\\viewkind4\\uc1\\pard\\nowidctlpar '
            + body + '}')


def write_rtf(md_text, out_path, header=None):
    """转换并落盘；返回 (out_path, n_bytes)。写盘前硬断言 ASCII 安全。"""
    rtf = md_to_rtf(md_text, header=header)
    rtf.encode('ascii')  # 硬断言：非 ASCII 字节绝不出本模块
    out_dir = os.path.dirname(os.path.abspath(out_path))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, 'w', encoding='ascii', newline='\n') as f:
        f.write(rtf)
    return out_path, len(rtf.encode('ascii'))


def main(argv=None):
    p = argparse.ArgumentParser(
        description='Markdown 子集 → RTF（ASCII 安全 · CJK 字体切换）')
    p.add_argument('input', help='输入 markdown 文件')
    p.add_argument('-o', '--out', required=True, help='输出 .rtf 文件')
    p.add_argument('--header', default=None,
                   help='RTF 页眉文本（如 DRAFT – FOR STATISTICAL PROGRAMMER REVIEW）')
    args = p.parse_args(argv)
    try:
        with open(args.input, 'r', encoding='utf-8') as f:
            md = f.read()
    except OSError as e:
        sys.stderr.write('[rtf_writer] 读取失败：%s\n' % e)
        return 2
    path, nbytes = write_rtf(md, args.out, header=args.header)
    sys.stdout.write('[rtf_writer] %s -> %s（%d bytes, ASCII-safe）\n'
                     % (args.input, path, nbytes))
    return 0


if __name__ == '__main__':
    sys.exit(main())
