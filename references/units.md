# ct-sdtm 原子任务单元（references/units.md）

> 依据 ct-base/BASE.md §6 单元 schema。每单元 5 字段：输入 / 输出 / 依赖 / AI 自治度 / 组合接口。
> AI 自治度：⬛ 全自动 ｜ 🟨 半自动(需确认) ｜ ⬜ 辅助。

| 单元 | 输入 | 输出 | 依赖 | AI 自治度 | 组合接口 |
|---|---|---|---|---|---|
| **U1 读取 raw + 映射规范** | raw 数据集（xlsx/csv/sas7bdat/xpt）+ 映射 spec（可来自 ct-ecrf 产物） | 规整源数据 + 映射表 | 无 | 🟨 | → U2 |
| **U2 通用域映射** | 规整源数据 + 映射表 | 标准 SDTM 域（DM/AE/LB/VS/EX/CM/DS/SV/RELREC） | U1 | 🟨 | → U3 / U4 |
| **U2.5 反向 CRF 字段匹配（v0.3.0 新增）** | CRF 字段名/标签 + 域参考文件 | 推荐的 SDTM 域+变量+置信度 | references/domains/*.json | ⬛ | → U2 / 独立使用 |
| **U3 受控术语应用** | 本地 CT 表（随技能内置） | 值域合规的 SDTM | U2 | ⬛ | → U4 |
| **U4 SDTM 合规校验** | 变量名 / 标签 / 长度 / 类型 + 域特定规则（SDTMIG v3.4） | 合规报告（含违规项清单） | U2 / U3 | 🟨 | → ct-datacheck |
| **U5 导出 XPT + Define 源** | 合规 SDTM | .xpt（xportr 合规）+ Define-XML 源数据 | U4 | 🟨 | → ct-adam / ct-submission |

## 设计要点

- **U2 由 Python 通用模板引擎 `map_generic` 驱动**：域参考文件（`references/domains/*.json`）单一数据源，不自研轻量映射层；specialty 域无现成规则时再评估扩展。
- **U3 本地 CT 表**：B 档不检索，受控术语必须随技能内置 / 离线更新，避免在线取词。
- **U4 版本基线**：校验规则锁 SDTMIG v3.4 + Define-XML v2.1（FDA 2025 强制 / 推荐）。
- **U5 预留 Dataset-JSON**：ct-submission 阶段如需 Dataset-JSON v1.1 导出，由下游衔接（本单元主出 XPT）。

## 开放问题

- specialty 域（onco / vaccine / neuro …）覆盖优先级？
- CDASH → SDTM 衔接是否纳入（ct-ecrf 负责规范，本技能负责执行）。
