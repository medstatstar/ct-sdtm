# MS Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`ms.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- Morphology（Morphology）域 — Morphology 形态学域（v3.4 新增，取代 MO）
- 英文全称：Morphology (MS) — Findings domain per CDISC SDTMIG v3.4. One record per subject per finding per time point. 63 variables.
- CDTM 分类：Findings 类
- 主键：STUDYID, DOMAIN, USUBJID, MSSEQ
- 变量数：63（Req=6, Exp=4）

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
| MSSEQ | Identifier | Num | Req | Sequence number to ensure uniqueness of records within a dat… |
| MSGRPID | Identifier | Char | Perm | Optional group identifier, used to link together a block of… |
| MSREFID | Identifier | Char | Perm | Optional internal or external identifier (e.g., an identifie… |
| MSSPID | Identifier | Char | Perm | Sponsor-defined reference number. May be preprinted on the C… |
| MSLNKID | Identifier | Char | Perm | Identifier used to link related records across domains. This… |
| MSTESTCD | Topic | Char | Req | Short character value for MSTEST used as a column name when… |
| MSTEST | Synonym Qualifier | Char | Req | Verbatim name of the test or examination used to obtain the… |
| MSAGENT | Variable Qualifier | Char | Exp | The name of the agent for which resistance is tested. The ag… |
| MSCONC | Variable Qualifier | Num | Perm | Numeric concentration of agent listed in MSAGENT. |
| MSCONCU | Variable Qualifier | Char | Perm | Units for value of the agent concentration listed in MSCONC.… |
| MSTSTDTL | Variable Qualifier | Char | Perm | Further description of MSTESTCD and MSTEST. |
| MSCAT | Grouping Qualifier | Char | Perm | Used to define a category of MSTEST values. |
| MSSCAT | Grouping Qualifier | Char | Perm | Used to define a further categorization of MSCAT values. |
| MSORRES | Result Qualifier | Char | Exp | Result of the measurement or finding as originally received… |
| MSORRESU | Variable Qualifier | Char | Perm | Unit for MSORRES. Examples: "ug/mL". |
| MSSTRESC | Result Qualifier | Char | Exp | Contains the result value for all findings, copied or derive… |
| MSSTRESN | Result Qualifier | Num | Perm | Used for continuous or numeric results or findings in standa… |
| MSSTRESU | Variable Qualifier | Char | Perm | Standardized units used for MSSTRESC and MSSTRESN. Example:… |
| MSNRIND | Variable Qualifier | Char | Perm | Used to indicate the value is outside the normal range or re… |
| MSRESCAT | Variable Qualifier | Char | Perm | Used to categorize the result of a finding. In SDTMIG v3.2,… |
| MSSTAT | Record Qualifier | Char | Perm | Used to indicate that a question was not asked or a test was… |
| MSREASND | Record Qualifier | Char | Perm | Reason not done. Used in conjunction with MSSTAT when value… |
| MSXFN | Record Qualifier | Char | Perm | Filename for an external file. |
| MSNAM | Record Qualifier | Char | Perm | Name or identifier of the vendor (e.g., laboratory) that pro… |
| MSLOINC | Synonym Qualifier | Char | Perm | Logical Observation Identifiers Names and Codes (LOINC) code… |
| MSSPEC | Record Qualifier | Char | Perm | Defines the type of specimen used for a measurement. Example… |
| MSSPCCND | Record Qualifier | Char | Perm | Defines the condition of the specimen. Example: "CLOUDY". |
| MSLOC | Record Qualifier | Char | Perm | Anatomical location of the subject relevant to the collectio… |
| MSLAT | Variable Qualifier | Char | Perm | Qualifier for anatomical location or specimen further detail… |
| MSDIR | Variable Qualifier | Char | Perm | Qualifier for anatomical location or specimen further detail… |
| MSMETHOD | Record Qualifier | Char | Perm | Method of the test or examination. Examples: "EPSILOMETER",… |
| MSANMETH | Record Qualifier | Char | Perm | Analysis method applied to obtain a summarized result. Analy… |
| MSLOBXFL | Record Qualifier | Char | Perm | Operationally derived indicator used to identify the last no… |
| MSBLFL | Record Qualifier | Char | Perm | {Y, N} |
| MSFAST | Record Qualifier | Char | Perm | Indicator used to identify fasting status. Valid values incl… |
| MSDRVFL | Record Qualifier | Char | Perm | Used to indicate a derived record (e.g., a record that repre… |
| MSEVAL | Record Qualifier | Char | Perm | Role of the person who provided the evaluation. Used only fo… |
| MSEVALID | Variable Qualifier | Char | Perm | Used to distinguish multiple evaluators with the same role r… |
| MSACPTFL | Record Qualifier | Char | Perm | In cases where more than 1 assessor provides an evaluation o… |
| MSLLOQ | Variable Qualifier | Num | Perm | Indicates the lower limit of quantitation for an assay. Unit… |
| MSULOQ | Variable Qualifier | Num | Perm | Indicates the upper limit of quantitation for an assay. Unit… |
| MSREPNUM | Record Qualifier | Num | Perm | The incidence number of a test that is repeated within a giv… |
| VISITNUM | Timing | Num | Exp | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Timing | Char | Perm | Protocol-defined description of a clinical encounter. |
| VISITDY | Timing | Num | Perm | Planned study day of VISIT. Should be an integer. |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| MSDTC | Timing | Char | Perm | Collection date and time of an observation. |
| MSDY | Timing | Num | Perm | Actual study day of visit/collection/exam expressed in integ… |
| MSDUR | Timing | Char | Perm | Collected duration of an event, intervention, or finding. Us… |
| MSTPT | Timing | Char | Perm | Text description of time when a measurement or observation s… |
| MSTPTNUM | Timing | Num | Perm | Numeric version of planned time point used in sorting. |
| MSELTM | Timing | Char | Perm | Planned elapsed time relative to a planned fixed reference (… |
| MSTPTREF | Timing | Char | Perm | Description of the fixed reference point referred to by MSEL… |
| MSRFTDTC | Timing | Char | Perm | Date/time for a fixed reference time point defined by MSTPTR… |
| MSEVLINT | Timing | Char | Perm | Duration of interval associated with an observation such as… |
| MSEVINTX | Timing | Char | Perm | Evaluation interval associated with an observation, where th… |
| MSMETOD | Record Qualifier | Char | Perm | Method of Test or Examination |
| MSDRFL | Record Qualifier | Char | Perm | Derivation Flag |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
- **CT 约束变量**：MSBLFL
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
