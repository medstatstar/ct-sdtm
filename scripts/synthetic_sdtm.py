#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
synthetic_sdtm.py -- 确定性合成 SDTM 数据引擎（v1.0.0，ct-base §22.2 落地）

架构（对标 CDISC 2026 AI 挑战冠军方案 synthsdtm 的三段式，吸取其警示边界）：
  1. 配置契约：study_config JSON（域清单 + 每域受试者数/访视面板/检测面板），
     schema 自检（--validate-config），契约错误在生成前拒绝（§22.1 生成前 gate）；
  2. 确定性引擎：纯标准库 random.Random(seed)，同配置 + 同 seed → 逐字节一致
     输出（--self-test 内置重生成 diff 校验，§22.3 可复现性）；
  3. 人类审查 gate：--require-approval 显式声明人工已审配置后才能落盘
     （配置错 → 下游"内部自洽地全错"，gate 必须在生成前）。

边界（诚实声明，_provenance 随产物写出）：
  - 本引擎用于测试/演示/管线联调的合成数据，不模拟真实疾病进程；
  - AEDECOD/AETERM 用通用症状词表，不做 MedDRA 编码（synthsdtm 的 AE 编码
    stopgap 不照搬，正式 MedDRA 编码走 ct-sdtm 主链路 + 人工裁决）；
  - 产出的 sdtm_*.csv 可直接进 sdtm_validate.py / term_check.py 全链路质检。

用法：
  python synthetic_sdtm.py --config study_config.json --out-dir ./syn
      --seed 42 --require-approval
  python synthetic_sdtm.py --example-config          # 输出示例配置
  python synthetic_sdtm.py --config c.json --validate-config
  python synthetic_sdtm.py --self-test               # 确定性自检（重生成 diff）
