# SDTM 模型级通用规则（CG.MODEL.*）

> 权威来源：CDISC **SDTM Model v2.0**（2021-11-29）§1.4 *Usage Restrictions* 与域分类。
> 机器可读版：`references/model_rules.json`（校验层事实来源）。
> 接入点：`scripts/sdtm_build.py` → `validate_model_rules()`，由 `validate_sdtm_gates()` 调用。

## 规则清单

### CG.MODEL.001（Error）— Findings 类禁用 --STDY 族
**适用范围**：`class == "Findings"` 的全部域（LB/EG/VS/PE/QS/PC/PP/FT/IS/RS/SS/FA/CP/GF/BE/BS/MI/OE/RE/RP/TR/TU/UR/…）。
**规则**：域输出列中不得出现以 `STDTC` / `STDY` / `XSTDY` / `CHSTDY` 结尾的变量。
**理由**：Findings 类的时间信息由 --DTC / --DY（相对参考期）表达；--STDY 等绝对研究日变量仅用于 Events / Interventions / Special Purpose 类的通用观测，Findings 中不应存在（SDTM Model v2.0 新增此 Usage Restriction）。

### CG.MODEL.002（Error）— AE 域禁用 --OCCUR
**适用范围**：`domain == "AE"`。
**规则**：AE 域输出列中不得出现以 `OCCUR` 结尾的变量（如 AEOCCUR）。
**理由**：SDTM Model v2.0 新增 Usage Restriction，AE 的发生标志由 `AESTDTC/AEENDTC` 与派生 `--DY` 表达，不再设 --OCCUR。

### CG.MODEL.003（Warning）— --LOINC 在 Findings 应为 Record Qualifier
**适用范围**：Findings 类域中的 `--LOINC` 变量（如 LBLOINC）。
**规则**：若存在 `--LOINC` 变量，其 `role` 应为 `Record Qualifier`。
**理由**：一个 `--TESTCD` 可对应多个 `--LOINC`（不同检测法/单位），故 --LOINC 是记录级限定符而非同义限定符（Model v2.0 将 --LOINC 由 Synonym Qualifier 改为 Record Qualifier）。

### CG.MODEL.004（Warning）— SV 属 Events 类
**适用范围**：`domain == "SV"`。
**规则**：SV 的 `class` 应为 `Events`（非 Special Purpose）。
**理由**：SDTM Model v2.0 将 SV（Subject Visits）自 Special Purpose 迁入 Events 类，SVUPDES 为 Events 类域变量。

### CG.MODEL.005（Warning）— RELSPEC 属关系域
**适用范围**：`domain == "RELSPEC"`。
**规则**：RELSPEC 的 `class` 应为 `Relationship`。
**理由**：RELSPEC 描述样本间 / 样本与其他域的关联，属关系域，非通用观测类。

## 实施说明
- 规则由 `validate_model_rules(summary)` 在 `validate_sdtm_gates()` 内统一执行，与 CG.GEN.* / CG.XREF.* 互补。
- 既有域参考文件已按上述规则校正（`sv.json` class→Events、`lb.json` LBLOINC role→Record Qualifier）。
- 任何新域经 `gen_domain_refs.py` 再生时，其 `class` 取自 CSV，--LOINC role 取自 CSV Role 列；如与规则冲突会以对应 severity 提示。
