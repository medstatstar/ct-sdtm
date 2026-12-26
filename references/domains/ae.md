# AE Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`ae.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。

## 1. 公共范围

- AE 域收录所有收集到的不良事件（无论是否与研究药物相关）
- 与 **CE**（Clinical Events）域的边界：CE 收集方案预定义事件，AE 收集所有
- 与 **DS**（Disposition）的重叠：死亡作为 AE 记录时，DS 的 DSDECOD 须一致
- AESEQ 为域内唯一序号，不跨域连续

## 2. Source / Mapping 原则

| 项目 | 说明 |
|---|---|
| 来源 | CRF AE 页面 / RDBS AE 模块 |
| AETERM = | CRF 报告的原话术语（verbatim term），全大写、去首尾空格、保留原意不修改拼写 |
| AEBODSYS = | MedDRA 系统器官分类（需外部编码） |
| AEDECOD = | MedDRA 首选术语（PT），由 AETERM 编码而来 |
| --DTC 时间戳 = | 优先取 CRF 收集时间，缺失时取数据库录入时间 |
| 日期精度处理 = | 项目级默认：保留原始采集精度（YYYY-MM / YYYY），不自动补全缺失日期成分。申办方另有完整日期要求时须在 spec 中声明补全策略。核验状态：候选依据，待项目级确认。 |

### 2.1 来源与核验状态

| 映射 | 来源 | 核验状态 |
|---|---|---|
| AETERM = 原话术语（verbatim） | CRF 报告 + CDISC 最佳实践 | 已核实 |
| AEBODSYS = MedDRA SOC | MedDRA 外部编码（需申办方编码服务） | 已核实 |
| AEDECOD = MedDRA PT | AETERM 经 MedDRA 编码而来 | 已核实 |
| --DTC = 优先 CRF 收集时间 | SDTMIG v3.4 §4.4（ISO 8601 时间标准） | 已核实 |
| 日期精度处理（保留采集精度） | 项目级默认口径；SDTMIG v3.4 §4.4.2 允许部分日期（YYYY-MM / YYYY） | 候选依据，待项目级确认 |

## 3. 变量契约

| 变量 | 角色 | 类型 | Core | 取值 / CT |
|---|---|---|---|---|
| STUDYID | Identifier | Char | Req | 项目唯一 |
| DOMAIN | Identifier | Char | Req | 固定 "AE" |
| USUBJID | Identifier | Char | Req | 受试者唯一 |
| AESEQ | Identifier | Num | Req | 域内唯一序号 |
| AETERM | Topic | Char | Req | 原话术语（verbatim） |
| AEDECOD | Synonym Qualifier | Char | Req | MedDRA PT |
| AEBODSYS | Record Qualifier | Char | Exp | MedDRA SOC |
| AESEV | Record Qualifier | Char | Perm | {MILD, MODERATE, SEVERE, NA} |
| AESER | Record Qualifier | Char | Exp | {Y, N} |
| AEREL | Record Qualifier | Char | Exp | {RELATED, PROBABLY RELATED, POSSIBLY RELATED, UNLIKELY RELATED, UNRELATED, MISSING} |
| AEACN | Record Qualifier | Char | Exp | {DOSE NOT CHANGED, DOSE REDUCED, DRUG WITHDRAWN, NOT APPLICABLE, UNKNOWN, OTHER} |
| AELOC | Record Qualifier | Char | Perm | CT: C74456 |
| AEOUT | Record Qualifier | Char | Perm | CT: C66768 |
| AECONTRT | Record Qualifier | Char | Perm | 合并治疗标记 |
| AEPRESP | Variable Qualifier | Char | Perm | CT: C66742 |
| AESTDTC | Timing | Char | Exp | ISO 8601 |
| AEENDTC | Timing | Char | Exp | ISO 8601 |

### 3.1 高风险变量语义契约

> 详见 `references/variable-contracts.md`（跨域共享语义契约）。本页仅标注 AE 域特有要点。

| 变量 | 常见误用 | 约束 |
|---|---|---|
| AETERM | 自动修正拼写 / 去隐私信息 / 翻译为英文 | 保留 verbatim 原话；隐私信息不修改，标记待复核 |
| AEDECOD | 与 AETERM 不一致时任意取舍 | 优先以 AEDECOD 为准（MedDRA 官方编码结果） |
| AESER | 缺失时默认 N | AESER=Y 时 AESEV 必填；缺失时标记 NA |
| AESTDTC | 精度不足时自动补全（补 "-01"） | 保留原始采集精度，补全须在 spec 中声明 |
| AESEQ | 跨域连续 | 域内唯一序号，不跨域连续 |

## 4. 补充变量决策

- **AEDUR**：暴露持续时间（仅药物暴露 AE 需记录）
- **AEENRTPT**：结束类型点（如 "ONGOING"、"RESOLVED"）
- **AECONTRT**：合并治疗标记（Y/N）

## 5. 通用派生规则

- **--DTC 时间戳**：优先取 CRF 收集时间，缺失时取数据库录入时间
- **AETERM 标准化**：全大写、去首尾空格、保留原意（不修改拼写）
- **日期精度处理**（项目级默认）：保留原始采集精度（YYYY-MM / YYYY），不自动补全缺失日期成分。申办方另有完整日期要求时，须在 spec 中明确声明补全策略。核验状态：候选依据，待项目级确认。

