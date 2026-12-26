#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ct_versioned_library.py — 版本化本地受控术语库（带 c-code）(ct-sdtm · C 项 · 纯本地零联网)

定位：把 CT 从「过窄内置表」重构为 versioned JSON（SDTMIG v3.4 + CT 包版本键），
支持：
  1. 内置保守基线子集（NY/SEX 等，c-code 逐条标注 verified；未经核实的 c-code 留空，
     全库标注 ⚠官方核实——CT 包更新需人工确认，不自动联网）。
  2. --import <官方 CT 包 JSON>：把 CDISC CT 包（Terminology 导出）合入为新的版本键，
     保留 codelist c-code 与逐条目 c-code（兼容常见键名拼写）。
  3. --save <json>：把 versioned 库落盘（references/ct_versioned_library.json），
     供 term_check.py 等以 --ct 方式消费。
  4. --check <codelist> --value <v> [--ct-version V] [--ct <json 覆盖>]：离线校验。

CLI:
  python scripts/ct_versioned_library.py --list-versions
  python scripts/ct_versioned_library.py --list
  python scripts/ct_versioned_library.py --show NY
  python scripts/ct_versioned_library.py --check NY --value Y
  python scripts/ct_versioned_library.py --import pkg.json --version-key SDTMCT-2024-xx --save refs.json
