# MB Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`mb.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Microbiology Specimen Findings (MB) — Findings domain per CDISC SDTMIG v3.4. 47 variables.
- CDTM 分类：Findings 类
- 主键：STUDYID, DOMAIN, USUBJID, MBSEQ
- 变量数：47（Req=6, Exp=5）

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
| FOCID | Identifier | Char | Perm | Identification of a focus of study-specific interest on or w… |
| MBSEQ | Identifier | Num | Req | Sequence number to ensure uniqueness of records within a dat… |
| MBGRPID | Identifier | Char | Perm | Optional group identifier, used to link together a block of… |
| MBREFID | Identifier | Char | Perm | Internal or external specimen identifier (e.g., sample ID fo… |
| MBSPID | Identifier | Char | Perm | Sponsor-defined reference number. May be preprinted on the C… |
| MBLNKID | Identifier | Char | Perm | Identifier used to link related records across domains. This… |
| MBLNKGRP | Identifier | Char | Perm | Identifier used to link related records across domains. This… |
| MBTESTCD | Topic | Char | Req | Short name of the measurement, test, or finding described in… |
| MBTEST | Synonym Qualifier | Char | Req | Verbatim name of the test or examination used to obtain the… |
| MBTSTDTL | Variable Qualifier | Char | Perm | Further description of MBTESTCD and MBTEST. Example: "VIRAL… |
| MBCAT | Grouping Qualifier | Char | Perm | Used to define a category of related records. |
| MBSCAT | Grouping Qualifier | Char | Perm | Used to define a further categorization of MBCAT values. |
| MBORRES | Result Qualifier | Char | Exp | Result of the microbiology measurement or finding as origina… |
| MBORRESU | Variable Qualifier | Char | Perm | Original unit for MBORRES. Example: "mcg/mL". |
| MBSTRESC | Result Qualifier | Char | Exp | Contains the result value for all findings copied or derived… |
| MBSTRESN | Result Qualifier | Num | Perm | Used for continuous or numeric results or findings in standa… |
| MBSTRESU | Variable Qualifier | Char | Perm | Standardized units used for MBSTRESC and MBSTRESN. |
| MBRESCAT | Variable Qualifier | Char | Perm | Used to categorize the result of a finding in a standard for… |
| MBSTAT | Record Qualifier | Char | Perm | Used to indicate that a question was not asked or a test was… |
| MBREASND | Record Qualifier | Char | Perm | Reason not done. Used in conjunction with MBSTAT when value… |
| MBNAM | Record Qualifier | Char | Perm | Name or identifier of the vendor (e.g., laboratory) that pro… |
| MBLOINC | Synonym Qualifier | Char | Perm | Logical Observation Identifiers Names and Codes (LOINC) code… |
| MBSPEC | Record Qualifier | Char | Perm | Defines the type of specimen used for a measurement. Example… |
| MBSPCCND | Record Qualifier | Char | Perm | Free or standardized text describing the condition of the sp… |
| MBLOC | Record Qualifier | Char | Perm | Anatomical location relevant to the collection of the measur… |
| MBLAT | Variable Qualifier | Char | Perm | Qualifier for specimen collection location further detailing… |
| MBDIR | Variable Qualifier | Char | Perm | Qualifier for specimen collection location further detailing… |
| MBMETHOD | Record Qualifier | Char | Exp | Method of the test or examination. Examples: "GRAM STAIN", "… |
| MBLOBXFL | Record Qualifier | Char | Perm | Operationally derived indicator used to identify the last no… |
| MBBLFL | Record Qualifier | Char | Perm | Indicator used to identify a baseline value. Should be "Y" o… |
| MBFAST | Record Qualifier | Char | Perm | Indicator used to identify fasting status. Valid values incl… |
| MBDRVFL | Record Qualifier | Char | Perm | Used to indicate a derived record (e.g., a record that repre… |
| VISITNUM | Timing | Num | Exp | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Timing | Char | Perm | Protocol-defined description of a clinical encounter. |
| VISITDY | Timing | Num | Perm | Planned study day of VISIT. Should be an integer. |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| MBDTC | Timing | Char | Exp | Date/time of specimen collection. |
| MBDY | Timing | Num | Perm | Study day of the specimen collection, measured as integer da… |
| MBTPT | Timing | Char | Perm | Text description of time when specimen should be taken. This… |
| MBTPTNUM | Timing | Num | Perm | Numeric version of MBTPT used in sorting. |
| MBELTM | Timing | Char | Perm | Planned elapsed time (in ISO 8601) relative to a planned fix… |
| MBTPTREF | Timing | Char | Perm | Name of the fixed reference point referred to by MBELTM, MBT… |
| MBRFTDTC | Timing | Char | Perm | Date/time for a fixed reference time point, MBTPTREF. |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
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
| SV（SV） | VISIT + VISITNUM 关联 | 访视须在 SV 中存在 |
