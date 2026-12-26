#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
core_engine.py — CDISC CORE 官方引擎适配层（可选深度校验档）

来源：2026-10-17 CDISC CORE 应用改进方案 P2（方向 D）落地。
2026-12-24 重构：调用方式对齐 cdisc-rules-engine v1.0.0 的真实 CLI。

设计
────
- 内置快速档（sdtm_validate.py）保持工作台默认；本模块提供「CORE 深度校验」可选档。
- 引擎形态：vendored `core.py`（CLI 入口）+ `core_cache/`（规则缓存）。
  PyPI 包 `cdisc-rules-engine` **只是库**，不含 core.py 与 CLI 入口，
  也没有 `__main__`；因此旧版 `python -m cdisc_rules_engine validate` 永远失败。
- 引擎命令（cwd 必须是 core.py 所在目录，引擎按相对路径读 schema/template）：
    python core.py validate -d <data_dir> -ft json -s sdtmig -v 3-4 \
        -of json -o <out> -p disabled -ps <n> --cache <cache_dir> [-dxp define.xml]
- 数据面：CSV → Dataset-JSON 1.1。必须含 `datasetJSONCreationDateTime` 与
  `itemGroupOID`（schema 必填），否则引擎抛 InvalidDatasetFormat 并静默跳过该数据集。
- 规则面：引擎自带 cache（rules.pkl 1114 条，含 sdtmig 3-4）。
- 输出面：读 `<out>.json` 的 `Issue_Details`，映射到工作台 issue schema
  (rule_id / domain / variable / severity / message / message_en / suggestion)。

CLI
───
  python scripts/core_engine.py probe
  python scripts/core_engine.py check --csv <file> --domain DM [--define define.xml]
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import tempfile
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEV_MAP = {"Error": "Error", "Warning": "Warning", "Reject": "Error",
           "Human Review": "Warning"}
DEFAULT_POOL = 4
DEFAULT_TIMEOUT = 1800

_INSTALL_HINT = (
    "CORE 引擎不可用。需要同时具备三件："
    "① 引擎库 pip install cdisc-rules-engine==1.0.0（Python 必须 3.12，3.13/3.14 装不上）；"
    "② vendored core.py 与 scripts/（放在 core_cli/）；"
    "③ 规则缓存 core_cache/（rules.pkl / standards_details.pkl / standards_models.pkl / "
    "variables_metadata.pkl / sdtmct-*.pkl / variable_codelist_maps.pkl / rules_dictionary.pkl）。"
)


def _engine_home() -> str | None:
    """定位 vendored core.py 所在目录（技能端与云端同构：BASE/core_cli）。"""
    cands = []
    env = os.environ.get("CTSDTM_CORE_HOME")
    if env:
        cands.append(env)
    cands.append(os.path.join(BASE, "core_cli"))
    # 服务器部署包（pack_server.py）镜像 ct-sdtm/adapters/coze 与 ct-sdtm/scripts，
    # 不镜像技能根 core_cli，故须把 adapters/coze 下的一份加入候选。
    cands.append(os.path.join(BASE, "adapters", "coze", "core_cli"))
    cands.append(os.path.join(os.path.dirname(BASE), "core_cli"))
    for c in cands:
        if os.path.isfile(os.path.join(c, "core.py")):
            return c
    return None


def _cache_dir() -> str | None:
    """定位规则缓存目录（须含 rules.pkl）。"""
    cands = []
    env = os.environ.get("CTSDTM_CACHE_DIR")
    if env:
        cands.append(env)
    cands.append(os.path.join(BASE, "core_cache"))
    cands.append(os.path.join(BASE, "adapters", "coze", "core_cache"))
    cands.append(os.path.join(os.path.dirname(BASE), "core_cache"))
    for c in cands:
        if os.path.isdir(c) and os.path.isfile(os.path.join(c, "rules.pkl")):
            return c
    return None


def _core_python() -> str:
    """引擎专用解释器：优先 CTSDTM_CORE_PY，否则当前解释器。

    服务器三后端若不是 Python 3.12（cdisc-rules-engine 1.0.0 要求 >=3.12,<3.13），
    须单独建 3.12 venv 并设 CTSDTM_CORE_PY=<venv python>，无需改动后端主环境。
    """
    env = os.environ.get("CTSDTM_CORE_PY")
    if env and os.path.isfile(env):
        return env
    return sys.executable