退出码：--check 命中 0 / 未命中 1 / 参数错误 2。
"""
import argparse
import json
import os
import sys

STD = "SDTMIG v3.4"

# ---- 内置基线子集（c-code verified=false 的条目表示待官方核实，不编造） ----
BASELINE = {
    "NY": {"c_code": "C66742", "name": "No Yes Response", "extensible": False,
           "terms": {"Y": {"name": "Yes", "c_code": "C49487", "verified": True},
                     "N": {"name": "No", "c_code": "C49488", "verified": True},
                     "U": {"name": "Unknown", "c_code": "", "verified": False}}},
    "SEX": {"c_code": "C66731", "name": "Sex", "extensible": False,
            "terms": {"F": {"name": "Female", "c_code": "C16576", "verified": True},
                      "M": {"name": "Male", "c_code": "C20197", "verified": True},
                      "U": {"name": "Unknown", "c_code": "", "verified": False}}},
}

VERSIONED_CT = {
    "schema": "ct_versioned_library/1.0",
    "standard": STD,
    "note": "本地版本化 CT 库；c-code verified=false 表示待官方核实（⚠官方核实）；"
            "CT 包更新需人工 --import，默认离线锁定。",
    "active_version": "local-baseline-v3.4",
    "codelists_by_version": {
        "local-baseline-v3.4": BASELINE,
    },
    "extensibility": {
        "local-baseline-v3.4": {k: v.get("extensible", False) for k, v in BASELINE.items()},
    },
}


def _pick(d, *keys):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return ""


def import_package(ct, pkg, version_key):
    """CDISC CT 包 JSON → 新版本键（兼容多键名拼写；保留 c-code）。"""
    cls = {}
    ext = {}
    for cl in pkg.get("codelists", []):
        code = str(_pick(cl, "code", "c_code", "codelist_code"))
        name = str(_pick(cl, "name", "codelist_name", "alias"))
        extensible = str(_pick(cl, "extensible", "isExtensible")).lower() in ("true", "yes", "1")
        sub = str(_pick(cl, "submissionValue", "submit", "shortName", "alias")) or name
        key = sub or name or code
        if not key:
            continue
        terms = {}
        items = cl.get("codelist_items") or cl.get("codelistItems") or cl.get("items") or []
        for it in items:
            tc = str(_pick(it, "code", "c_code", "conceptId"))
            tsub = str(_pick(it, "submissionValue", "submit", "submission_value"))
            tname = str(_pick(it, "name", "value", "preferredTerm", "definition"))
            if not tsub:
                continue
            terms[tsub] = {"name": tname, "c_code": tc, "verified": bool(tc)}
        if not terms:
            continue
        cls[key] = {"c_code": code, "name": name, "extensible": extensible, "terms": terms}
        ext[key] = extensible
    if not cls:
        raise ValueError("CT 包中未解析到任何 codelist（键名不兼容？）")
    ct["codelists_by_version"][version_key] = cls
    ct["extensibility"][version_key] = ext
    return len(cls), sum(len(v["terms"]) for v in cls.values())


def load_ct(path=None):
    if not path:
        return json.loads(json.dumps(VERSIONED_CT))
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check_term(ct, codelist, value, version=None):
    ver = version or ct.get("active_version")
    cls = ct.get("codelists_by_version", {}).get(ver, {})
    entry = cls.get(codelist)
    if entry is None:
        return {"ok": False, "reason": f"codelist {codelist} 不存在于版本 {ver}"}
    t = entry["terms"].get(str(value).strip())
    return {"ok": t is not None, "version": ver, "codelist": codelist,
            "codelist_c_code": entry.get("c_code", ""),
            "extensible": entry.get("extensible", False),
            "term": t or None}


def main(argv=None):
    ap = argparse.ArgumentParser(description="版本化本地受控术语库（带 c-code，离线）")
    ap.add_argument("--ct", help="versioned CT JSON 路径（覆盖内置基线）")
    ap.add_argument("--list-versions", action="store_true")
    ap.add_argument("--list", action="store_true", help="列出激活版本的 codelist")
    ap.add_argument("--show", help="显示某 codelist 详情（含 c-code）")
    ap.add_argument("--check", help="校验目标 codelist")
    ap.add_argument("--value", help="--check 的提交值")
    ap.add_argument("--ct-version", help="指定版本键（默认 active_version）")
    ap.add_argument("--import", dest="imp", help="CDISC CT 包 JSON（本地文件）")
    ap.add_argument("--version-key", help="--import 的版本键")
    ap.add_argument("--save", help="合并后 versioned JSON 落盘路径")
    ap.add_argument("--set-active", help="把某版本设为 active_version 后随 --save 落盘")
    args = ap.parse_args(argv)

    ct = load_ct(args.ct)
    if args.imp:
        if not args.version_key:
            print("ERROR --import 需配 --version-key", file=sys.stderr)
            return 2
        if not os.path.exists(args.imp):
            print(f"ERROR 文件不存在: {args.imp}", file=sys.stderr)
            return 2
        try:
            with open(args.imp, encoding="utf-8") as f:
                pkg = json.load(f)
            n_cl, n_t = import_package(ct, pkg, args.version_key)
        except Exception as e:
            print(f"ERROR --import 失败: {e}", file=sys.stderr)
            return 2
        ct["active_version"] = args.version_key
        print(f"[OK] 已导入 {args.version_key}：{n_cl} 个 codelist / {n_t} 条目"
              f"（⚠官方核实 c-code 后再用于递交）")
    if args.set_active:
        if args.set_active not in ct.get("codelists_by_version", {}):
            print(f"ERROR 版本不存在: {args.set_active}", file=sys.stderr)
            return 2
        ct["active_version"] = args.set_active
    if args.save:
        os.makedirs(os.path.dirname(os.path.abspath(args.save)), exist_ok=True)
        with open(args.save, "w", encoding="utf-8") as f:
            json.dump(ct, f, ensure_ascii=False, indent=2)
        print(f"[OK] versioned CT 库已落盘: {args.save}")

    if args.list_versions:
        for v, cls in ct.get("codelists_by_version", {}).items():
            mark = " (active)" if v == ct.get("active_version") else ""
            print(f"{v}{mark}: {len(cls)} codelists / "
                  f"{sum(len(c['terms']) for c in cls.values())} terms")
        return 0
    ver = args.ct_version or ct.get("active_version")
    cls = ct.get("codelists_by_version", {}).get(ver, {})
    if args.list:
        for k, v in sorted(cls.items()):
            print(f"{k}\t{v.get('c_code','')}\textensible={v.get('extensible')}\t"
                  f"{len(v['terms'])} terms")
        return 0
    if args.show:
        e = cls.get(args.show)
        if e is None:
            print(f"ERROR codelist 不存在: {args.show}（版本 {ver}）", file=sys.stderr)
            return 2
        print(f"{args.show} (c_code={e.get('c_code','')}, extensible={e.get('extensible')})")
        for sub, t in sorted(e["terms"].items()):
            print(f"  {sub}\tc_code={t.get('c_code', '')}\t"
                  f"name={t.get('name', '')}\tverified={t.get('verified')}")
        return 0
    if args.check:
        if args.value is None:
            print("ERROR --check 需配 --value", file=sys.stderr)
            return 2
        r = check_term(ct, args.check, args.value, args.ct_version)
        print(json.dumps(r, ensure_ascii=False))
        if not r["ok"]:
            return 1
        return 0
    if not (args.imp or args.save or args.list_versions or args.list or args.show):
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
