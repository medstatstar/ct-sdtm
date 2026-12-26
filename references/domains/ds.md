# DS Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`ds.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。
> 生成时间：由 `scripts/gen_domain_md.py` 批量生成（维护工具，不入业务结果链）。

## 1. 公共范围

- Disposition（Disposition）域 — Disposition 既往/处置域
- 英文全称：Disposition (DS) — Events domain per CDISC SDTMIG v3.4. One record per subject per disposition event. 16 variables.
- CDTM 分类：Events 类
- 主键：STUDYID, DOMAIN, USUBJID, DSSEQ
- 变量数：16（Req=6, Exp=3）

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
| DSSEQ | Identifier | Num | Req | Sequence number given to ensure uniqueness of subject record… |
| DSGRPID | Identifier | Char | Perm | Used to tie together a block of related records in a single… |
| DSREFID | Identifier | Char | Perm | Internal or external identifier. |
| DSSPID | Identifier | Char | Perm | Sponsor-defined reference number. May be preprinted on the C… |
| DSTERM | Topic | Char | Req | Verbatim name of the event or protocol milestone. Some terms… |
| DSDECOD | Synonym Qualifier | Char | Req | Controlled terminology for the name of disposition event or… |
| DSCAT | Grouping Qualifier | Char | Exp | {DISPOSITION EVENT, OTHER EVENT} |
| DSSCAT | Grouping Qualifier | Char | Perm | A further categorization of DSCAT (e.g., "STUDY PARTICIPATIO… |
| EPOCH | Timing | Char | Perm | {SCREENING, TREATMENT, FOLLOW-UP, WASHOUT, RUN-IN, OTHER, ...} |
| DSDTC | Timing | Char | Perm | Collection date and time of the disposition observation repr… |
| DSSTDTC | Timing | Char | Exp | Start date/time of the disposition event in ISO 8601 charact… |
| DSDY | Timing | Num | Perm | Study day of collection of event relative to the sponsor-def… |
| DSSTDY | Timing | Num | Exp | Study day of start of event relative to the sponsor-defined… |

## 4. 补充变量决策

- **时间类变量**：EPOCH, DSDTC, DSSTDTC, DSDY, DSSTDY（ISO 8601 格式）
- **CT 约束变量**：DSCAT
- **Exp（期望）变量**：3 个，建议尽量填写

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
| DM（DM） | DTHFL ↔ DSDECOD | 死亡记录双向一致 |
| AE（AE） | AE 死亡记录 ↔ DS | AEOUT=死亡时须有 DS 记录 |
| SV（SV） | 末次访视 ↔ DS 完成 | 访视完成与处置记录一致 |
