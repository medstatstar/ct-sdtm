# AGENTS.md — ct-sdtm v2.9.0（B 档 · 本地 · 不出域）

> 本技能为 **B 档涉密技能**，按 ct-base/BASE.md §4 例外：**正文纯中文、不发布、不做双语 README**（仅中文 README_zh-CN.md）。对外发布技能的 AGENTS.md 英文正文规则在此不适用。

## 技能概述 / Overview

`ct-sdtm`：将申办方 raw 数据按 CDISC SDTM 规范映射为合规数据集（DM/AE/EX/VS/LB/CM…），应用受控术语、做合规检查并准备 Define-XML 源数据。全程本地处理，保密数据不出域。 / `ct-sdtm`: maps sponsor raw datasets to CDISC-compliant SDTM domains locally; confidential data never leaves the machine.

---

## 核心规则 / Core Rules（继承 ct-base 全库通用 + B 档强化）

### 1. 档位与安全红线 / Tier & Security
- **B 档**：处理受试者级保密数据，**默认 `network: none`**，绝不把保密输入发往任何外部服务（云端 LLM / SaaS / 第三方 API）。
  - 受控术语（CT）表随技能内置 / 离线更新，不在线取词。
  - 本技能为**纯 Python 确定性引擎**，无 R 代码生成；所有映射与校验在本地标准库环境执行，零外部依赖。

### 2. 代码执行 / Code Execution
- 映射与校验全部由 `scripts/sdtm_build.py`（纯 Python 标准库）确定性执行；无 R 子进程、无外部依赖。
- 所有文件路径经白名单正则校验（`_SAFE_PATH_RE`），杜绝注入 / RCE。
- **维护工具不入业务结果链**：`scripts/` 下的维护脚本（如 `link_check.py`）只维护文档连接，不参与 SDTM 产出、mapping 或 submission 判断。

### 3. 环境检测 / Environment
  - Python 3.11+（标准库即可，零依赖）；引擎不依赖 R。

### 4. 复用底座 / Reuse from base
- 共享件已 vendored 到本技能 `scripts/`（i18n.py）与 `references/`（language_policy.md、report_template.md），自包含运行，无需 ct-base。
- 权威规范见 `ct-base/BASE.md` §1.5 / §9 / §10。

### 5. 原子任务单元 / Units
- 见 `references/units.md`（U1–U9）。agent 串联时按「上游 ct-ecrf → 本技能 → ct-datacheck → ct-adam → ct-submission」顺序；U9 审阅指南草稿（SDRG/ADRG）在 U5/U7/U8 之后运行，输出草稿 + 审核清单，**须统计编程逐条确认 [TBC] 后方可定稿**。

### 6. 版本基线 / Version Baseline
- 映射与校验锁 **SDTMIG v3.4**（FDA 2025-03-15 强制）+ **Define-XML v2.1**（推荐）。勿沿用 v3.2。

---

### 7. 交互与 Triage 合规 / Interaction & Triage Compliance
- 本技能为**显式调用型数据处理技能**：由 ct-advisor 路由，或用户直接点名能力 + 具体子意图（如「映射此 SDTM」「跑这份 TLF」）调用。按 ct-base §5.2，显式调用即 Simple/Complex 明确态，**不需澄清菜单**；遵循 AGENTS.md §6（菜单非互斥基线，本技能无交互式菜单）。 / This skill is an explicit-invocation data-processing skill: invoked via ct-advisor routing or by the user naming a capability + specific sub-intent. Per ct-base §5.2, explicit invocation is already a Simple/Complex explicit state - no clarification menu needed; follows AGENTS.md §6 (non-exclusive menu baseline; this skill has no interactive menu).
- 若未来增加对话式澄清菜单 / 交互式 CLI，须先 triage（§5.2）：Simple 直接给结果、Vague 走 grill-me 逐分支追问，不替用户拍板。 / If a conversational clarification menu / interactive CLI is added later, triage first (§5.2): Simple -> direct result, Vague -> grill-me branch-by-branch probing; never decide for the user.

## 依赖 / Dependencies

### Python（引擎）
```
标准库即可（scripts/sdtm_build.py 仅用 argparse + csv + 标准库，零外部依赖）
```
