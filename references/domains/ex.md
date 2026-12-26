# EX Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`ex.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Exposure (EX) — Interventions domain per CDISC SDTMIG v3.4. 38 variables.
- CDTM 分类：Interventions 类
- 主键：STUDYID, DOMAIN, USUBJID, EXSEQ
- 变量数：38（Req=5, Exp=5）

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
| USUBJID | Identifier | Char | Req | Identifier used to uniquely identify a subject across all st… |
| EXSEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| EXGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| EXREFID | Identifier | Char | Perm | Internal or external identifier (e.g., kit number, bottle la… |
| EXSPID | Identifier | Char | Perm | Sponsor-defined reference number. May be preprinted on the C… |
| EXLNKID | Identifier | Char | Perm | Identifier used to link related records across domains. |
| EXLNKGRP | Identifier | Char | Perm | Identifier used to link related, grouped records across doma… |
| EXTRT | Topic | Char | Req | Name of the protocol-specified study treatment given during… |
| EXCAT | Grouping Qualifier | Char | Perm | Used to define a category of EXTRT values. |
| EXSCAT | Grouping Qualifier | Char | Perm | A further categorization of EXCAT values. |
| EXDOSE | Record Qualifier | Num | Exp | Amount of EXTRT when numeric. Not populated when EXDOSTXT is… |
| EXDOSTXT | Record Qualifier | Char | Perm | Amount of EXTRT when non-numeric. Dosing amounts or a range… |
| EXDOSU | Variable Qualifier | Char | Exp | Units for EXDOSE, EXDOSTOT, or EXDOSTXT representing protoco… |
| EXDOSFRM | Variable Qualifier | Char | Exp | Dose form for EXTRT. Examples: "TABLET", "LOTION". |
| EXDOSFRQ | Record Qualifier | Char | Perm | Usually expressed as the number of repeated administrations… |
| EXDOSRGM | Record Qualifier | Char | Perm | Text description of the intended schedule or regimen for the… |
| EXROUTE | Variable Qualifier | Char | Perm | {ORAL, INTRAVENOUS, INTRAMUSCULAR, SUBCUTANEOUS, TOPICAL, RECTAL, ...} |
| EXLOT | Record Qualifier | Char | Perm | Lot number of the intervention product. |
| EXLOC | Record Qualifier | Char | Perm | Specifies location of administration. Examples: "ARM", "LIP"… |
| EXLAT | Variable Qualifier | Char | Perm | Qualifier for anatomical location further detailing laterali… |
| EXDIR | Variable Qualifier | Char | Perm | Qualifier for anatomical location further detailing directio… |
| EXFAST | Record Qualifier | Char | Perm | Indicator used to identify fasting status. Examples: "Y", "N… |
| EXADJ | Record Qualifier | Char | Perm | Describes reason or explanation of why a dose is adjusted. |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| EXSTDTC | Timing | Char | Exp | The date/time when administration of the treatment indicated… |
| EXENDTC | Timing | Char | Exp | The date/time when administration of the treatment indicated… |
| EXSTDY | Timing | Num | Perm | Study day of EXSTDTC relative to DM.RFSTDTC. |
| EXENDY | Timing | Num | Perm | Study day of EXENDTC relative to DM.RFSTDTC. |
| EXDUR | Timing | Char | Perm | Collected duration of administration. Used only if collected… |
| EXTPT | Timing | Char | Perm | Text description of time when administration should occur. T… |
| EXTPTNUM | Timing | Num | Perm | Numerical version of EXTPT to aid in sorting. |
| EXELTM | Timing | Char | Perm | Planned elapsed time relative to the planned fixed reference… |
| EXTPTREF | Timing | Char | Perm | Name of the fixed reference point referred to by EXELTM, EXT… |
| EXRFTDTC | Timing | Char | Perm | Date/time for a fixed reference time point defined by EXTPTR… |
| EXVAMT | Variable Qualifier | Num | Perm |  |

## 4. 补充变量决策

- **时间类变量**：TAETORD, EPOCH, EXSTDTC, EXENDTC, EXSTDY ...（ISO 8601 格式）
- **CT 约束变量**：EXROUTE
- **Exp（期望）变量**：5 个，建议尽量填写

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
| DM（DM） | USUBJID 外键引用 | 受试者须在 DM 中存在 |
| AE（AE） | 暴露时间窗 ↔ AE 发生 | 时间逻辑合理 |
| SV（SV） | 暴露日期 ↔ 访视日期 | 访视时间窗内暴露 |
