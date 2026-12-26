#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sdtm_lineage_bundle.py -- 产出 ct-sdtm-lineage-bundle.json（CRF→SDTM 血缘交接）。

契约真源：ct-base/references/lineage_contract.md v1.0（schema=ct-lineage-bundle/1.0）
流水线口径：ct-base/references/dm_pipeline_contract.md（两 gate 横切）

补齐契约 §4 中 ct-sdtm 段的 🔴 待实现，使「CRF 字段改 → 影响哪张 ADaM/TFL」
的全链路血缘在首段闭合。节点 ID 严格遵循四层规范：
    CRF:<PAGE>.<FIELD>  →  SDTM:<DOMAIN>.<VAR>

输入：mapping_spec.json（Raw/CRF 列别名 → SDTM 变量映射规格，见 references/mapping_spec.json）
输出：ct-sdtm-lineage-bundle.json（仅元数据，禁止任何受试者级取值）

依赖：仅 Python 标准库。零联网、零受试者值外传。
用法：
    python scripts/sdtm_lineage_bundle.py --self-test
    python scripts/sdtm_lineage_bundle.py --spec references/mapping_spec.json \
        --out out/ct-sdtm-lineage-bundle.json --producer ct-sdtm@2.9.0
"""
import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys

SCHEMA = "ct-lineage-bundle/1.0"
CONTRACT_VERSION = "1.0"
NODE_RE = re.compile(r"^(CRF|SDTM|ADAM|TFL):[A-Za-z0-9_.=:-]+$")
_CLEAN_RE = re.compile(r"[^A-Z0-9_]")
_ALIAS_MAX = 8  # 每个 SDTM 变量最多取前 8 个别名，避免 bundle 膨胀

__all__ = ["build_bundle", "validate_bundle", "compute_digest"]


def _norm_field(raw):
    """规范原始字段名为大写 [A-Z0-9_]，空则回退 UNKNOWN。"""
    s = _CLEAN_RE.sub("_", str(raw).upper()).strip("_")
    return s or "UNKNOWN"


def _sha256_meta(obj):
    payload = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_bundle(spec, producer="ct-sdtm@2.9.0", source=None):
    """从 mapping_spec.json 构建 CRF→SDTM 血缘 bundle。

    spec 形态：{ "<DOMAIN>": { "<SDTM_VAR>": ["alias1", "alias2", ...] }, ... }
    跳过 "metadata" 等非域键（值非 dict 或键非全大写域名）。
    """
    if not isinstance(spec, dict):
        raise ValueError("spec must be a dict")
    nodes = set()
    edges = []
    seen_edges = set()
    for domain, varmap in sorted(spec.items()):
        if not isinstance(domain, str) or not re.fullmatch(r"[A-Z]{2,8}", domain):
            continue
        if not isinstance(varmap, dict):
            continue
        sdtm_node = "SDTM:%s.%s"
        for var, aliases in sorted(varmap.items()):
            if not isinstance(var, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", var):
                continue
            dst = sdtm_node % (domain, var)
            nodes.add(dst)
            if isinstance(aliases, str):
                aliases = [aliases]
            if not isinstance(aliases, list):
                continue
            for alias in aliases[:_ALIAS_MAX]:
                field = _norm_field(alias)
                # 以目标域作为 CRF PAGE 分组，别名作为 FIELD（契约示例 CRF:VS.VSSTRESN）
                src = "CRF:%s.%s" % (domain, field)
                nodes.add(src)
                e = (src, dst)
                if e not in seen_edges:
                    seen_edges.add(e)
                    edges.append({"src": src, "dst": dst, "kind": "maps_to"})
    bundle = {
        "schema": SCHEMA,
        "contract_version": CONTRACT_VERSION,
        "producer": producer,
        "layer": "SDTM",
        "generated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": source or {"mapping_spec": "references/mapping_spec.json"},
        "nodes": sorted(nodes),
        "edges": edges,
        "value_level": [],
    }
    bundle["lineage_digest"] = compute_digest(bundle)
    return bundle


def compute_digest(bundle):
    """纯元数据指纹 sha256（域/变量/别名/层序），不含任何 cell.value。"""
    meta = {
        "producer": bundle.get("producer"),
        "layer": bundle.get("layer"),
        "nodes": bundle.get("nodes", []),
        "edges": bundle.get("edges", []),
    }
    return _sha256_meta(meta)


def validate_bundle(bundle):
    """按契约 §2/§3 校验，返回错误列表（空列表=通过）。"""
    errs = []
    if bundle.get("schema") != SCHEMA:
        errs.append("schema 不符: %r" % bundle.get("schema"))
    if bundle.get("layer") != "SDTM":
        errs.append("layer 应为 SDTM: %r" % bundle.get("layer"))
    nodes = bundle.get("nodes") or []
    edges = bundle.get("edges") or []
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return errs + ["nodes/edges 必须为数组"]
    node_set = set(nodes)
    layer_rank = {"CRF": 0, "SDTM": 1, "ADAM": 2, "TFL": 3}
    for n in nodes:
        if not isinstance(n, str) or not NODE_RE.match(n):
            errs.append("非法节点 ID: %r" % (n,))
    for e in edges:
        src, dst = e.get("src"), e.get("dst")
        for tag, nid in (("src", src), ("dst", dst)):
            if nid not in node_set:
                errs.append("%s 未出现在 nodes: %r" % (tag, nid))
        if not (isinstance(src, str) and isinstance(dst, str)):
            continue
        s_layer, d_layer = src.split(":", 1)[0], dst.split(":", 1)[0]
        if s_layer not in layer_rank or d_layer not in layer_rank:
            continue
        if layer_rank[d_layer] <= layer_rank[s_layer]:
            errs.append("层序非递增: %s -> %s" % (src, dst))
    if bundle.get("value_level"):
        errs.append("value_level 必须为空（禁止受试者级取值）")
    return errs


def self_test():
    spec = {
        "DM": {"AGE": ["age", "age_years"], "SEX": ["sex", "gender"]},
        "AE": {"AETERM": ["aeterm", "term"]},
        "metadata": {"description": "should be skipped"},
    }
    b = build_bundle(spec, producer="ct-sdtm@test")
    assert validate_bundle(b) == [], validate_bundle(b)
    assert "CRF:DM.AGE" in b["nodes"] and "SDTM:DM.AGE" in b["nodes"]
    assert b["lineage_digest"].startswith("sha256:")
    assert b["layer"] == "SDTM"
    assert any(e["src"] == "CRF:AE.TERM" and e["dst"] == "SDTM:AE.AETERM" for e in b["edges"])
    # 非法层序应被捕获
    bad = {"schema": SCHEMA, "layer": "SDTM", "nodes": ["SDTM:DM.AGE", "CRF:DM.AGE"],
           "edges": [{"src": "SDTM:DM.AGE", "dst": "CRF:DM.AGE"}], "value_level": []}
    assert validate_bundle(bad), "逆向边应报错"
    print("sdtm_lineage_bundle self-test: PASS (nodes=%d edges=%d)" %
          (len(b["nodes"]), len(b["edges"])))
    return 0


def main():
    ap = argparse.ArgumentParser(description="产出 ct-sdtm-lineage-bundle.json")
    ap.add_argument("--spec", default="references/mapping_spec.json")
    ap.add_argument("--out", default="out/ct-sdtm-lineage-bundle.json")
    ap.add_argument("--producer", default="ct-sdtm@2.9.0")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    bundle = build_bundle(spec, producer=a.producer,
                          source={"mapping_spec": os.path.basename(a.spec)})
    errs = validate_bundle(bundle)
    if errs:
        print("[FAIL] bundle 校验失败: " + "; ".join(errs), file=sys.stderr)
        return 2
    out_dir = os.path.dirname(os.path.abspath(a.out))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(bundle, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("[OK] %s (layer=%s nodes=%d edges=%d digest=%s)" % (
        a.out, bundle["layer"], len(bundle["nodes"]), len(bundle["edges"]),
        bundle["lineage_digest"][:22]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