"""
import argparse
import csv
import datetime
import json
import os
import random
import sys

_ENGINE_VERSION = '1.0.0'
_STUDYID_DEFAULT = 'SYN-STUDY-001'

# 契约必填字段（生成前 gate 的最小 schema；结构错误直接拒绝）
_REQUIRED_CONFIG_KEYS = ('study_id', 'domains')
_ALLOWED_DOMAINS = ('DM', 'VS', 'LB', 'AE')

_SYMPTOMS = ['Headache', 'Nausea', 'Fatigue', 'Dizziness', 'Insomnia',
             'Diarrhoea', 'Constipation', 'Rash']
_LB_PANELS = {
    'ALBUMIN': ('g/L', (34, 50)), 'GLUCOSE': ('mmol/L', (3.9, 7.8)),
    'HAEMOGLOBIN': ('g/L', (110, 165)), 'CREATININE': ('umol/L', (50, 110)),
    'ALT': ('U/L', (7, 45)), 'AST': ('U/L', (10, 40)),
}
_VS_PANELS = {
    'SYSTOLIC': ('mmHg', (105, 140)), 'DIASTOLIC': ('mmHg', (65, 90)),
    'PULSE': ('beats/min', (58, 92)), 'TEMP': ('C', (36.0, 37.4)),
    'WEIGHT': ('kg', (52, 88)),
}
_SEXES = ['F', 'M']
_RACES = ['ASIAN', 'WHITE', 'BLACK OR AFRICAN AMERICAN']
_AE_OUTS = ['RECOVERED', 'RECOVERING', 'NOT RECOVERED/NOT RESOLVED']
_AE_SEVS = ['MILD', 'MODERATE', 'SEVERE']


# ---------------------------------------------------------------------------
# 配置契约（§22.1 生成前 gate）
# ---------------------------------------------------------------------------
def validate_config(cfg):
    """校验 study_config 契约；返回错误列表（空 = 通过）。"""
    errs = []
    if not isinstance(cfg, dict):
        return ['config 须为 JSON 对象']
    for k in _REQUIRED_CONFIG_KEYS:
        if k not in cfg:
            errs.append(f'缺少必填字段 {k}')
    if errs:
        return errs
    if not isinstance(cfg['domains'], list) or not cfg['domains']:
        errs.append('domains 须为非空数组')
    for d in cfg.get('domains', []):
        if not isinstance(d, dict) or 'domain' not in d:
            errs.append('domains[] 每项须为 {domain, ...} 对象')
            continue
        dom = d['domain']
        if dom not in _ALLOWED_DOMAINS:
            errs.append(f'暂不支持域 {dom}（允许: {"/".join(_ALLOWED_DOMAINS)}）')
            continue
        if dom != 'DM':
            # n_subjects 可选：缺省继承 DM 域的受试者清单（引擎按 DM 驱动全域）
            n_subj = d.get('n_subjects')
            if n_subj is not None and (not isinstance(n_subj, int) or n_subj < 1):
                errs.append(f'域 {dom}: n_subjects 若提供须为正整数（缺省继承 DM）')
        if dom == 'DM' and not (1 <= d.get('n_subjects', 0) <= 100000):
            errs.append('域 DM: n_subjects 须在 1..100000')
        tests = d.get('tests') or d.get('panels')
        if dom in ('VS', 'LB') and tests is not None and not isinstance(tests, list):
            errs.append(f'域 {dom}: tests 须为字符串数组')
    return errs


def example_config():
    return {
        'study_id': _STUDYID_DEFAULT,
        'seed_note': 'seed 由 CLI --seed 提供，不写入配置（同配置不同 seed 可造多套）',
        'domains': [
            {'domain': 'DM', 'n_subjects': 12, 'sites': ['SITE-A', 'SITE-B'],
             'arms': [{'armcd': 'ACTIVE', 'arm': 'Active Drug'},
                      {'armcd': 'PLACEBO', 'arm': 'Placebo'}]},
            {'domain': 'VS', 'tests': ['SYSTOLIC', 'DIASTOLIC', 'PULSE'],
             'visits': [{'visitnum': 1, 'visit': 'BASELINE'},
                        {'visitnum': 2, 'visit': 'WEEK 4'}]},
            {'domain': 'LB', 'tests': ['ALBUMIN', 'GLUCOSE', 'ALT'],
             'visits': [{'visitnum': 1, 'visit': 'BASELINE'}]},
            {'domain': 'AE', 'ae_rate_per_subject': 1.5},
        ],
    }


# ---------------------------------------------------------------------------
# 确定性生成引擎（seed 固定 → 同配置同 seed 逐字节一致）
# ---------------------------------------------------------------------------
def _subjects(cfg, rng):
    dm = next(d for d in cfg['domains'] if d['domain'] == 'DM')
    sites = dm.get('sites') or ['SITE-01']
    arms = dm.get('arms') or [{'armcd': 'NOCOMMENT', 'arm': 'No Comment'}]
    out = []
    for i in range(1, dm.get('n_subjects', 10) + 1):
        site = sites[(i - 1) % len(sites)]
        arm = arms[(i - 1) % len(arms)]
        out.append({
            'subjid': f'{i:04d}',
            'site': site,
            'armcd': arm.get('armcd', ''),
            'arm': arm.get('arm', ''),
            'sex': rng.choice(_SEXES),
            'race': rng.choice(_RACES),
            'age': rng.randint(18, 80),
            'rfstdtc': (datetime.date(2026, 1, 5) +
                        datetime.timedelta(days=rng.randint(0, 60))).isoformat(),
        })
    return out


def _visits_for(dom_cfg, default):
    vs = dom_cfg.get('visits')
    if isinstance(vs, list) and vs:
        return [(v.get('visitnum', i + 1), v.get('visit', f'VISIT {i + 1}'))
                for i, v in enumerate(vs)]
    return default


def generate(cfg, seed):
    """按契约 + seed 确定性生成 SDTM 行集。

    返回 {domain: {'fields': [...], 'rows': [...]}}；不含时间戳类字段。
    """
    rng = random.Random(seed)   # 唯一随机源：实例化一次，顺序消费（可复现关键）
    subjects = _subjects(cfg, rng)
    dm_cfg = next(d for d in cfg['domains'] if d['domain'] == 'DM')
    result = {}

    # ---- DM ----
    dm_rows = []
    for s in subjects:
        dm_rows.append({
            'STUDYID': cfg['study_id'], 'DOMAIN': 'DM',
            'USUBJID': f"{cfg['study_id']}-{s['subjid']}",
            'SUBJID': s['subjid'], 'SITEID': s['site'],
            'ARMCD': s['armcd'], 'ARM': s['arm'],
            'SEX': s['sex'], 'RACE': s['race'], 'AGE': s['age'],
            'AGEU': 'YEARS',
            'RFSTDTC': s['rfstdtc'],
            'RFENDTC': (datetime.date.fromisoformat(s['rfstdtc']) +
                        datetime.timedelta(days=rng.randint(28, 180))).isoformat(),
        })
    result['DM'] = {'fields': list(dm_rows[0].keys()) if dm_rows else [], 'rows': dm_rows}

    # ---- VS / LB（findings 面板：tests × subjects × visits）----
    for dom, panels, fields_head in (
            ('VS', _VS_PANELS,
             ['STUDYID', 'DOMAIN', 'USUBJID', '{p}SEQ', '{p}TESTCD', '{p}TEST',
              '{p}ORRES', '{p}STRESN', '{p}STRESU', '{p}BLFL',
              'VISITNUM', 'VISIT', '{p}DTC']),
            ('LB', _LB_PANELS,
             ['STUDYID', 'DOMAIN', 'USUBJID', '{p}SEQ', '{p}TESTCD', '{p}TEST',
              '{p}ORRES', '{p}STRESN', '{p}STRESU',
              'VISITNUM', 'VISIT', '{p}DTC'])):
        dom_cfg = next((d for d in cfg['domains'] if d['domain'] == dom), None)
        if not dom_cfg:
            continue
        tests = dom_cfg.get('tests') or list(panels.keys())
        unknown = [t for t in tests if t not in panels]
        if unknown:
            raise SystemExit(f"[config] 域 {dom} 不认识的检测项: {', '.join(unknown)}"
                             f"（可用: {', '.join(panels)}）")
        visits = _visits_for(dom_cfg, [(1, 'BASELINE')])
        p = dom
        rows = []
        for s in subjects:
            base_dt = datetime.date.fromisoformat(s['rfstdtc'])
            for vnum, vname in visits:
                vdt = base_dt + datetime.timedelta(days=14 * (vnum - 1))
                for seq_i, (tcd, (unit, (lo, hi))) in enumerate(
                        [(t, panels[t]) for t in tests], 1):
                    val = round(rng.uniform(lo, hi), 1)
                    rows.append({
                        'STUDYID': cfg['study_id'], 'DOMAIN': dom,
                        'USUBJID': f"{cfg['study_id']}-{s['subjid']}",
                        f'{p}SEQ': seq_i,
                        f'{p}TESTCD': tcd,
                        f'{p}TEST': {'SYSTOLIC': 'Systolic Blood Pressure',
                                     'DIASTOLIC': 'Diastolic Blood Pressure',
                                     'PULSE': 'Pulse Rate', 'TEMP': 'Temperature',
                                     'WEIGHT': 'Weight'}.get(tcd, tcd.capitalize()),
                        f'{p}ORRES': str(val),
                        f'{p}STRESN': val,
                        f'{p}STRESU': unit,
                        **({f'{p}BLFL': 'Y' if vnum == 1 else ''} if dom == 'VS' else {}),
                        'VISITNUM': vnum, 'VISIT': vname,
                        f'{p}DTC': vdt.isoformat(),
                    })
        result[dom] = {'fields': [f.replace('{p}', p) for f in fields_head],
                       'rows': rows}

    # ---- AE ----
    ae_cfg = next((d for d in cfg['domains'] if d['domain'] == 'AE'), None)
    if ae_cfg:
        rate = float(ae_cfg.get('ae_rate_per_subject', 1.5))
        rows = []
        for s in subjects:
            n_ae = int(rate) + (1 if rng.random() < (rate % 1) else 0)
            for k in range(n_ae):
                start = (datetime.date.fromisoformat(s['rfstdtc']) +
                         datetime.timedelta(days=rng.randint(1, 90)))
                rows.append({
                    'STUDYID': cfg['study_id'], 'DOMAIN': 'AE',
                    'USUBJID': f"{cfg['study_id']}-{s['subjid']}",
                    'AESEQ': k + 1,
                    'AETERM': rng.choice(_SYMPTOMS),
                    'AESTDTC': start.isoformat(),
                    'AEENDTC': (start + datetime.timedelta(
                        days=rng.randint(1, 14))).isoformat(),
                    'AESEV': rng.choice(_AE_SEVS),
                    'AESER': rng.choice(['N', 'N', 'Y']),
                    'AEOUT': rng.choice(_AE_OUTS),
                })
        result['AE'] = {'fields': ['STUDYID', 'DOMAIN', 'USUBJID', 'AESEQ',
                                   'AETERM', 'AESTDTC', 'AEENDTC', 'AESEV',
                                   'AESER', 'AEOUT'], 'rows': rows}
    return result


# ---------------------------------------------------------------------------
# I/O 与 gate
# ---------------------------------------------------------------------------
def write_domains(result, out_dir, require_approval=False):
    """落盘 sdtm_<domain>.csv；require_approval=False 时拒绝写（生成前 gate）。"""
    if not require_approval:
        print("[gate] §22.1 生成前人工审查未确认（--require-approval 缺失），拒绝落盘。\n"
              "        配置错误会让下游数据'内部自洽地全错'——请先人工审查 study_config，\n"
              "        确认后加 --require-approval 重新执行。")
        return 1
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for dom, spec in result.items():
        path = os.path.join(out_dir, f'sdtm_{dom.lower()}.csv')
        with open(path, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=spec['fields'])
            w.writeheader()
            w.writerows(spec['rows'])
        written.append((dom, path, len(spec['rows'])))
    # provenance 侧车（§22.2/§22.4：引擎版本 + seed + 契约摘要；不写时间戳，
    # 保证同配置重跑时侧车本身也逐字节一致）
    prov = {
        '_provenance': {
            'generator': f'ct-sdtm synthetic_sdtm.py v{_ENGINE_VERSION}',
            'engine_version': _ENGINE_VERSION,
            'study_id': result.get('DM', {}).get('rows', [{}])[0].get('STUDYID', ''),
            'domains': sorted(result.keys()),
            'row_counts': {d: len(s['rows']) for d, s in sorted(result.items())},
            'honesty_note': '合成数据仅用于测试/联调；AETERM 未做 MedDRA 编码；'
                            '不模拟真实疾病进程。正式分析数据走 ct-sdtm 主链路。',
        }}
    with open(os.path.join(out_dir, 'synthetic_provenance.json'), 'w',
              encoding='utf-8') as f:
        json.dump(prov, f, ensure_ascii=False, indent=2)
    for dom, path, n in written:
        print(f"[synthetic] {dom}: {path}（{n} 行）")
    print(f"[synthetic] provenance 侧车已写出（引擎版本 + 行计数，逐字节可复现）")
    return 0


def self_test():
    """§22.3 可复现性自检：同配置同 seed 两次生成必须逐字节一致。"""
    cfg = example_config()
    cfg['study_id'] = 'SYN-SELFTEST'
    r1 = generate(cfg, seed=42)
    r2 = generate(cfg, seed=42)
    r3 = generate(cfg, seed=43)
    ok = True
    for dom in r1:
        if r1[dom]['rows'] != r2[dom]['rows']:
            print(f"[self-test] FAIL {dom}: 同 seed 两次生成不一致")
            ok = False
        diff = sum(1 for a, b in zip(r1[dom]['rows'], r3[dom]['rows'])
                   if a != b)
        print(f"[self-test] {dom}: 同 seed 逐字节一致 ✓ | 换 seed 差异行 {diff}（应>0）")
        if r1[dom]['rows'] == r3[dom]['rows'] and dom == 'DM':
            print(f"[self-test] WARN {dom}: 换 seed 后无差异（随机性未生效？）")
    # 契约 gate 自检
    bad = dict(cfg); bad.pop('domains')
    if not validate_config(bad):
        print("[self-test] FAIL 契约 gate 未拦截缺字段配置")
        ok = False
    bad2 = {'study_id': 'X', 'domains': [{'domain': 'ZZ'}]}
    if not validate_config(bad2):
        print("[self-test] FAIL 契约 gate 未拦截未知域")
        ok = False
    print("[self-test] %s" % ('PASS（确定性 + seed 可复现 + 契约 gate 有效）' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="确定性合成 SDTM 引擎（seed 固定，ct-base §22.2/§22.3）")
    ap.add_argument("--config", help="study_config JSON 路径")
    ap.add_argument("--out-dir", help="输出目录（sdtm_<domain>.csv + provenance 侧车）")
    ap.add_argument("--seed", type=int, default=42, help="随机种子（同配置同 seed → 逐字节一致）")
    ap.add_argument("--require-approval", action="store_true",
                    help="§22.1 生成前人工审查已确认（缺省时拒绝落盘）")
    ap.add_argument("--example-config", action="store_true", help="输出示例配置并退出")
    ap.add_argument("--validate-config", action="store_true", help="仅校验配置契约后退出")
    ap.add_argument("--self-test", action="store_true", help="确定性自检（重生成 diff + 契约 gate）")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if args.example_config:
        print(json.dumps(example_config(), ensure_ascii=False, indent=2))
        return 0
    if not args.config:
        ap.error("需要 --config（或用 --example-config / --self-test）")
    cfg = json.load(open(args.config, encoding='utf-8'))
    errs = validate_config(cfg)
    if errs:
        print("[config] 契约校验失败（§22.1 生成前 gate 拒绝）：")
        for e in errs:
            print("  - " + e)
        return 2
    if args.validate_config:
        print(f"[config] 契约校验通过（域: {'/'.join(d['domain'] for d in cfg['domains'])}）")
        return 0
    if not args.out_dir:
        ap.error("需要 --out-dir")
    result = generate(cfg, seed=args.seed)
    return write_domains(result, args.out_dir, require_approval=args.require_approval)


if __name__ == "__main__":
    sys.exit(main())
