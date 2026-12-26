# AG Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`ag.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Accompanying Therapies (AG) — Interventions domain per CDISC SDTMIG v3.4. 41 variables.
- CDTM 分类：Interventions 类
- 主键：STUDYID, DOMAIN, USUBJID, AGSEQ
- 变量数：41（Req=5, Exp=1）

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
| AGSEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| AGGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| AGSPID | Identifier | Char | Perm | Sponsor-defined reference number. May be preprinted on the C… |
| AGLNKID | Identifier | Char | Perm | Identifier used to link related records across domains.This… |
| AGLNKGRP | Identifier | Char | Perm | Identifier used to link related records across domains.This… |
| AGTRT | Topic | Char | Req | Verbatim medication name that is either preprinted or collec… |
| AGMODIFY | Synonym Qualifier | Char | Perm | If AGTRT is modified to facilitate coding, then AGMODIFY wil… |
| AGDECOD | Synonym Qualifier | Char | Perm | Standardized or dictionary-derived text description of AGTRT… |
| AGCAT | Grouping Qualifier | Char | Perm | Used to define a category of agent. Examples: "CHALLENGE AGE… |
| AGSCAT | Grouping Qualifier | Char | Perm | Further categorization of agent. |
| AGPRESP | Variable Qualifier | Char | Perm | Used to indicate whether ("Y"/null) information about the us… |
| AGOCCUR | Record Qualifier | Char | Perm | When the use of specific agent is solicited, AGOCCUR is used… |
| AGSTAT | Record Qualifier | Char | Perm | Used to indicate that a question about a prespecified agent… |
| AGREASND | Record Qualifier | Char | Perm | Describes the reason a response to a question about the occu… |
| AGCLAS | Variable Qualifier | Char | Perm | Drug class. May be obtained from coding. When coding to a si… |
| AGCLASCD | Variable Qualifier | Char | Perm | Class code corresponding to AGCLAS. Drug class. May be obtai… |
| AGDOSE | Record Qualifier | Num | Perm | Amount of AGTRT taken. |
| AGDOSTXT | Record Qualifier | Char | Perm | Dosing amounts or a range of dosing information collected in… |
| AGDOSU | Variable Qualifier | Char | Perm | Units for AGDOSE and AGDOSTXT. Examples: "ng", "mg", "mg/kg"… |
| AGDOSFRM | Variable Qualifier | Char | Perm | Dose form for AGTRT. Examples: "TABLET", "AEROSOL". |
| AGDOSFRQ | Record Qualifier | Char | Perm | Usually expressed as the number of repeated administrations… |
| AGROUTE | Variable Qualifier | Char | Perm | Route of administration for AGTRT. Example: "ORAL". |
| VISITNUM | Timing | Num | Exp | 1. Clinical encounter number. \n 2. Numeric version of VISIT… |
| VISIT | Timing | Char | Perm | 1. Protocol-defined description of clinical encounter. \n 2.… |
| VISITDY | Timing | Num | Perm | Planned study day of the visit based upon RFSTDTC in Demogra… |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| AGSTDTC | Timing | Char | Perm | The date/time when administration of the treatment indicated… |
| AGENDTC | Timing | Char | Perm | The date/time when administration of the treatment indicated… |
| AGSTDY | Timing | Num | Perm | Study day of start of agent relative to the sponsor-defined… |
| AGENDY | Timing | Num | Perm | Study day of end of agent relative to the sponsor-defined RF… |
| AGDUR | Timing | Char | Perm | Collected duration for an agent episode. Used only if collec… |
| AGSTRF | Timing | Char | Perm | Describes the start of the agent relative to sponsor-defined… |
| AGENRF | Timing | Char | Perm | Describes the end of the agent relative to the sponsor-defin… |
| AGSTRTPT | Timing | Char | Perm | Identifies the start of the agent as being before or after t… |
| AGSTTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |
| AGENRTPT | Timing | Char | Perm | Identifies the end of the agent as being before or after the… |
| AGENTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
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
| DM（DM） | USUBJID 外键引用 | 受试者须在 DM 中存在 |
| SV（SV） | VISIT + VISITNUM 关联 | 访视须在 SV 中存在 |
