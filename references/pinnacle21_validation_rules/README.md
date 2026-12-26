# 主流校验工具 公开 Validation Rules — CT 系列权威规则底料

> 抓取时间：2026-10-14　|　来源：该工具厂商 主流校验工具社区版 公开规则库（零授权、公开可浏览）
> 原始数据：本目录 `SDTM.json` / `SEND.json` / `ADaM.json` / `Define-XML.json`（字段见下文 schema）。
>
> **定位**：本数据集是 主流校验工具 公开维护的 CDISC 校验规则全集，是 CDISC 校验规则中**覆盖范围最广**的公开规则集（含 FDA / PMDA / NMPA 三个监管机构的严重度分级与 SDTM/SEND/ADaM/Define-XML 多版本）。
> 用途：作为 ct-sdtm / ct-submission 等技能做 CDISC 一致性校验、受控术语校验、define.xml 校验时的**权威规则参考**；不复制 主流校验工具 云端架构，仅取其公开规则数据。

## 一、覆盖范围总览

| 标准 | 规则数 | 覆盖版本 | FDA Reject | PMDA Reject | NMPA 覆盖 |
|---|---|---|---|---|---|
| SDTM | 566 | SDTM Implementation Guide (3.1.2 / 3.1.3 / 3.2 / 3.3 / 3.4) + SDTM-TIG 1.0 | 6 | 9 | 413 |
| SEND | 581 | SEND Implementation Guide (3.1 / 3.1.1) + AR 1.0 / DART 1.1 / GENETOX 1.0 / SEND-TIG 1.0 | 6 | 0 | 0 |
| ADaM | 456 | ADaM Implementation Guide (1.0 / 1.1 / 1.2 / 1.3) + ADaM-TIG 1.0 | 2 | 4 | 368 |
| Define-XML | 167 | Define-XML (2.0 / 2.1) | 0 | 14 | 166 |
| **合计** | **1770** | — | — | — | — |

## 二、单条规则 schema

每条记录字段：

- `code` — 规则编号（如 `CT2001`、`SD0001`、`AD0001`、`DEF0001`）
- `message` — 校验触发时的提示信息
- `description` — 规则说明（何时触发、为何重要）
- `domains` — 适用域（如 `ALL`、具体域如 `AE`/`DM`，或空）
- `severity-fda` / `severity-pmda` / `severity-nmpa` — 各监管机构严重度（`Reject` / `Error` / `Warning` / `N/A` / 空）
- `standard-version-*` — 布尔，标记该规则适用于哪些标准版本（如 `standard-version-3-4: true`）
- `notes` — 备注（常含机构特定解释，如 PMDA 对具体变量/术语对的说明）

## 三、各标准：高严重度（Reject）规则 — 合规红线

> 以下为任一监管机构（FDA/PMDA/NMPA）标记为 `Reject` 的规则，是递交前必须清零的硬性校验项。

### SDTM（13 条 Reject）

| Code | Message | Domains | FDA | PMDA | NMPA | 适用版本 |
|---|---|---|---|---|---|---|
| CT2001 | Variable value not found in non-extensible codelist | ALL | N/A | Reject |  | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| CT2004 | Variable value not found in non-extensible codelist when value-level condition occurs | ALL | N/A | Reject |  | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| DD0101 | Missing define.xml file | ALL | Reject | Reject | N/A | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD0002 | Null value in variable marked as Required | ALL | N/A | Reject | N/A | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD0056 | SDTM Required variable not found | ALL | N/A | Reject | N/A | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD0062 | Incompatible data source | ALL | N/A | Reject | N/A | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD0064 | Subject is not present in DM domain | EVENTS, FINDINGS, FINDINGS ABOUT, INTERVENTIONS, RELATIONSHIP, SPECIAL PURPOSE (-APDM, -DI, -DM) | N/A | Reject | N/A | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD1020 | Missing DM dataset | DM | Reject | Reject | N/A | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD1074 | Variable which can be used only in SEND | ALL | N/A | Reject | N/A | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD1115 | Missing TS dataset | TS | Reject | Error |  | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD2232 | Missing SSTDTC Trial Summary Parameter | TS | Reject | Warning |  | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD2247 | Invalid TSVAL value for SSTDTC | TS | Reject | Error | N/A | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |
| SD2247A | Incomplete date for study start date | TS | Reject | Error | N/A | 3-1-2, 3-1-3, 3-2, 3-3, 3-4, SDTM-TIG 1.0 |

### SEND（6 条 Reject）

