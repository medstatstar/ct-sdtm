# IS Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`is.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- IS（Immunogenicity Specimen Assessments）域 — 免疫原性数据。收集受试者的抗体和免疫原性检测结果。
- 英文全称：Immunogenicity Specimen Assessments (IS) — Findings domain per CDISC SDTMIG v3.4. One record per immunogenicity result per subject. 54 variables.
- CDTM 分类：Findings 类
- 主键：STUDYID, DOMAIN, USUBJID, ISSEQ
- 变量数：54（Req=6, Exp=13）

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
| NHOID | Identifier | Char | Perm | Sponsor-defined identifier for a non-host organism which sho… |
| ISSEQ | Identifier | Num | Req | Sequence number to ensure uniqueness of records within a dat… |
| ISGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| ISREFID | Identifier | Char | Perm | Internal or external specimen identifier. Example: "458975-0… |
| ISSPID | Identifier | Char | Perm | Sponsor-defined identifier. |
| ISTESTCD | Topic | Char | Req | Short name of the measurement, test, or examination describe… |
| ISTEST | Synonym Qualifier | Char | Req | Verbatim name of the test or examination used to obtain the… |
| ISTSTCND | Variable Qualifier | Char | Perm | Identifies any planned condition imposed by the assay system… |
| ISCNDAGT | Record Qualifier | Char | Perm | The textual description of the agent used to impose a test c… |
| ISBDAGNT | Variable Qualifier | Char | Perm | Text description of the agent that is binding to the entity… |
| ISTSTOPO | Variable Qualifier | Char | Perm | Text description of the high-level purpose of the test at th… |
| ISMSCBCE | Variable Qualifier | Char | Perm | Text description of the entity secreted by the cells represe… |
| ISTSTDTL | Variable Qualifier | Char | Perm | Further description of ISTESTCD and ISTEST. |
| ISCAT | Grouping Qualifier | Char | Perm | Used to define a category of topic-variable values across su… |
| ISSCAT | Grouping Qualifier | Char | Perm | A further categorization of ISCAT. |
| ISORRES | Result Qualifier | Char | Exp | Result of the measurement or finding as originally received… |
| ISORRESU | Variable Qualifier | Char | Exp | Original units in which the data were collected. The unit fo… |
| ISORNRLO | Variable Qualifier | Char | Exp | Lower end of reference range for continuous measurement in o… |
| ISORNRHI | Variable Qualifier | Char | Exp | Upper end of reference range for continuous measurement in o… |
| ISSTRESC | Result Qualifier | Char | Exp | Contains the result value for all findings copied or derived… |
| ISSTRESN | Result Qualifier | Num | Exp | Used for continuous or numeric results or findings in standa… |
| ISSTRESU | Variable Qualifier | Char | Exp | Standardized units used for ISSTRESC and ISSTRESN. Examples:… |
| ISSTNRLO | Variable Qualifier | Num | Exp | Lower end of reference range for continuous measurements for… |
| ISSTNRHI | Variable Qualifier | Num | Exp | Upper end of reference range for continuous measurements in… |
| ISSTNRC | Variable Qualifier | Char | Perm | For normal range values that are character in ordinal scale… |
| ISNRIND | Variable Qualifier | Char | Exp | Indicates where the value falls with respect to reference ra… |
| ISSTAT | Record Qualifier | Char | Perm | Used to indicate a test was not done. Should be null if a re… |
| ISREASND | Record Qualifier | Char | Perm | Describes why a measurement or test was not performed. Used… |
| ISNAM | Record Qualifier | Char | Perm | Name or identifier of the laboratory or vendor who provided… |
| ISSPEC | Record Qualifier | Char | Perm | Defines the types of specimen used for a measurement. Exampl… |
| ISSPCCND | Record Qualifier | Char | Perm | Free or standardized text describing the condition of the sp… |
| ISSPCUFL | Record Qualifier | Char | Perm | Describes the usability of the specimen for the test. The va… |
| ISMETHOD | Record Qualifier | Char | Perm | Method of the test or examination. Examples: "ELISA", "ELISP… |
| ISLOBXFL | Record Qualifier | Char | Perm | Operationally derived indicator used to identify the last no… |
| ISBLFL | Record Qualifier | Char | Perm | Indicator used to identify a baseline value. Should be "Y" o… |
| ISDRVFL | Record Qualifier | Char | Perm | Used to indicate a derived record. The value should be "Y" o… |
| ISLLOQ | Variable Qualifier | Num | Exp | Indicates the lower limit of quantitation for an assay. Unit… |
| VISITNUM | Timing | Num | Exp | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Timing | Char | Perm | Protocol-defined description of a clinical encounter. May be… |
| VISITDY | Timing | Num | Perm | Planned study day of the visit based upon RFSTDTC in Demogra… |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| ISDTC | Timing | Char | Exp | Collection date and time of an observation. |
| ISENDTC | Timing | Char | Perm | End date/time of the observation. |
| ISDY | Timing | Num | Perm | Actual study day of visit/collection/exam expressed in integ… |
| ISENDY | Timing | Num | Perm | Actual study day of end of observation expressed in integer… |
| ISTPT | Timing | Char | Perm | Text description of time when specimen should be taken. This… |
| ISTPTNUM | Timing | Num | Perm | Numerical version of ISTPT to aid in sorting. |
| ISELTM | Timing | Char | Perm | Planned elapsed time (in ISO 8601) relative to a planned fix… |
| ISTPTREF | Timing | Char | Perm | Name of the fixed reference point referred to by ISELTM, IST… |
| ISRFTDTC | Timing | Char | Perm | Date/time of the reference time point, ISTPTREF. |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
- **Exp（期望）变量**：13 个，建议尽量填写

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
