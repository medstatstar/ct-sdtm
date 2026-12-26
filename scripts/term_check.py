#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
term_check.py -- SDTM 受控术语本地校验（B 档·本地·零联网）

对标参考（2026-08-29 增量）：cdm-mcp-server（CDASHIG v2.3 / SDTMIG v3.4
受控术语校验）、cdisc-org/cdisc-rules-engine CORE（规则引擎按受控术语字典
核查取值）。此处以纯 Python 标准库实现**常用 SDTM 受控术语的取值校验**，
内置 CDISC 公开受控术语的高频子集（SEX/RACE/ETHNIC/SEXU/AGEU/COUNTRY/
VISITNUM/AETOXGR/AEREL/AESEV/AEACN/DOMAIN 等），支持自定义 codelist JSON
增量覆盖（新增取值/整表替换），零联网、不出域。

输入：CSV（首行表头）或 JSON（[{var: val, ...}]）单数据集；--var 指定校验
变量；--domain 指定域以启用域级默认（如 AE 的 AETOXGR/AESEV/AEREL）。
输出：违规行号 + 变量 + 取值 + 期望 codelist + 建议；exit 0 无违规 / 1 有违规。

用法示例：
  python term_check.py --input dm.csv --var SEX
  python term_check.py --input ae.json --domain AE
  python term_check.py --input dm.csv --var RACE --codelist my_terms.json
  python term_check.py --list                 # 列出内置受控术语表
  python term_check.py --input ae.csv --domain AE --strict   # Warning 也判失败

