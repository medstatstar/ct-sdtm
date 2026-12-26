# PE Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`pe.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- Physical Examinations（Physical Examinations）域 — Physical Examination 体格检查域
- 英文全称：Physical Examinations (PE) — Findings domain per CDISC SDTMIG v3.4. One record per subject per finding per time point. 38 variables.
- CDTM 分类：Findings 类
- 主键：STUDYID, DOMAIN, USUBJID, PESEQ
- 变量数：38（Req=6, Exp=4）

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
| PESEQ | Identifier | Num | Req | Sequence number to ensure uniqueness of records within a dat… |
| PEGRPID | Identifier | Char | Perm | Used to link together a block of related records in a single… |
| PESPID | Identifier | Char | Perm | Sponsor-defined reference number. Perhaps preprinted on the… |
| PETESTCD | Topic | Char | Req | Short name of a part of the body examined in a physical exam… |
| PETEST | Synonym Qualifier | Char | Req | Long name of a part of the body examined in a physical exami… |
| PEMODIFY | Synonym Qualifier | Char | Perm | If the value of PEORRES is modified for coding purposes, the… |
| PECAT | Grouping Qualifier | Char | Perm | Used to define a category of topic-variable values. Example:… |
| PESCAT | Grouping Qualifier | Char | Perm | Used to define a further categorization of --CAT values. |
| PEBODSYS | Record Qualifier | Char | Perm | Body system or organ class (e.g., MedDRA SOC) that is involv… |
| PEORRES | Result Qualifier | Char | Exp | Text description of any abnormal findings. If the examinatio… |
| PEORRESU | Variable Qualifier | Char | Perm | Original units in which the data were collected. The unit fo… |
| PESTRESC | Result Qualifier | Char | Exp | If there are findings for a body system, then either the dic… |
| PESTAT | Record Qualifier | Char | Perm | Used to indicate exam not done. Must be null if a result exi… |
| PEREASND | Record Qualifier | Char | Perm | Describes why an examination was not performed or why a body… |
| PELOC | Record Qualifier | Char | Perm | Anatomical location of the subject relevant to the collectio… |
| PELAT | Variable Qualifier | Char | Perm | Qualifier for anatomical location or specimen further detail… |
| PEMETHOD | Record Qualifier | Char | Perm | Method of the test or examination. Examples: "PALPATION", "P… |
| PELOBXFL | Record Qualifier | Char | Perm | Operationally derived indicator used to identify the last no… |
| PEBLFL | Record Qualifier | Char | Perm | {Y, N} |
| PEEVAL | Record Qualifier | Char | Perm | Role of the person who provided the evaluation. Used only fo… |
| VISITNUM | Timing | Num | Exp | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Timing | Char | Perm | Protocol-defined description of a clinical encounter. May be… |
| VISITDY | Timing | Num | Perm | Planned study day of VISIT. Should be an integer. |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| PEDTC | Timing | Char | Exp | Date and time of the physical examination represented in ISO… |
| PEDY | Timing | Num | Perm | Study day of physical exam, measured as integer days. Algori… |
| PELNKID | Identifier | Char | Perm | Link ID |
| PESTRESN | Topic | Num | Perm | Standardized Result in Numeric Format |
| PESTRESU | Topic | Char | Perm | Standardized Units |
| PENAM | Record Qualifier | Char | Perm | Vendor Name |
| PEMETOD | Record Qualifier | Char | Perm | Method of Test or Examination |
| PEDRFL | Record Qualifier | Char | Perm | Derivation Flag |
| PEORRES2 | Topic | Char | Perm | Result or Finding in Original Units 2 |
| PEEVALID | Record Qualifier | Char | Perm | Validity of the Finding |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
- **CT 约束变量**：PEBLFL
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
| SV（SV） | 检查日期 ↔ 访视日期 | 访视时间窗内检查 |
| AE（AE） | 体格检查异常 → AE 关联 | 异常发现可能触发 AE |
