# -*- coding: utf-8 -*-
"""S2-1 三轨规则注册表生成器（build_rule_registry.py）

将 ct-sdtm 技能的全部校验规则登记为一份机器可读注册表
（references/rule_registry.json），五轨并列、互不替代：

  1. CG        ct-sdtm 自有映射期规则（CG.*，sdtm_build.validate_sdtm_gates）
  2. CORE      CDISC CORE 规则子集（CORE-*，sdtm_validate.core_check，
               references/core_rules_cache.json）
  3. CUSTOM    用户自定义规则（CUSTOM-*，references/custom_rules.json）
  4. P21-SDTM  Pinnacle 21 SDTM 数据集规则（SD*/CT*，p21_check，
               references/pinnacle21_validation_rules/SDTM.json 快照）
  5. P21-DEFINE Pinnacle 21 Define-XML 规则（OD*/DD*，define_self_check，
               references/pinnacle21_validation_rules/Define-XML.json 快照）

用法：
  python scripts/build_rule_registry.py [--out references/rule_registry.json]

说明：
  - CG 规则在 sdtm_build.py 内联实现，本脚本按 ID 扫描登记（含静态英文消息），
    动态消息不虚构；
  - CORE/CUSTOM/P21 轨直接消费各自 JSON 源的权威字段；
  - P21-DEFINE 轨额外标注 define_self_check 的本地可执行性
    （PART_A/PART_C 注册表 + UNEXECUTED_REASONS 归因）；
  - 注册表只做「登记与索引」，不替代任何轨的执行引擎。
"""
import argparse
import hashlib
import io
import json
import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
REFS = os.path.join(SKILL, 'references')
P21_DIR = os.path.join(REFS, 'pinnacle21_validation_rules')

# 引擎单一真源：历史上位于 scripts/sdtm_build.py，现已统一到 Coze 适配层。
# 按优先级探测，避免迁移后注册表无法再生。
_ENGINE_CANDIDATES = (
    os.path.join(HERE, 'sdtm_build.py'),
    os.path.join(SKILL, 'adapters', 'coze', 'scripts', 'sdtm_build.py'),
)


def _resolve_engine():
    for p in _ENGINE_CANDIDATES:
        if os.path.isfile(p):
            return p
    raise FileNotFoundError(
        'sdtm_build.py 未找到，已探测：' + ', '.join(_ENGINE_CANDIDATES))


ENGINE_SRC = _resolve_engine()
ENGINE_REL = os.path.relpath(ENGINE_SRC, SKILL).replace('\\', '/')


def sha256_of(path):
    h = hashlib.sha256()
    with io.open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    with io.open(path, encoding='utf-8') as f:
        return json.load(f)


# ---------------------------------------------------------------- CG 轨
def build_cg_track():
    """扫描 sdtm_build.py 的 CG.* 规则 ID 与静态英文消息表。"""
    src_p = ENGINE_SRC
    with io.open(src_p, encoding='utf-8') as f:
        src = f.read()

    ids = sorted(set(re.findall(r"['\"](CG\.[A-Z0-9.]+)['\"]", src)))
    # 静态英文消息表 _ENGINE_MSG_EN
    msg_en = {}
    m = re.search(r'_ENGINE_MSG_EN = \{(.*?)\n\}', src, re.S)
    if m:
        for rid, msg in re.findall(r"'(CG\.[A-Z0-9.]+)':\s*\"(.*?)\",", m.group(1)):
            msg_en[rid] = msg

    def category(rid):
        if rid.startswith('CG.GEN.'):
            return 'generic-domain'
        if rid.startswith('CG.XREF.'):
            return 'cross-reference'
        if rid.startswith('CG.VL.'):
            return 'value-level'
        return 'domain-specific'

    rules = [{'id': rid,
              'category': category(rid),
              'message_en': msg_en.get(rid)}
             for rid in ids]
    return {
        'engine': 'sdtm_build.validate_sdtm_gates',
        'phase': 'mapping（映射期）',
        'source': ENGINE_REL + '（内联实现）',
        'rule_count': len(rules),
        'note': ('规则在映射代码内联实现；message_en 仅静态消息表可提取的 14 条，'
                 '其余为调用点动态消息（不虚构）。前缀分类：CG.NNN=域特定、'
                 'CG.GEN.*=通用域、CG.XREF.*=跨域引用、CG.VL.*=值级路由。'),
        'rules': rules,
    }