注：借鉴 P21 受控术语的「可扩展性二分」——closed 码表脱靶值判 Error（exit 1），
extensible 码表脱靶值仅 Warning（不阻断，新增术语合法），可扩展性未标注者 Warning+人工核实。
"""
import argparse
import csv
import json
import os
import sys

# ---------------------------------------------------------------- codelist
# CDISC 公开受控术语（SDTMIG 常用高频子集；发布时值级以 CDISC Library 为准，
# 本地内置为离线兜底字典，允许 --codelist 覆盖/扩展）
BUILTIN_CODELISTS = {
    "DOMAIN": [
        "DM", "CO", "AE", "CE", "DS", "EC", "EX", "FA", "HO", "LB", "MH",
        "ML", "PC", "PE", "PP", "PR", "QS", "RS", "SC", "SS", "SR", "SU",
        "TF", "TI", "TV", "VS", "AE", "CM", "DD", "DV", "EG", "IE", "IS",
        "MB", "MS", "OI", "PK", "RE", "RP", "SB", "TA", "TX", "UR",
    ],
    "SEX": ["M", "F", "U", "UNDIFFERENTIATED"],
    "SEXU": ["M", "F", "U", "UNDIFFERENTIATED"],
    "RACE": [
        "AMERICAN INDIAN OR ALASKA NATIVE", "ASIAN", "BLACK OR AFRICAN AMERICAN",
        "NATIVE HAWAIIAN OR OTHER PACIFIC ISLANDER", "WHITE",
        "MULTIPLE", "UNKNOWN", "NOT REPORTED", "OTHER",
    ],
    "ETHNIC": ["HISPANIC OR LATINO", "NOT HISPANIC OR LATINO", "UNKNOWN", "NOT REPORTED"],
    "AGEU": ["YEARS", "MONTHS", "WEEKS", "DAYS", "HOURS", "MINUTES", "SECONDS"],
    "VISITNUM": [],  # 数值型域，不校验取值但标记为 numeric
    "AETOXGR": ["1", "2", "3", "4", "5"],
    "AESEV": ["MILD", "MODERATE", "SEVERE"],
    "AEREL": ["NOT RELATED", "UNLIKELY RELATED", "POSSIBLY RELATED", "PROBABLY RELATED", "RELATED"],
    "AEACN": ["DOSE NOT CHANGED", "DOSE REDUCED", "DOSE INTERRUPTED", "DRUG WITHDRAWN", "NOT APPLICABLE", "UNKNOWN"],
    "AEOUT": ["RECOVERED/RESOLVED", "RECOVERING/RESOLVING", "NOT RECOVERED/NOT RESOLVED",
              "RECOVERED/RESOLVED WITH SEQUELAE", "FATAL", "UNKNOWN"],
    "COUNTRY": [
        "USA", "CAN", "GBR", "DEU", "FRA", "ITA", "ESP", "CHN", "JPN", "KOR",
        "AUS", "BRA", "MEX", "IND", "RUS", "ZAF", "NLD", "BEL", "CHE", "SWE",
        "NOR", "DNK", "FIN", "POL", "TUR", "ISR", "SGP", "HKG", "TWN", "NZL",
    ],
    "SEV": ["MILD", "MODERATE", "SEVERE", "LIFE-THREATENING", "DEATH"],
    "DOSEFRM": [
        "TABLET", "CAPSULE", "INJECTION", "INFUSION", "CREAM", "OINTMENT",
        "PATCH", "SYRUP", "SUSPENSION", "SOLUTION", "POWDER", "GRANULE",
        "DROPS", "SPRAY", "SUPPOSITORY", "OTHER",
    ],
    "DOSU": ["mg", "mg/kg", "mg/m2", "ug", "g", "mL", "IU", "U"],
    "EPOCH": ["SCREENING", "TREATMENT", "FOLLOW-UP", "RUN-IN", "WASHOUT", "POST-TREATMENT"],
    # 数值型标记（codelist 为空 + _NUMERIC=True 时仅做非空/可解析校验）
    "_NUMERIC": {"VISITNUM", "AESEQ", "AESTDY", "AEENDY", "LBSEQ", "VSSEQ"},
}

# 域 → 默认校验变量映射（仅当 --domain 且未指定 --var 时启用）
DOMAIN_DEFAULT_VARS = {
    "DM": ["SEX", "RACE", "ETHNIC", "COUNTRY", "AGEU"],
    "AE": ["AETOXGR", "AESEV", "AEREL", "AEACN", "AEOUT"],
    "EX": ["DOSEFRM", "DOSU"],
    "DS": ["EPOCH"],
}


def _normalize(v):
    if v is None:
        return ""
    s = str(v).strip()
    return s.upper()


def _codelist_ok(value, codelist, numeric):
    """取值是否合规：数值域检查可解析；codelist 域做大小写不敏感包含匹配。"""
    if value is None:
        return False
    s = str(value).strip()
    if s == "":
        return False
    if numeric:
        try:
            float(s)
            return True
        except ValueError:
            return False
    return _normalize(s) in {_normalize(c) for c in codelist}


def load_rows(path):
    """读取 CSV 或 JSON 数据集，返回 (表头列表或 None, 行字典列表)。"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and "rows" in data:
            rows = data["rows"]
        elif isinstance(data, list):
            rows = data
        else:
            raise ValueError("JSON 输入须为行数组或 {rows: [...]}")
        if not rows:
            return None, []
        return list(rows[0].keys()), rows
    # 默认按 CSV 处理（含 .csv / .txt / 无扩展名）
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = [dict(r) for r in reader]
    if not rows:
        return None, []
    return list(rows[0].keys()), rows


def _near_hint(value, codelist, max_dist=2, top=2):
    """CT 近似值建议（v1.4.2 B3）：编辑距离 ≤ max_dist 的标准术语提示。

    输出形如 "（是否指 'SEVERE'？）"，无近似候选返回空串。仅提示不改判。
    """
    v = str(value or '').strip().upper()
    if not v or not codelist:
        return ''
    cands = []
    for term in codelist:
        t = str(term).strip().upper()
        if not t or t == v:
            continue
        d = _edit_distance(v, t)
        # 短值放宽到 1，长值允许 2（避免噪声）
        lim = 1 if len(v) <= 4 else max_dist
        if d <= lim:
            cands.append((d, t))
    if not cands:
        return ''
    cands.sort(key=lambda x: (x[0], x[1]))
    return '（是否指 %s？）' % ' / '.join("'%s'" % t for _, t in cands[:top])


