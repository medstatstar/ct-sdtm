#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
domain_maps_ext.py — SDTM 域覆盖扩展：CM/DS/SV 映射 + RELREC 校验 + EPOCH 推导
(ct-sdtm · A 项 · 纯本地零联网，stdlib)

定位：与 adapters/coze/scripts/sdtm_build.py 的 DEFAULT_COLMAPS 同构的扩展映射模块，
聚焦递交常见域 CM/DS/SV（含 *STDTC/*ENDTC 标准日期变量与 xxFL 标志变量），
另附 RELREC 跨域关系一致性校验与基于 DM 参考日期的 EPOCH 粗推导。
后续可被 sdtm_build.py 以 `from domain_maps_ext import DEFAULT_COLMAPS_EXT` 吸收。

CLI（映射：raw CSV → SDTM CSV）:
  python scripts/domain_maps_ext.py --raw-dir <dir> --dm-csv sdtm_dm.csv --out-dir out/sdtm
    raw-dir 内 cm.csv / ds.csv / sv.csv（列名经 colmap 映射；缺失列按可选处理）
CLI（RELREC 校验）:
  python scripts/domain_maps_ext.py --check-relrec relrec.csv --data-dir <sdtm csv 目录>

EPOCH 规则（保守，⚠官方核实）：RFSTDTC 前→SCREENING；RFSTDTC..RFENDTC→TREATMENT；
RFENDTC 后→FOLLOW-UP；无 RFSTDTC→空。
"""
import argparse
import csv
import json
import os
import re
import sys

# ---- CM/DS/SV 列映射（raw → SDTM 标准变量；值列可按研究自定义） ----
DEFAULT_COLMAPS_EXT = {
    "CM": {"USUBJID": "USUBJID", "CMTRT": "CMTRT", "CMDECOD": "CMDECOD",
           "CMINDC": "CMINDC", "CMDOSE": "CMDOSE", "CMDOSU": "CMDOSU",
           "CMROUTE": "CMROUTE", "CMSTDTC": "CMSTDTC", "CMENDTC": "CMENDTC",
           "CMONGO": "CMONGO", "CMENRF": "CMENRF", "CMSTAT": "CMSTAT"},
    "DS": {"USUBJID": "USUBJID", "DSTERM": "DSTERM", "DSDECOD": "DSDECOD",
           "DSCAT": "DSCAT", "DSSCAT": "DSSCAT", "DSSTDTC": "DSSTDTC",
           "DSDTC": "DSDTC"},
    "SV": {"USUBJID": "USUBJID", "VISIT": "VISIT", "VISITNUM": "VISITNUM",
           "SVSTDTC": "SVSTDTC", "SVENDTC": "SVENDTC"},
}
SEQ_VAR = {"CM": "CMSEQ", "DS": "DSSEQ", "SV": "SVSEQ"}
DOMAIN_META = {"CM": "INTERVENTIONS", "DS": "EVENTS", "SV": "EVENTS"}


def _read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rdr = csv.DictReader(f)
        return [{(k or "").upper(): v for k, v in r.items()} for r in rdr]


def _write_csv(path, rows, fieldnames):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def _iso_norm(v):
    """ISO 8601 宽松规整：接受 2026/01/02 与 2026-1-2 → 2026-01-02（截断保持部分日期）。"""
    v = str(v or "").strip().replace("/", "-")
    if not v:
        return ""
    m = re.match(r"^(\d{4})-(\d{1,2})(?:-(\d{1,2}))?", v)
    if not m:
        return v
    out = f"{m.group(1)}-{int(m.group(2)):02d}"
    if m.group(3):
        out += f"-{int(m.group(3)):02d}"
    return out + v[m.end():]


def _dtcmp(a, b):
    """部分日期安全比较：等长前缀逐字符比较（ISO 排序性质）。"""
    a, b = (a or "").strip(), (b or "").strip()
    n = min(len(a), len(b))
    return (a[:n] > b[:n]) - (a[:n] < b[:n])


def derive_epoch(dt, rfstdtc, rfendtc):
    dt = (dt or "").strip()
    if not dt or not rfstdtc:
        return ""
    if _dtcmp(dt, rfstdtc) < 0:
        return "SCREENING"
    if not rfendtc or _dtcmp(dt, rfendtc) <= 0:
        return "TREATMENT"
    return "FOLLOW-UP"


def load_dm_index(dm_rows):
    idx = {}
    for r in dm_rows:
        idx[str(r.get("USUBJID", ""))] = (str(r.get("RFSTDTC", "")).strip(),
                                          str(r.get("RFENDTC", "")).strip())
    return idx


def build_domain(dom, raw_rows, dm_index=None):
    """raw → SDTM 行：DOMAIN/--SEQ/映射变量/EPOCH（日期域）。"""
    colmap = DEFAULT_COLMAPS_EXT[dom]
    seq = SEQ_VAR[dom]
    out = []
    per_subj = {}
    for r in raw_rows:
        uid = str(r.get("USUBJID", "")).strip()
        per_subj.setdefault(uid, 0)
        per_subj[uid] += 1
        row = {"STUDYID": str(r.get("STUDYID", "")).strip(),
               "DOMAIN": dom, "USUBJID": uid, seq: per_subj[uid]}
        for raw_k, sdtm_k in colmap.items():
            if raw_k == "USUBJID":
                continue
            v = str(r.get(raw_k, r.get(sdtm_k, "")) or "").strip()
            if sdtm_k.endswith("DTC"):
                v = _iso_norm(v)
            row[sdtm_k] = v
        if dm_index is not None:
            rfstdtc, rfendtc = dm_index.get(uid, ("", ""))
            dt = row.get(f"{dom}STDTC", "")
            row["EPOCH"] = derive_epoch(dt, rfstdtc, rfendtc)
        out.append(row)
    fields = ["STUDYID", "DOMAIN", "USUBJID", seq] + [
        c for c in DEFAULT_COLMAPS_EXT[dom].values() if c != "USUBJID"]
    if dm_index is not None:
        fields.append("EPOCH")
    return out, fields


def check_relrec(relrec_rows, data_dir):
    """RELREC 一致性：引用的 RDOMAIN 记录键在数据集中是否存在。
    relrec 行需含 USUBJID/RDOMAIN/IDVAR/IDVARVAL（两边各一条，取现有列）。"""
    loaded = {}
    problems = []
    for i, r in enumerate(relrec_rows, 1):
        for side in ("", "2"):
            dom = str(r.get(f"RDOMAIN{side}", "")).strip().upper()
            uid = str(r.get(f"USUBJID{side}", "")).strip()
            idvar = str(r.get(f"IDVAR{side}", "")).strip().upper()
            val = str(r.get(f"IDVARVAL{side}", "")).strip()
            if not dom or not uid:
                continue
            if dom not in loaded:
                p = os.path.join(data_dir, f"sdtm_{dom.lower()}.csv")
                loaded[dom] = _read_csv(p) if os.path.exists(p) else None
                if loaded[dom] is None:
                    problems.append({"row": i, "message": f"RDOMAIN={dom} 数据集文件缺失"})
                    continue
            ds = loaded[dom]
            if ds is None:
                continue
            hit = any(str(x.get("USUBJID", "")) == uid for x in ds)
            if not hit:
                problems.append({"row": i, "message": f"{dom} 中无受试者 {uid}"})
                continue
            if idvar and val:
                if idvar not in (ds[0] if ds else {}):
                    problems.append({"row": i, "message": f"{dom} 缺 IDVAR 列 {idvar}"})
                elif not any(str(x.get(idvar, "")) == val and
                             str(x.get("USUBJID", "")) == uid for x in ds):
                    problems.append({"row": i,
                                     "message": f"{dom} {idvar}={val} 记录不存在（{uid}）"})
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description="SDTM CM/DS/SV 映射 + RELREC/EPOCH（本地）")
    ap.add_argument("--raw-dir", help="raw 输入目录（cm.csv/ds.csv/sv.csv）")
    ap.add_argument("--dm-csv", help="sdtm_dm.csv 路径（提供则推导 EPOCH）")
    ap.add_argument("--out-dir", default="out/sdtm", help="映射输出目录")
    ap.add_argument("--check-relrec", help="relrec.csv 路径（RELREC 校验模式）")
    ap.add_argument("--data-dir", help="RELREC 校验用 sdtm_*.csv 目录")
    ap.add_argument("--report", help="RELREC 校验结果 JSON 输出路径")
    args = ap.parse_args(argv)

    if args.check_relrec:
        if not args.data_dir or not os.path.isdir(args.data_dir):
            print("ERROR --check-relrec 需配 --data-dir（sdtm_*.csv 目录）", file=sys.stderr)
            return 2
        problems = check_relrec(_read_csv(args.check_relrec), args.data_dir)
        print(f"[relrec] 校验完成：问题 {len(problems)} 处")
        for p in problems:
            print(f"  row {p['row']}: {p['message']}")
        if args.report:
            with open(args.report, "w", encoding="utf-8") as f:
                json.dump({"problems": problems, "n_checked_rows": 0},
                          f, ensure_ascii=False, indent=2)
        return 1 if problems else 0

    if not args.raw_dir:
        ap.error("--raw-dir 或 --check-relrec 必填其一")
    if not os.path.isdir(args.raw_dir):
        print(f"ERROR --raw-dir 不存在: {args.raw_dir}", file=sys.stderr)
        return 2
    dm_index = None
    if args.dm_csv:
        if not os.path.exists(args.dm_csv):
            print(f"ERROR --dm-csv 不存在: {args.dm_csv}", file=sys.stderr)
            return 2
        dm_index = load_dm_index(_read_csv(args.dm_csv))
    os.makedirs(args.out_dir, exist_ok=True)
    total = 0
    for dom in ("CM", "DS", "SV"):
        src = os.path.join(args.raw_dir, f"{dom.lower()}.csv")
        if not os.path.exists(src):
            print(f"[跳过] {dom}: 未找到 {src}")
            continue
        rows, fields = build_domain(dom, _read_csv(src), dm_index)
        dst = os.path.join(args.out_dir, f"sdtm_{dom.lower()}.csv")
        _write_csv(dst, rows, fields)
        print(f"[OK] {dom}: {len(rows)} 行 → {dst}（列: {','.join(fields)}）")
        total += len(rows)
    print(f"[完成] 共 {total} 行，域 CM/DS/SV（EPOCH {'已' if dm_index is not None else '未'}推导）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
