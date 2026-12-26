# OE Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`oe.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Ophthalmic Examinations (OE) — Findings domain per CDISC SDTMIG v3.4. 52 variables.
- CDTM 分类：Findings 类
- 主键：STUDYID, DOMAIN, USUBJID, OESEQ
- 变量数：52（Req=6, Exp=12）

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
| OESEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| OEGRPID | Identifier | Char | Perm | Optional group identifier, used to link together a block of… |
| OELNKID | Identifier | Char | Perm | Identifier used to link related records across domains. This… |
| OELNKGRP | Identifier | Char | Perm | Identifier used to link related records across domains. This… |
| OETESTCD | Topic | Char | Req | Short character value for OETEST used as a column name when… |
| OETEST | Synonym Qualifier | Char | Req | Long name for the test or examination used to obtain the mea… |
| OETSTDTL | Variable Qualifier | Char | Perm | Further description of OETESTCD and OETEST. |
| OECAT | Grouping Qualifier | Char | Perm | Used to define a category of topic-variable values. Examples… |
| OESCAT | Grouping Qualifier | Char | Perm | Used to define a further categorization of OECAT values. Exa… |
| OEORRES | Result Qualifier | Char | Exp | Result of the measurement or finding as originally received… |
| OEORRESU | Variable Qualifier | Char | Exp | Original unit for OEORRES. Examples: "mm", "um". |
| OEORNRLO | Variable Qualifier | Char | Perm | Lower end of normal range or reference range for results sto… |
| OEORNRHI | Variable Qualifier | Char | Perm | Upper end of normal range or reference range for results sto… |
| OESTRESC | Result Qualifier | Char | Exp | Contains the result value for all findings copied or derived… |
| OESTRESN | Result Qualifier | Num | Exp | Used for continuous or numeric results or findings in standa… |
| OESTRESU | Variable Qualifier | Char | Exp | Standardized units used for OESTRESC and OESTRESN. Examples:… |
| OESTNRLO | Variable Qualifier | Num | Perm | Lower end of normal range or reference range for standardize… |
| OESTNRHI | Variable Qualifier | Num | Perm | Upper end of normal range or reference range for standardize… |
| OESTNRC | Variable Qualifier | Char | Perm | Normal range or reference range for results stored in OESTRE… |
| OENRIND | Variable Qualifier | Char | Perm | Used to indicate the value is outside the normal range or re… |
| OERESCAT | Variable Qualifier | Char | Perm | Used to categorize the result of a finding or medical status… |
| OESTAT | Record Qualifier | Char | Perm | Used to indicate that a question was not asked or a test was… |
| OEREASND | Record Qualifier | Char | Perm | Reason not done. Used in conjunction with OESTAT when value… |
| OEXFN | Record Qualifier | Char | Perm | Filename for an external file, such as one for a retinal OCT… |
| OELOC | Record Qualifier | Char | Exp | Anatomical location of the subject relevant to the collectio… |
| OELAT | Variable Qualifier | Char | Exp | Qualifier for anatomical location or specimen further detail… |
| OEDIR | Variable Qualifier | Char | Perm | Qualifier for anatomical location or specimen further detail… |
| OEPORTOT | Variable Qualifier | Char | Perm | Qualifier for anatomical location or specimen further detail… |
| OEMETHOD | Record Qualifier | Char | Exp | Method of the test or examination. Example: "ETDRS EYE CHART… |
| OELOBXFL | Record Qualifier | Char | Exp | Operationally derived indicator used to identify the last no… |
| OEBLFL | Record Qualifier | Char | Perm | Indicator used to identify a baseline value. Should be "Y" o… |
| OEDRVFL | Record Qualifier | Char | Perm | Used to indicate a derived record (e.g., a record that repre… |
| OEEVAL | Record Qualifier | Char | Perm | Role of the person who provided the evaluation. Used only fo… |
| OEEVALID | Variable Qualifier | Char | Perm | Used to distinguish multiple evaluators with the same role r… |
| OEACPTFL | Record Qualifier | Char | Perm | In cases where more than one assessor provides an evaluation… |
| OEREPNUM | Record Qualifier | Num | Perm | The incidence number of a test that is repeated within a giv… |
| VISITNUM | Timing | Num | Exp | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Timing | Char | Perm | Protocol-defined description of a clinical encounter. |
| VISITDY | Timing | Num | Perm | Planned study day of the visit based upon RFSTDTC in Demogra… |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| OEDTC | Timing | Char | Exp | Collection date/time of the observation. |
| OEDY | Timing | Num | Exp | Actual study day of observation/exam expressed in integer da… |
| OETPT | Timing | Char | Perm | Text description of time when a measurement or observation s… |
| OETPTNUM | Timing | Num | Perm | Numeric version of planned time point used in sorting. |
| OEELTM | Timing | Char | Perm | Planned elapsed time relative to a planned fixed reference (… |
| OETPTREF | Timing | Char | Perm | Description of the fixed reference point referred to by OETP… |
| OERFTDTC | Timing | Char | Perm | Date/time of the reference time point, OETPTREF. |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
- **Exp（期望）变量**：12 个，建议尽量填写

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