def _edit_distance(s1, s2):
    """Levenshtein 距离（自实现，零依赖）。"""
    if s1 == s2:
        return 0
    if not s1:
        return len(s2)
    if not s2:
        return len(s1)
    prev = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1, 1):
        cur = [i]
        for j, c2 in enumerate(s2, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (0 if c1 == c2 else 1)))
        prev = cur
    return prev[-1]


def check_variable(rows, var, codelist, numeric, label, severity="ERROR"):
    """校验单变量，返回违规列表 [(row_no, var, value, label, severity)]。

    v1.4.2：空值不判违规（缺失值属 Required/Permissible 规则职责，CT 层只判
    「有值但不合规」），避免把缺失误报为术语脱靶。
    """
    findings = []
    for i, row in enumerate(rows, start=2):  # 行号从 2 起（表头占 1）
        val = row.get(var)
        if val is None or str(val).strip() == '':
            continue
        if not _codelist_ok(val, codelist, numeric):
            findings.append((i, var, "" if val is None else str(val), label, severity))
    return findings


from _refs import ref_path  # 镜像单源化：coze 侧参考数据回退 adapters/coze/references/

CT_LIB_PATH = ref_path('ct_codelists.json')


def list_ct_versions(path=None):
    """列出可用 CT 版本（v1.4.2 B1）。

    返回 {'active': <版本ID>, 'versions': [{id, name, description, released, active}]}。
    文件缺失 / 无版本化块时返回 {'active': None, 'versions': []}。
    """
    p = path or CT_LIB_PATH
    try:
        lib = json.load(open(p, encoding='utf-8'))
    except Exception:
        return {'active': None, 'versions': []}
    meta = lib.get('metadata', {})
    active = meta.get('active_version')
    versions = []
    for v in (meta.get('versions') or []):
        if not isinstance(v, dict):
            continue
        versions.append({
            'id': v.get('id') or v.get('version_id'),
            'name': v.get('name', ''),
            'description': v.get('description', ''),
            'released': v.get('released', ''),
            'active': (v.get('id') or v.get('version_id')) == active,
        })
    return {'active': active, 'versions': versions}


def load_ct_library(ct_version=None, path=None):
    """加载 CT 库（版本感知，v1.4.2 B1 抽取为可复用函数）。

    返回 (codelists, ext_status, active_version, used_version)：
      codelists      {变量名: [允许值...]}（内置 BUILTIN_CODELISTS 打底）
      ext_status     {变量名(大写): 'closed'|'extensible'|'unknown'}
      active_version metadata.active_version
      used_version   实际加载的版本 ID（ct_version 优先，回退 active，再回退顶层）
    """
    codelists = dict(BUILTIN_CODELISTS)
    ext_status = {}
    active_version = None
    used_version = None
    p = path or CT_LIB_PATH
    if not os.path.exists(p):
        return codelists, ext_status, active_version, used_version
    try:
        lib = json.load(open(p, encoding='utf-8'))
        meta = lib.get('metadata', {})
        active_version = meta.get('active_version')
        used_version = ct_version or active_version
        ver_data = lib.get('codelists_by_version', {}).get(used_version, {})
        if ver_data:
            for k, v in ver_data.get('by_variable', {}).items():
                if isinstance(v, list) and len(v) >= 2:
                    codelists[k] = v
            for k, m in ver_data.get('extensibility', {}).items():
                ext_status[k.upper()] = m.get('status')
        else:
            used_version = None      # 未命中版本化块 → 顶层兼容兜底
            for k, v in lib.get('by_variable', {}).items():
                if isinstance(v, list) and len(v) >= 2:
                    codelists[k] = v
            for k, m in lib.get('extensibility', {}).items():
                ext_status[k.upper()] = m.get('status')
    except Exception:
        pass
    return codelists, ext_status, active_version, used_version


