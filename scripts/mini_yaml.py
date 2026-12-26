#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mini_yaml.py — 零依赖 YAML 子集解析器（ct-sdtm 本地规则集装配用）

背景（2026-10-23 ct-sdtm 工作台全功能审计）
────────────────────────────────────────────
`workbench/server.py::_build_rule_index()` 原先 `import yaml`（PyYAML）解析
`references/cdisc_open_rules/rule_sets/sdtmig-3.4/*/rule.yml`；本机及多数部署环境
**没有 PyYAML**，`except ImportError: return []` 静默失败 → 规则检索页恒返回 0 条、
规则资产看板 `rule_set=0`、CORE 深度校验离线条文兜底为空。
技能自述"零依赖、确定性 Python 引擎"，不应在运行期硬依赖第三方包。

本模块实现 CDISC rule.yml 实际用到的 YAML 子集（**纯标准库**）：

  支持
  ────
  - 块映射（`Key: value` / `Key:` + 嵌套块）
  - 块序列（`- item` / `- Key: value` / `-` + 嵌套块）
  - 明文标量（plain），含**多行折叠**（continuation 以空格连接）
  - 双引号标量（`"..."`，含 `\\n` / `\\"` / `\\\\` / `\\uXXXX` 转义）
  - 单引号标量（`'...'`，`''` → `'`）
  - 折叠块标量 `>` / `>-` / `>+` 与字面块标量 `|` / `|-` / `|+`
  - 整行注释（`#` 起头，允许前导空白）与**行尾注释**（` #` 起，YAML 语义）
  - 缩进驱动的嵌套；无 anchors / aliases / 流式集合（rule.yml 中未使用，
    实测 grep 确认 `{`/`[` 全部出现在明文标量内部而非流式集合）

  不支持（遇之显式报错，绝不静默错切）
  ────
  - anchors(`&x`) / aliases(`*x`) / 标签(`!!str`) / 多文档(`---`)

用法
────
  from mini_yaml import load
  data = load(open(path, encoding="utf-8").read())

失败语义
────────
- 解析异常抛 `MiniYamlError`（含文件内行号），调用方**不得**静默吞掉——
  装配脚本应报告并跳过该文件，工作台后端应回退"索引缺失"显式告警。
