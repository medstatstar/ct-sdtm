# -*- coding: utf-8 -*-
"""link_check.py — 维护 references/ 文档内部链接检查。

检查 references/ 内所有 .md 文件中的 [text](other.md) 相对路径链接是否存在。
不产出 SDTM 数据、不判断 mapping、不参与 submission 判断。

用法：
  python scripts/link_check.py                          # 检查全部
  python scripts/link_check.py --file domains/ae.md     # 检查单个文件
  python scripts/link_check.py --quiet                  # 只打印 Broken

退出码：0=全通，1=Broken 发现。
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REFERENCES = os.path.join(os.path.dirname(HERE), "references")

# 匹配 [text](path) 和 [text]: path 两种格式
_LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')

def check_file(path):
    """检查单个 md 文件，返回 broken 链接列表。"""
    broken = []
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    dir_path = os.path.dirname(os.path.abspath(path))
    for m in _LINK_RE.finditer(content):
        target = m.group(2)
        # 跳过 URL / 绝对路径 / 锚点
        if target.startswith(("http://", "https://", "/", "#")):
            continue
        # 去掉锚点
        target = target.split("#")[0]
        if not target:
            continue
        target_path = os.path.normpath(os.path.join(dir_path, target))
        if not os.path.exists(target_path):
            broken.append((m.group(0), target))
    return broken


def main():
    ap = argparse.ArgumentParser(description="检查 references/ 内部 .md 链接")
    ap.add_argument("--file", help="指定单个文件（相对 references/）")
    ap.add_argument("--quiet", action="store_true", help="只打印 Broken")
    args = ap.parse_args()

    if args.file:
        path = os.path.join(REFERENCES, args.file)
        if not os.path.exists(path):
            print(f"ERROR: {path} not found", file=sys.stderr)
            sys.exit(1)
        files = [path]
    else:
        files = []
        for root, _, fnames in os.walk(REFERENCES):
            for fn in fnames:
                if fn.endswith(".md"):
                    files.append(os.path.join(root, fn))

    all_broken = {}
    for f in files:
        broken = check_file(f)
        if broken:
            all_broken[f] = broken

    if not all_broken:
        if not args.quiet:
            print(f"OK: {len(files)} files checked, 0 broken links")
        return

    n_broken = sum(len(v) for v in all_broken.values())
    print(f"WARN: {n_broken} broken links across {len(all_broken)} files:")
    for f, links in all_broken.items():
        rel = os.path.relpath(f, os.path.dirname(REFERENCES))
        print(f"  [{rel}]")
        for orig, target in links:
            print(f"    {orig} -> (missing: {target})")
    sys.exit(1)


if __name__ == "__main__":
    main()