| Code | Message | Domains | FDA | PMDA | NMPA | 适用版本 |
|---|---|---|---|---|---|---|
| DD0101 | Missing define.xml file | ALL | Reject |  |  | 3-1, 3-1-1, AR 1.0, DART 1.1, GENETOX 1.0, SEND-TIG 1.0 |
| SD1020 | Missing DM dataset | DM | Reject |  |  | 3-1, 3-1-1, AR 1.0, DART 1.1, GENETOX 1.0, SEND-TIG 1.0 |
| SD1115 | Missing TS dataset | TS | Reject |  |  | 3-1, 3-1-1, AR 1.0, DART 1.1, GENETOX 1.0, SEND-TIG 1.0 |
| SE2218 | Missing STSTDTC Trial Summary Parameter | TS | Reject |  |  | 3-1, 3-1-1, AR 1.0, DART 1.1, GENETOX 1.0, SEND-TIG 1.0 |
| SE2325 | Invalid TSVAL value for STSTDTC | TS | Reject |  |  | 3-1, 3-1-1, AR 1.0, DART 1.1, GENETOX 1.0, SEND-TIG 1.0 |
| SE2325A | Incomplete date for study start date | TS | Reject |  |  | 3-1, 3-1-1, AR 1.0, DART 1.1, GENETOX 1.0, SEND-TIG 1.0 |

### ADaM（4 条 Reject）

| Code | Message | Domains | FDA | PMDA | NMPA | 适用版本 |
|---|---|---|---|---|---|---|
| AD0001 | Missing ADSL dataset | ADSL | Reject | Reject | N/A | 1-0, 1-1, 1-2, 1-3, ADaM-TIG 1.0 |
| CT2001 | Variable value not found in non-extensible codelist | ALL | N/A | Reject |  | 1-0, 1-1, 1-2, 1-3, ADaM-TIG 1.0 |
| DD0101 | Missing define.xml file | ALL | Reject | Reject | N/A | 1-0, 1-1, 1-2, 1-3, ADaM-TIG 1.0 |
| SD0062 | Incompatible data source | ALL | N/A | Reject | N/A | 1-0, 1-1, 1-2, 1-3, ADaM-TIG 1.0 |

### Define-XML（14 条 Reject）

| Code | Message | Domains | FDA | PMDA | NMPA | 适用版本 |
|---|---|---|---|---|---|---|
| DD0001 | XML schema validation issue within Define.xml | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| DD0002 | Missing or invalid <namespace> namespace reference | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| DD0003 | Missing required <attribute> value for <object> | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| DD0006 | Missing required <element> value | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| DD0020B | Invalid def:DefineVersion value | ALL |  | Reject | N/A | 2-0, 2-1 |
| DD0021 | Invalid Standard Name value <value> | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| DD0022 | Invalid Standard Version value <value> for <standard> | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| DD0025 | Invalid MedDRA Version <version> | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| DD0150 | Missing expected Standard | ALL | N/A | Reject | N/A | 2-1 |
| OD0001 | XML is not well-formed | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| OD0010 | Missing XML declaration | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| OD0012 | Invalid root element | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| OD0022 | Duplicate Study OID | ALL | N/A | Reject | N/A | 2-0, 2-1 |
| OD0027 | Duplicate MetaDataVersion OID | ALL | N/A | Reject | N/A | 2-0, 2-1 |

## 四、各标准：代表性样例（按 code 排序前 20 条）

### SDTM

| Code | Message | Domains | FDA | PMDA | NMPA |
|---|---|---|---|---|---|
| CT2001 | Variable value not found in non-extensible codelist | ALL | N/A | Reject |  |
| CT2002 | Variable value not found in extensible codelist | ALL | N/A | Warning |  |
| CT2003 | Coded and Decoded values do not have the same Code in CDISC CT | ALL | N/A | Error |  |
| CT2004 | Variable value not found in non-extensible codelist when value-level condition occurs | ALL | N/A | Reject |  |
| CT2005 | Variable value not found in extensible codelist when value-level condition occurs | ALL | N/A | Warning |  |
| CT2006 | Coded and Decoded values do not have the same Code in CDISC CT when value-level condition occurs | ALL | N/A | Error |  |
| DD0101 | Missing define.xml file | ALL | Reject | Reject | N/A |
| SD0001 | No records in data source | ALL | N/A | Warning | N/A |
| SD0002 | Null value in variable marked as Required | ALL | N/A | Reject | N/A |
| SD0003 | Invalid ISO 8601 value for variable | EVENTS, FINDINGS, FINDINGS ABOUT, INTERVENTIONS, SPECIAL PURPOSE (-DI, -DR) | N/A | Error | N/A |
| SD0004 | Inconsistent value for DOMAIN | ALL (-APRELSUB, -POOLDEF, -RELREC, -RELSPEC, -RELSUB) | N/A | Warning | N/A |
| SD0005 | Duplicate value for --SEQ variable | EVENTS, FINDINGS (-PT), FINDINGS ABOUT, INTERVENTIONS, SPECIAL PURPOSE (-DM, -IN, -IT) | N/A | Error | N/A |
| SD0006 | No baseline flag record in Domain for subject | EG, LB, MB, MS, PC, VS | N/A | Warning |  |
| SD0007 | Inconsistent value for Standard Units | FINDINGS, FINDINGS ABOUT | N/A | Warning | N/A |
| SD0008 | Value for --DECOD not found in MedDRA dictionary | AE, APAE, APCE, APMH, CE, MH | N/A | Error | N/A |
| SD0008C | Value for --DECOD is in incorrect case | AE, APAE, APCE, APMH, CE, MH | N/A | Warning | N/A |
| SD0009 | No qualifiers set to 'Y' when AE is Serious | AE, APAE | N/A | Warning | N/A |
| SD0011 | ARM is not 'Screen Failure' when ARMCD equals 'SCRNFAIL', or vice versa | DM, TA | N/A | Error | N/A |
| SD0012 | --STDY is after --ENDY | EVENTS, INTERVENTIONS, SE, SM, SV | N/A | Error | N/A |
| SD0013 | --STDTC is after --ENDTC | EVENTS, INTERVENTIONS, APDM, DM, SE, SM, SV | N/A | Error | N/A |

