# DM Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`dm.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与问题处理决策。

## 1. 公共范围

- DM（Demographics）是每个受试者**一条记录**的核心域
- 承载受试者唯一标识（USUBJID）与总体试验信息
- 是所有其他域的「主键参照域」——几乎所有域都通过 USUBJID 与 DM 关联
- 不可缺失：每个入试受试者必须有且仅有一条 DM 记录

## 2. Source / Mapping 原则

### 2.1 来源与核验状态

| 映射 | 来源 | 核验状态 |
|---|---|---|
| 主域变量映射 | SDTMIG v3.4 §6.X（对应域变量定义） | 已核实 |
| 日期精度处理（保留采集精度） | 项目级默认口径；SDTMIG v3.4 §4.4.2 允许部分日期 | 候选依据，待项目级确认 |
## 3. 变量契约

| 变量 | 角色 | 类型 | Core | 取值 / CT |
|---|---|---|---|---|
| STUDYID | Identifier | Char | Req | 项目唯一 |
| DOMAIN | Identifier | Char | Req | 固定 "DM" |
| USUBJID | Identifier | Char | Req | 受试者唯一 |
| SUBJID | Topic | Char | Req | 受试者编号 |
| SITEID | Record Qualifier | Char | Req | 中心编号 |
| SEX | Record Qualifier | Char | Req | {M, F, U, UNKNOWN} |
| COUNTRY | Record Qualifier | Char | Req | ISO 3166-1 alpha-3 |
| AGE | Record Qualifier | Num | Exp | 数值 |
| AGEU | Variable Qualifier | Char | Exp | {YEARS, MONTHS, WEEKS, DAYS, HOURS, MINUTES} |
| RACE | Record Qualifier | Char | Exp | 多选：{WHITE, BLACK OR AFRICAN AMERICAN, ASIAN, AMERICAN INDIAN OR ALASKA NATIVE, NATIVE HAWAIIAN OR OTHER PACIFIC ISLANDER, OTHER, UNKNOWN, NOT REPORTED} |
| ETHNIC | Record Qualifier | Char | Perm | {HISPANIC OR LATINO, NOT HISPANIC OR LATINO, UNKNOWN, NOT REPORTED} |
| ARMCD | Record Qualifier | Char | Exp | 方案定义的计划组代码 |
| ARM | Synonym Qualifier | Char | Exp | 计划组描述 |
| ACTARMCD | Record Qualifier | Char | Exp | 实际治疗组代码 |
| ACTARM | Synonym Qualifier | Char | Exp | 实际治疗组描述 |
| DTHFL | Record Qualifier | Char | Exp | {Y, N} |
| RFSTDTC | Record Qualifier | Char | Exp | 首次入组日期（ISO 8601） |
| RFENDTC | Record Qualifier | Char | Exp | 末次出组日期（ISO 8601） |
| BRTHDTC | Record Qualifier | Char | Perm | 出生日期（ISO 8601） |
| DMDTC | Timing | Char | Perm | DM 数据收集日期 |
| INVID | Record Qualifier | Char | Perm | 研究者 ID |
| INVNAM | Synonym Qualifier | Char | Perm | 研究者姓名 |

## 4. 补充变量决策

- **BRTHDTC**：出生日期。如只有年龄无出生日期，留空 AGE 录入计算值
- **RACE**：多选变量。SDTMIG v3.4 允许用 RACE 多值（多行）或 RACE1/RACE2（单行多列），本技能采用多行方案
- **DTHFL**：死亡标记。来自 DS 域或独立死亡通知，须在 DM 中同步
- **ARMCD/ACTARMCD**：计划/实际治疗组。随机化系统直接提供；非随机化试验按方案定义录入

## 5. 通用派生规则

### 5.1 派生规则来源与核验

| 规则 | 适用条件 | 来源 | 核验状态 |
|---|---|---|---|
| --DTC 时间戳优先取 CRF 收集时间 | 所有含时间戳的记录 | SDTMIG v3.4 §4.4（ISO 8601 时间标准） | 已核实 |
| 日期精度处理 | 采集精度不足时 | 项目级默认口径；SDTMIG v3.4 §4.4.2 允许部分日期 | 候选依据，待项目级确认 |
## 6. 问题处理

| 问题 | 处理 | 严重级 |
|---|---|---|
| USUBJID 跨域不一致 | 以 DM 域为准，检查其他域 USUBJID 是否存在 | Error |
| SEX 取值不在 CT | 标记为 UNKNOWN 或 U，不删除记录 | Warning |
| AGE 与 BRTHDTC 逻辑矛盾 | 以 BRTHDTC 为准重新计算 AGE | Warning |
| 同一受试者多条 DM 记录 | 严重错误，标记为 Error | Error |
| SITEID 与 INVID 所属中心不一致 | 标记待人工复核 | Notice |
| DTHFL=Y 但无 DS 死亡记录 | Error（跨域一致性） | Error |
| ARMCD 与 ACTARMCD 不一致 | 标记为 Vague，需方案澄清 | Notice |

## 7. 验证要求

### 7.1 验证依据

| 验证层 | 依据 | 核验状态 |
|---|---|---|
| Dataset 内容（必填项/取值域/唯一性） | SDTMIG v3.4 变量定义 + CT 枚举 | 已核实 |
| Source 追溯（记录数平衡/去向可解释） | 数据完整性原则：每行来源可追溯 | 已核实 |
| 跨域一致性 | SDTMIG v3.4 §7（跨域规则） | 已核实 |
## 8. Original / QC 实现差异

- **Original**：从 CRF/随机化系统 → DM 域正向映射
- **QC**：独立复算 USUBJID 构造规则、AGE 计算逻辑、跨域外键完整性
- **QC 比较点**：记录数、USUBJID 一致性、外键引用完整性
- **允许差异范围**：无（DM 为静态域，所有字段须完全一致）

## 9. 相关 Domain 关联

| 关联域 | 关联方式 | 检查要点 |
|---|---|---|
| 所有其他域 | USUBJID 外键引用 | USUBJID 必须存在于 DM |
| DS（Disposition） | DTHFL ↔ DSDECOD | 死亡记录双向一致 |
| SV（Subject Visits） | USUBJID + 访视日期 | 访视受试者须在 DM 中存在 |
| EX（Exposure） | USUBJID + 暴露日期 | 暴露受试者须在 DM 中存在 |
| TA（Trial Arms） | ARMCD ↔ TA.ARMCD | 方案组定义与 DM 一致 |
