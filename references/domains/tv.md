# TV Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`tv.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- Trial Visits（Trial Visits）域 — 描述各 arm 内计划的访视顺序与访视起止规则。
- 英文全称：Trial Visits (TV) — Trial Design domain per CDISC SDTMIG v3.4. One record per planned Visit per Arm. 9 variables.
- CDTM 分类：Trial Design 类
- 主键：STUDYID, DOMAIN
- 变量数：9（Req=5, Exp=1）

## 2. Source / Mapping 原则

### 2.1 来源与核验状态

| 映射 | 来源 | 核验状态 |
|---|---|---|
| 主域变量映射 | SDTMIG v3.4 §6.X（对应域变量定义） | 已核实 |
| 日期精度处理（保留采集精度） | 项目级默认口径；SDTMIG v3.4 §4.4.2 允许部分日期 | 候选依据，待项目级确认 |
## 3. 变量契约

| 变量 | 角色 | 类型 | Core | 取值 / CT |
|---|---|---|---|---|
| STUDYID | Identifier | Char | Req | Unique identifier for a study. |
| DOMAIN | Identifier | Char | Req | Two-character abbreviation for the domain. |
| VISITNUM | Topic | Num | Req | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Synonym Qualifier | Char | Req | Description of clinical encounter. This is often defined in… |
| VISITDY | Timing | Num | Perm | Planned study day of VISIT. Due to its sequential nature, us… |
| ARMCD | Record Qualifier | Char | Exp | 1. ARMCD is limited to 20 characters and does not have speci… |
| ARM | Synonym Qualifier | Char | Perm | 1. Name given to an arm or treatment group. \n 2. If the tim… |
| TVSTRL | Rule | Char | Req | Rule describing when the visit starts, in relation to the se… |
| TVENRL | Rule | Char | Perm | Rule describing when the visit ends, in relation to the sequ… |

## 4. 补充变量决策

- **时间类变量**：VISITDY（ISO 8601 格式）
- **Exp（期望）变量**：1 个，建议尽量填写

## 5. 通用派生规则

### 5.1 派生规则来源与核验

| 规则 | 适用条件 | 来源 | 核验状态 |
|---|---|---|---|
| --DTC 时间戳优先取 CRF 收集时间 | 所有含时间戳的记录 | SDTMIG v3.4 §4.4（ISO 8601 时间标准） | 已核实 |
| 日期精度处理 | 采集精度不足时 | 项目级默认口径；SDTMIG v3.4 §4.4.2 允许部分日期 | 候选依据，待项目级确认 |
## 6. 问题处理

| 问题 | 处理 | 严重级 |
|---|---|---|
| 必需变量（Req）整列缺失 | Error（STUDYID 等缺失时不可提交） | Error |
| CT 取值不在枚举内 | 标记为 Warning 并提示正确取值范围 | Warning |
| 键组合重复 | Error（主键唯一性违反） | Error |
| 日期不符合 ISO 8601 | 尝试归一化，失败则标记 Warning | Warning |

## 7. 验证要求

### 7.1 验证依据

| 验证层 | 依据 | 核验状态 |
|---|---|---|
| Dataset 内容（必填项/取值域/唯一性） | SDTMIG v3.4 变量定义 + CT 枚举 | 已核实 |
| Source 追溯（记录数平衡/去向可解释） | 数据完整性原则：每行来源可追溯 | 已核实 |
| 跨域一致性 | SDTMIG v3.4 §7（跨域规则） | 已核实 |
## 8. Original / QC 实现差异

- **Original**：从 raw → SDTM 正向映射（`sdtm_build.py` 主路径）
- **QC**：从 raw + 标准证据独立复算，不依赖 Original 代码路径
- **QC 比较点**：记录数、关键字段取值一致性、跨域关联完整性
- **允许差异范围**：仅浮点精度（如有数值变量），其余字段须完全一致

## 9. 相关 Domain 关联

| 关联域 | 关联方式 | 检查要点 |
|---|---|---|
| SV（SV） | VISIT + VISITNUM 关联 | 访视须在 SV 中存在 |
