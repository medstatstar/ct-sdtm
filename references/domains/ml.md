# ML Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`ml.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Medical History (Legacy) (ML) — Interventions domain per CDISC SDTMIG v3.4. 37 variables.
- CDTM 分类：Interventions 类
- 主键：STUDYID, DOMAIN, USUBJID, MLSEQ
- 变量数：37（Req=5, Exp=0）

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
| MLSEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| MLGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| MLSPID | Identifier | Char | Perm | Sponsor-defined reference number. Examples: a number preprin… |
| MLTRT | Topic | Char | Req | Verbatim food product name that is either preprinted or coll… |
| MLCAT | Grouping Qualifier | Char | Perm | Used to define a category of MLTRT values. |
| MLSCAT | Grouping Qualifier | Char | Perm | Used to define a further categorization of MLCAT values. |
| MLPRESP | Variable Qualifier | Char | Perm | Used when a specific meal is prespecified on a CRF. Values s… |
| MLOCCUR | Record Qualifier | Char | Perm | Used to record whether a prespecified meal occurred when inf… |
| MLSTAT | Record Qualifier | Char | Perm | Used to indicate when a question about the occurrence of a p… |
| MLREASND | Record Qualifier | Char | Perm | Describes the reason a response to a question about the occu… |
| MLDOSE | Record Qualifier | Num | Perm | Amount of MLTRT consumed. Not populated when MLDOSTXT is pop… |
| MLDOSTXT | Record Qualifier | Char | Perm | Amount description of MLTRT consumed, collected in text form… |
| MLDOSU | Variable Qualifier | Char | Perm | Units for MLDOSE, MLDOSTOT, or MLDOSTXT. |
| MLDOSFRM | Variable Qualifier | Char | Perm | Dosage form for MLTRT. Example: "BAR, CHEWABLE". |
| VISITNUM | Timing | Num | Perm | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Timing | Char | Perm | Protocol-defined description of a clinical encounter. |
| VISITDY | Timing | Num | Perm | Planned study day of VISIT. Should be an integer. |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| MLDTC | Timing | Char | Perm | Collection date and time of the meal represented in ISO 8601… |
| MLSTDTC | Timing | Char | Perm | Start date/time of the meal represented in ISO 8601 characte… |
| MLENDTC | Timing | Char | Perm | End date/time of the meal represented in ISO 8601 character… |
| MLDY | Timing | Num | Perm | Actual study day of the visit/collection expressed in intege… |
| MLSTDY | Timing | Num | Perm | Actual study day of start of the meal expressed in integer d… |
| MLENDY | Timing | Num | Perm | Actual study day of end of the meal expressed in integer day… |
| MLDUR | Timing | Char | Perm | Collected duration of the meal represented in ISO 8601 chara… |
| MLTPT | Timing | Char | Perm | Text description of time when a measurement or observation s… |
| MLTPTNUM | Timing | Num | Perm | Numeric version of planned time point used in sorting. |
| MLELTM | Timing | Char | Perm | Planned elapsed time (in ISO 8601) relative to the planned f… |
| MLTPTREF | Timing | Char | Perm | Description of the fixed reference point referred to by MLEL… |
| MLRFTDTC | Timing | Char | Perm | Date/time for a fixed reference time point defined by MLTPTR… |
| MIDS | Timing | Char | Perm | The name of a specific instance of a disease milestone type… |
| RELMIDS | Timing | Char | Perm | The temporal relationship of the observation to the disease… |
| MIDSDTC | Timing | Char | Perm | The start date/time of the disease milestone instance name i… |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
- **Exp（期望）变量**：0 个，建议尽量填写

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
