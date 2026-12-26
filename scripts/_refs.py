# -*- coding: utf-8 -*-
"""references 路径双候选解析（镜像单源化配套）。

背景：凡是 Coze 端上传使用的参考数据（ct_codelists.json、mapping_rules.json、
domains/*.json）一律只保留在 adapters/coze/references/（镜像 = 部署单一真相源），
外层技能目录不再保留冗余副本。本地脚本经本助手解析路径：

  1) 外层 references/（本地专属数据，如 rule_registry、core_rules_cache）优先；
  2) 不存在时回退 adapters/coze/references/（镜像内的 coze 侧数据）。

仅外层 scripts/ 下的本地脚本使用；adapters/coze/scripts/ 内的部署脚本
自带相对 SKILL_DIR 解析，不依赖本模块。
"""
import os

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COZE_REF_DIR = os.path.join(SKILL_DIR, "adapters", "coze", "references")


def _json_count(d):
    try:
        return sum(1 for f in os.listdir(d) if f.endswith(".json"))
    except OSError:
        return -1


def ref_path(*parts):
    """返回 references 下相对路径 parts 的实际存在路径；都不存在时返回外层候选（便于报错）。

    目录候选按 *.json 数量择优：coze 侧数据（domains 等）唯一副本在镜像，
    外层同名目录可能仅剩本地 .md 文档。
    """
    p = os.path.join(SKILL_DIR, "references", *parts)
    q = os.path.join(COZE_REF_DIR, *parts)
    if os.path.isdir(p) and os.path.isdir(q) and _json_count(q) > _json_count(p):
        return q
    if os.path.exists(p):
        return p
    return q if os.path.exists(q) else p
