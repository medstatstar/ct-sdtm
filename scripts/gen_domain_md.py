#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_domain_md.py — 从 references/domains/*.json 批量生成 agent 可读域知识页 (*.md)。

与现有 ae.md / dm.md / lb.md / vs.md 结构一致，但内容从 JSON 派生，
不包含人工整理的 Source/Mapping 经验、问题处理细节、跨域关联——这些需后续
在 P0 核心域（DS/EX/CM/SV/MH/EG/IE）上人工补充。

维护工具，不入业务结果链（ct-base §2 / AGENTS.md §2）。

用法：
  python scripts/gen_domain_md.py                    # 仅生成缺失的 .md
  python scripts/gen_domain_md.py --force            # 全部覆盖（含已有）
  python scripts/gen_domain_md.py --domains ds ex cm # 仅生成指定域
  python scripts/gen_domain_md.py --dry-run          # 预览不写入
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
from _refs import ref_path
DOMAINS_DIR = os.path.join(SKILL_DIR, "references", "domains")  # .md 本地文档写目标固定外层
CT_PATH = ref_path("ct_codelists.json")

# ──────────────── 加载受控术语 ────────────────
_CT_CACHE = None

def load_ct():
    global _CT_CACHE
    if _CT_CACHE is not None:
        return _CT_CACHE
    if not os.path.isfile(CT_PATH):
        _CT_CACHE = {}
        return _CT_CACHE
    with open(CT_PATH, encoding="utf-8") as f:
        data = json.load(f)
    _CT_CACHE = data.get("by_variable", {}) or data.get("by_codelist", {})
    return _CT_CACHE


def ct_values(var_name):
    """获取变量的 CT 枚举值列表（最多 6 项）。"""
    ct = load_ct()
    vals = ct.get(var_name, [])
    if not vals:
        return ""
    if len(vals) <= 6:
        return "{" + ", ".join(str(v) for v in vals) + "}"
    return "{" + ", ".join(str(v) for v in vals[:6]) + ", ...}"


# ──────────────── 域关系映射（来源 + 跨域关联） ────────────────
# 静态映射：域 → 常见来源 CRF 页面 / 系统
DOMAIN_SOURCE_HINT = {
    "DS": "CRF 筛选/入组/中止/完成页面 + 随机化系统（IVRS/IWRS）",
    "EX": "CRF 暴露/给药记录页面",
    "CM": "CRF 合并用药记录页面",
    "SV": "CRF 访视记录 + 访视计划表",
    "MH": "CRF 病史记录页面",
    "EG": "CRF 心电图测量/判读页面",
    "IE": "CRF 入排标准评估页面",
    "PE": "CRF 体格检查页面",
    "VS": "CRF 生命体征测量页面",
    "LB": "中心实验室（Central Lab）或本地实验室",
    "AE": "CRF AE 页面 / RDBS AE 模块",
    "DM": "CRF 筛选/入组页面 + 随机化系统（IVRS/IWRS）",
    "FA": "CRF 发现事件记录（跨域关联）",
}

