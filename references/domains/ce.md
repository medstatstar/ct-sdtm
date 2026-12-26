# CE Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`ce.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- Clinical Events（Clinical Events）域 — Clinical Events 临床事件域
- 英文全称：Clinical Events (CE) — Events domain per CDISC SDTMIG v3.4. One record per clinical event per subject. 33 variables.
- CDTM 分类：Events 类
- 主键：STUDYID, DOMAIN, USUBJID, CESEQ
- 变量数：33（Req=5, Exp=0）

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
| CESEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| CEGRPID | Identifier | Char | Perm | Used to link together a block of related records for a subje… |
| CEREFID | Identifier | Char | Perm | Internal or external identifier (e.g., lab specimen ID, UUID… |
| CESPID | Identifier | Char | Perm | Sponsor-defined identifier. |
| CETERM | Topic | Char | Req | Term for the medical condition or event. Most likely preprin… |
| CEDECOD | Synonym Qualifier | Char | Perm | Controlled terminology for the name of the clinical event. T… |
| CECAT | Grouping Qualifier | Char | Perm | Used to define a category of related records. |
| CESCAT | Grouping Qualifier | Char | Perm | A further categorization of the condition or event. |
| CEPRESP | Variable Qualifier | Char | Perm | Used to indicate whether the event in CETERM was prespecifie… |
| CEOCCUR | Record Qualifier | Char | Perm | Used when the occurrence of specific events is solicited, to… |
| CESTAT | Record Qualifier | Char | Perm | The status indicates that a question from a prespecified lis… |
| CEREASND | Record Qualifier | Char | Perm | Describes the reason clinical event data was not collected.… |
| CEBODSYS | Record Qualifier | Char | Perm | Dictionary-derived. Body system or organ class that is invol… |
| CESEV | Record Qualifier | Char | Perm | {MILD, MODERATE, SEVERE} |
| CETOXGR | Record Qualifier | Char | Perm | Toxicity grade according to a standard toxicity scale (e.g.,… |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| CEDTC | Timing | Char | Perm | Collection date and time for the clinical event observation… |
| CESTDTC | Timing | Char | Perm | Start date/time of the clinical event represented in ISO 860… |
| CEENDTC | Timing | Char | Perm | End date/time of the clinical event, represented in ISO 8601… |
| CEDY | Timing | Num | Perm | Study day of clinical event collection, measured as integer… |
| CESTDY | Timing | Num | Perm | Actual study day of start of the clinical event expressed in… |
| CEENDY | Timing | Num | Perm | Actual study day of end of the clinical event expressed in i… |
| CESTRF | Timing | Char | Perm | Describes the start of the clinical event relative to the sp… |
| CEENRF | Timing | Char | Perm | Describes the end of the event relative to the sponsor-defin… |
| CESTRTPT | Timing | Char | Perm | Identifies the start of the observation as being before or a… |
| CESTTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |
| CEENRTPT | Timing | Char | Perm | Identifies the end of the observation as being before or aft… |
| CEENTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |
| CERES | Result Qualifier | Char | Perm | Resolution of the Clinical Event |

## 4. 补充变量决策

- **时间类变量**：TAETORD, EPOCH, CEDTC, CESTDTC, CEENDTC ...（ISO 8601 格式）
- **CT 约束变量**：CESEV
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
