# CP Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`cp.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Cell Phenotyping Findings (CP) — Findings domain per CDISC SDTMIG v3.4. 62 variables.
- CDTM 分类：Findings 类
- 主键：STUDYID, DOMAIN, USUBJID, CPSEQ
- 变量数：62（Req=6, Exp=4）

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
| CPSEQ | Identifier | Num | Req | Sequence number to ensure uniqueness of subject records with… |
| CPGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| CPREFID | Identifier | Char | Perm | Internal or external specimen identifier. |
| CPSPID | Identifier | Char | Perm | Sponsor-defined reference number. May be preprinted on the C… |
| CPLNKID | Identifier | Char | Perm | Identifier used to link related records across domains. This… |
| CPLNKGRP | Identifier | Char | Perm | Identifier used to link related records across domains. This… |
| CPTESTCD | Topic | Char | Req | Short name of the measurement, test, or examination describe… |
| CPTEST | Synonym Qualifier | Char | Req | Long name for CPTESTCD. For cell phenotyping, the name (ofte… |
| CPSBMRKS | Variable Qualifier | Char | Perm | Used to further subset the cell population identified in CPT… |
| CPCELSTA | Variable Qualifier | Char | Perm | A textual description of a subset of the cell population ide… |
| CPCSMRKS | Variable Qualifier | Char | Perm | Identifies the marker(s) or indicator(s) used to define the… |
| CPTSTCND | Variable Qualifier | Char | Perm | Identifies any planned condition imposed by the assay system… |
| CPCNDAGT | Record Qualifier | Char | Perm | The textual description of the agent, if applicable, used to… |
| CPBDAGNT | Record Qualifier | Char | Perm | The textual description of the agent that is binding to the… |
| CPABCLID | Record Qualifier | Char | Perm | Identifies the antibody clone (e.g., supplier-provided catal… |
| CPMRKSTR | Record Qualifier | Char | Exp | The text string identifying the full set of markers/indicato… |
| CPGATE | Record Qualifier | Char | Perm | The sponsor-defined name assigned to a gate. Gates are elect… |
| CPGATDEF | Record Qualifier | Char | Perm | The text string identifying the set of parameters and the or… |
| CPSPTSTD | Record Qualifier | Char | Perm | Sponsor's description of a test. The variable is intended to… |
| CPCAT | Grouping Qualifier | Char | Perm | Used to define a category of topic-variable values across su… |
| CPSCAT | Grouping Qualifier | Char | Perm | A further categorization of CPCAT. |
| CPTSTPNL | Grouping Qualifier | Char | Perm | Sponsor-defined textual description used to group tests run… |
| CPORRES | Result Qualifier | Char | Exp | Result of the measurement or finding as originally received… |
| CPORRESU | Variable Qualifier | Char | Perm | Original units in which the data were collected. The unit fo… |
| CPRESSCL | Record Qualifier | Char | Perm | Classifies the scale of the original result value with respe… |
| CPRESTYP | Record Qualifier | Char | Perm | Classifies the kind of result (i.e., property type) original… |
| CPCOLSRT | Record Qualifier | Char | Perm | Used to indicate the type of collected summary result. This… |
| CPORNRLO | Variable Qualifier | Char | Perm | Lower end of reference range for continuous measurement in o… |
| CPORNRHI | Variable Qualifier | Char | Perm | Upper end of reference range for continuous measurement in o… |
| CPSTRESC | Result Qualifier | Char | Exp | Contains the result value for all findings, copied or derive… |
| CPSTRESN | Result Qualifier | Num | Perm | Used for continuous or numeric results or findings in standa… |
| CPSTRESU | Variable Qualifier | Char | Perm | Standardized unit used for CPSTRESC or CPSTRESN. |
| CPSTNRLO | Variable Qualifier | Num | Perm | Lower end of reference range for continuous measurements for… |
| CPSTNRHI | Variable Qualifier | Num | Perm | Upper end of reference range for continuous measurements in… |
| CPNRIND | Variable Qualifier | Char | Perm | Indicates where the value falls with respect to reference ra… |
| CPSTAT | Record Qualifier | Char | Perm | Used to indicate that the test was not performed or that it… |
| CPREASND | Record Qualifier | Char | Perm | Describes why a test was not performed, e.g., "BROKEN EQUIPM… |
| CPNAM | Record Qualifier | Char | Perm | The name or identifier of the laboratory that performed the… |
| CPLOINC | Synonym Qualifier | Char | Perm | Code for the test from the LOINC code system. The sponsor is… |
| CPSPEC | Record Qualifier | Char | Perm | Defines the type of specimen used for a measurement. Example… |
| CPSPCCND | Record Qualifier | Char | Perm | The physical state or quality of a specimen for an assessmen… |
| CPMETHOD | Record Qualifier | Char | Perm | Method of the test or examination. Example: "FLOW CYTOMETRY"… |
| CPANMETH | Record Qualifier | Char | Perm | Analysis method applied to obtain a summarized result. Analy… |
| CPLOBXFL | Record Qualifier | Char | Perm | Operationally-derived indicator used to identify the last no… |
| CPBLFL | Record Qualifier | Char | Perm | Indicator used to identify a baseline value. The value shoul… |
| CPDRVFL | Record Qualifier | Char | Perm | Used to indicate a derived record. The value should be "Y" o… |
| CPCLSIG | Record Qualifier | Char | Perm | Used to indicate whether a collected observation is clinical… |
| VISITNUM | Timing | Num | Perm | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Timing | Char | Perm | Protocol-defined description of clinical encounter. May be u… |
| VISITDY | Timing | Num | Perm | Planned study day of the visit based upon RFSTDTC in Demogra… |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| CPDTC | Timing | Char | Exp | Date/time of specimen collection represented in ISO 8601 cha… |
| CPDY | Timing | Num | Perm | Study day of specimen collection, measured in integer days.… |
| CPTPT | Timing | Char | Perm | Text description of time when a specimen is to be taken, as… |
| CPTPTNUM | Timing | Num | Perm | Numerical version of CPTPT to aid in sorting. When CPTPT is… |
| CPELTM | Timing | Char | Perm | Planned elapsed time relative to the planned fixed reference… |
| CPTPTREF | Timing | Char | Perm | Descriptive name of the fixed reference point referred to by… |
| CPRFTDTC | Timing | Char | Perm | Date/time for a fixed reference time point defined by CPTPTR… |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
- **Exp（期望）变量**：4 个，建议尽量填写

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