def check_rows(rows, vars_to_check, ct_version=None, custom_codelist=None,
               codelist_path=None):
    """结构化 CT 校验（v1.4.2 B1，供 API / CLI 共用）。

    返回 {'errors': [...], 'notices': [...], 'infos': [...],
          'activeVersion':..., 'usedVersion':...}；
    每条 finding = {row, variable, value, label, severity, hint}。
    """
    codelists, ext_status, active_version, used_version = load_ct_library(ct_version)
    if custom_codelist and codelist_path:
        try:
            extra = json.load(open(codelist_path, encoding='utf-8'))
            for k, v in extra.items():
                if not (k.startswith('_') and k == '_NUMERIC'):
                    codelists[k] = v
        except Exception:
            pass
    numeric_vars = codelists.get('_NUMERIC', set())
    errors, notices, infos = [], [], []
    for var in vars_to_check:
        cl = codelists.get(var) or codelists.get(var.upper())
        if cl is None:
            infos.append({'row': 0, 'variable': var, 'value': '',
                          'label': '<无字典>', 'severity': 'INFO', 'hint': ''})
            continue
        label = '受控术语 %s' % var.upper()
        sev = ext_status.get(var.upper())
        severity = 'NOTICE' if sev in ('extensible', 'unknown') else 'ERROR'
        # _NUMERIC 为「数值型变量名集合」，此处须做成员判定（非整集当真值）
        numeric = var.upper() in numeric_vars
        for row_no, var2, val, lbl, s in check_variable(rows, var, cl, numeric,
                                                        label, severity):
            item = {'row': row_no, 'variable': var2, 'value': val, 'label': lbl,
                    'severity': s, 'hint': _near_hint(val, cl)}
            (errors if s == 'ERROR' else notices).append(item)
    return {'errors': errors, 'notices': notices, 'infos': infos,
            'activeVersion': active_version, 'usedVersion': used_version}


def build_adjudication_list(errors, notices, infos, codelists, ext_status):
    """「歧义即停」人工裁决清单（v2.4.0 P1-2，ct-base §22.1）。

    把所有非阻断性歧义（NOTICE：可扩展/未知扩展性码表新值；INFO：无字典变量）
    集中到单一出口，输出结构化裁决清单——AI 不自行判定，交人工拍板。
    对标 CDISC 2026 AI 挑战开源投稿的「口径含糊 → 提交人工确认」纪律。

    返回 [{'row','variable','value','kind','extensibility','candidates',
           'hint','decision'}]，decision 恒为 'PENDING'（人工填 APPROVED/
           REJECTED/MAPPED）。
    """
    items = []
    for row_no, var, val, label, _sev in notices:
        ext = ext_status.get(var.upper(), 'unknown')
        items.append({
            'row': row_no, 'variable': var, 'value': val,
            'kind': 'NOTICE', 'extensibility': ext,
            'candidates': _near_hint(val, codelists.get(var.upper())),
            'hint': ('可扩展码表新值——人工确认是否提交/是否受控'
                     if ext == 'extensible'
                     else '扩展性未标注——人工核实码表属性后判定'),
            'decision': 'PENDING',
        })
    for row_no, var, val, label in infos:
        items.append({
            'row': row_no, 'variable': var, 'value': val,
            'kind': 'INFO', 'extensibility': '',
            'candidates': '', 'hint': label, 'decision': 'PENDING',
        })
    return items