### SEND

| Code | Message | Domains | FDA | PMDA | NMPA |
|---|---|---|---|---|---|
| CT2001 | Variable value not found in non-extensible codelist | ALL | N/A |  |  |
| CT2002 | Variable value not found in extensible codelist | ALL | N/A |  |  |
| CT2003 | Coded and Decoded values do not have the same Code in CDISC CT | ALL | N/A |  |  |
| CT2004 | Variable value not found in non-extensible codelist when value-level condition occurs | ALL | N/A |  |  |
| CT2005 | Variable value not found in extensible codelist when value-level condition occurs | ALL | N/A |  |  |
| CT2006 | Coded and Decoded values do not have the same Code in CDISC CT when value-level condition occurs | ALL | N/A |  |  |
| DD0101 | Missing define.xml file | ALL | Reject |  |  |
| SD0001 | No records in data source | ALL | N/A |  |  |
| SD0002 | Null value in variable marked as Required | ALL | N/A |  |  |
| SD0003 | Invalid ISO 8601 value for variable | EVENTS, FINDINGS, FINDINGS ABOUT, INTERVENTIONS, SPECIAL PURPOSE (-DI, -DR) | N/A |  |  |
| SD0004 | Inconsistent value for DOMAIN | ALL (-APRELSUB, -POOLDEF, -RELREC, -RELSPEC, -RELSUB) | N/A |  |  |
| SD0005 | Duplicate value for --SEQ variable | EVENTS, FINDINGS (-PT), FINDINGS ABOUT, INTERVENTIONS, SPECIAL PURPOSE (-DM, -IN, -IT) | N/A |  |  |
| SD0007 | Inconsistent value for Standard Units | FINDINGS (-PT), FINDINGS ABOUT | N/A |  |  |
| SD0008 | Value for --DECOD not found in MedDRA dictionary | AE, APAE, APCE, APMH, CE, MH | N/A |  |  |
| SD0008C | Value for --DECOD is in incorrect case | AE, APAE, APCE, APMH, CE, MH | N/A |  |  |
| SD0012 | --STDY is after --ENDY | INTERVENTIONS, MH, SE, SJ | N/A |  |  |
| SD0013 | --STDTC is after --ENDTC | INTERVENTIONS, MH, SE, SJ | N/A |  |  |
| SD0014 | Negative value for --DOSE | INTERVENTIONS | N/A |  |  |
| SD0015 | Negative value for --DUR | FINDINGS, INTERVENTIONS, FA, MH, SE, SJ, TE, TT | N/A |  |  |
| SD0016 | Missing value for --STRESC when --DRVFL='Y' | FINDINGS, FINDINGS ABOUT | N/A |  |  |

### ADaM