# ---------------------------------------------------------------- CORE / CUSTOM 轨
def build_json_track(path, engine, phase, id_key='core_id'):
    d = load_json(path)
    rules_raw = d.get('rules', [])
    rules = []
    for r in rules_raw:
        rules.append({
            'id': r.get(id_key),
            'category': r.get('category'),
            'substandard': r.get('substandard'),
            'severity': r.get('severity'),
            'scope': r.get('scope'),
            'cdc_rule_id': r.get('cdc_rule_id'),
            'rule': r.get('rule'),
        })
    return {
        'engine': engine,
        'phase': phase,
        'source': os.path.relpath(path, SKILL).replace('\\', '/'),
        'rule_count': len(rules),
        'note': (d.get('description') or d.get('_meta', {}).get('description', '')),
        'rules': rules,
    }


# ---------------------------------------------------------------- P21 轨
def build_p21_track(path, engine, phase, market_fields=True):
    d = load_json(path)
    data = d.get('data', d if isinstance(d, list) else [])
    rules = []
    for r in data:
        entry = {
            'code': r.get('code'),
            'message': r.get('message'),
            'kind': r.get('kind'),
            'domains': r.get('domains'),
        }
        if market_fields:
            entry['severity'] = {
                'fda': r.get('severity-fda'),
                'pmda': r.get('severity-pmda'),
                'nmpa': r.get('severity-nmpa'),
            }
            vers = {k.replace('standard-version-', ''): v
                    for k, v in r.items()
                    if k.startswith('standard-version-')}
            entry['standard_versions'] = sorted(
                k for k, v in vers.items() if str(v).lower() == 'true')
        rules.append(entry)
    return {
        'engine': engine,
        'phase': phase,
        'source': os.path.relpath(path, SKILL).replace('\\', '/'),
        'rule_count': len(rules),
        'rules': rules,
    }


def annotate_define_executability(track):
    """用 define_self_check 的注册表标注 P21-DEFINE 每条规则的本地可执行性。"""
    sys.path.insert(0, HERE)
    try:
        import define_self_check as dsc
    except Exception as e:
        track['executability_error'] = repr(e)
        return track
    part_a = {c for c, _, _ in dsc.PART_A_CHECKS}
    part_c = set(dsc.PART_C_CODES)
    for r in track['rules']:
        code = r.get('code') or ''
        if code in part_a:
            r['local_execution'] = 'executable（Part A 结构检查）'
        elif code in part_c:
            r['local_execution'] = 'executable（Part C define↔dataset 接口，需 --sdtm-dir）'
        else:
            r['local_execution'] = 'deferred'
            try:
                r['deferred_reason'] = dsc.unexecuted_reason_for(
                    {'code': code,
                     'message': r.get('message') or '',
                     'description': ''})
            except Exception:
                r['deferred_reason'] = 'domain-specific-semantics'
    n_loc = sum(1 for r in track['rules']
                if str(r.get('local_execution', '')).startswith('executable'))
    track['local_executable_count'] = n_loc
    track['executability_note'] = (
        'executable=define_self_check 已实现检查器；deferred=诚实披露未执行'
        '（原因见 deferred_reason，不构成「通过」结论）。')
    return track