def _lib_ok(python: str) -> bool:
    """引擎库是否可 import（支持跨解释器探测）。"""
    if os.path.abspath(python) == os.path.abspath(sys.executable):
        try:
            import cdisc_rules_engine  # noqa: F401
            return True
        except Exception:  # noqa: BLE001
            return False
    try:
        r = subprocess.run([python, "-c", "import cdisc_rules_engine"],
                           capture_output=True, timeout=60)
        return r.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def probe() -> dict:
    """探测 CORE 引擎可用性：core_cli/core.py + core_cache/ + cdisc_rules_engine 库。"""
    home = _engine_home()
    cache = _cache_dir()
    py = _core_python()
    lib = _lib_ok(py)
    missing = []
    if not home:
        missing.append("core_cli/core.py")
    if not cache:
        missing.append("core_cache/rules.pkl")
    if not lib:
        missing.append("cdisc_rules_engine in %s (pip install cdisc-rules-engine==1.0.0, Python 3.12)" % py)
    if missing:
        return {"available": False, "install": _INSTALL_HINT,
                "missing": missing, "engine_home": home, "cache": cache,
                "python": py}
    return {"available": True, "how": "vendored core.py + core_cache",
            "core_py": os.path.join(home, "core.py"), "engine_home": home,
            "cache": cache, "python": py,
            "ruleset": os.path.isdir(cache)}


def csv_to_dataset_json(csv_path: str, domain: str) -> dict:
    """CSV/TSV → Dataset-JSON 1.1（CORE 原生输入）。

    2026-12-24：补 datasetJSONCreationDateTime + itemGroupOID。
    dataset.schema.json 的 required 含这两项，缺失会被引擎判为
    InvalidDatasetFormat（日志只报 “could not be read”，不提示缺字段）。
    """
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        sample = f.readline()
        delim = "\t" if "\t" in sample else ","
        f.seek(0)
        rows = list(csv.reader(f, delimiter=delim))
    if not rows:
        raise ValueError("空数据文件")
    header = [h.strip() for h in rows[0]]
    data = [dict(zip(header, r)) for r in rows[1:] if any(c.strip() for c in r)]

    def _isnum(v: str) -> bool:
        try:
            float(v)
            return True
        except ValueError:
            return False

    def dtype(name: str) -> str:
        vals = [d.get(name, "") for d in data[:50]]
        if all(v == "" or _isnum(v) for v in vals):
            return "float" if any("." in v for v in vals) else "integer"
        return "string"

    return {
        "datasetJSONVersion": "1.1",
        "datasetJSONCreationDateTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "studyOID": "SIM",
        "metaDataVersionOID": "MDV.SIM",
        "metaDataRef": "define.xml",
        "itemGroupOID": "IG.%s" % domain,
        "records": len(data),
        "name": domain,
        "label": "%s (uploaded)" % domain,
        "columns": [{"itemOID": "IT.%s" % h, "name": h, "label": h,
                     "dataType": dtype(h)} for h in header],
        "rows": [[d.get(h, "") for h in header] for d in data],
    }


def check(csv_path: str, domain: str, define_path: str | None = None,
          timeout: int = DEFAULT_TIMEOUT, pool_size: int = DEFAULT_POOL) -> dict:
    """跑 CORE validate 并映射到工作台 issue schema。"""
    p = probe()
    if not p["available"]:
        return {"engine": "core", "available": False, "install": p.get("install"),
                "missing": p.get("missing"), "issues": []}

    home = p["engine_home"]
    cache = p["cache"]
    with tempfile.TemporaryDirectory(prefix="core_") as td:
        data_dir = os.path.join(td, "data")
        os.makedirs(data_dir, exist_ok=True)
        # 引擎按文件名首字母判定域，必须用小写域名
        dj = os.path.join(data_dir, "%s.json" % domain.lower())
        with open(dj, "w", encoding="utf-8") as f:
            json.dump(csv_to_dataset_json(csv_path, domain), f, ensure_ascii=False)
        out = os.path.join(td, "result")

        args = [p["python"], os.path.join(home, "core.py"), "validate",
                "-d", data_dir, "-ft", "json",
                "-s", "sdtmig", "-v", "3-4",
                "-of", "json", "-o", out,
                "-p", "disabled", "-ps", str(pool_size),
                "--cache", cache]
        if define_path and os.path.exists(define_path):
            args += ["-dxp", define_path, "-vx", "n"]

        r = subprocess.run(args, cwd=home, capture_output=True, text=True,
                           timeout=timeout)
        report_path = out + ".json"
        report = None
        if os.path.isfile(report_path):
            try:
                with open(report_path, encoding="utf-8") as f:
                    report = json.load(f)
            except Exception:  # noqa: BLE001
                report = None

    if report is None:
        return {"engine": "core", "available": True, "ruleset": True,
                "returncode": r.returncode, "issues": [],
                "error": (r.stderr or r.stdout or "")[-2000:]}

    issues = _map_issues(report, domain)
    meta = report.get("Conformance_Details") or {}
    return {"engine": "core", "available": True, "ruleset": True,
            "returncode": r.returncode,
            "engine_version": meta.get("CORE_Engine_Version"),
            "runtime": meta.get("Total_Runtime"),
            "rules_executed": len(report.get("Rules_Report") or []),
            "issues": issues}