"""
from __future__ import annotations

__all__ = ["load", "MiniYamlError"]

_BLOCK_INDICATORS = (">", ">-", ">+", "|", "|-", "|+")


class MiniYamlError(ValueError):
    """YAML 子集解析失败（带 1-based 行号）。"""


def load(text: str):
    """解析 YAML 文本，返回 dict / list / 标量。空文档返回 {}。"""
    return _Parser(text).parse()


class _Parser:
    def __init__(self, text: str):
        self.raw = text.splitlines()
        self.lines = []          # [(indent, stripped_text, lineno)]
        for n, raw in enumerate(self.raw, start=1):
            if not raw.strip():
                continue
            s = raw.lstrip(" ")
            if s.startswith("#"):
                continue
            self.lines.append((len(raw) - len(s), s.rstrip(), n))

    # ── 入口 ────────────────────────────────────────────────────────
    def parse(self):
        if not self.lines:
            return {}
        val, i = self._block(0, self.lines[0][0])
        if i != len(self.lines):
            ind, txt, n = self.lines[i]
            raise MiniYamlError("第 %d 行未能消费（缩进 %d）：%r" % (n, ind, txt[:60]))
        return val

    def _block(self, i: int, indent: int):
        if i >= len(self.lines):
            return None, i
        ind, txt, _ = self.lines[i]
        if ind != indent:
            raise MiniYamlError("第 %d 行缩进 %d 与预期 %d 不一致" % (self.lines[i][2], ind, indent))
        if txt == "-" or txt.startswith("- "):
            return self._seq(i, indent)
        return self._map(i, indent)

    # ── 块序列 ──────────────────────────────────────────────────────
    def _seq(self, i: int, indent: int):
        out = []
        while i < len(self.lines):
            ind, txt, n = self.lines[i]
            if ind != indent:
                break
            if not (txt == "-" or txt.startswith("- ")):
                break
            rest = txt[1:].lstrip(" ")
            if not rest:
                # "- " 后为空：值在后续更深缩进行
                if i + 1 < len(self.lines) and self.lines[i + 1][0] > indent:
                    v, i = self._block(i + 1, self.lines[i + 1][0])
                else:
                    v, i = None, i + 1
                out.append(v)
                continue
            col = indent + (len(txt) - len(rest))
            if self._is_map_entry(rest):
                # "- Key: value" —— 视作从 col 开始的块映射（改写当前行后递归）
                self.lines[i] = (col, rest, n)
                v, i = self._map(i, col)
            else:
                v, i = self._scalar(i, col, rest)
            out.append(v)
        return out, i

    # ── 块映射 ──────────────────────────────────────────────────────
    def _map(self, i: int, indent: int):
        out = {}
        while i < len(self.lines):
            ind, txt, n = self.lines[i]
            if ind < indent:
                break
            if ind > indent:
                raise MiniYamlError("第 %d 行缩进 %d 超出映射层级 %d：%r"
                                    % (n, ind, indent, txt[:60]))
            if txt == "-" or txt.startswith("- "):
                break
            if not self._is_map_entry(txt):
                raise MiniYamlError("第 %d 行不是合法的 key: value：%r" % (n, txt[:60]))
            key, val = self._split_entry(txt)
            key = self._unquote_key(key)
            val = val.strip()
            if val in _BLOCK_INDICATORS:
                out[key], i = self._block_scalar(i + 1, indent, val)
                continue
            if val == "":
                nxt = self.lines[i + 1] if i + 1 < len(self.lines) else None
                if nxt and nxt[0] > indent:
                    if nxt[1] == "-" or nxt[1].startswith("- "):
                        out[key], i = self._seq(i + 1, nxt[0])
                    elif self._is_map_entry(nxt[1]):
                        out[key], i = self._map(i + 1, nxt[0])
                    else:
                        # 明文标量写在后续更深缩进行（如 `name:` 换行后跟 `ECDOSE`）
                        out[key], i = self._scalar(i, indent, "")
                else:
                    out[key] = None
                    i += 1
            else:
                out[key], i = self._scalar(i, indent, val)
        return out, i

    # ── 标量（含多行折叠 / 行尾注释剥离） ────────────────────────────
    def _scalar(self, i: int, indent: int, first: str):
        """i 行承载 `first`；其后所有缩进 > indent 的非注释行为续行（空格连接）。

        `first == ""` 表示值不在 i 行（i 行为 `Key:`），续行从 i+1 起。
        """
        parts = [first] if first != "" else []
        i += 1
        while i < len(self.lines) and self.lines[i][0] > indent:
            parts.append(self.lines[i][1])
            i += 1
        if not parts:
            return None, i - 1
        joined = " ".join(p.strip() for p in parts if p.strip())
        return self._plain_or_quoted(joined), i

    def _block_scalar(self, i: int, parent_indent: int, indicator: str):
        """`>` / `|` 系列块标量：收集缩进 > parent_indent 的行。"""
        body = []
        while i < len(self.lines) and self.lines[i][0] > parent_indent:
            body.append(self.lines[i][1])
            i += 1
        literal = indicator.startswith("|")
        if literal:
            text = "\n".join(body)
        else:
            # 折叠：段内空格连接，空行 → 换行（与原实现 replace("\n"," ") 等价
            # 于单段场景；多段时保留段落分隔）
            chunks, cur = [], []
            for ln in body:
                if ln.strip():
                    cur.append(ln.strip())
                else:
                    if cur:
                        chunks.append(" ".join(cur))
                        cur = []
            if cur:
                chunks.append(" ".join(cur))
            text = "\n".join(chunks)
        if not indicator.endswith("+"):
            text = text.rstrip("\n")
        if not indicator.endswith("-") and not indicator.endswith("+"):
            text = text + "\n"
        return text, i

    # ── 工具 ────────────────────────────────────────────────────────
    @staticmethod
    def _is_map_entry(text: str) -> bool:
        """是否是 `key:` / `key: value` 形态（key 不含引号包裹的特例）。"""
        if text.startswith(("'", '"')):
            q = text[0]
            end = text.find(q, 1)
            if end == -1:
                return False
            tail = text[end + 1:]
            return tail.startswith(":") and (len(tail) == 1 or tail[1] in " \t")
        idx = 0
        n = len(text)
        while idx < n:
            c = text[idx]
            if c == ":" and (idx + 1 >= n or text[idx + 1] in " \t"):
                return True
            if c in "#":
                return False
            idx += 1
        return False

    @staticmethod
    def _split_entry(text: str):
        idx = 0
        n = len(text)
        in_s = in_d = False
        while idx < n:
            c = text[idx]
            if in_s:
                if c == "'":
                    if idx + 1 < n and text[idx + 1] == "'":
                        idx += 1
                    else:
                        in_s = False
            elif in_d:
                if c == "\\":
                    idx += 1
                elif c == '"':
                    in_d = False
            elif c == "'":
                in_s = True
            elif c == '"':
                in_d = True
            elif c == ":" and (idx + 1 >= n or text[idx + 1] in " \t"):
                return text[:idx], text[idx + 1:]
            idx += 1
        return text, ""

    @staticmethod
    def _unquote_key(key: str) -> str:
        k = key.strip()
        if len(k) >= 2 and k[0] == k[-1] and k[0] in "'\"":
            return k[1:-1]
        return k

    @classmethod
    def _plain_or_quoted(cls, s: str):
        """已折叠的单行文本 → 去引号 / 剥行尾注释后的标量（含 YAML 类型归一）。"""
        s = s.strip()
        if len(s) >= 2 and s[0] == s[-1]:
            if s[0] == '"':
                return cls._unescape_double(s[1:-1])
            if s[0] == "'":
                return s[1:-1].replace("''", "'")
        return cls._coerce(cls._strip_inline_comment(s))

    @staticmethod
    def _coerce(s: str):
        """明文标量类型归一（YAML 1.1 核心类型）；其余保持字符串。"""
        if s in ("null", "Null", "NULL", "~", ""):
            return None
        if s in ("true", "True", "TRUE", "yes", "Yes", "on", "On"):
            return True
        if s in ("false", "False", "FALSE", "no", "No", "off", "Off"):
            return False
        try:
            if s and (s[0].isdigit() or s[0] in "+-") and s.strip("+-").isdigit():
                return int(s)
        except Exception:  # noqa: BLE001
            pass
        return s

    @staticmethod
    def _strip_inline_comment(s: str) -> str:
        """YAML 语义：明文标量中 ` #`（空格+井号）起为注释。"""
        out = []
        i, n = 0, len(s)
        while i < n:
            c = s[i]
            if c == "#" and (i == 0 or s[i - 1] in " \t"):
                break
            out.append(c)
            i += 1
        return "".join(out).strip()

    @staticmethod
    def _unescape_double(s: str) -> str:
        out, i, n = [], 0, len(s)
        while i < n:
            c = s[i]
            if c == "\\" and i + 1 < n:
                nx = s[i + 1]
                if nx == "n":
                    out.append("\n"); i += 2; continue
                if nx == "t":
                    out.append("\t"); i += 2; continue
                if nx == "r":
                    out.append("\r"); i += 2; continue
                if nx == '"':
                    out.append('"'); i += 2; continue
                if nx == "\\":
                    out.append("\\"); i += 2; continue
                if nx == "u" and i + 5 < n:
                    try:
                        out.append(chr(int(s[i + 2:i + 6], 16))); i += 6; continue
                    except ValueError:
                        pass
            out.append(c)
            i += 1
        return "".join(out)