def main():
    ap = argparse.ArgumentParser(description='生成 ct-sdtm 三轨规则注册表')
    ap.add_argument('--out', default=os.path.join(REFS, 'rule_registry.json'))
    args = ap.parse_args()

    sources = []
    tracks = {}

    # 1) CG 轨
    tracks['CG'] = build_cg_track()
    sources.append({'file': ENGINE_REL,
                    'sha256': sha256_of(ENGINE_SRC),
                    'n_rules': tracks['CG']['rule_count']})

    # 2) CORE 轨
    core_p = os.path.join(REFS, 'core_rules_cache.json')
    tracks['CORE'] = build_json_track(
        core_p, 'sdtm_validate.core_check', 'dataset（数据集校验期）')
    sources.append({'file': 'references/core_rules_cache.json',
                    'sha256': sha256_of(core_p),
                    'n_rules': tracks['CORE']['rule_count']})

    # 3) CUSTOM 轨
    cust_p = os.path.join(REFS, 'custom_rules.json')
    tracks['CUSTOM'] = build_json_track(
        cust_p, 'sdtm_validate.core_check（合并执行）', 'dataset（数据集校验期）')
    sources.append({'file': 'references/custom_rules.json',
                    'sha256': sha256_of(cust_p),
                    'n_rules': tracks['CUSTOM']['rule_count']})

    # 4) P21-SDTM 轨
    sdtm_p = os.path.join(P21_DIR, 'SDTM.json')
    tracks['P21-SDTM'] = build_p21_track(
        sdtm_p, 'p21_check', 'submission（递交期）')
    sources.append({'file': 'references/pinnacle21_validation_rules/SDTM.json',
                    'sha256': sha256_of(sdtm_p),
                    'n_rules': tracks['P21-SDTM']['rule_count']})

    # 5) P21-DEFINE 轨
    def_p = os.path.join(P21_DIR, 'Define-XML.json')
    tracks['P21-DEFINE'] = build_p21_track(
        def_p, 'define_self_check', 'submission（递交期）')
    tracks['P21-DEFINE'] = annotate_define_executability(tracks['P21-DEFINE'])
    sources.append({'file': 'references/pinnacle21_validation_rules/Define-XML.json',
                    'sha256': sha256_of(def_p),
                    'n_rules': tracks['P21-DEFINE']['rule_count']})

    registry = {
        'metadata': {
            'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'generator': 'ct-sdtm scripts/build_rule_registry.py',
            'policy': ('五轨编号并列登记、互不替代：CG=技能自有映射规则；'
                       'CORE/CUSTOM=CDISC CORE 与用户自定义数据集规则；'
                       'P21-SDTM/P21-DEFINE=Pinnacle 21 数据集/Define-XML 规则。'
                       '同一合规关注点可能被多轨覆盖，执行时任选其一或全部，'
                       '注册表不做替代表决。'),
            'total_rules': sum(t['rule_count'] for t in tracks.values()),
            'sources': sources,
        },
        'tracks': tracks,
        'cross_track_execution': [
            {'engine': 'define_self_check（P21-DEFINE 轨引擎）',
             'executes_rules_from': 'P21-SDTM 轨',
             'codes': ['SD0054', 'SD0055', 'SD0059', 'SD0060', 'SD0061',
                       'SD1063'],
             'context': 'Part C define↔dataset 接口检查（--sdtm-dir 提供时）；'
                        '这些 SD* 规则登记在 SDTM.json 快照（P21-SDTM 轨），'
                        '由 define_self_check 在执行 Define 校验时联动执行。'},
            {'engine': 'p21_check（P21-SDTM 轨引擎）',
             'executes_rules_from': 'P21-DEFINE 轨',
             'codes': ['DD0101'],
             'context': 'define.xml 文件缺失检查在数据集侧执行，'
                        'define_self_check 不重复。'},
        ],
        'notes': [
            ('命名空间区分：ct-sdtm 自有规则号为「CG.*」（带点，如 CG.010）；'
             'CDISC CORE 规则的 publisher 号为「CGnnnn」（不带点，如 CG0001，'
             '见 CORE 轨 cdc_rule_id 字段）。两者编号体系不同，不可混用。'),
            ('P21-DEFINE 快照 167 条规则的 fda/nmpa severity 均为 N/A、'
             '仅 PMDA 标注（厂商实现口径）；--market fda/nmpa 下该轨无'
             '可执行规则，建议 --market all 或 pmda。'),
            ('P21 规则为 Pinnacle 21 Community 公开验证规则'
             '（Certara 对 CDISC 标准的实现，非标准本身），'
             '快照采集日期见各源文件 SHA256SUMS。'),
            ('CG 轨 severity 由各调用点按情境判定（Reject/Error/Warning/Info），'
             '注册表不逐条固化；CORE/CUSTOM 轨 severity 取规则源权威值。'),
        ],
    }

    out = args.out
    tmp = out + '.n'
    with io.open(tmp, 'w', encoding='utf-8') as f:
        json.dump(registry, f, ensure_ascii=False, indent=1)
    try:
        os.replace(tmp, out)
    except PermissionError:
        residue = os.path.join(os.path.dirname(out), '_residue')
        os.makedirs(residue, exist_ok=True)
        os.rename(out, os.path.join(residue, os.path.basename(out) + '.pre'))
        os.rename(tmp, out)
    total = registry['metadata']['total_rules']
    print('[rule_registry] 已写出：%s' % out)
    for name, t in tracks.items():
        extra = ''
        if name == 'P21-DEFINE':
            extra = '（本地可执行 %d）' % t.get('local_executable_count', 0)
        print('  %-11s %4d 条  %s%s' % (name, t['rule_count'],
                                        t['engine'], extra))
    print('  合计 %d 条规则，%d 个来源' % (total, len(sources)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
