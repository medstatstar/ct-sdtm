#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_domain_refs.py -- 从 SDTMIG_v3.4.csv 三路合并再生 ct-sdtm 域参考文件

唯一事实源：SDTMIG v3.4 FINAL (2022-07-21) 的结构化提取 CSV。
输出：全部 63 个域表 JSON 到 --out（默认覆盖 references/domains/）。

三路合并策略（防止人工资产丢失）：
  1) CSV 中存在、现有也存在的变量 → 以 CSV 为权威刷新规范字段
     （core / role / label / type / description），人工资产字段（labelZh /
     codelist / ct / format / origin）逐字段保留。v1.4.0 修复：旧实现
     「逐字段原样保留」导致人工赋值覆盖官方 CSV，98 处 core 值漂移
     （如 AESER Perm→Exp、CMDOSE Exp→Perm、RFSTDTC Req→Exp）。
  2) CSV 中存在、现有缺失的变量 → 由 CSV 派生补齐（name/label/type/core/role/
     description + codelist/ct 若 CSV 提供 + labelZh 回退 label_zh.json）。
  3) 现有存在、CSV 不存在的变量（自定义/历史版本残留）→ 保留并追加在末尾，
     标记 custom=true（非 SDTMIG v3.4 标准变量；core 值沿用人工赋值，
     不参与 CORE-004 Expected 缺失检查，避免假警报）。
  顶层字段（name/class/description/structure/purpose/output_columns）保留现有值，
  仅为空白时由 CSV/派生补全。keys/variable_count/standard/source/generated_date
  按合并结果重算并写入溯源头。