# 域 → 常见跨域关联
DOMAIN_CROSS_REFS = {
    "DS": [("DM", "DTHFL ↔ DSDECOD", "死亡记录双向一致"),
          ("AE", "AE 死亡记录 ↔ DS", "AEOUT=死亡时须有 DS 记录"),
          ("SV", "末次访视 ↔ DS 完成", "访视完成与处置记录一致")],
    "EX": [("DM", "USUBJID 外键引用", "受试者须在 DM 中存在"),
          ("AE", "暴露时间窗 ↔ AE 发生", "时间逻辑合理"),
          ("SV", "暴露日期 ↔ 访视日期", "访视时间窗内暴露")],
    "CM": [("DM", "USUBJID 外键引用", "受试者须在 DM 中存在"),
          ("AE", "AE 合并用药 ↔ CM 记录", "AECONTRT=Y 时须有 CM"),
          ("SV", "用药日期 ↔ 访视日期", "访视时间窗内用药")],
    "SV": [("DM", "USUBJID 外键引用", "受试者须在 DM 中存在"),
          ("EX", "访视日期 ↔ 暴露日期", "暴露发生在访视期间"),
          ("LB", "访视日期 ↔ 采样日期", "访视时间窗内采样")],
    "MH": [("DM", "USUBJID 外键引用", "受试者须在 DM 中存在"),
          ("AE", "病史 ↔ 不良事件关联", "既往病史可能影响 AE 判断"),
          ("CM", "病史 → 合并用药", "如高血压→降压药")],
    "EG": [("DM", "USUBJID 外键引用", "受试者须在 DM 中存在"),
          ("SV", "测量日期 ↔ 访视日期", "访视时间窗内测量"),
          ("AE", "QT 延长 → AE 关联", "严重 QT 延长可能触发 AE")],
    "IE": [("DM", "入排结论 → DM.ARMCD", "筛选成功受试者进入 DM"),
          ("DS", "筛选失败 → DS", "筛选失败须有 DS 记录"),
          ("SV", "入组日期 → 基线访视", "入组后首次访视为基线")],
    "PE": [("DM", "USUBJID 外键引用", "受试者须在 DM 中存在"),
          ("SV", "检查日期 ↔ 访视日期", "访视时间窗内检查"),
          ("AE", "体格检查异常 → AE 关联", "异常发现可能触发 AE")],
}

# 默认跨域关联生成器
def default_cross_refs(domain_code, var_names):
    """基于变量名推断跨域关联。"""
    refs = []
    if "USUBJID" in var_names:
        refs.append(("DM", "USUBJID 外键引用", "受试者须在 DM 中存在"))
    if any(v in var_names for v in ["SVSTDTC", "SVENDTC", "VISIT", "VISITNUM"]):
        refs.append(("SV", "VISIT + VISITNUM 关联", "访视须在 SV 中存在"))
    if any(v in var_names for v in ["AESEQ", "AETERM"]):
        refs.append(("AE", "跨域关联键", "RELREC 记录完整"))
    return refs


# ──────────────── 变量分类 ────────────────
def classify_variable(v):
    """按角色分组变量。"""
    role = v.get("role", "")
    if role == "Identifier":
        return "identifier"
    if role == "Topic":
        return "topic"
    if role == "Sequence":
        return "sequence"
    if role == "Timing":
        return "timing"
    if "Qualifier" in role or role == "Synonym":
        return "qualifier"
    return "other"


