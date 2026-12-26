# LB Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`lb.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与处理决策。

## 1. 公共范围

- LB（Laboratory Test Results）域收录**实验室检查**结果数据
- 每条记录对应一次实验室检查的一个检测指标
- 与 **VS**（Vital Signs）域的区别：VS 是生命体征（血压/心率/体温等），LB 是实验室检测（血常规/血生化/尿常规等）
- 与 **FA**（Findings About）域的区别：FA 记录实验室检查发现的事件，LB 记录原始检测结果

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
| DOMAIN | Identifier | Char | Req | 固定 "LB" |
| USUBJID | Identifier | Char | Req | 受试者唯一 |
| LBSEQ | Identifier | Num | Req | 域内唯一序号 |
| LBTESTCD | Topic | Char | Req | 检测指标代码 |
| LBTEST | Synonym Qualifier | Char | Req | 检测指标名称 |
| LBORRES | Result Qualifier | Char | Exp | 原始结果值 |
| LBORRESU | Variable Qualifier | Char | Exp | 原始单位 |
| LBSTRESC | Result Qualifier | Char | Exp | 标准化结果字符 |
| LBSTRESN | Result Qualifier | Num | Exp | 标准化数值 |
| LBSTRESU | Variable Qualifier | Char | Exp | 标准化单位 |
| LBCAT | Grouping Qualifier | Char | Exp | 检测大类 |
| LBSCAT | Grouping Qualifier | Char | Perm | 检测子类 |
| LBSTAT | Record Qualifier | Char | Perm | CT: C66789（NOT DONE / NOT APPLICABLE / ...） |
| LBNRIND | Variable Qualifier | Char | Exp | {LOW, NORMAL, HIGH, ABNORMAL, UNKNOWN} |
| LBSPCCND | Record Qualifier | Char | Perm | CT: C78733 |
| LBSPEC | Record Qualifier | Char | Perm | CT: C78734（血清 / 尿液 / 全血 / ...） |
| VISIT | Timing | Char | Perm | 访视描述 |
| VISITNUM | Timing | Num | Exp | 访视编号 |
| LBDTC | Timing | Char | Exp | 样本采集日期（ISO 8601） |

## 4. 补充变量决策

- **LBNRIND**：结果正常范围指示。仅当检测结果可判断时填写，不可判断时留空
- **LBSTRESU / LBSTRESN**：标准化单位与数值。仅在原始单位与标准单位不同时填写
- **LBSPCCND**：样本条件。当样本状态异常时填写（如溶血、脂血）
- **LBSPEC**：样本类型。与检测项目相关（血清、血浆、尿液等）

## 5. 通用派生规则

### 5.1 派生规则来源与核验

| 规则 | 适用条件 | 来源 | 核验状态 |
|---|---|---|---|
| --DTC 时间戳优先取 CRF 收集时间 | 所有含时间戳的记录 | SDTMIG v3.4 §4.4（ISO 8601 时间标准） | 已核实 |
| 日期精度处理 | 采集精度不足时 | 项目级默认口径；SDTMIG v3.4 §4.4.2 允许部分日期 | 候选依据，待项目级确认 |
## 6. 问题处理

| 问题 | 处理 | 严重级 |
|---|---|---|
| LBTESTCD 与 LBTEST 不匹配 | 标记待人工复核 | Warning |
| LBORRES 为空但 LBSTAT 非 NOT DONE | Error（结果缺失需有原因） | Error |
| LBORRESU 与 LBTEST 常规单位不符 | 标记为 Warning | Warning |
| LBNRIND 与 LBSTRESN 逻辑矛盾 | 以 LBSTRESN 为准重新推断 | Warning |
| 同一受试者同一访视同一指标多条记录 | 严重错误，标记为 Error | Error |
| LBDTC 与 VISIT 逻辑矛盾（日期不在访视窗内） | 标记为 Warning | Warning |

## 7. 验证要求

### 7.1 验证依据

| 验证层 | 依据 | 核验状态 |
|---|---|---|
| Dataset 内容（必填项/取值域/唯一性） | SDTMIG v3.4 变量定义 + CT 枚举 | 已核实 |
| Source 追溯（记录数平衡/去向可解释） | 数据完整性原则：每行来源可追溯 | 已核实 |
| 跨域一致性 | SDTMIG v3.4 §7（跨域规则） | 已核实 |
## 8. Original / QC 实现差异

- **Original**：从中心实验室/本地实验室 → LB 域正向映射
- **QC**：独立复算单位转换、正常范围判断、跨域外键完整性
- **QC 比较点**：记录数、数值精度（允许浮点误差）、单位一致性、跨域关联完整性
- **允许差异范围**：仅浮点精度误差，其余字段须完全一致

## 9. 相关 Domain 关联

| 关联域 | 关联方式 | 检查要点 |
|---|---|---|
| DM（Demographics） | USUBJID 外键引用 | 受试者须在 DM 中存在 |
| SV（Subject Visits） | VISIT + VISITNUM | 访视须在 SV 中存在 |
| VS（Vital Signs） | 同时采集 | 同一次访视的 LB 与 VS 逻辑关联 |
| FA（Findings About） | LBTESTCD ↔ FA.FATESTCD | 发现事件关联 |
| RELREC | 跨域关联键 | RELREC 记录完整 |
