#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
oak_api_check.py — R/sdtm.oak 模板 API 签名核查（ct-sdtm · E 项 · 纯本地零联网）

背景：R 模板中 oak_id_var / oak_obs_number / oak_*_create 等调用为示意，
sdtm.oak API 跨版本变动大，照用会报错。本脚本不联网，提供两种本地核查路径：

  1. --scan <R 文件...|目录>：静态扫描 R 文件中的 oak_* / sdtm.oak 调用，
     输出函数名、实参个数/实参名，未匹配签名注册表的一律标 ⚠官方核实。
  2. --registry <json>：签名注册表 {函数名: [形参...]}，扫描结果与其比对
     （R 支持命名实参，按「实参名 ⊆ 形参集」宽松判定，逐条输出 known/unknown/arg_mismatch）。
  3. --build-registry-from-rd <man 目录>：解析本地 sdtm.oak 安装包 man/*.Rd 的
     \\usage{} 首个调用生成注册表（随后 --save-registry 落盘），实现「按本机包版本回填真实签名」。

CLI:
  python scripts/oak_api_check.py --scan template.R
  python scripts/oak_api_check.py --scan template.R --registry oak_signatures.json --strict
  python scripts/oak_api_check.py --build-registry-from-rd <sdtm.oak/man> --save-registry oak_signatures.json
退出码：0=全部 known；1=存在 unknown/arg_mismatch（--strict 时）；2=参数/IO 错误。
"""
import argparse
import json
import os
import re
import sys

# sdtm.oak 核心 API 大多不以 oak_ 开头（源码实查 sdtm.oak 1.x 导出 25 个：
# assign_* / hardcode_* / derive_* / condition_* / create_* / generate_* /
# read_* / cal_* / ct_* / oak_* + 裸名 problems 等）。历史版本只匹配 oak_
# 前缀 → 核心 API 全部漏检、误报「0 处待核实」，让「参考路」本身失真
# （ct-base §4.4 B 档双核查前置）。这里扩展为「已知前缀 ∪ 裸名」，保持
# 对未知 oak_* 的兜底匹配；配合 --registry 的签名比对仍是最终裁决。
OAK_FN_RE = (
    r"(?:oak_|assign_|hardcode_|derive_|condition_|create_|generate_|"
    r"read_|cal_|ct_|sbj_|fmt_|problems|generate_oak_)"
    r"[A-Za-z0-9_.]*"
)
CALL_RE = re.compile(r"\b(" + OAK_FN_RE + r")\s*\(")
USAGE_RE = re.compile(r"\\usage\{")


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def collect_r_files(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += [os.path.join(p, f) for f in sorted(os.listdir(p))
                      if f.endswith(".R") or f.endswith(".r")]
        else:
            files.append(p)
    return files


def scan_calls(text, fname):
    """逐调用抽取：函数名 + 括号内顶层逗号分割的实参（名=值 形式取名）。"""
    calls = []
    for m in CALL_RE.finditer(text):
        fn = m.group(1)
        i = m.end()
        depth, args, cur, in_str, quote = 1, [], [], None, ""
        while i < len(text) and depth > 0:
            ch = text[i]
            if in_str:
                if ch == quote and text[i - 1] != "\\":
                    in_str = None
                cur.append(ch)
            elif ch in "\"'":
                in_str, quote = ch, ch
                cur.append(ch)
            elif ch in "([{":
                depth += 1
                cur.append(ch)
            elif ch in ")]}":
                depth -= 1
                if depth == 0:
                    break
                cur.append(ch)
            elif ch == "," and depth == 1:
                args.append("".join(cur).strip())
                cur = []
            else:
                cur.append(ch)
            i += 1
        if cur or args:
            args.append("".join(cur).strip())
        argnames, n_pos = [], 0
        for a in args:
            if not a:
                continue
            nm = re.match(r"^([A-Za-z._][A-Za-z0-9._]*)\s*=(?!=)", a)
            if nm:
                argnames.append(nm.group(1))
            else:
                n_pos += 1
        calls.append({"file": fname, "fn": fn, "n_args": n_pos + len(argnames),
                      "named_args": argnames, "line": text[:m.start()].count("\n") + 1})
    return calls


def classify(call, registry):
    fn = call["fn"]
    if fn not in registry:
        return "unknown", f"签名注册表无 {fn}（⚠官方核实）"
    formals = set(registry[fn])
    bad = [a for a in call["named_args"] if a not in formals]
    if bad:
        return "arg_mismatch", f"实参 {bad} 不在 {fn} 形参中（⚠官方核实）"
    return "known", f"{fn}({','.join(sorted(formals))[:60]}…)" if formals else fn


def build_registry_from_rd(man_dir):
    """解析 man/*.Rd 中 \\usage{ fn(formals) } → {fn: [formals]}。"""
    reg = {}
    for fn_rd in sorted(os.listdir(man_dir)):
        if not fn_rd.endswith(".Rd"):
            continue
        text = _read(os.path.join(man_dir, fn_rd))
        m = USAGE_RE.search(text)
        if not m:
            continue
        usage = text[m.end():text.find("}", m.end()) + 4000]
        # 与 CALL_RE 共用 OAK_FN_RE，避免扫描端与注册表端前缀漂移
        for cm in re.finditer(r"\b(" + OAK_FN_RE + r")\s*\(([^)]*)", usage):
            formals = [a.split("=")[0].strip() for a in cm.group(2).split(",")]
            reg[cm.group(1)] = [f for f in formals if f and f != ""]
    return reg


def main(argv=None):
    ap = argparse.ArgumentParser(description="sdtm.oak R 模板 oak_* API 签名核查（本地）")
    ap.add_argument("--scan", nargs="+", help="R 文件或目录（可多个）")
    ap.add_argument("--registry", help="签名注册表 JSON {fn:[formals]}")
    ap.add_argument("--strict", action="store_true", help="存在 unknown/arg_mismatch 即退出码 1")
    ap.add_argument("--build-registry-from-rd", dest="rd_dir", help="sdtm.oak man/*.Rd 目录")
    ap.add_argument("--save-registry", help="注册表落盘路径")
    args = ap.parse_args(argv)

    registry = {}
    if args.registry:
        if not os.path.exists(args.registry):
            print(f"ERROR --registry 不存在: {args.registry}", file=sys.stderr)
            return 2
        with open(args.registry, encoding="utf-8") as f:
            registry = json.load(f)
    if args.rd_dir:
        if not os.path.isdir(args.rd_dir):
            print(f"ERROR --build-registry-from-rd 不存在: {args.rd_dir}", file=sys.stderr)
            return 2
        reg = build_registry_from_rd(args.rd_dir)
        if not reg:
            print("[WARN] Rd 中未解析到 oak_* usage（包版本或目录不对？）", file=sys.stderr)
        registry.update(reg)
        print(f"[OK] 从 Rd 构建注册表：{len(reg)} 个函数（⚠官方核实：随包版本变化）")

    if args.save_registry:
        os.makedirs(os.path.dirname(os.path.abspath(args.save_registry)), exist_ok=True)
        with open(args.save_registry, "w", encoding="utf-8") as f:
            json.dump(registry, f, ensure_ascii=False, indent=2)
        print(f"[OK] 注册表已落盘: {args.save_registry}")

    if not args.scan:
        if not (args.rd_dir or args.save_registry):
            ap.print_help()
            return 0
        return 0
    if not registry:
        print("[WARN] 无签名注册表，仅扫描调用并列出（全部待 ⚠官方核实）", file=sys.stderr)

    files = collect_r_files(args.scan)
    if not files:
        print("ERROR 未找到 R 文件", file=sys.stderr)
        return 2
    n_bad = 0
    for p in files:
        if not os.path.exists(p):
            print(f"ERROR 文件不存在: {p}", file=sys.stderr)
            return 2
        for call in scan_calls(_read(p), os.path.basename(p)):
            if registry:
                status, msg = classify(call, registry)
            else:
                status, msg = "unverified", "无注册表，⚠官方核实"
            n_bad += status in ("unknown", "arg_mismatch", "unverified")
            print(f"  [{status}] {call['file']}:{call['line']} {call['fn']}"
                  f"({call['n_args']} args {call['named_args']}) — {msg}")
    print(f"[完成] 扫描 {len(files)} 个 R 文件；待核实 {n_bad} 处")
    if args.strict and n_bad:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