# ──────────────── Markdown 生成 ────────────────
def generate_md(domain_code, force=False):
    """为一个域生成 Markdown 知识页。"""
    json_path = os.path.join(DOMAINS_DIR, domain_code.lower() + ".json")
    md_path = os.path.join(DOMAINS_DIR, domain_code.lower() + ".md")

    if not os.path.isfile(json_path):
        return None, f"JSON not found: {json_path}"

    if os.path.isfile(md_path) and not force:
        return None, "MD already exists (use --force to overwrite)"

    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    domain_code_upper = domain_code.upper()
    name = data.get("name") or domain_code_upper
    name_en = data.get("name_en") or name
    cls = data.get("class") or ""
    desc_zh = data.get("description") or ""
    desc_en = data.get("description_en") or ""
    keys = data.get("keys") or ["STUDYID", "DOMAIN", "USUBJID"]
    output_cols = data.get("output_columns") or []
    variables = data.get("variables", [])

    ct_data = load_ct()

    # 变量分组
    id_vars = [v for v in variables if classify_variable(v) == "identifier"]
    topic_vars = [v for v in variables if classify_variable(v) == "topic"]
    seq_vars = [v for v in variables if classify_variable(v) == "sequence"]
    timing_vars = [v for v in variables if classify_variable(v) == "timing"]
    qualifier_vars = [v for v in variables if classify_variable(v) in ("qualifier", "other")]
    req_vars = [v for v in variables if v.get("core") == "Req"]
    exp_vars = [v for v in variables if v.get("core") == "Exp"]

    # 构建变量契约表
    all_var_names = [v["name"] for v in variables]
    var_contract_rows = []
    for v in variables:
        vn = v["name"]
        role = v.get("role", "")
        vtype = v.get("type", "")
        core = v.get("core", "")
        ct = ct_values(vn)
        desc_short = v.get("description", "")
        if desc_short:
            desc_short = desc_short[:60].rstrip() + ("…" if len(v.get("description", "")) > 60 else "")
        var_contract_rows.append(f"| {vn} | {role} | {vtype} | {core} | {ct or desc_short} |")

    # 找出 output_columns 中的核心域变量（排除通用标识符）
    domain_specific = [c for c in output_cols if c not in ("STUDYID", "DOMAIN", "USUBJID")]

    # 来源提示
    source_hint = DOMAIN_SOURCE_HINT.get(domain_code_upper, f"CRF {name_en} 记录页面")

    # 跨域关联
    cross_refs = DOMAIN_CROSS_REFS.get(domain_code_upper, [])
    if not cross_refs:
        cross_refs = default_cross_refs(domain_code_upper, all_var_names)

    # 组装 Markdown
    lines = []
    lines.append(f"# {domain_code_upper} Domain 公共判断知识页（SDTMIG v3.4）")
    lines.append("")
    lines.append(f"> agent 可读的语义知识页。引擎数据来源：`{domain_code.lower()}.json`。"
                 f"本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。")
    lines.append(f"> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。")
    lines.append("")

    # 1. 公共范围
    lines.append("## 1. 公共范围")
    lines.append("")
    if desc_zh:
        lines.append(f"- {name}（{name_en}）域 — {desc_zh}")
    if desc_en:
        lines.append(f"- 英文全称：{desc_en}")
    lines.append(f"- CDTM 分类：{cls} 类")
    if keys:
        lines.append(f"- 主键：{', '.join(keys)}")
    lines.append(f"- 变量数：{len(variables)}（Req={len(req_vars)}, Exp={len(exp_vars)}）")
    lines.append("")

    # 2. Source / Mapping 原则
    lines.append("## 2. Source / Mapping 原则")
    lines.append("")
    lines.append(f"| 项目 | 说明 |")
    lines.append(f"|---|---|")
    lines.append(f"| 来源 | {source_hint} |")
    lines.append(f"| 主域变量 | {', '.join(domain_specific[:10])}{' ...' if len(domain_specific) > 10 else ''} |")
    lines.append("")

    # 3. 变量契约
    lines.append("## 3. 变量契约")
    lines.append("")
    lines.append("| 变量 | 角色 | 类型 | Core | 取值 / CT |")
    lines.append("|---|---|---|---|---|")
    for row in var_contract_rows:
        lines.append(row)
    lines.append("")

    # 4. 补充变量决策
    lines.append("## 4. 补充变量决策")
    lines.append("")
    if timing_vars:
        lines.append(f"- **时间类变量**：{', '.join(v['name'] for v in timing_vars[:5])}"
                     f"{' ...' if len(timing_vars) > 5 else ''}（ISO 8601 格式）")
    if qualifier_vars:
        ct_quals = [v for v in qualifier_vars if ct_values(v["name"])]
        if ct_quals:
            lines.append(f"- **CT 约束变量**：{', '.join(v['name'] for v in ct_quals[:5])}"
                         f"{' ...' if len(ct_quals) > 5 else ''}")
    lines.append(f"- **Exp（期望）变量**：{len(exp_vars)} 个，建议尽量填写")
    lines.append("")

    # 5. 通用派生规则
    lines.append("## 5. 通用派生规则")
    lines.append("")
    lines.append("- **--DTC 时间戳**：优先取 CRF 收集时间，缺失时取数据库录入时间")
    lines.append("- **日期精度处理**：仅有年月 → 补 \"01\"；仅有年 → 补 \"01-01\"")
    if domain_code_upper == "DS":
        lines.append("- **DSCAT**：区分筛选失败（SCREEN FAILURE）、随机化（RANDOMIZATION）、"
                     "完成（COMPLETED）、中止（DISCONTINUED）")
        lines.append("- **DSDECOD + DSTERM**：DSTERM 取自 CRF 原话，DSDECOD 为标准编码")
    lines.append("")

    # 6. 问题处理
    lines.append("## 6. 问题处理")
    lines.append("")
    lines.append("| 问题 | 处理 | 严重级 |")
    lines.append("|---|---|---|")
    lines.append(f"| 必需变量（Req）整列缺失 | Error（{variables[0].get('name','?')} 等缺失时不可提交） | Error |")
    lines.append("| CT 取值不在枚举内 | 标记为 Warning 并提示正确取值范围 | Warning |")
    lines.append("| 键组合重复 | Error（主键唯一性违反） | Error |")
    lines.append("| 日期不符合 ISO 8601 | 尝试归一化，失败则标记 Warning | Warning |")
    lines.append("")

    # 7. 验证要求（三层）
    lines.append("## 7. 验证要求")
    lines.append("")
    lines.append("### 第一层：Dataset 内容")
    if req_vars:
        lines.append(f"- 必需变量（Req）：{', '.join(v['name'] for v in req_vars)}")
    lines.append("- CT 取值必须在枚举范围内")
    lines.append("")
    lines.append("### 第二层：Source 追溯")
    lines.append("- raw 记录数 ↔ domain 记录数 + reject 数 + 筛选逻辑")
    lines.append("")
    lines.append("### 第三层：跨域一致性")
    if cross_refs:
        for ref_domain, ref_type, ref_point in cross_refs[:3]:
            lines.append(f"- 与 {ref_domain} 关联：{ref_point}")
    lines.append("")

    # 8. Original / QC
    lines.append("## 8. Original / QC 实现差异")
    lines.append("")
    lines.append("- **Original**：从 raw → SDTM 正向映射（`sdtm_build.py` 主路径）")
    lines.append("- **QC**：从 raw + 标准证据独立复算，不依赖 Original 代码路径")
    lines.append("- **QC 比较点**：记录数、关键字段取值一致性、跨域关联完整性")
    lines.append("- **允许差异范围**：仅浮点精度（如有数值变量），其余字段须完全一致")
    lines.append("")

    # 9. 相关 Domain 关联
    lines.append("## 9. 相关 Domain 关联")
    lines.append("")
    lines.append("| 关联域 | 关联方式 | 检查要点 |")
    lines.append("|---|---|---|")
    for ref_domain, ref_type, ref_point in cross_refs[:5]:
        lines.append(f"| {ref_domain}（{ref_domain}） | {ref_type} | {ref_point} |")
    lines.append("")

    return "\n".join(lines), None