| Code | Message | Domains | FDA | PMDA | NMPA |
|---|---|---|---|---|---|
| AD0001 | Missing ADSL dataset | ADSL | Reject | Reject | N/A |
| AD0005 | *FL value is not Y, N or null | ALL | N/A | Error | N/A |
| AD0005B | *FL value is not Y, N or null | ALL | N/A | Error | N/A |
| AD0006 | *FN value is not 0, 1 or null | ALL | N/A | Error | N/A |
| AD0006B | *FN value is not 0, 1 or null | ALL | N/A | Error | N/A |
| AD0007 | Secondary variable *FN is present, but its primary variable *FL is not present | ALL | N/A | Error | N/A |
| AD0010 | *FL = Y and *FN != 1 | ALL | N/A | Error | N/A |
| AD0011 | *FL = N and *FN != 0 | ALL | N/A | Error | N/A |
| AD0012 | Secondary variable *FN is populated, but its primary variable *FL is not populated | ALL | N/A | Error | N/A |
| AD0013 | Illegal variable name: basic format is violated | ALL | N/A | Error | N/A |
| AD0016 | Variable label length is greater than 40 characters | ALL |  | Error |  |
| AD0018 | Variable label mismatch between dataset and ADaM standard | ALL | N/A | Warning |  |
| AD0019 | Variable subject-population flag value is null | ALL | N/A | Error | N/A |
| AD0026 | Variable subject-population flag value is null | ADDL, ADSL | N/A | Error | N/A |
| AD0033 | *RFL value is not Y or null | ADAMOTHER, BDS | N/A | Error | N/A |
| AD0034 | *PFL value is not Y or null | ADAMOTHER, BDS | N/A | Error | N/A |
| AD0035 | *RFN value is not 1 or null | ADAMOTHER, BDS | N/A | Error | N/A |
| AD0036 | *PFN value is not 1 or null | ADAMOTHER, BDS | N/A | Error | N/A |
| AD0037 | Inconsistent value for *GRyN | ALL |  | Error |  |
| AD0037B | Inconsistent value for *GRyN | ALL | N/A | Error | N/A |

### Define-XML

| Code | Message | Domains | FDA | PMDA | NMPA |
|---|---|---|---|---|---|
| DD0001 | XML schema validation issue within Define.xml | ALL | N/A | Reject | N/A |
| DD0002 | Missing or invalid <namespace> namespace reference | ALL | N/A | Reject | N/A |
| DD0003 | Missing required <attribute> value for <object> | ALL | N/A | Reject | N/A |
| DD0004 | Attribute <attribute> is not allowed to appear in element <element> | ALL | N/A | Warning | N/A |
| DD0006 | Missing required <element> value | ALL | N/A | Reject | N/A |
| DD0007 | Invalid content was found starting with element <element> | ALL | N/A | Warning | N/A |
| DD0008 | Element in wrong position within Define.xml | ALL | N/A | Error | N/A |
| DD0009 | Element occurs more than once | ALL | N/A | Error | N/A |
| DD0010 | ODM attribute <attribute> should not be included in Define.xml | ALL | N/A | Warning | N/A |
| DD0011 | ODM element <element> should not be included in Define.xml | ALL | N/A | Warning | N/A |
| DD0012 | Duplicate Document ID | ALL | N/A | Error | N/A |
| DD0013 | Duplicate Method OID | ALL | N/A | Error | N/A |
| DD0014 | Duplicate ValueListDef OID | ALL | N/A | Error | N/A |
| DD0015 | Referenced Document is missing | ALL | N/A | Error | N/A |
| DD0016 | Referenced Method is missing | ALL | N/A | Error | N/A |
| DD0017 | Referenced Value Level metadata is missing | ALL | N/A | Error | N/A |
| DD0018 | def:ArchiveLocationID/def:leaf mismatch | ALL | N/A | Error | N/A |
| DD0019 | Invalid FileType value | ALL | N/A | Error | N/A |
| DD0020 | Invalid def:DefineVersion value | ALL | N/A |  |  |
| DD0020B | Invalid def:DefineVersion value | ALL |  | Reject | N/A |

## 五、在 ct-base 中的使用建议

1. **权威规则底料**：`references/sdtm-mapper/` 现有数据为映射/变量级参考；本目录的 主流校验工具 规则是**机构级校验规则**，二者互补——前者管“怎么映射”，后者管“怎么算合规”。
2. **ct-sdtm / ct-submission 校验层**：加载 `SDTM.json` / `ADaM.json` / `Define-XML.json`，按 `severity-fda|pmda|nmpa` 给用户做分级（Reject→阻断，Error→必改，Warning→审查）。
3. **受控术语校验**：`code` 以 `CT` 开头的规则（如 `CT2001`）即 MedDRA/WHODrug/CDISC 术语校验，可与 ct-safety 的术语层、ct-base 的 `term_map.json` / `drug_name_map.json` 联动。
4. **多版本对齐**：`standard-version-*` 字段可直接映射到具体递交标准版本（如 NMPA 用 SDTM 3.2、FDA 用 3.4），支撑按目标监管市场裁剪校验集。
5. **增量更新**：源站规则随 CDISC/机构更新；如需刷新，重跑 XHR 抓取即可（公开端点，无需授权）。

---
*本目录为 主流校验工具 公开规则的可引用快照，仅供 CT 系列技能做 CDISC 校验参考，不代表官方工具。*