def main():
    ap = argparse.ArgumentParser(description="SDTM 受控术语本地校验（零联网）")
    ap.add_argument("--input", help="输入数据集（CSV 或 JSON）")
    ap.add_argument("--var", action="append", default=[], help="校验变量（可多次）")
    ap.add_argument("--domain", help="域代码（启用域级默认变量，如 AE）")
    ap.add_argument("--codelist", help="自定义 codelist JSON（{'TERM': ['v1','v2'], ...}，整表覆盖或新增）")
    ap.add_argument("--list", action="store_true", help="列出内置受控术语表并退出")
    ap.add_argument("--strict", action="store_true", help="Warning 也视为失败（exit 1）")
    ap.add_argument("--adjudication-out", dest="adjudication_out", default=None,
                    help="「歧义即停」人工裁决清单输出路径（JSON，v2.4.0 §22.1）；"
                         "未指定时若有 NOTICE/INFO 歧义则自动写到输入文件同目录 adjudication_needed.json")
    ap.add_argument("--ct-version", default=None, help="CT 版本 ID（如 SDTMIG-3.4-2022），不指定则用激活版本 / 顶层兼容")
    ap.add_argument("--list-versions", action="store_true", help="列出可用的 CT 版本并退出")
    args = ap.parse_args()

    codelists = dict(BUILTIN_CODELISTS)

    # v4.1 CT 版本化：--ct-version 指定版本；未指定则用 metadata.active_version
    # 回退；顶层 by_variable/extensibility 为兼容兜底（与最新版本同步）。
    _ct_path = ref_path('ct_codelists.json')
    _ext_status = {}  # 变量(大写) -> 可扩展性 status (closed|extensible|unknown)
    _active_version = None
    if os.path.exists(_ct_path):
        try:
            _ctlib = json.load(open(_ct_path, encoding='utf-8'))
            _meta = _ctlib.get('metadata', {})
            _active_version = _meta.get('active_version')

            # 确定要加载的版本
            _version_id = args.ct_version or _active_version
            _ver_data = _ctlib.get('codelists_by_version', {}).get(_version_id, {})

            if _ver_data:
                # 版本化加载：从 codelists_by_version 取 by_variable / extensibility
                for _k, _v in _ver_data.get('by_variable', {}).items():
                    if isinstance(_v, list) and len(_v) >= 2:
                        codelists[_k] = _v
                for _k, _m in _ver_data.get('extensibility', {}).items():
                    _ext_status[_k.upper()] = _m.get('status')
            else:
                # 兼容回退：顶层 by_variable / extensibility
                for _k, _v in _ctlib.get('by_variable', {}).items():
                    if isinstance(_v, list) and len(_v) >= 2:
                        codelists[_k] = _v
                for _k, _m in _ctlib.get('extensibility', {}).items():
                    _ext_status[_k.upper()] = _m.get('status')
        except Exception:
            pass

    if args.codelist:
        with open(args.codelist, encoding="utf-8") as f:
            extra = json.load(f)
        for k, v in extra.items():
            if k.startswith("_") and k in ("_NUMERIC",):
                if isinstance(v, list):
                    codelists.setdefault("_NUMERIC", set())
                    codelists["_NUMERIC"] = codelists["_NUMERIC"] | set(v)
            else:
                codelists[k] = v

    if args.list_versions:
        info = list_ct_versions(_ct_path)
        print("Active version: %s" % (info['active'] or '(none)'))
        if info['versions']:
            print("Available versions:")
            for v in info['versions']:
                tag = " [active]" if v['active'] else ""
                print("  %s%s: %s (%s)" % (v['id'], tag, v['name'], v['description']))
        else:
            print("Available versions: (无版本化块，使用顶层兼容术语表)")
        return 0

    if args.list:
        if _active_version:
            print(f"CT version: {_active_version}")
        for k, v in codelists.items():
            if k == "_NUMERIC":
                continue
            ext = _ext_status.get(k.upper())
            tag = f" [{ext}]" if ext else ""
            print(f"[{k}]{tag} ({len(v)} terms): {', '.join(str(x) for x in v[:20])}"
                  + (" ..." if len(v) > 20 else ""))
        return 0

    if not args.input:
        ap.error("--input 必填（或使用 --list）")

    header, rows = load_rows(args.input)
    if not rows:
        print("OK 数据集为空，无校验项")
        return 0

    vars_to_check = list(args.var)
    if args.domain and not vars_to_check:
        vars_to_check = DOMAIN_DEFAULT_VARS.get(args.domain.upper(), [])

    if not vars_to_check:
        ap.error("请指定 --var 或 --domain")

    all_findings = []
    _cl_map = {}   # v1.4.2 B3：var → 码表值集（供近似值建议）
    for var in vars_to_check:
        if header and var not in header:
            all_findings.append((0, var, "<变量缺失>", "数据集无此变量"))
            continue
        numeric = var.upper() in codelists.get("_NUMERIC", set())
        cl = codelists.get(var.upper())
        if cl is None:
            all_findings.append((0, var, "<无字典>", "内置/自定义均无此变量的受控术语，跳过"))
            continue
        label = f"受控术语 {var.upper()}"
        _sev = _ext_status.get(var.upper())
        # Phase 1.1（P21 Diagnostic 4 档严重级）：
        #   closed 码表脱靶 → ERROR（必须为标准术语）
        #   extensible / unknown 码表新值 → NOTICE（可扩展，仅提示，不阻断）
        _severity = "NOTICE" if _sev in ("extensible", "unknown") else "ERROR"
        _cl_map[var] = cl
        all_findings.extend(check_variable(rows, var, cl, numeric, label, _severity))

    violations = [f for f in all_findings if f[2] != "<变量缺失>" and f[2] != "<无字典>"]
    infos = [f for f in all_findings if f[2] in ("<变量缺失>", "<无字典>")]
    errors = [f for f in violations if f[4] == "ERROR"]
    notices = [f for f in violations if f[4] == "NOTICE"]

    for row_no, var, val, label in infos:
        print(f"INFO 行{row_no or '-'} {var}: {label}")

    if not errors and not notices:
        print(f"OK {len(rows)} 行数据，{len(vars_to_check)} 个变量全部通过受控术语校验")
        return 0

    for row_no, var, val, label, _sev in errors:
        print(f"ERROR 行{row_no} {var}='{val}' 不在 {label}（closed 码表，必须为标准术语）"
              + _near_hint(val, _cl_map.get(var)))
    for row_no, var, val, label, _sev in notices:
        if _ext_status.get(var.upper()) == "extensible":
            note = "（可扩展码表，新增术语仅提示，不阻断）"
        else:
            note = "（可扩展性未标注，无法确定是否允许扩展，建议人工核实）"
        print(f"NOTICE 行{row_no} {var}='{val}' 不在 {label} {note}"
              + _near_hint(val, _cl_map.get(var)))

    if errors:
        print(f"FAIL {len(errors)} 处 Error / {len(notices)} 处 Notice")
        _write_adjudication(args, errors, notices, infos, _cl_map, _ext_status)
        return 1
    if notices or infos:
        # 「歧义即停」单一出口（§22.1）：NOTICE/INFO 全部进裁决清单，AI 不代判
        _write_adjudication(args, errors, notices, infos, _cl_map, _ext_status)
    print(f"PASS(WITH NOTICES) {len(notices)} 处 Notice（可扩展码表或未知扩展性，未阻断）")
    return 1 if args.strict else 0


def _write_adjudication(args, errors, notices, infos, _cl_map, _ext_status):
    """写人工裁决清单（显式 --adjudication-out 或输入同目录自动命名）。"""
    items = build_adjudication_list(errors, notices, infos, _cl_map, _ext_status)
    if not items:
        return
    out_path = args.adjudication_out
    if not out_path:
        base = os.path.dirname(os.path.abspath(args.input)) if args.input else os.getcwd()
        out_path = os.path.join(base, "adjudication_needed.json")
    try:
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump({'_meta': {
                'generator': 'ct-sdtm term_check.py (§22.1 歧义即停)',
                'pending_count': sum(1 for i in items if i['decision'] == 'PENDING'),
                'note': 'decision 由人工填写：APPROVED / REJECTED / MAPPED（AI 禁止代判）',
            }, 'items': items}, f, ensure_ascii=False, indent=2)
        print(f"[§22.1] 人工裁决清单已写出：{out_path}（{len(items)} 项待裁决，decision=PENDING）")
    except OSError as e:
        print(f"[§22.1] 裁决清单写出失败（不阻断主流程）: {e}")


if __name__ == "__main__":
    sys.exit(main())