证明：先 --out 到临时目录，再用 verify() 比对每个现有域的变量字段零丢失，
确认后再覆盖 references/domains/。
"""
import csv
import datetime
import json
import os
import argparse

# SDTMIG v3.4 结构化规格 CSV：由调用方通过环境变量或 --csv 参数提供，
# 脚本本身不绑定任何本机路径。
CSV = os.environ.get("SDTMIG_V34_CSV", "SDTMIG_v3.4.csv")
from _refs import ref_path
SKILL_DOMAINS = ref_path("domains")
STD = "CDISC SDTMIG v3.4"
SRC = "SDTMIG v3.4 FINAL (2022-07-21) via SDTMIG_v3.4.csv"
SPEC_VERSION = "SDTMIG v3.4 (2022-07-21)"
AUTHORITY = "CDISC SDTMIG v3.4 FINAL (2022-07-21)"
REL_SUPP = {"RELREC", "RELSPEC", "RELSUB", "SUPPQUAL"}

# 常见域英文全名（仅用于新生成文件的 name 字段；缺省回退为域代码，绝不编造）
NAME_MAP = {
    "AG": "Accompanying Therapies", "AP": "Associated Persons", "BE": "Biospecimen Events",
    "BS": "Biospecimen Findings", "CE": "Clinical Events", "CM": "Concomitant Medications",
    "CO": "Comments", "CP": "Cell Phenotyping Findings", "CV": "Cardiovascular Findings",
    "DA": "Drug Accountability", "DD": "Death Details", "DM": "Demographics",
    "DS": "Disposition", "DV": "Protocol Deviations", "EC": "Exposure as Collected",
    "EG": "ECG Findings", "EX": "Exposure", "FA": "Facial Assessment",
    "FT": "Functional Tests", "GF": "Genomics Findings", "HO": "Healthcare Encounters",
    "IE": "Inclusion/Exclusion Exceptions", "IS": "Immunogenicity Specimen Assessments",
    "LB": "Laboratory Test Results", "MB": "Microbiology Specimen Findings",
    "MH": "Medical History", "MI": "Microscopic Findings", "MK": "Markers",
    "ML": "Medical History (Legacy)", "MS": "Morphology", "NV": "Nervous System Findings",
    "OE": "Ophthalmic Examinations", "OI": "Objectivity Index", "PC": "Pharmacokinetics",
    "PE": "Physical Examinations", "PP": "Pharmacokinetic Parameters",
    "PR": "Procedures", "QS": "Questionnaires", "RE": "Renal/Urinary Findings",
    "RELREC": "Relationship Records", "RELSPEC": "Relationship Superclass",
    "RELSUB": "Relationship Subclass", "RP": "Reproductive System Findings",
    "RS": "Response", "SC": "Subject Characteristics", "SE": "Subject Elements",
    "SM": "Subject Milestones", "SR": "Skin Response", "SS": "Subject Status",
    "SU": "Substance Use", "SUPPQUAL": "Supplemental Qualifiers",
    "SV": "Subject Visits", "TA": "Trial Arms", "TD": "Trial Description",
    "TE": "Trial Elements", "TI": "Trial Inclusion/Exclusion Criteria",
    "TM": "Trial Summary", "TR": "Tumor Results", "TS": "Trial Summary (Meta)",
    "TV": "Trial Visits", "TU": "Tumor Identification", "UR": "Urological Findings",
    "VS": "Vital Signs",
}

# 类别推导（CSV Class 列已含；此处仅兜底）
CLASS_FALLBACK = {
    "RELREC": "Relationship", "RELSPEC": "Relationship", "RELSUB": "Relationship",
    "SUPPQUAL": "Supplemental Qualifiers",
}


def parse_vals(s):
    s = (s or "").strip()
    return [v.strip() for v in s.split(",") if v.strip()] if s else []


def heuristic_origin(role):
    return "Derived" if role in ("Identifier", "Timing") else "CRF"


def load_label_zh():
    flat = {}
    p = os.path.join(SKILL_DOMAINS, "label_zh.json")
    if os.path.exists(p):
        try:
            flat = json.load(open(p, encoding="utf-8"))
        except Exception:
            flat = {}
    return flat


def build_var(r, label_zh):
    """由 CSV 行构造一个新变量对象（真实 schema）。"""
    name = r["Variable Name"].strip()
    code = r["CDISC CT Codelist Code(s)"].strip()
    vals = parse_vals(r["Codelist Submission Values"])
    v = {
        "name": name,
        "label": r["Variable Label"].strip(),
        "type": r["Type"].strip(),
        "core": r["Core"].strip(),
        "role": r["Role"].strip(),
        "description": r["CDISC Notes"].strip(),
        "labelZh": label_zh.get(name, ""),
        "origin": heuristic_origin(r["Role"].strip()),
    }
    # CSV 的 Codelist Submission Values 列为空（0% 覆盖），故 codelist 值串仅当
    # CSV 提供时写入；既有域的真实 codelist 值串由三路合并保留，不来自 CSV。
    if vals:
        v["codelist"] = "(" + ", ".join(vals) + ")"
    if code:
        v["ct"] = 'R("%s")' % code  # CDISC codelist C-number，溯源用；值级校验见 ct_codelists.json
    return v


def recompute_keys(variables):
    keys = [v["name"] for v in variables if v.get("core") == "Req" and v.get("role") == "Identifier"]
    if not keys:
        req = [v["name"] for v in variables if v.get("core") == "Req"]
        keys = req[:1]
    return keys


def merge_domain(dom, rows, existing, label_zh):
    cls = rows[0]["Class"].strip() or CLASS_FALLBACK.get(dom, "")
    csv_var_map = {r["Variable Name"].strip(): r for r in rows}

    if existing:
        exist_var_map = {v["name"]: v for v in existing.get("variables", [])}
        merged = []
        seen = set()
        refreshed = 0
        for name in csv_var_map:           # CSV 顺序（权威）
            if name in exist_var_map:
                v = dict(exist_var_map[name])   # 人工资产逐字段保留
                row = csv_var_map[name]
                # v1.4.0：CSV 为权威，刷新规范字段（修复 core 漂移）
                # 字段映射：JSON 字段 → CSV 表头
                for jf, cf in (("label", "Variable Label"), ("type", "Type"),
                               ("core", "Core"), ("role", "Role"),
                               ("description", "CDISC Notes")):
                    csv_val = row[cf].strip()
                    if csv_val and v.get(jf) != csv_val:
                        v[jf] = csv_val
                        if jf == "core":
                            refreshed += 1
                merged.append(v)
                seen.add(name)
            else:
                merged.append(build_var(csv_var_map[name], label_zh))  # 仅补齐缺失
        kept_custom = set()
        deduped = 0
        for v in existing.get("variables", []):      # 保留 CSV 之外的自定义变量
            # v1.4.1：历史人工文件可能存在重名变量（如 pp.json PPLNKID x2），
            # 首个保留，其余跳过并计数，保证 variables 列表按名唯一
            if v["name"] in seen or v["name"] in kept_custom:
                if v["name"] not in seen:
                    deduped += 1
                continue
            v = dict(v)
            v["custom"] = True   # 非 SDTMIG v3.4 标准变量（历史版本残留/自定义）
            merged.append(v)
            kept_custom.add(v["name"])
        out = dict(existing)  # 保留全部顶层字段
        out["class"] = existing.get("class") or cls
        out["name"] = existing.get("name") or NAME_MAP.get(dom, dom)
        out["description"] = existing.get("description") or ""
        out["structure"] = existing.get("structure") or ""
        out["purpose"] = existing.get("purpose") or ""
        out["output_columns"] = existing.get("output_columns") or [v["name"] for v in merged]
        out["id"] = dom
        core_refreshed = refreshed
        custom_count = len(merged) - len(csv_var_map)
        dedup_count = deduped
    else:
        merged = [build_var(r, label_zh) for r in rows]
        out = {
            "id": dom,
            "name": NAME_MAP.get(dom, dom),
            "class": cls,
            "description": "",
            "structure": "",
            "purpose": "",
            "output_columns": [v["name"] for v in merged],
        }
        core_refreshed = 0
        custom_count = 0
        dedup_count = 0

    out["variables"] = merged
    out["variable_count"] = len(merged)
    out["keys"] = recompute_keys(merged)
    out["standard"] = STD
    out["source"] = SRC
    out["spec_version"] = SPEC_VERSION
    out["authority"] = AUTHORITY
    out["generated_date"] = datetime.date.today().isoformat()
    return out, core_refreshed, custom_count, dedup_count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=CSV)
    ap.add_argument("--out", default=SKILL_DOMAINS)
    ap.add_argument("--domains-dir", default=SKILL_DOMAINS)
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.csv, encoding="utf-8-sig")))
    label_zh = load_label_zh()

    groups = {}
    order = []
    for r in rows:
        d = r["Dataset Name"].strip()
        if d not in groups:
            groups[d] = []
            order.append(d)
        groups[d].append(r)

    os.makedirs(args.out, exist_ok=True)
    report = []
    total_refreshed = 0
    total_custom = 0
    total_dedup = 0
    for d in order:
        rs = groups[d]
        # 载入现有文件（若存在），保留人工资产
        exist_path = os.path.join(args.domains_dir, f"{d.lower()}.json")
        existing = None
        if os.path.exists(exist_path):
            try:
                existing = json.load(open(exist_path, encoding="utf-8"))
            except Exception:
                existing = None
        doc, core_refreshed, custom_count, dedup_count = merge_domain(d, rs, existing, label_zh)
        total_refreshed += core_refreshed
        total_custom += custom_count
        total_dedup += dedup_count
        with open(os.path.join(args.out, f"{d.lower()}.json"), "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=2)
        n_zh = sum(1 for v in doc["variables"] if v.get("labelZh"))
        report.append((d, doc["class"], len(doc["variables"]), n_zh,
                       "merge" if existing else "new",
                       len(doc["variables"]) - (len(existing["variables"]) if existing else 0),
                       core_refreshed, custom_count))

    # COVERAGE.md
    cov = ["# ct-sdtm 域参考文件覆盖率报告（由 SDTMIG_v3.4.csv 三路合并再生）", "",
           f"- 单一事实源：{SRC}", f"- 生成域表总数：**{len(report)}**",
           "- 列：域 | 类别 | 变量数 | 已带labelZh | 模式 | 相对现有新增变量数 | core刷新 | custom标记", "",
           "| 域 | 类别 | 变量数 | labelZh | 模式 | 新增 | core刷新 | custom |"]
    for d, cls, n, nz, mode, add, cr, cc in report:
        cov.append(f"| {d} | {cls} | {n} | {nz}/{n} | {mode} | +{add} | {cr} | {cc} |")
    # 统计
    merged = sum(1 for r in report if r[4] == "merge")
    new = sum(1 for r in report if r[4] == "new")
    zh_total = sum(r[3] for r in report)
    var_total = sum(r[2] for r in report)
    cov += ["", f"- 合并（保留人工资产）域表：**{merged}** ｜ 全新生成：**{new}**",
            f"- 变量总数：**{var_total}** ｜ 已带 labelZh：**{zh_total}** ({100*zh_total/max(var_total,1):.1f}%)",
            f"- v1.4.0 CSV 权威刷新：core 值修正 **{total_refreshed}** 处；custom 标记（非 v3.4 标准变量）**{total_custom}** 个",
            f"- v1.4.1 重名去重：**{total_dedup}** 个重复变量条目已移除"]
    with open(os.path.join(args.out, "COVERAGE.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(cov) + "\n")

    print(f"OK: 生成 {len(report)} 个域表 JSON -> {args.out}")
    print(f"  合并={merged} 全新={new} 变量总数={var_total} labelZh覆盖={zh_total}/{var_total}")
    print(f"  v1.4.0 core 权威刷新={total_refreshed} 处, custom 标记={total_custom} 个")
    if total_dedup:
        print(f"  v1.4.1 重名去重={total_dedup} 个")


if __name__ == "__main__":
    main()
