#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
xpt_define_export.py — SDTM 多域 XPT 导出 + Define-XML v2.1 源 metadata
(ct-sdtm · B 项 · 纯本地零联网)

定位：默认 CSV 不变；--xpt 显式开关时批量把 sdtm_*.csv 写成 SAS Transport v5
（复用 ct-adam/scripts/xport_export.py 的纯 Python XPORT 编码器，软依赖导入），
并输出 define 源 metadata JSON（数据集/变量/类型/长度/def:Subclass 建议），
供 Define-XML v2.1 生成器（define_xml_kit）消费。

XPT v5 约束：变量名 ≤8 字符、标签 ≤40 字符；--strict 时违规直接报错退出。

CLI:
  python scripts/xpt_define_export.py --data-dir <sdtm csv 目录> --out-dir out/xpt
  python scripts/xpt_define_export.py --data-dir d --out-dir o --define-out define_source.json
  python scripts/xpt_define_export.py --data-dir d --out-dir o --labels labels.json --strict
退出码：0=成功；1=strict 校验失败；2=参数/依赖错误。
"""
import argparse
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# def:Subclass / SDTM 类别建议（SDTMIG v3.4，⚠官方核实）
DOMAIN_CLASS = {
    "DM": "SPECIAL PURPOSE", "CO": "SPECIAL PURPOSE", "SV": "EVENTS",
    "DS": "EVENTS", "MH": "EVENTS", "AE": "EVENTS", "EX": "INTERVENTIONS",
    "CM": "INTERVENTIONS", "PR": "INTERVENTIONS",
    "LB": "FINDINGS", "VS": "FINDINGS", "EG": "FINDINGS", "PE": "FINDINGS",
}


def _import_xport():
    """软依赖 ct-adam xport_export（纯 Python XPORT 编码器，不出域）。"""
    cand = os.path.normpath(os.path.join(HERE, "..", "..", "ct-adam", "scripts"))
    if cand not in sys.path:
        sys.path.insert(0, cand)
    try:
        import xport_export  # noqa: F401
        return xport_export
    except Exception as e:
        print(f"ERROR 无法导入 ct-adam xport_export（{cand}）: {e}", file=sys.stderr)
        return None


def _read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rdr = csv.reader(f)
        header = next(rdr, None) or []
        rows = [dict(zip(header, r + [""] * (len(header) - len(r)))) for r in rdr]
    return [h.upper() for h in header], rows


def _infer_var_meta(header, rows):
    """变量类型/长度推断：数值列→float（全数值时），长度取最大字符宽。"""
    meta = {}
    for c in header:
        vals = [str(r.get(c, "")) for r in rows]
        numeric = all(v == "" or _isnum(v) for v in vals)
        width = max([len(v) for v in vals] + [1])
        meta[c] = {"type": "float" if numeric else "char", "length": max(width, 1)}
    return meta


def _isnum(v):
    try:
        float(v)
        return True
    except ValueError:
        return False


def export_dir(data_dir, out_dir, labels=None, strict=False, xport_mod=None):
    datasets, violations = {}, []
    for fn in sorted(os.listdir(data_dir)):
        if not fn.lower().endswith(".csv"):
            continue
        stem = os.path.splitext(fn)[0].lower()
        dom = stem[5:].upper() if stem.startswith("sdtm_") else stem.upper()
        if not re_dom(dom):
            continue
        header, rows = _read_csv(os.path.join(data_dir, fn))
        bad = [c for c in header if len(c) > 8]
        if bad:
            violations.append({"domain": dom, "file": fn, "too_long_vars": bad})
            if strict:
                continue
        xpt_path = os.path.join(out_dir, f"{dom.lower()}.xpt")
        label_map = (labels or {}).get(dom, {})
        info = xport_mod.export_to_xpt(os.path.join(data_dir, fn), xpt_path,
                                       label_map=label_map or None, version="v5")
        meta = _infer_var_meta(header, rows)
        datasets[dom] = {
            "file": fn, "xpt": os.path.basename(xpt_path), "rows": info.get("rows", len(rows)),
            "def:Class": DOMAIN_CLASS.get(dom, "FINDINGS"),
            "variables": [{"name": c, "label": label_map.get(c, c),
                           "type": meta[c]["type"], "length": meta[c]["length"]}
                          for c in header],
        }
        print(f"[OK] {dom}: {datasets[dom]['rows']} 行 → {xpt_path}")
    return datasets, violations


def re_dom(dom):
    return len(dom) == 2 and dom.isalpha()


def write_define_source(datasets, path):
    doc = {"metadata_version": "define 2.1 source（供 Define-XML v2.1 生成器消费）",
           "standard": "SDTMIG v3.4 · SDTM CT（⚠官方核实随 CT 包更新）",
           "itemgroupdef": [
               {"name": d, "domain": d, "records": v["rows"],
                "def:Class": v["def:Class"], "file": v["file"], "xpt": v["xpt"],
                "variables": v["variables"]}
               for d, v in sorted(datasets.items())]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    print(f"[OK] define 源 metadata → {path}（{len(datasets)} 个数据集）")


def main(argv=None):
    ap = argparse.ArgumentParser(description="SDTM 多域 XPT 导出 + define 源 metadata（本地）")
    ap.add_argument("--data-dir", required=True, help="sdtm_*.csv 目录")
    ap.add_argument("--out-dir", default="out/xpt", help="XPT 输出目录")
    ap.add_argument("--labels", help="标签 JSON：{域:{变量:标签}}（可选）")
    ap.add_argument("--define-out", help="define 源 metadata JSON 输出路径")
    ap.add_argument("--strict", action="store_true",
                    help="变量名 >8 字符即报错退出（对齐 xportr strict_checks 语义）")
    args = ap.parse_args(argv)

    if not os.path.isdir(args.data_dir):
        print(f"ERROR --data-dir 不存在: {args.data_dir}", file=sys.stderr)
        return 2
    xport_mod = _import_xport()
    if xport_mod is None:
        return 2
    labels = {}
    if args.labels:
        try:
            with open(args.labels, encoding="utf-8") as f:
                labels = json.load(f)
        except Exception as e:
            print(f"ERROR --labels 读取失败: {e}", file=sys.stderr)
            return 2
    os.makedirs(args.out_dir, exist_ok=True)
    datasets, violations = export_dir(args.data_dir, args.out_dir, labels,
                                      args.strict, xport_mod)
    if violations:
        for v in violations:
            print(f"[WARN] {v['domain']}: 变量名超 8 字符 {v['too_long_vars']}（XPT v5 约束）")
    if args.strict and violations:
        print("[strict] 检出 XPT v5 违规，已中止对应域导出", file=sys.stderr)
        return 1
    if args.define_out:
        write_define_source(datasets, args.define_out)
    print(f"[完成] XPT {len(datasets)} 个（strict={args.strict}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
