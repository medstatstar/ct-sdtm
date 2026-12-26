#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ct-sdtm 原生引擎单入口（V2 /run 方言 A 调用）。

设计纪律：
  - 只加载 ct-sdtm 自身的引擎模块（scripts/ 与 adapters/coze/），
    V2 后端不再跨技能读取统一镜像 handler；
  - 入参沿用工作台现有 action/params 形态；
  - 引擎不可用返回明确 error，不静默降级、不伪造结果。
"""
from __future__ import annotations

import os
import sys
from typing import Any, Dict

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
_SKILL = os.path.dirname(_SCRIPTS)
_COZE_SRC = os.path.join(_SKILL, "adapters", "coze", "src")
_COZE_SCRIPTS = os.path.join(_SKILL, "adapters", "coze", "scripts")
# 注意：不得把技能目录永久插入 sys.path（会遮蔽 V2 后端自身的同名包）。
# 运行期按需 import 一律走 _call_file 的临时路径 + 恢复。

ACTIONS = (
    "mapping_files", "map_ct_check", "validate", "compare", "ct_check",
    "core_deep", "config_lint", "domain_info", "list_domains", "reviewers_guide",
    "dataset_preview",
)


def _err(reason: str) -> Dict[str, Any]:
    return {"status": "error", "error": reason}


def _import_dataset_viewer():
    """临时把本引擎 scripts/ 挂入 sys.path 加载共享件 dataset_viewer，用后恢复。

    背景：V2 后端 native_engines 加载本模块后会恢复 sys.path，函数内直接
    import dataset_viewer 会 ImportError（ct-base §21 外部端契约）。
    """
    added = _SCRIPTS not in sys.path
    if added:
        sys.path.insert(0, _SCRIPTS)
    try:
        import dataset_viewer as dv
    finally:
        if added:
            try:
                sys.path.remove(_SCRIPTS)
            except ValueError:
                pass
    return dv


def _domain_info(params: dict) -> Dict[str, Any]:
    dom = str(params.get("domain") or "").strip().upper()
    refs = os.path.join(_SKILL, "references", "domains")
    if not dom:
        return _err("domain 缺失")
    path = os.path.join(refs, dom.lower() + ".md")
    if not os.path.isfile(path):
        return _err("未知域: %s" % dom)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    return {"status": "ok", "domain": dom, "chars": len(text),
            "preview": text[:1200]}


def _list_domains(params: dict) -> Dict[str, Any]:
    refs = os.path.join(_SKILL, "references", "domains")
    if not os.path.isdir(refs):
        return _err("域参考目录缺失")
    codes = sorted(
        os.path.splitext(f)[0].upper()
        for f in os.listdir(refs)
        if f.endswith(".md") and not f.startswith("_")
    )
    return {"status": "ok", "domains": codes, "total": len(codes)}


def _call_file(path: str, func: str, params: dict, module_name: str,
               extra_dirs=()) -> Dict[str, Any]:
    """按绝对路径加载技能自身模块并单次调用；sys.path 调用后恢复。"""
    import importlib.util

    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        return _err("引擎模块无法加载: %s" % os.path.basename(path))
    saved = list(sys.path)
    try:
        # 隔离：移除其他技能留下的 scripts/ 目录，避免 p21_check 等同名模块串味。
        _all_skills = os.path.dirname(_SKILL) + os.sep
        sys.path[:] = [p for p in sys.path
                       if not (p.startswith(_all_skills)
                               and (p.endswith(os.sep + "scripts")
                                    or p.endswith(os.sep + "src")))]
        for d in extra_dirs:
            if os.path.isdir(d) and d not in sys.path:
                sys.path.insert(0, d)
        # 清理其他技能已缓存的同名模块（p21_check 等）
        for _name, _mod in list(sys.modules.items()):
            _file = str(getattr(_mod, "__file__", "") or "")
            if _file.startswith(_all_skills) and not any(
                    _file.startswith(d) for d in extra_dirs):
                sys.modules.pop(_name, None)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fn = getattr(mod, func, None)
        if not callable(fn):
            return _err("引擎入口缺失: %s::%s" % (os.path.basename(path), func))
        return fn(params)
    finally:
        sys.path[:] = saved


def _load_ext(action: str, params: dict) -> Dict[str, Any]:
    """调用技能自身的扩展引擎（映射/校验/比较/CT 等），不污染后端 sys.path。"""
    dirs = (_COZE_SRC, _COZE_SCRIPTS, _SCRIPTS)
    ext = {
        "mapping_files": "run_mapping_files",
        "map_ct_check": "run_map_ct_check",
        "validate": "run_validate",
        "compare": "run_compare",
        "ct_check": "run_ct_check",
        "reviewers_guide": "run_reviewers_guide",
    }
    func = ext.get(action)
    if not func:
        return _err("action 未实现: %s" % action)
    return _call_file(os.path.join(_COZE_SRC, "ext_engine.py"), func, params,
                      "_ct_sdtm_ext_" + action, dirs)


def _core_deep(params: dict) -> Dict[str, Any]:
    """与工作台同契约的 CORE 深度检查（引擎缺失时 available=false，不伪造结果）。"""
    import csv as _csv
    import importlib.util
    import io as _io
    import shutil
    import tempfile

    domain = str(params.get("domain") or "DM").upper()
    text = str(params.get("csv") or "")
    if not text.strip():
        return {"status": "error", "error": "csv is empty"}
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ct_sdtm_core_engine", os.path.join(_SCRIPTS, "core_engine.py"))
    if spec is None or spec.loader is None:
        return {"status": "ok", "engine": "core", "available": False,
                "install": "core_engine 无法加载"}
    mod = importlib.util.module_from_spec(spec)
    saved = list(sys.path)
    tmpdir = tempfile.mkdtemp(prefix="core_req_")
    try:
        _all_skills = os.path.dirname(_SKILL) + os.sep
        sys.path[:] = [p for p in sys.path
                       if not (p.startswith(_all_skills)
                               and (p.endswith(os.sep + "scripts")
                                    or p.endswith(os.sep + "src")))]
        for d in (_SCRIPTS, _COZE_SCRIPTS):
            if d not in sys.path:
                sys.path.insert(0, d)
        spec.loader.exec_module(mod)
        csv_path = os.path.join(tmpdir, domain + ".csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        define_path = None
        dx = str(params.get("define_xml") or "").strip()
        if dx:
            define_path = os.path.join(tmpdir, "define.xml")
            with open(define_path, "w", encoding="utf-8") as fh:
                fh.write(dx)
        try:
            res = mod.check(csv_path, domain, define_path)
        except Exception as exc:  # noqa: BLE001
            res = {"engine": "core", "available": False,
                   "install": "CORE 运行异常: %s" % type(exc).__name__}
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
        sys.path[:] = saved
    res.setdefault("status", "ok")
    res.setdefault("engine", "core")
    res.setdefault("issues", [])
    return res


def _apply_scope(params: dict, result: Dict[str, Any]) -> Dict[str, Any]:
    """V2 引擎内追加 Tier2/3 scope 检查（服务端唯一实现，无本地降级）。

    2026-11-27 完整迁移：scope=source/submission 不再由工作台本地执行。
    Tier1 issues 原样保留，Tier2/3 由 scripts/scope_check.py::run_scope 追加；
    模块不可用返回显式 error，不静默退回仅 Tier1。
    """
    if not isinstance(result, dict):
        return result
    if not isinstance(result.get("issues"), list):
        return result  # fix=true 返回 fixed_csv/fixes，scope 不适用
    scoped = _call_file(
        os.path.join(_SCRIPTS, "scope_check.py"), "run_scope",
        {
            "scope": params.get("scope"),
            "csv": params.get("csv"),
            "raw_csv": params.get("raw_csv"),
            "domain": params.get("domain"),
            "studyid": params.get("studyid"),
            "define_xml": params.get("define_xml"),
            "artifacts": params.get("artifacts"),
            "issues": result.get("issues"),
        },
        "_ct_sdtm_scope_check", (_SCRIPTS,))
    if not isinstance(scoped, dict) or scoped.get("status") == "error":
        reason = scoped.get("error") if isinstance(scoped, dict) else "unknown"
        return _err("scope_check 不可用: %s" % reason)
    if isinstance(scoped.get("issues"), list):
        result["issues"] = scoped["issues"]
    if isinstance(scoped.get("scope"), dict):
        result["scope"] = scoped["scope"]
    return result


def _config_lint(params: dict) -> Dict[str, Any]:
    return _call_file(os.path.join(_COZE_SRC, "engine.py"), "run_config_lint", params,
                      "_ct_sdtm_config_lint", (_COZE_SRC, _COZE_SCRIPTS, _SCRIPTS))


def _dataset_preview(params: dict) -> Dict[str, Any]:
    """核对视图（§21 dataset_viewer 六条语义纪律）：二进制 .xpt/.sas7bdat 内存直读。

    入参：files=[{name, b64}|{name, csv}]；可选 where / cols / limit / raw_values / encoding。
    出参：views[] 与 dataset_payload 同构 {meta, columns, rows, missing_counts[, raw_rows]}。
    与 mapping_files 的 b64 双模不同：本 action **不落盘**，直接内存字节读取。
    """
    files = params.get("files")
    if not isinstance(files, list) or not files:
        return _err("缺少 files（需 [{name, b64}|{name, csv}]）")
    try:
        dv = _import_dataset_viewer()
    except ImportError:
        return _err("核对视图需要 ct-base 共享件 dataset_viewer.py（技能包不完整）")
    views = []
    for item in files:
        if not isinstance(item, dict):
            continue
        name = os.path.basename(str(item.get("name") or ""))
        b64 = str(item.get("b64") or "")
        csv_text = item.get("csv")
        if not b64 and csv_text is None:
            return _err("数据集 %s 缺少 b64 或 csv 载荷" % (name or "(空)"))
        raw_payload = b64 if b64 else str(csv_text).encode("utf-8")
        try:
            view = dv.dataset_payload(
                raw_payload, name,
                encoding=str(params.get("encoding") or "auto"),
                where=params.get("where"),
                cols=([c.strip() for c in str(params["cols"]).split(",")]
                      if params.get("cols") else None),
                limit=int(params.get("limit") or 100),
                raw_values=bool(params.get("raw_values")),
                user_missing=True)
        except ValueError as exc:
            return _err("%s：%s" % (name or "(空)", str(exc)[:200]))
        except Exception as exc:  # noqa: BLE001
            return _err("%s 读取失败：%s: %s"
                        % (name or "(空)", type(exc).__name__, str(exc)[:160]))
        views.append({'name': name, 'payload': view})
    if not views:
        return _err("没有可解析的二进制数据集")
    return {"status": "ok", "views": views,
            "summary": {"n_datasets": len(views),
                        "rows": sum(int(v["payload"]["meta"].get("row_count") or 0)
                                    for v in views)}}


def run_envelope(envelope: dict) -> Dict[str, Any]:
    if not isinstance(envelope, dict):
        return _err("信封应为 JSON 对象")
    action = str(envelope.get("action") or "")
    if action not in ACTIONS:
        return _err("未知 action：%s" % action)
    params = envelope.get("params") or {}
    if not isinstance(params, dict):
        return _err("params 应为对象")
    try:
        if action == "list_domains":
            result = _list_domains(params)
        elif action == "domain_info":
            result = _domain_info(params)
        elif action == "config_lint":
            result = _config_lint(params)
        elif action == "core_deep":
            result = _core_deep(params)
        elif action == "dataset_preview":
            result = _dataset_preview(params)
        else:
            result = _load_ext(action, params)
        # Tier2/3 scope 统一在 V2 引擎内执行（2026-11-27 完整迁移）
        if action in ("validate", "core_deep") and isinstance(result, dict):
            result = _apply_scope(params, result)
    except Exception:  # noqa: BLE001
        return _err("引擎执行失败: %s" % action)
    if isinstance(result, dict):
        result.setdefault("engine", "sdtm-native")
        result.setdefault("engine_version", "2.9.0")
    return result


if __name__ == "__main__":
    import json
    json.dump(run_envelope(json.load(sys.stdin)), sys.stdout, ensure_ascii=False, indent=2)
