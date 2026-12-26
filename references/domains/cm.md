# CM Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`cm.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Concomitant Medications (CM) — Interventions domain per CDISC SDTMIG v3.4. 41 variables.
- CDTM 分类：Interventions 类
- 主键：STUDYID, DOMAIN, USUBJID, CMSEQ
- 变量数：41（Req=5, Exp=0）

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
| CMSEQ | Identifier | Num | Req | Sequence number to ensure uniqueness of subject records with… |
| CMGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| CMSPID | Identifier | Char | Perm | Sponsor-defined reference number. Example: a number preprint… |
| CMTRT | Topic | Char | Req | Verbatim medication name that is either preprinted or collec… |
| CMMODIFY | Synonym Qualifier | Char | Perm | If CMTRT is modified to facilitate coding, then CMMODIFY wil… |
| CMDECOD | Synonym Qualifier | Char | Perm | Standardized or dictionary-derived text description of CMTRT… |
| CMCAT | Grouping Qualifier | Char | Perm | Used to define a category of medications/treatment. Examples… |
| CMSCAT | Grouping Qualifier | Char | Perm | A further categorization of medications/treatment. Examples:… |
| CMPRESP | Variable Qualifier | Char | Perm | {Y, N} |
| CMOCCUR | Record Qualifier | Char | Perm | {Y, N} |
| CMSTAT | Record Qualifier | Char | Perm | Used to indicate that a question about the occurrence of a p… |
| CMREASND | Record Qualifier | Char | Perm | Reason not done. Used in conjunction with CMSTAT when value… |
| CMINDC | Record Qualifier | Char | Perm | {Y, N} |
| CMCLAS | Variable Qualifier | Char | Perm | Drug class. May be obtained from coding. When coding to a si… |
| CMCLASCD | Variable Qualifier | Char | Perm | Class code corresponding to CMCLAS. Drug class. May be obtai… |
| CMDOSE | Record Qualifier | Num | Perm | Amount of CMTRT given. Not populated when CMDOSTXT is popula… |
| CMDOSTXT | Record Qualifier | Char | Perm | Dosing amounts or a range of dosing information collected in… |
| CMDOSU | Variable Qualifier | Char | Perm | Units for CMDOSE, CMDOSTOT, or CMDOSTXT. Examples: "ng", "mg… |
| CMDOSFRM | Variable Qualifier | Char | Perm | Dose form for CMTRT. Examples: "TABLET", "LOTION". |
| CMDOSFRQ | Record Qualifier | Char | Perm | Usually expressed as the number of repeated administrations… |
| CMDOSTOT | Record Qualifier | Num | Perm | Total daily dose of CMTRT using the units in CMDOSU. Used wh… |
| CMDOSRGM | Record Qualifier | Char | Perm | Text description of the (intended) schedule or regimen for t… |
| CMROUTE | Variable Qualifier | Char | Perm | {ORAL, INTRAVENOUS, INTRAMUSCULAR, SUBCUTANEOUS, TOPICAL, RECTAL, ...} |
| CMADJ | Record Qualifier | Char | Perm | Describes reason or explanation of why a dose is adjusted. E… |
| CMRSDISC | Record Qualifier | Char | Perm | When dosing of a treatment is recorded over multiple success… |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| CMSTDTC | Timing | Char | Perm | Start date/time of the medication administration represented… |
| CMENDTC | Timing | Char | Perm | End date/time of the medication administration represented i… |
| CMSTDY | Timing | Num | Perm | Study day of start of medication relative to the sponsor-def… |
| CMENDY | Timing | Num | Perm | Study day of end of medication relative to the sponsor-defin… |
| CMDUR | Timing | Char | Perm | Collected duration for a treatment episode. Used only if col… |
| CMSTRF | Timing | Char | Perm | Describes the start of the medication relative to sponsor-de… |
| CMENRF | Timing | Char | Perm | Describes the end of the medication relative to the sponsor-… |
| CMSTRTPT | Timing | Char | Perm | Identifies the start of the medication as being before or af… |
| CMSTTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |
| CMENRTPT | Timing | Char | Perm | Identifies the end of the medication as being before or afte… |
| CMENTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |

## 4. 补充变量决策

- **时间类变量**：TAETORD, EPOCH, CMSTDTC, CMENDTC, CMSTDY ...（ISO 8601 格式）
- **CT 约束变量**：CMPRESP, CMOCCUR, CMINDC, CMROUTE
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
| AE（AE） | AE 合并用药 ↔ CM 记录 | AECONTRT=Y 时须有 CM |
| SV（SV） | 用药日期 ↔ 访视日期 | 访视时间窗内用药 |
