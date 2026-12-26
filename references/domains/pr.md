# PR Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`pr.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Procedures (PR) — Interventions domain per CDISC SDTMIG v3.4. 45 variables.
- CDTM 分类：Interventions 类
- 主键：STUDYID, DOMAIN, USUBJID, PRSEQ
- 变量数：45（Req=5, Exp=1）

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
| PRSEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| PRGRPID | Identifier | Char | Perm | Used to link together a block of related records within a su… |
| PRSPID | Identifier | Char | Perm | Sponsor-defined identifier. Example: preprinted line identif… |
| PRLNKID | Identifier | Char | Perm | Used to facilitate identification of relationships between r… |
| PRLNKGRP | Identifier | Char | Perm | Used to facilitate identification of relationships between r… |
| PRTRT | Topic | Char | Req | Name of procedure performed, either preprinted or collected… |
| PRDECOD | Synonym Qualifier | Char | Perm | Standardized or dictionary-derived name of PRTRT. If the cod… |
| PRCAT | Grouping Qualifier | Char | Perm | Used to define a category of procedure values. |
| PRSCAT | Grouping Qualifier | Char | Perm | Used to define a further categorization of PRCAT values. |
| PRPRESP | Variable Qualifier | Char | Perm | Used when a specific procedure is pre-specified on a CRF. Va… |
| PROCCUR | Record Qualifier | Char | Perm | Used to record whether a prespecified procedure occurred whe… |
| PRINDC | Record Qualifier | Char | Perm | Denotes the indication for the procedure (e.g., why the proc… |
| PRDOSE | Record Qualifier | Num | Perm | Amount of PRTRT administered. Not populated when PRDOSTXT is… |
| PRDOSTXT | Record Qualifier | Char | Perm | Dosing information collected in text form. Examples: "<1", "… |
| PRDOSU | Variable Qualifier | Char | Perm | Units for PRDOSE, PRDOSTOT, or PRDOSTXT. |
| PRDOSFRM | Variable Qualifier | Char | Perm | Dose form for PRTRT. |
| PRDOSFRQ | Record Qualifier | Char | Perm | Usually expressed as the number of doses given per a specifi… |
| PRDOSRGM | Record Qualifier | Char | Perm | Text description of the intended schedule or regimen for the… |
| PRROUTE | Variable Qualifier | Char | Perm | Route of administration for PRTRT. |
| PRLOC | Record Qualifier | Char | Perm | Anatomical location of a procedure. |
| PRLAT | Variable Qualifier | Char | Perm | Qualifier for anatomical location or specimen further detail… |
| PRDIR | Variable Qualifier | Char | Perm | Qualifier for anatomical location or specimen further detail… |
| PRPORTOT | Variable Qualifier | Char | Perm | Qualifier for anatomical location or specimen further detail… |
| VISITNUM | Timing | Num | Perm | Clinical encounter number. Numeric version of VISIT, used fo… |
| VISIT | Timing | Char | Perm | Protocol-defined description of a clinical encounter. |
| VISITDY | Timing | Num | Perm | Planned study day of VISIT. Should be an integer. |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| PRSTDTC | Timing | Char | Exp | Start date/time of the procedure represented in ISO 8601 cha… |
| PRENDTC | Timing | Char | Perm | End date/time of the procedure represented in ISO 8601 chara… |
| PRSTDY | Timing | Num | Perm | Study day of start of procedure expressed in integer days re… |
| PRENDY | Timing | Num | Perm | Study day of end of procedure expressed in integer days rela… |
| PRDUR | Timing | Char | Perm | Collected duration of a procedure represented in ISO 8601 ch… |
| PRTPT | Timing | Char | Perm | Text description of time when a procedure should be performe… |
| PRTPTNUM | Timing | Num | Perm | Numerical version of planned time point used in sorting. |
| PRELTM | Timing | Char | Perm | Planned elapsed time in ISO 8601 format relative to a planne… |
| PRTPTREF | Timing | Char | Perm | Description of the fixed reference point referred to by PREL… |
| PRRFTDTC | Timing | Char | Perm | Date/time for a fixed reference time point defined by PRTRTR… |
| PRSTRTPT | Timing | Char | Perm | Identifies the start of the observation as being before or a… |
| PRSTTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |
| PRENRTPT | Timing | Char | Perm | Identifies the end of the observation as being before or aft… |
| PRENTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |

## 4. 补充变量决策

- **时间类变量**：VISITNUM, VISIT, VISITDY, TAETORD, EPOCH ...（ISO 8601 格式）
- **Exp（期望）变量**：1 个，建议尽量填写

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
