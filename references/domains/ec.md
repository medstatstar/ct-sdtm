# EC Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`ec.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Exposure as Collected (EC) — Interventions domain per CDISC SDTMIG v3.4. 45 variables.
- CDTM 分类：Interventions 类
- 主键：STUDYID, DOMAIN, USUBJID, ECSEQ
- 变量数：45（Req=5, Exp=5）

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
| ECSEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| ECGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| ECREFID | Identifier | Char | Perm | Internal or external identifier (e.g., kit number, bottle la… |
| ECSPID | Identifier | Char | Perm | Sponsor-defined reference number. May be preprinted on the C… |
| ECLNKID | Identifier | Char | Perm | Identifier used to link related records across domains. |
| ECLNKGRP | Identifier | Char | Perm | Identifier used to link related, grouped records across doma… |
| ECTRT | Topic | Char | Req | Name of the intervention treatment known to the subject and/… |
| ECMOOD | Record Qualifier | Char | Perm | Mode or condition of the record specifying whether the inter… |
| ECCAT | Grouping Qualifier | Char | Perm | Used to define a category of related ECTRT values. |
| ECSCAT | Grouping Qualifier | Char | Perm | A further categorization of ECCAT values. |
| ECPRESP | Variable Qualifier | Char | Perm | Used when a specific intervention is prespecified. Values sh… |
| ECOCCUR | Record Qualifier | Char | Perm | Used to indicate whether a treatment occurred when informati… |
| ECREASOC | Record Qualifier | Char | Perm | The reason for the value in --OCCUR. If --OCCUR = "N", this… |
| ECDOSE | Record Qualifier | Num | Exp | Amount of ECTRT when numeric. Not populated when ECDOSTXT is… |
| ECDOSTXT | Record Qualifier | Char | Perm | Amount of ECTRT when non-numeric. Dosing amounts or a range… |
| ECDOSU | Variable Qualifier | Char | Exp | Units for ECDOSE, ECDOSTOT, or ECDOSTXT. |
| ECDOSFRM | Variable Qualifier | Char | Exp | Dose form for ECTRT. Examples: "TABLET", "LOTION". |
| ECDOSFRQ | Record Qualifier | Char | Perm | Usually expressed as the number of repeated administrations… |
| ECDOSTOT | Record Qualifier | Num | Perm | Total daily dose of ECTRT using the units in ECDOSU. Used wh… |
| ECDOSRGM | Record Qualifier | Char | Perm | Text description of the intended schedule or regimen for the… |
| ECROUTE | Variable Qualifier | Char | Perm | Route of administration for the intervention. Examples: "ORA… |
| ECLOT | Record Qualifier | Char | Perm | Lot number of the ECTRT product. |
| ECLOC | Record Qualifier | Char | Perm | Specifies location of administration. Example: "ARM", "LIP". |
| ECLAT | Variable Qualifier | Char | Perm | Qualifier for anatomical location further detailing laterali… |
| ECDIR | Variable Qualifier | Char | Perm | Qualifier for anatomical location further detailing directio… |
| ECPORTOT | Variable Qualifier | Char | Perm | Qualifier for anatomical location further detailing distribu… |
| ECFAST | Record Qualifier | Char | Perm | Indicator used to identify fasting status. Examples: "Y", "N… |
| ECPSTRG | Record Qualifier | Num | Perm | Amount of an active ingredient expressed quantitatively per… |
| ECPSTRGU | Variable Qualifier | Char | Perm | Unit for ECPSTRG. Examples: "mg/TABLET", "mg/mL". |
| ECADJ | Record Qualifier | Char | Perm | Describes reason or explanation of why a dose is adjusted. |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| ECSTDTC | Timing | Char | Exp | The date/time when administration of the treatment indicated… |
| ECENDTC | Timing | Char | Exp | The date/time when administration of the treatment indicated… |
| ECSTDY | Timing | Num | Perm | Study day of ECSTDTC relative to the sponsor-defined DM.RFST… |
| ECENDY | Timing | Num | Perm | Study day of ECENDTC relative to the sponsor-defined DM.RFST… |
| ECDUR | Timing | Char | Perm | Collected duration of administration. Used only if collected… |
| ECTPT | Timing | Char | Perm | Text description of time when administration should occur. T… |
| ECTPTNUM | Timing | Num | Perm | Numerical version of ECTPT to aid in sorting. |
| ECELTM | Timing | Char | Perm | Planned elapsed time relative to the planned fixed reference… |
| ECTPTREF | Timing | Char | Perm | Name of the fixed reference point referred to by ECELTM, ECT… |
| ECRFTDTC | Timing | Char | Perm | Date/time for a fixed reference time point defined by ECTPTR… |

## 4. 补充变量决策

- **时间类变量**：TAETORD, EPOCH, ECSTDTC, ECENDTC, ECSTDY ...（ISO 8601 格式）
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
