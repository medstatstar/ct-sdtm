# QS Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`qs.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- Questionnaires（Questionnaires）域 — Questionnaires 问卷域
- 英文全称：Questionnaires (QS) — Findings domain per CDISC SDTMIG v3.4. One record per subject per questionnaire item per time point. 43 variables.
- CDTM 分类：Findings 类
- 主键：STUDYID, DOMAIN, USUBJID, QSSEQ
- 变量数：43（Req=7, Exp=5）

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
| QSSEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| QSGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| QSSPID | Identifier | Char | Perm | Sponsor-defined reference number. May be preprinted on the C… |
| QSTESTCD | Topic | Char | Req | Topic variable for QS. Short name for the value in QSTEST, w… |
| QSTEST | Synonym Qualifier | Char | Req | Verbatim name of the question or group of questions used to… |
| QSCAT | Grouping Qualifier | Char | Req | Used to specify the questionnaire in which the question iden… |
| QSSCAT | Grouping Qualifier | Char | Perm | A further categorization of the questions within the categor… |
| QSORRES | Result Qualifier | Char | Exp | Finding as originally received or collected (e.g., "RARELY",… |
| QSORRESU | Variable Qualifier | Char | Perm | Original units in which the data were collected. The unit fo… |
| QSSTRESC | Result Qualifier | Char | Exp | Contains the finding for all questions or subscores copied o… |
| QSSTRESN | Result Qualifier | Num | Perm | Used for continuous or numeric findings in standard format;… |
| QSSTRESU | Variable Qualifier | Char | Perm | Standardized unit used for QSSTRESC or QSSTRESN. |
| QSSTAT | Record Qualifier | Char | Perm | Used to indicate that a question was not done or was not ans… |
| QSREASND | Record Qualifier | Char | Perm | Describes why a question was not answered. Used in conjuncti… |
| QSMETHOD | Record Qualifier | Char | Perm | Method of the test or examination. |
| QSLOBXFL | Record Qualifier | Char | Exp | Operationally derived indicator used to identify the last no… |
| QSBLFL | Record Qualifier | Char | Perm | {Y, N} |
| QSDRVFL | Record Qualifier | Char | Perm | Used to indicate a derived record. The value should be "Y" o… |
| VISITNUM | Timing | Num | Exp | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Timing | Char | Perm | Protocol-defined description of clinical encounter. May be u… |
| VISITDY | Timing | Num | Perm | Planned study day of the visit based upon RFSTDTC in Demogra… |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| QSDTC | Timing | Char | Exp | Date of questionnaire. |
| QSDY | Timing | Num | Perm | Study day of finding collection, measured as integer days. A… |
| QSTPT | Timing | Char | Perm | Text description of time when questionnaire should be admini… |
| QSTPTNUM | Timing | Num | Perm | Numerical version of QSTPT to aid in sorting. |
| QSELTM | Timing | Char | Perm | Planned elapsed time (in ISO 8601) relative to a planned fix… |
| QSTPTREF | Timing | Char | Perm | Name of the fixed reference point referred to by QSELTM, QST… |
| QSRFTDTC | Timing | Char | Perm | Date/time of the reference time point, QSTPTREF. |
| QSEVLINT | Timing | Char | Perm | Evaluation interval associated with a QSTEST question repres… |
| QSEVINTX | Timing | Char | Perm | Evaluation interval associated with an observation, where th… |
| QSLNKID | Identifier | Char | Perm | Link ID |
| QSNAM | Record Qualifier | Char | Perm | Vendor Name |
| QSMETOD | Record Qualifier | Char | Perm | Method of Test or Examination |
| QSDRFL | Record Qualifier | Char | Perm | Derivation Flag |
| QSEVAL | Record Qualifier | Char | Perm | Evaluator |
| QSORRES2 | Topic | Char | Perm | Result or Finding in Original Units 2 |
| QSEVALID | Record Qualifier | Char | Perm | Validity of the Finding |
| QSDAT | Timing | Char | Perm | Date of Collection |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
- **CT 约束变量**：QSBLFL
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
