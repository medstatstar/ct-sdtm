# VS Domain 公共判断知识页（SDTMIG v3.4）

> agent 可读的语义知识页。引擎数据来源：`vs.json`。本知识页**不参与引擎执行**，只供 agent 参考路由与处理决策。

## 1. 公共范围

- VS（Vital Signs）域收录**生命体征**测量数据
- 每条记录对应一次生命体征测量的一个指标
- 与 **LB**（Laboratory Test Results）域的区别：VS 是床旁测量的生命体征，LB 是实验室检测
- 常见指标：血压（收缩压/舒张压）、心率、体温、呼吸频率、体重、身高、BMI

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
| DOMAIN | Identifier | Char | Req | 固定 "VS" |
| USUBJID | Identifier | Char | Req | 受试者唯一 |
| VSSEQ | Identifier | Num | Req | 域内唯一序号 |
| VSTESTCD | Topic | Char | Req | 检测指标代码 |
| VSTEST | Synonym Qualifier | Char | Req | 检测指标名称 |
| VSORRES | Result Qualifier | Char | Exp | 原始结果值 |
| VSORRESU | Variable Qualifier | Char | Exp | 原始单位 |
| VSSTRESC | Result Qualifier | Char | Exp | 标准化结果字符 |
| VSSTRESN | Result Qualifier | Num | Exp | 标准化数值 |
| VSSTRESU | Variable Qualifier | Char | Exp | 标准化单位 |
| VSCAT | Grouping Qualifier | Char | Perm | 检测大类 |
| VSSCAT | Grouping Qualifier | Char | Perm | 检测子类 |
| VSSTAT | Record Qualifier | Char | Perm | CT: C66789 |
| VSNRIND | Qualifier | Char | Perm | {LOW, NORMAL, HIGH, ABNORMAL, UNKNOWN} |
| VSPOS | Record Qualifier | Char | Perm | {STANDING, SUPINE, SITTING} |
| VSLAT | Result Qualifier | Char | Perm | {LEFT, RIGHT, BILATERAL} |
| VISIT | Timing | Char | Perm | 访视描述 |
| VISITNUM | Timing | Num | Exp | 访视编号 |
| VSDTC | Timing | Char | Exp | 测量日期（ISO 8601） |

## 4. 补充变量决策

- **VSPOS**：测量体位。血压测量时尤为重要（卧位/坐位/立位结果差异大）
- **VSLAT**：测量侧。血压、心率等可能需要区分左右侧
- **VSNRIND**：结果正常范围指示。仅当测量结果可判断时填写
- **VSSTRESU / VSSTRESN**：标准化单位与数值。仅在原始单位与标准单位不同时填写

## 5. 通用派生规则

### 5.1 派生规则来源与核验

| 规则 | 适用条件 | 来源 | 核验状态 |
|---|---|---|---|
| --DTC 时间戳优先取 CRF 收集时间 | 所有含时间戳的记录 | SDTMIG v3.4 §4.4（ISO 8601 时间标准） | 已核实 |
| 日期精度处理 | 采集精度不足时 | 项目级默认口径；SDTMIG v3.4 §4.4.2 允许部分日期 | 候选依据，待项目级确认 |
## 6. 问题处理

| 问题 | 处理 | 严重级 |
|---|---|---|
| VSTESTCD 与 VSTEST 不匹配 | 标记待人工复核 | Warning |
| VSORRES 为空但 VSSTAT 非 NOT DONE | Error（结果缺失需有原因） | Error |
| SYSBP ≤ DIASBP | Error（逻辑矛盾） | Error |
| VSPOS 缺失但 VSTESTCD 为血压相关 | 标记为 Warning | Warning |
| 同一受试者同一访视同一指标多条记录 | 严重错误，标记为 Error | Error |
| VSDTC 与 VISIT 逻辑矛盾（日期不在访视窗内） | 标记为 Warning | Warning |
| VSNRIND 与 VSSTRESN 逻辑矛盾 | 以 VSSTRESN 为准重新推断 | Warning |

## 7. 验证要求

### 7.1 验证依据

| 验证层 | 依据 | 核验状态 |
|---|---|---|
| Dataset 内容（必填项/取值域/唯一性） | SDTMIG v3.4 变量定义 + CT 枚举 | 已核实 |
| Source 追溯（记录数平衡/去向可解释） | 数据完整性原则：每行来源可追溯 | 已核实 |
| 跨域一致性 | SDTMIG v3.4 §7（跨域规则） | 已核实 |
## 8. Original / QC 实现差异

- **Original**：从 CRF 生命体征页面 → VS 域正向映射
- **QC**：独立复算单位转换、正常范围判断、血压逻辑规则、跨域外键完整性
- **QC 比较点**：记录数、数值精度（允许浮点误差）、单位一致性、血压逻辑规则
- **允许差异范围**：仅浮点精度误差，其余字段须完全一致

## 9. 相关 Domain 关联

| 关联域 | 关联方式 | 检查要点 |
|---|---|---|
| DM（Demographics） | USUBJID 外键引用 | 受试者须在 DM 中存在 |
| SV（Subject Visits） | VISIT + VISITNUM | 访视须在 SV 中存在 |
| LB（Laboratory Test Results） | 同时测量 | 同一次访视的 VS 与 LB 逻辑关联 |
| AE（Adverse Events） | 不良事件 → 生命体征异常 | 严重 AE 可能伴随生命体征异常 |
| RELREC | 跨域关联键 | RELREC 记录完整 |