### 5.1 派生规则来源与核验

| 规则 | 适用条件 | 来源 | 核验状态 |
|---|---|---|---|
| --DTC 时间戳优先取 CRF 收集时间 | 所有含时间戳的 AE 记录 | SDTMIG v3.4 §4.4（ISO 8601 时间标准） | 已核实（通用 SDTM 时间规则） |
| AETERM 标准化（全大写/去空格/保留原意） | AETERM 非空字符串 | CDISC 最佳实践 + MedDRA 编码前置要求 | 已核实（行业惯例） |
| 日期精度处理 | 采集精度不足（仅 YYYY-MM 或 YYYY）时 | 项目级默认口径（非 SDTMIG 强制要求）；SDTMIG v3.4 §4.4.2 允许部分日期 | 候选依据，待项目级确认（申办方有完整日期要求时须在 spec 中声明） |

## 6. 问题处理

| 问题 | 处理 | 严重级 |
|---|---|---|
| AE 记录缺失 --DTC | 标记为 Warning（时间戳不可缺） | Warning |
| AETERM 与 AEDECOD 不一致 | 优先以 AEDECOD 为准（MedDRA 编码结果） | Notice |
| AESER=Y 但 AESEV 缺失 | Error（严重 AE 必须有严重程度） | Error |
| RELREC 与 DS 不一致（死亡 AE 无对应 DS 记录） | Error（跨域一致性） | Error |
| AESEV 取值为空字符串或未知值 | 标记为 NA 而非删除记录 | Notice |
| AETERM 含受试者隐私信息 | 不修改、标记待人工复核 | Warning |

### 6.1 问题处理依据

| 问题 | 依据 | 核验状态 |
|---|---|---|
| AE 记录缺失 --DTC | SDTMIG v3.4 §4.4（时间戳为 Exp 必填变量） | 已核实 |
| AETERM 与 AEDECOD 不一致 | MedDRA 编码优先原则（AEDECOD 为官方编码结果） | 已核实 |
| AESER=Y 但 AESEV 缺失 | 严重性约束：AESER=Y 时 AESEV 不可缺失 | 已核实 |
| RELREC 与 DS 不一致 | 跨域一致性：AEOUT=死亡 ↔ DSDECOD=死亡 | 已核实 |
| AESEV 取值为空 | CT 枚举规则：空值/未知 → NA，保留记录 | 已核实 |
| AETERM 含隐私信息 | 患者隐私保护原则：不修改原始记录，标记待复核 | 已核实（伦理/合规要求） |

## 7. 验证要求

### 第一层：Dataset 内容
- AETERM / AEBODSYS / AESER 必填；AESER=Y → AESEV 必填
- AESER / AESEV / AEREL 取值必须在 CT 枚举内
- AESEQ 必须连续、唯一

### 第二层：Source 追溯
- raw 中 AE 记录数 ↔ AE domain 记录数 + reject 数 + 筛选逻辑
- 每条缺失记录须能追溯到具体筛选规则或 reject 原因

### 第三层：跨域一致性
- 与 DS（死亡）、CM（合并用药）、EX（暴露）的一致性
- RELREC 关联完整性

### 7.1 验证依据

| 验证层 | 依据 | 核验状态 |
|---|---|---|
| Dataset 内容（必填项/取值域/唯一性） | SDTMIG v3.4 §6.2.1 AE 变量定义 + CT 枚举 | 已核实 |
| Source 追溯（记录数平衡/去向可解释） | 数据完整性原则：每行来源可追溯 | 已核实 |
| 跨域一致性（DS/CM/EX/RELREC） | SDTMIG v3.4 §7（跨域规则） | 已核实 |

## 8. Original / QC 实现差异

- **Original**：从 raw → SDTM 正向映射（`sdtm_build.py` 主路径）
- **QC**：从 raw + 标准证据独立复算，不依赖 Original 代码路径
- **QC 比较点**：记录数、关键字段取值一致性、跨域关联完整性
- **允许差异范围**：仅浮点精度（如有数值变量），其余字段须完全一致

### 8.1 实现差异依据

| 比较点 | 依据 | 核验状态 |
|---|---|---|
| Original 路径：正向映射 | ct-sdtm SKILL.md §工作流 | 已核实 |
| QC 路径：独立复算 | QC 独立性原则（防共享错误假设） | 已核实 |
| 允许差异：浮点精度 | 数值计算固有误差 | 已核实 |
| 不允许差异：记录数 / 关键字段 | 数据完整性 + 跨域一致性 | 已核实 |

## 9. 相关 Domain 关联

| 关联域 | 关联方式 | 检查要点 |
|---|---|---|
| DS（Disposition） | AEOUT=死亡 ↔ DSDECOD | 死亡记录双向一致 |
| CM（Concomitant Meds） | AECONTRT=Y ↔ CM 记录 | 合并用药记录存在 |
| EX（Exposure） | 暴露时间窗内 AE ↔ EX 记录 | 暴露记录与 AE 时间逻辑合理 |
| RELREC | 跨域关联键 | RELREC 记录完整 |