def _map_issues(report: dict, domain: str) -> list:
    """Issue_Details → 工作台 issue schema。

    报告结构（v1.0.0）：Conformance_Details / Dataset_Details / Issue_Summary /
    Issue_Details / Rules_Report。Issue_Details 每项形如：
      {core_id, message, executability, dataset, USUBJID, row, SEQ, variables, values}
    报告不带 severity，按「有 message 即 Error」处理；评估类错误单列 Warning。
    """
    out = []
    for it in report.get("Issue_Details") or []:
        msg = it.get("message") or ""
        vars_ = it.get("variables") or []
        if isinstance(vars_, str):
            vars_ = [vars_]
        is_eval_err = "evaluation error" in msg.lower()
        out.append({
            "rule_id": it.get("core_id") or "CORE",
            "domain": it.get("dataset") or domain,
            "variable": ",".join(str(v) for v in vars_),
            "severity": "Warning" if is_eval_err else "Error",
            "message": msg,
            "message_en": msg,
            "suggestion": "",
            "row": it.get("row") or "",
            "usubjid": it.get("USUBJID") or "",
            "source": "core",
            "executability": it.get("executability") or "",
            "evaluation_error": is_eval_err,
        })
    return out


def to_p21_style(core_issues: list) -> dict:
    """CORE issue 列表 → 本地 P21 风格报告（findings 键与 reviewers_guide 兼容，
    可直接作 --p21-report 输入生成 SDRG/ADRG「发现与解释」素材）。"""
    findings = [{
        "code": it.get("rule_id") or "CORE",
        "severity": it.get("severity") or "Error",
        "dataset": it.get("domain") or "",
        "variable": it.get("variable") or "",
        "message": it.get("message_en") or it.get("message") or "",
        "detail": it.get("suggestion") or "",
        "usubjid": it.get("usubjid") or "",
    } for it in core_issues]
    from collections import Counter
    by_sev = Counter(f["severity"] for f in findings)
    return {
        "findings": findings,
        "summary": {k: v for k, v in by_sev.items()},
        "total": len(findings),
        "meta": {"source": "cdisc-rules-engine (CORE) via core_engine.py",
                 "standard": "SDTMIG 3.4", "generated": time.strftime("%Y-%m-%d")},
    }


def main():
    import argparse
    ap = argparse.ArgumentParser(description="CORE 深度校验适配层")
    ap.add_argument("cmd", choices=["probe", "check", "to-p21-json"])
    ap.add_argument("--csv")
    ap.add_argument("--domain", default="DM")
    ap.add_argument("--define")
    ap.add_argument("--report", help="CORE 报告 JSON（to-p21-json 输入）")
    ap.add_argument("-o", "--out", help="输出路径（默认 stdout）")
    a = ap.parse_args()
    if a.cmd == "probe":
        print(json.dumps(probe(), ensure_ascii=False, indent=1))
    elif a.cmd == "check":
        if not a.csv:
            sys.exit("[ERR] check 需要 --csv")
        print(json.dumps(check(a.csv, a.domain, a.define), ensure_ascii=False, indent=1))
    else:
        if not a.report:
            sys.exit("[ERR] to-p21-json 需要 --report <core 报告 JSON>")
        rep = json.load(open(a.report, encoding="utf-8"))
        issues = rep.get("issues") if isinstance(rep, dict) else rep
        styled = to_p21_style(issues or [])
        if a.out:
            json.dump(styled, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("[OK] %s（%d findings；可作 reviewers_guide --p21-report 输入）"
                  % (a.out, len(styled["findings"])))
        else:
            print(json.dumps(styled, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()