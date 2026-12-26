# HO Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`ho.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- 英文全称：Healthcare Encounters (HO) — Events domain per CDISC SDTMIG v3.4. 28 variables.
- CDTM 分类：Events 类
- 主键：STUDYID, DOMAIN, USUBJID, HOSEQ
- 变量数：28（Req=5, Exp=1）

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
| HOSEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| HOGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| HOREFID | Identifier | Char | Perm | Internal or external healthcare encounter identifier. |
| HOSPID | Identifier | Char | Perm | Sponsor-defined identifier. May be preprinted on the CRF as… |
| HOTERM | Topic | Char | Req | Verbatim or preprinted CRF term for the healthcare encounter… |
| HODECOD | Synonym Qualifier | Char | Perm | Dictionary or sponsor-defined derived text description of HO… |
| HOCAT | Grouping Qualifier | Char | Perm | Used to define a category of topic-related values. |
| HOSCAT | Grouping Qualifier | Char | Perm | A further categorization of HOCAT values. |
| HOPRESP | Variable Qualifier | Char | Perm | A value of "Y" indicates that this healthcare encounter even… |
| HOOCCUR | Record Qualifier | Char | Perm | Used when the occurrence of specific healthcare encounters i… |
| HOSTAT | Record Qualifier | Char | Perm | The status indicates that the prespecified question was not… |
| HOREASND | Record Qualifier | Char | Perm | Describes the reason data for a prespecified event were not… |
| TAETORD | Timing | Num | Perm | Number that gives the planned order of the element within th… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| HODTC | Timing | Char | Perm | Collection date and time of the healthcare encounter. |
| HOSTDTC | Timing | Char | Exp | Start date/time of the healthcare encounter (e.g., date of a… |
| HOENDTC | Timing | Char | Perm | End date/time of the healthcare encounter (e.g., date of dis… |
| HODY | Timing | Num | Perm | Study day of event collection relative to the sponsor-define… |
| HOSTDY | Timing | Num | Perm | Study day of the start of the healthcare encounter relative… |
| HOENDY | Timing | Num | Perm | Study day of the end of the healthcare encounter relative to… |
| HODUR | Timing | Char | Perm | Collected duration of the healthcare encounter. Used only if… |
| HOSTRTPT | Timing | Char | Perm | Identifies the start of the observation as being before or a… |
| HOSTTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |
| HOENRTPT | Timing | Char | Perm | Identifies the end of the event as being before or after the… |
| HOENTPT | Timing | Char | Perm | Description or date/time in ISO 8601 character format of the… |

## 4. 补充变量决策

- **时间类变量**：TAETORD, EPOCH, HODTC, HOSTDTC, HOENDTC ...（ISO 8601 格式）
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
