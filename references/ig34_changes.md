# CDISC SDTMIG v3.4 变更清单（官方正名版）

> 基线：CDISC SDTMIG v3.4 Final（2022-07-21，配套 SDTM Model v2.0 / 2021-11-29）
> 强制基线：FDA 2025-03-15 起要求遵循 v3.4
> **权威来源**：`SDTMIG v3.4-FINAL_2022-07-21.pdf` §1.3 *Relationship to Prior CDISC Documents*（逐条可溯源）
> 机器规格：`SDTMIG_v3.4.csv`（63 域表 / 1917 变量行，作为域参考文件唯一事实源）
> 对应 ct-sdtm 改进计划 P1 Item 4（v0.4.0 → v1.3.0 已落地）
>
> ⚠️ **本文件为官方 §1.3 的忠实摘录**，取代旧版（来源为微信公众号文章，含误判）。
> 仅「PGx 来源域」等真正未闭环项保留 `⚠️ 待官方复核` 标注。

---

## 一、域（Domain）级变更（官方 §1.3 逐条）

### 1. MO 域停用（Decommissioned）✅ 与官方一致
SDTMIG v3.4 起 **MO（Microscopic Organism）域正式停用**。相关数据按宿主系统拆分至既有 Findings 域（CV/MK/NV/RE 等）。
**影响**：ct-sdtm 不实现 MO 域；若 raw 含 MO 记录，应输出 issue 提示用户按 v3.4 拆分至对应 Findings 域。

### 2. 新增域（Added in v3.4）— 旧版误判已纠正
| 域 | 全称 | 用途 | ct-sdtm 参考文件 |
|---|---|---|---|
| **CP** | Cell Phenotyping Findings | 细胞表型发现 | ✅ `cp.json`（已生成） |
| **GF** | Genomics Findings | 基因组学发现 | ✅ `gf.json`（已生成） |

> ❌ **纠正旧版误判**：旧 `ig34_changes.md` 称 CP/GF「非 v3.4 核心域 ⚠️ 官方核实」——与 §1.3「Added Cell Phenotyping Findings (CP) and Genomics Findings (GF) domains」**直接矛盾**。CP/GF 为 v3.4 **明确新增**，ct-sdtm 已实现其域参考文件，映射引擎经 `_GENERIC_DOMAIN_NAMES` 注册可正向映射。

### 3. 自 SDTMIG-PGx v1.0 迁入 v3.4 的域（Copied in）— 旧版误判已纠正
| 域 | 全称 | 用途 | ct-sdtm 参考文件 |
|---|---|---|---|
| **BE** | Biospecimen Events | 生物样本事件 | ✅ `be.json`（已生成） |
| **BS** | Biospecimen Findings | 生物样本发现 | ✅ `bs.json`（已生成） |
| **RELSPEC** | Related Specimens | 样本关联关系 | ✅ `relspec.json`（已生成） |

> ❌ **纠正旧版误判**：旧版称 BE/BS「非 v3.4 核心域」。§1.3 明确「Copied in Biospecimen Events (BE), Biospecimen Findings (BS), and Related Specimens (RELSPEC) from the provisional SDTMIG-PGx v1.0 in preparation for its eventual retirement」——三者**已在 v3.4 IG 中**，为 PGx 退役做准备。
> ⚠️ **待官方复核（唯一保留项）**：PGx 正式退役后，BE/BS/RELSPEC 的最终归属/状态可能调整；当前实现并标注 `source` 为 PGx 迁入，不影响其他域使用。

### 4. 域范围扩展 / 调整
| 域 | 变更（§1.3 原文） |
|---|---|
| **DA** | 范围扩展为「研究产品」（study products），不再限于研究药物（study drugs）。见 §6.3.1 Product Accountability。 |
| **IS** | 范围扩展为抗原诱导的体液/细胞免疫应答评估（antigen-induced humoral or cell-mediated immune response）。见 §6.3.5.5。 |
| **SC** | 范围扩展为支持随时间采集（collection over time）。见 §6.3.10。 |
| **QRS (FT/QS/RS)** | 更新 QRS 规范与假设，拆分 RS 疾病应答 / 临床分类两种用例。见 §6.3.9。 |
| **TU/TR** | 更新肿瘤/病灶域假设：指示问题、疾病复发约定、关注部位建模。见 §6.3.12。 |
| **FA** | 更新指导与示例。见 §6.4。 |
| **SV** | 从 Special Purpose 迁入 Events 类（属 SDTM Model v2.0 变更，见 model_rules）；SVSTDTC/SVENDTC 区分实际 vs 计划日期。 |
| 标本 Findings 域 (CP/GF/LB) | 分组为「Specimen-based Findings Domains」并新增通用规范。见 §6.3.5。 |