def main():
    import argparse
    ap = argparse.ArgumentParser(description="批量生成域知识 Markdown")
    ap.add_argument("--force", action="store_true", help="覆盖已有 .md")
    ap.add_argument("--domains", nargs="+", help="指定域代码（如 ds ex cm）")
    ap.add_argument("--dry-run", action="store_true", help="预览不写入")
    args = ap.parse_args()

    # 收集待处理域
    if args.domains:
        domain_codes = [d.lower() for d in args.domains]
    else:
        domain_codes = []
        for f in sorted(os.listdir(DOMAINS_DIR)):
            if f.endswith(".json") and f != "label_zh.json":
                domain_codes.append(f[:-5])

    generated = 0
    skipped = 0
    errors = []

    for dc in domain_codes:
        content, err = generate_md(dc, force=args.force)
        if err:
            if "already exists" in err:
                skipped += 1
            else:
                errors.append(f"  {dc.upper()}: {err}")
            continue

        md_path = os.path.join(DOMAINS_DIR, dc + ".md")
        if args.dry_run:
            print(f"[dry-run] {dc.upper()} → {md_path} ({len(content)} chars)")
        else:
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"✓ {dc.upper()} → {md_path}")
            generated += 1

    print(f"\n总计：{generated} 生成, {skipped} 跳过（已有）, {len(errors)} 错误")
    if errors:
        print("\n".join(errors))


if __name__ == "__main__":
    main()