### 5. 旧版「DD/FT/MS 为 v3.4 新增」误判纠正
- **DD（Death Details）**：在 SDTMIG 3.2 即已存在，非 v3.4 本次新增。ct-sdtm 已实现 `dd.json`。
- **MS（Morphology）**：由旧 MB/MS（Microbiology）重构为 **Morphology**，与 MO 停用相关但**非「取代 MO」**（MO 的宿主系统数据按系统拆分至 CV/MK/NV/RE 等 Findings 域）。ct-sdtm 已实现 `ms.json`。
- **FT（First Aid）**：§1.3 未将其列为新增域；属既有 QRS 范畴。ct-sdtm 已实现 `ft.json`。

---

## 二、变量（Variable）级变更（官方 §1.3 明确列举）

### 2.1 LB 域 +10 新变量（§6.3.5.6）
Test Condition、Binding Agent、Test Operational Objective、Result Scale、Result Type、Collected Summary Result Type、Lower Limit of Detection、Method Sensitivity、Point in Time Flag、Planned Duration。
> ct-sdtm：`lb.json` 已由 CSV 再生，上述变量均已纳入 `variables`（core/role 按规格）。

### 2.2 IS 域 +3 新变量（§6.3.5.5）
Binding Agent、Molecule Secreted by Cells、Test Operational Objective。
> ct-sdtm：`is.json` 已纳入。

### 2.3 标本 Findings 域通用规范
CP/GF/LB 共用 §6.3.5 通用规范（标本标识、采集、处理变量族）。

### 2.4 其他域变量迭代（源自规格/CSV，非 §1.3 摘要枚举，⚠️ 待逐变量复核）
| 变量 | 域 | 说明 |
|---|---|---|
| EXDOSRGM / ECMOOD / SUDOSTXT | EX/SU | 剂量/采集情境/剂量描述文本（递交常用，已纳入对应域 JSON） |
| EGLEAD | EG | ECG 导联细化 |
| SVSTDTC/SVENDTC | SV | 实际 vs 计划日期区分 |

---

## 三、Core 值修正（官方 §1.3 精确 5 变量）
§1.3 明确「Corrected Core values for the following variables: **DSDY, DSSTDY, LBSTREFC, MILOBXFL, MIBLFL**」。
> ct-sdtm：已在对应域 JSON 中按 v3.4 修正 `core`（见 Phase 4 修正记录）。

## 四、受控术语（CT）变更
§1.3：「Updated Controlled Terminology for applicable variables across all domains, if available.」
> ct-sdtm：CT 库由 `references/domains/*.json` 的 `codelist` 值串 + `references/ct_codelists.json`（按变量名聚合）提供；完整 CT 集以 NCI EVS CodeList 为权威（见第六节）。

---

## 五、非标准 / 自定义变量收录
SDTMIG v3.4 自定义变量处理规则：
1. **--SU 前缀**：Subject Use 类（受试者级补充变量）
2. **--TVAR 前缀**：Trial Design 类自定义变量
3. **变量名长度**：标准变量 ≤8 字符；自定义变量无此限制，但须在 Define-XML 声明

ct-sdtm 处理：自定义变量允许映射，但经 `validate_sdtm_gates` 输出 `CG.GEN.006 / CG.GEN.005` 标注（不在标准域变量集内）。

---

## 六、CT 链接格式（NCI EVS CodeList，权威）
```
变量级 CT: https://evs.nci.nih.gov/ftp1/CDISC/SDTM/<version>/<code>.html
域级 CT:   https://evs.nci.nih.gov/ftp1/CDISC/SDTM/<version>/<domain>-Domain.html
```
常用 CT 代码：SEX / RACE / ETHNIC / AGEU / EPOCH / COUNTRY（详见 NCI EVS）。
ct-sdtm 输出 issue 时可附带上述链接，便于用户直接核查。

---

## 七、对 ct-sdtm 的影响（v1.3.0 落地状态）
| 变更项 | 落地状态 |
|---|---|
| MO 停用 | ✅ 不实现 + issue 提示拆分 |
| 新增 CP/GF | ✅ `cp.json`/`gf.json` 已生成 + 引擎注册 |
| PGx 迁入 BE/BS/RELSPEC | ✅ 已生成（标注 PGx 来源，⚠️ 待 PGx 退役复核） |
| DA 范围扩展 | ✅ `da.json` 已生成（变量按 specimen/product 规格） |
| LB +10 / IS +3 | ✅ 已纳入 `lb.json`/`is.json` |
| Core 修正 5 变量 | ✅ 已修正（DSDY/DSSTDY/LBSTREFC/MILOBXFL/MIBLFL） |
| 63 域表全覆盖 | ✅ `references/domains/*.json` 全部由 CSV 再生（34 合并 + 29 全新） |
| CT 库扩展 | ✅ `ct_codelists.json`（按变量名聚合提交值） |
| 模型级规则 | ✅ `model_rules.json`（Findings 禁 --STDY 等，CG.MODEL.*） |
