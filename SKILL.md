---
slug: ct-sdtm
displayName: Clinical Trial SDTM Standardization / 临床试验 SDTM 标准化专家
name: ct-sdtm
cn_name: 临床试验 SDTM 标准化专家
version: 2.9.0
required_commands: [python]
summary: 将申办方原始数据按 CDISC SDTMIG v3.4 映射为合规 SDTM 数据集，应用受控术语校验并产出可递交的 XPT v5 与 Define-XML v2.1 源数据；支持反向 CRF 字段匹配、审阅指南草稿与合成测试数据生成。面向需要把原始采集数据转换为标准 SDTM 的数据管理与统计编程人员。
license: MIT
description: "Maps sponsor raw data to compliant SDTM datasets per CDISC SDTMIG v3.4, applies controlled-terminology validation and produces submission-ready XPT v5 with Define-XML v2.1 source metadata; supports reverse CRF field matching, reviewer's-guide drafting and synthetic test-data generation. For data-management and statistical-programming staff who standardize collected data into SDTM. / 将申办方原始数据按 CDISC SDTMIG v3.4 映射为合规 SDTM 数据集，应用受控术语校验并产出可递交的 XPT v5 与 Define-XML v2.1 源数据；支持反向 CRF 字段匹配、审阅指南草稿与合成测试数据生成。面向需要把原始采集数据转换为标准 SDTM 的数据管理与统计编程人员。"
triggers:
  - "SDTM standardization"
  - "CDISC SDTM"
  - "SDTM mapping"
  - "raw to SDTM"
  - "SDTM conversion"
  - "controlled terminology"
  - "clinical trial SDTM"
  - "SDTM domains"
  - "SDTM workbench"
  - "SDRG"
  - "ADRG"
  - "reviewer's guide"
  - "Study Data Reviewer's Guide"
  - "Analysis Data Reviewer's Guide"
  - "SDTM 标准化"
  - "临床试验 SDTM"
  - "临床试验 数据标准化"
  - "SDTM 映射"
  - "SDTM 转换"
  - "受控术语 应用"
  - "SDTM 域"
  - "SDTM 工作台"
  - "审阅指南"
metadata:
  openclaw: { emoji: "🗂️" }
  authors: ["medstatstar", "phoe-zip"]
  license: "MIT"
  tags: [clinical-trial, CDISC, SDTM, data-standardization, controlled-terminology, local-only, confidential]
  homepage: "https://github.com/medstatstar/ct-sdtm"
permissions:
  scope: "user-space-only"
  network: "none"
  network_note: "B 档涉密技能：默认零联网。受控术语(CT)表随技能内置/离线更新，不向任何外部服务发送数据。"
  filesystem: "reads user-provided raw datasets and optional column-map spec from the current working directory; writes compliant SDTM .csv and issue list to a user-specified output directory; otherwise read-only"
  data: "local-only — confidential subject-level data is processed entirely on the local machine and never transmitted"

---
<!-- AUTO_UPGRADE_INDEX_POINTER -->
> **自动升级资产索引**：`references/INDEX.md` 登记了本技能由每日情报→自动改进流水线落盘的本地资产（方法学参考、核查清单、竞品基准）。处理相关任务时，**先按 INDEX.md 的「触发场景」列匹配并按需加载对应资产**；不要把索引当装饰性目录。索引由 `ct-update/scripts/asset_index.py sync` 自动维护；本指针一次性写入，不随落盘改动。

## Language

- **English guide** → [README.md](https://github.com/medstatstar/ct-sdtm/blob/main/README.md) · **中文指南** → [README_zh-CN.md](https://github.com/medstatstar/ct-sdtm/blob/main/README_zh-CN.md)
- Bilingual auto-switch: the answer language follows the user's question language (English question → English answer, Chinese question → Chinese answer).

## Cross-turn Continuity (跨轮连续性 · 必须)

> 家族标准见 `ct-base/references/continuity.md`（模式 A 轻量）。多轮映射 / 核查下，前轮的输入输出与域清单必须可定位。

每次操作后**回显对象块**：

```
## 当前对象：input=<raw.csv> | output=<SDTM/> | domains=<DM,AE> | issues=<N>
```

追问时 LLM **必须读取对话中最近一个对象块，只改变化字段**（如只补一个域），其余原样继承。

# Clinical Trial SDTM Standardization

> **🛡️ B 档红线**：本技能处理**受试者级保密数据**，全程本地处理，数据不向不可控第三方外传；默认 `network: none`。
>
> **✅ 真实实现（v0.4.0）**：默认用**确定性 Python 映射引擎**（`scripts/sdtm_build.py`，零依赖、可复现、含回归测试），**正向映射覆盖 SDTMIG v3.4 全部 34 域 + RELREC**（混合式架构：8 个特殊逻辑域保留专用 mapper，26 个同构域由 `map_generic` 模板从域参考文件驱动），并做受控术语校验。新增**反向 CRF 字段匹配引擎**（`scripts/crf_match.py`，基于四级策略：精确/标签/模糊/上下文推断），支持**中英双语标签输出**（`--bilingual` 参数）。

## 1. 定位与档位

- **生命周期阶段**：⑤ 数据管理（转换侧，与 `ct-datacheck` 核查侧同阶段但职责不同）。
- **档位**：**B（输入涉密）** —— raw 含保密数据，映射在本地完成，数据不向不可控第三方外传。
- **边界**：`ct-ecrf`（设计期，方案 → CRF → SDTM 映射规范）产出**映射规范**；本技能做**采集后实际转换**（运行期）。规范 vs 执行，无重叠（见 ct-base/BASE.md §1.5 边界规则）。
- **版本基线**：映射规则与受控术语一律按 **SDTMIG v3.4**（FDA 自 2025-03-15 强制）+ **Define-XML v2.1**（推荐），勿沿用 v3.2。
- **审阅指南边界（v2.2.0 新增）**：U9 生成 SDRG/ADRG **草稿**（内容生成侧：PhUSE cSDRG v1.3 / ADRG v1.2 章节骨架 + [TBC] 硬纪律 + 统计编程审核清单，不定稿、不替代审核）；eCTD 汇编打包归 `ct-submission`（未来落地时衔接）。

## 2. 安全模型（B 档，最高优先级）

| 行为 | 说明 |
|---|---|
| 本地处理 | raw / spec / 产物均在用户工作目录与本地 Python 环境内；不读用户私人文件除非显式授权 |
| 私有部署闭环 | 默认本地处理；计算可经**项目私有部署的计算端点**（项目自有可控服务）——数据不出项目可控边界；受控术语本地内置，不在线取词 |
| 输入校验 | 所有文件路径经白名单正则校验，杜绝注入 / RCE |

## 3. 原子任务单元

详见 `references/units.md`（U1–U9：U1 读 raw+spec → U2 通用域映射 → U3 受控术语 → U4 合规校验 → U5 导出 SDTM+issue 清单 → U6 验证范围 → U7 主流校验工具 机构口径校验 → U8 Define-XML 自检 → U9 SDRG/ADRG 草稿生成）。每个单元登记输入/输出/依赖/AI 自治度/组合接口，供 agent 按需串联。

## 4. 技术栈

### 4.1 映射引擎

- **默认引擎（Python，零依赖）**：`scripts/sdtm_build.py` 实现 **SDTMIG v3.4 全部 34 域 + RELREC** 的正向映射——**混合式架构（v0.4.0）**：8 个特殊逻辑域保留专用 mapper（DM/AE/DS/SV/EX/CM/RELREC/LB/VS 中的复杂派生），26 个同构域由 `map_generic` 模板从域参考文件（`references/domains/*.json`）驱动（Findings 11 + Events 3 + 特殊简单域 4 + Trial Design 7 + OI），Req 缺失发 CG.GEN.001 Error、codelist 多项枚举校验发 CG.GEN.002 Warning；受控术语校验（SEX∈{M,F,U}、AESEV∈{MILD,MODERATE,SEVERE,NA} 等），确定性、可复现、可测。
- **反向 CRF 字段匹配引擎（v0.3.0 新增）**：`scripts/crf_match.py` —— 基于域参考文件（`references/domains/*.json`）的四级匹配策略（精确/标签/模糊/上下文推断），输入 CRF 字段名/标签，输出推荐的 SDTM 域+变量+置信度。
- **双语输出（v0.3.0 新增）**：`--bilingual` 参数输出中英文双标签（CSV 增加 `<VAR>_LABEL_ZH` 列），中文标签来自域参考文件的 `labelZh` 字段。
- **映射灵活性**：内置默认列别名映射；可用 `--spec` JSON 覆盖（raw 列别名 → SDTM 变量），适配不同 EDC 导出结构。
- 不重复造轮子——包装成熟开源资产，仅做中文 / NMPA 与界面封装。

### 4.2 开放资产引用（v1.1.0 · 外部开源工具集成）

| 工具 | 来源 | 用途 | 接入方式 |
|---|---|---|---|
| **CDISC Rules Engine (CORE)** | `pip install cdisc-rules-engine` | SDTM 合规校验引擎：`python core.py test -s sdtmig -v 3-4 -d ./data` 跑官方 CORE 规则集 | 校验层增强，与 `validate_sdtm_gates` 互补 |
| **R Consortium Submissions Pilot** | github.com/RConsortium/submissions-pilot1 | FDA 纯 R 递交包模板（ADaM 程序组织、renv 锁定、eCTD Module 5 打包） | 合规参考文档 |
| **CDISC CDISCPilot01** | github.com/cdisc-org/sdtm-adam-pilot-project（基准副本 yanmingyu92/eSubmission-Benchmark） | FDA 公开试点提交：22 个 SDTM 域 + 真值 ADaM（ADSL 254×49 / ADAE 1,191 / ADLBC 7,778，零 PII） | 黄金回归夹具（共享登记 → `ct-base/references/cdiscpilot01_regression_fixture.md`，v1.2.1） |

### 4.3 合规基线（v1.2.0 · CDE 44 号文对齐）

CDE《药物临床试验计算机化系统和电子数据指导原则》（2026 年第 44 号通告，2026-09-22 施行）确立 ALCOA++ 十项原则、稽查轨迹硬要求（自动生成/时间戳/原值新值/可导出/与源数据同期限）与电子数据全生命周期控制。对 ct-sdtm 的直接约束：**每条映射产出须可溯源（规则编号 + spec 版本 + 引擎版本），run manifest 即稽查轨迹等价物**。完整核查清单（共享版）→ `ct-base/references/cde_44_electronic_data_checklist.md`；manifest 的**防篡改工程实现**（Merkle 哈希链，v1.2.1 指针）→ `ct-submission/references/merkle_audit_store.md`。

### 4.4 工作台架构（v1.0.0）

工作台采用**前端 + 双后端模式**架构（`workbench/`，不随技能包发布）：

| 层 | 路径 | 职责 |
|---|---|---|
| 前端 | `static/index.html` + `static/app.js` | `ApiClient` 抽象层根据 `backend.mode`（local/remote）自动切换调用路径；UI 渲染（文件上传/域选择/结果展示/历史会话） |
| 计算端 | 私有部署引擎入口 | 暴露 5 个标准入口函数（`run_mapping` / `run_config_lint` / `run_crf_match` / `get_domain_info` / `list_domains`），零外部依赖 |
| 本地后端 | `server.py`（薄壳，~117 行） | 仅静态文件托管 + `/api/health` + `/api/config`，不含业务逻辑 |

`workbench.config.json` 的 `backend.mode` 控制模式：`local`（本地 server.py，默认端口 8790）/ `remote`（调用私有部署计算端点，URL 由 `backend.url` 指定）。

### 4.5 标准资料索引 + CT 版本字段标注（P1，2026-10-18 情报推进）

> 源自公开标准资料治理实践：标准资料（SDTM Terminology / CDISC CT）落成索引后，AI 才"找对依据"；每个生成物须标注所依据的 CDISC CT 季度版本，并自动标记偏离当前 codelist 的取值。细则见 `ct-base/references/standard_material_index.md`。

- **标准资料索引**：把本技能依赖的 SDTMIG / CDISC-CT 标准资料落成索引 JSON（schema `ct-base/assets/standard_material_index.schema.json`），字段含 `source_file` / `sheet` / `generated_at` / `source_columns` / `row_count`；随技能内置、离线检索。
- **CT 版本字段（每个生成物必带）**：`sdtmig_version`（v3.4）+ `cdisc_ct_version`（如 `sdtmct-2026-03-27`）+ `define_xml_version`（v2.1），写入 run manifest / `define_source_meta.json`。
- **偏离自动标记**：取值不在当前 pin 的 codelist → 标 `ct_deviation=true` 进 issue 清单（CG 规则编号），不静默放过；版本漂移须在 manifest 声明（参照 `ct_codelists.json` extensibility 块 + `core_rules_cache.json` publisher_id/scope）。
- 复用 `ct-base/assets/artifact_version_pin.schema.json` 做版本 pin 清单。

## 5. 使用方式（CLI）

```bash
# 默认执行：从 raw 目录映射 SDTM 并写出（raw 目录含 raw_dm.csv / raw_ae.csv …）
python scripts/sdtm_build.py --raw data/raw --out out/sdtm

# 限定域 + 指定 STUDYID
python scripts/sdtm_build.py --raw data/raw --out out/sdtm --domains DM,AE --studyid STUDY-001

# 自定义列映射覆盖（可选 JSON）
python scripts/sdtm_build.py --raw data/raw --out out/sdtm --spec spec/colmap.json

# 仅预览映射概要（各域行数 + issue 数，不写文件）
python scripts/sdtm_build.py --raw data/raw --out out/sdtm --preview

# 写出多域 XPT v5 + Define-XML v2.1（供递交/下游 ADaM 消费）
#   注意：可递交的 XPT 依赖 pyreadstat + pandas（pip install pyreadstat pandas）
python scripts/sdtm_build.py --raw data/raw --out out/sdtm --xpt

# 研究配置前置校验（study_config.json → SDTM 命名/结构问题清单，纯本地零联网）
#   把 主流校验工具 才会暴露的非法域名/越界变量名，前移到配置阶段拦截
python scripts/study_config_lint.py --config study_config.json [--out issues.json] [--strict]

# 反向 CRF 字段匹配（v0.3.0 新增）：CRF 字段 → SDTM 变量推荐
python scripts/crf_match.py --query "受试者性别" --crf "知情同意" \
  --fields '[{"name":"sex","label":"性别","type":"选择项"}]'

# 双语标签输出（v0.3.0 新增）：CSV 增加 <VAR>_LABEL_ZH 列
python scripts/sdtm_build.py --raw data/raw --out out/sdtm --bilingual

# 声明式映射规格 lint（v1.0.0 新增）：先校验 spec，再跑映射
#   v2.1.0：spec 须过 MS008 _meta 门控（sdtmig_version/spec_version/mode 必填）
python scripts/mapping_spec.py --spec spec/colmap.json [--md issues.md] [--strict]
# 人读形态（v2.1.0 新增）：stdout 出审阅摘要（结论先行 + 必改/建议分级）
python scripts/mapping_spec.py --spec spec/colmap.json --render-human
# 从参考域生成 spec 骨架（source/derive 留 <待填写> 占位，绝不猜测映射来源）
#   v2.1.0：骨架带 _meta（版本/模式/规则集溯源）+ 空 sponsor_custom 段
python scripts/mapping_spec.py --emit DM,AE --out spec/skeleton.json --sdtmig-version 3.4

# CDISC Define-XML UI 术语对照（v1.3.0 新增，zh↔en，72 条，源官方 XSL 中文版 MIT）
python scripts/i18n.py --cdisc-lookup 代码清单 受控术语
python scripts/i18n.py --cdisc-reverse "Code Lists"

# SDRG/ADRG 审阅指南草稿（v2.2.0 新增，U9）：PhUSE 模板 + [TBC] 硬纪律 + 审核清单
#   define.xml 未定型（缺 ItemGroupDef/ItemDef）将前置拒绝；--lang both 出中英双份
python scripts/reviewers_guide.py --doc-type sdrg --define out/sdtm/define.xml \
  --datasets out/sdtm --主流校验工具-report out/p21_report.json \
  --protocol protocol.md --studyid STUDY-001 --lang both --out out/reviewguide

# ADRG 需 ADaM define.xml；--sdtm-define 指向上游 SDTM 定义（1.4 节源数据声明）
python scripts/reviewers_guide.py --doc-type adrg --define out/adam/define.xml \
  --sdtm-define out/sdtm/define.xml --sap sap.md --lang both --out out/reviewguide

# 工作台 / 计算端入口（v2.2.1 后置项落地）：工作台「审阅指南」页（/api/reviewers-guide，
# 上传 define.xml + 可选 主流校验工具/Protocol/SAP 在服务端真引擎生成）；计算端 action=reviewers_guide

# md → RTF（ASCII 安全；--header 常驻草稿免责页眉）
python scripts/rtf_writer.py out/reviewguide/SDRG_zh.md -o out/reviewguide/SDRG_zh.rtf \
  --header "DRAFT - FOR STATISTICAL PROGRAMMER REVIEW"
```

输出：每个域 `sdtm_<domain>.csv`（如 `sdtm_dm.csv`，可直接作为 `ct-adam` 的 `--sdtm` 输入）+ 汇总 `sdtm_issues.csv`（CG 规则编号 + 严重级）；含非标准列时另出 `sdtm_supp_<domain>.csv`（SUPPQUAL）；`--xpt` 时另出 `sdtm_<domain>.xpt`（XPT v5）+ `define.xml`（Define-XML v2.1）+ `define_source_meta.json`（源 metadata）。`--bilingual` 时 CSV 增加中文标签列。

**XPT 递交依赖（v0.7.0 明确）**：`--xpt` 产出**可递交** XPT 需 `pip install pyreadstat pandas`（变量标签经 `column_names_to_labels` 写入）。未安装时走手写兜底，并在 `sdtm_<domain>.xpt.README.txt` 标注 **「不可用于 eCTD 递交」**（缺 SAS 日期格式 E8601DA/E8601DT、变量标签不完整）。**递交前必须确认未走兜底路径。**

**校验规则（v0.7.0）**：单域 `core_check` 覆盖 CORE-001..010；跨域 `validate_sdtm_gates` 覆盖 CG.GEN.005~010（变量名 / TESTCD / SEQ / 日期 ISO / Permissible Missing / 孤儿列）+ CG.XREF.001~002（USUBJID 父键引用、TA.ARMCD ⊂ DM.ARMCD）。

## 5.1 SUPP→NSV 影响评估清单（P1 · CDISC 2026 / PharmaSUG DS-354）

> 来源：CDISC 2026 盘点 + PharmaSUG 2026 DS-354。SUPP（QNAM/QVAL 纵向）将改为关联数据集的**列**表达（NSV），支持变量级元数据与数据类型。

**评估清单（先选一个代表性域做对比，不一次性迁移）**：

1. 映射规格：列出依赖 SUPP 的域与 QNAM，标注 NSV 列化后的等价变量。
2. 变量级元数据：QLABEL/QORIG/QEVAL 迁移为 NSV 列级元数据。
3. 生成程序：SUPP 拼接/拆分宏改写；验证 NSV 输入喂给下游 ADaM 派生。
4. 下游读取：ct-adam / Define-XML 读取 SUPP 的逻辑改为读 NSV 关联数据集（承接 ct-adam §5.10）。
5. 检查兼容：主流校验工具 / 自定义规则新增 NSV 等价检查，旧 SUPP 检查标记弃用。

## 5.2 命名健康度检测（2026-11-02 情报新增 · Lost Attention）

> 来源：Lost Attention《从 Word CRF 到 EDC Spec…》（2026-03-16）。核心：变量命名是建库中最耗脑力且易出错环节；AI 对照 CDASH 标准 + 团队私有全局库推荐合规变量名，并对命名做「健康度检测」，自动标记偏离标准、可能影响后续 SDTM 映射的变量，将人工审核压力缩减到极少数「异常字段」。

**纪律（命名合规检查须覆盖）**：

1. 标准比对：变量名须对照 CDASH 标准域 + 团队私有全局库，自动推荐合规名并保留已有规范命名。
2. 偏离预警：自动标记偏离标准、或语义上会拖累后续 SDTM 映射的变量（如与标准域语义冲突、缩写不一致）。
3. 异常聚焦：人工审核界面只高亮「异常字段」，正常字段默认可信；漏标偏离变量视为检查缺陷。
4. 与 §5.1 协同：命名健康度检测发现的偏离项若涉及非标准变量表达，应进入 SUPP→NSV 影响评估。

## 5.3 Pharmaverse 全流程审计自动化验收参照（2026-11-02 情报新增 · 源资科技）

> 来源：源资科技《PharmaRUG 直击｜Positron + AI 驱动的统计编程新实践》（2026-03-30）。核心：通过 Pharmaverse 实现 SDTM / ADaM 转换、TLF 生成、全流程审计自动化，严格遵循 CDISC 标准。

**验收参照（与现有 Pharmaverse 路线同路印证）**：

1. 转换 + 审计一体：SDTM/ADaM/TLF 生成须内置全流程审计追踪，而非事后补审计。
2. CDISC 合规：输出须可对照 SDTMIG / ADaMIG / Define-XML 校验（主流校验工具 等价检查）。
3. 可复现：审计自动化链路须可重放（承接 §22.7 确定性 + §22.3 可复现）。

## 6. 测试与验证（§17.2 / §17.3）

- 回归基线由 ct-base 统一维护，技能包内不含测试脚本与 fixture。
- 可消费 `ct-synthdata` 生成的合成 SDTM 作回归基线（零真实 PII，符合 ct-base §17.5）。

### 6.1 产出核对视图

`sdtm_validate.py` 的 `_read_raw_file` 已能读 `.xpt/.sas7bdat`（pyreadstat），但**只把值字符串化、丢弃 Label/Format 元数据**，不适合人工核对。产出后的人工核对口径见 `references/validation-scope.md` §6「数据查看口径」；只读查看语义层由 ct-base 共享件提供（不随本技能包发布）。

强制口径：三行表头（Name/Label/Format 同屏）、缺失码分列（`._ < . < .A…< .Z`）、日期先格式化阅读再核精度、WHERE 语法错 fail-closed。**不替代** `sdtm_validate.py` 的规则校验，二者是「查看 vs 校验」分工。

## 7. 上下游与协作

> 全库统一口径见 `ct-base/references/dm_pipeline_contract.md`（v1.0，2026-11-11 定，2026-12-24 补回落盘）。本技能与 `ct-datacheck`、`ct-adam` 构成「两个转换站 + 两道横切 Gate」，非三站串联。

- **上游**：`ct-ecrf`（映射规范，设计期）→ 本技能消费其产物。
- **下游**：`ct-datacheck`（合规核查）→ `ct-adam`（ADaM 推导）→ `ct-analysis` / `ct-tlf` / `ct-csr` / `ct-submission`。
- **同阶段协作**：`ct-datacheck` 在其后跑核查。
- **血缘首段交接**：`scripts/sdtm_lineage_bundle.py` 从 `mapping_spec.json` 产出 `ct-sdtm-lineage-bundle.json`（`CRF:`→`SDTM:` 节点/边 + `lineage_digest`，仅元数据、零受试者值），遵循 `ct-base/references/lineage_contract.md` v1.0，补齐全链路血缘首段（对接 `ct-adam` 血缘图与 `ct-datacheck` lineageDigest）。

## 8. 溯源与合规（ct- 全库硬规则）

- 输出的每条规范性断言须可溯源到 `references/` 章节或官方条款 / 文号（如 SDTMIG v3.4、Define-XML v2.1）。
- 无法溯源的断言须显式标记 `⚠️ 官方核实` 并提示用户对照官方原文核实，不得当作确定结论。
- 涉及「现行版本 / 状态 / 截止日」的时效事项，仍须走官方核实。

## 9. 相关技能（ct- 库，agent 直接串联，无中央编排层）

- **同档相邻**：`ct-datacheck`（核查）、`ct-adam`（ADaM）、`ct-analysis`、`ct-tlf`、`ct-csr`、`ct-submission`。
- **上游**：`ct-ecrf`（A 档，映射规范）、`ct-protocol`（A 默认 / B 检索）。
- **权威映射 / 分级**：`ct-base/BASE.md` §1.5 / §9。

## 10. 升级状态

- **v0.1.1（脚手架）**：`build_r()` 生成含 `# TODO` 占位的 R，真实映射甩给用户。
- **v0.2.0（真实实现）**：默认 Python 确定性映射引擎（DM/AE/LB/VS/EX）+ 受控术语校验（CG 规则编号）+ 回归测试。
- **v0.3.0（反向匹配 + 双语）**：域参考文件覆盖 SDTMIG v3.4 **全部 34 域**（Special Purpose 6 + Events 5 + Findings 13 + Interventions 2 + Trial Design 7 + OI，570 变量全带 labelZh 中文标签；含 v3.4 新增 DD/FT/MS）。数据来源：公开 SDTMIG 资料整理（13 域）+ CDISC SDTMIG v3.4 官方定义补齐（21 域）。新增 `scripts/crf_match.py` 反向 CRF 字段匹配引擎（五级策略：精确/标签/中文模糊/上下文推断/相似度兜底），新增 `--bilingual` 双语标签输出。参考文件：`references/domains/{domain}.json`。
- **v0.4.0（混合式正向映射 34 域全覆盖）**：`map_generic` 通用模板映射引擎——由域参考文件变量定义（name/core/role/codelist）单一数据源驱动，26 个同构域（Findings 11 + Events 3 + CO/SE/SM/DD + Trial Design 7 + OI）正向映射落地；8 个特殊逻辑域保留专用 mapper；域专属派生通过 `GENERIC_HOOKS` 钩子注入（效果等价手写）。CO/SE/SM 域参考文件补齐标识变量，修复 16 个域 keys 字段抓取遗留脏数据。参数化测试 10 项新增（总计 51）。
- **v0.5.0（DY 通用推导 + CT 全量扩展）**：`--DY/--STDY/--ENDY` 与 EPOCH 通用推导（`_derive_timing_generic`，RFSTDTC 当天=Study Day 1）；48 个变量真正做 CT 枚举校验（46 个变量 codelist 由「引用名」升级为「值集」）。
- **v0.6.0（SUPPQUAL + Define-XML v2.1）**：非标准 raw 列自动路由 `SUPP<DOMAIN>`；基于 ODM v1.3.2 生成真正 `define.xml`（ItemGroupDef/ItemDef/CodeList/MethodDef，双语标签）。
- **v0.7.0（XPT 合规加固 + 完整校验规则集）**：XPT 递交依赖 pyreadstat 明确化、手写兜底标注「不可递交」；Define-XML 补 `def:Format`（E8601DA/E8601DT）；新增 `validate_sdtm_gates`（CG.GEN.005~010 + CG.XREF.001~002 跨域引用）；34 域 JSON 补 `origin`/`format` 精标；修复 v0.6.0 遗留的 Define-XML 命名空间错用。测试 71/71。
- **v0.8.0（P1-7 ValueListDef / WhereClause）**：新增 `references/value_level_rules.json`，为 LB/VS/AE/DS/EX 配值级规则；`build_define_xml` 实现 ValueListDef 生成（含 WhereClause 引用父变量 + 内联 CodeList），ItemDef 增 ValueListRef；端到端 25 个 ValueListDef + 23 个 WhereClause。测试 73/73。
- **v0.9.0（多格式 raw 支持 + B 类技能发布安全加固）**：新增 `_read_raw_file()` + `_normalize_rows()` 支持 CSV/TSV/XLSX/XLS/SAS7BDAT/XPT/JSON 七种格式；删除 `/api/domain/<DOM>` 公开端点，前端域详情改为从 `workbench.config.json` 的 `domainSummaries` 摘要读取；测试 73/73 零退化。
- **v1.0.0（架构重组：前端 + 双后端模式）**：工作台拆分为独立前端（`static/index.html` + `static/app.js`，`ApiClient` 抽象层根据 `backend.mode` 切换 local/remote）+ 计算端引擎（暴露 `run_mapping` / `run_crf_match` / `run_config_lint` / `get_domain_info` / `list_domains` 五个标准入口）+ 精简 `server.py`（薄壳模式，仅静态托管 + `/api/health` + `/api/config`，~117 行）；`workbench.config.json` 新增 `backend.url` 字段支持 `mode: "remote"`。

- **后续规划**：IG3.4 变更清单内嵌、CT 链接扩展（NCI EVS CodeList）。
- **v1.1.0（2026-10-08 · 外部开源资产引用）**：新增 §4.2「开放资产引用」表格——① **CDISC Rules Engine (CORE)** 作为 SDTM 合规校验增强；③ **R Consortium Submissions Pilot** 作为 FDA 纯 R 递交参考。
- **v1.2.0（2026-10-08 · CDE 44 号文合规基线）**：新增 §4.3「合规基线」——映射产出可溯源 + run manifest 作稽查轨迹等价物；共享核查清单下沉 `ct-base/references/cde_44_electronic_data_checklist.md`（公众号情报周报落地）。

- **v1.3.0（2026-10-14 · CORE 数据驱动化 + Define-XML 2.1 规范化）**：① CORE 规则引擎数据驱动化——`core_rules_cache.json` 40 条注入 `operator`+`params`（15 算子），`core_check` 315 行 elif 链改 `_CORE_OPERATORS` 分发表，未知算子 raise 失败关闭；基线快照逐字节比对零行为漂移。② 修复 ODM 命名空间错误（`v1.3.2`→官方 `v1.3`，v0.6.0 起遗留 P0）+ Define-XML 2.1 元数据结构规范化（`def:Origin` 子元素 / `odm:Description` 标签 / `def:DisplayFormat` / `ItemRef@Role,MethodOID` / 标准 `def:ValueListDef`+`def:WhereClauseDef`+`RangeCheck` / `def:CommentDef` / schema 元素顺序）。③ 官方 `define2-1-0.xsl`（MIT）收编 `references/` 作 XSL 一致性 harness（断言渲染无 `[未解决:` 且 Origin 被拾取）。④ `i18n.py` 接线 `cdisc_zh_terms.json`（`t_cdisc` API + CLI）。测试 100/100。

- **v2.0.0（2026-10-16 · Agent 知识层 + 验证范围三层）**：新增 `references/domains/{ae,dm,lb,vs}.md` agent 可读语义知识页 + `references/validation-scope.md` 三层验证范围显式化 + units.md U6 单元。
- **v2.1.0（2026-10-17 · 主流校验工具 五轨规则体系 + spec-as-code + 治理刷新）**：① 新增 `p21_check.py`（主流校验工具 SDTM 566 条规则校验，三机构口径 + fitness_score 就绪度评分）与 `define_self_check.py`（Define-XML 自检三通道 96 检查器 + 已知偏差登记表，修复 OID 判重真 bug）；② 新增 `references/rule_registry.json` 五轨规则注册表（858 条，CG/CORE/CUSTOM/P21-SDTM/P21-DEFINE 并列登记 + 跨轨执行登记）；③ `mapping_spec.py` spec-as-code 升级（MS008 _meta 门控 / MS009+MS011 申办方自定义双模口径 / MS010 版本漂移 / 人读+机读双形态）；④ 规则快照治理流程（默认只打印、显式才联网、变更登记）；⑤ validation-scope.md 诚实覆盖率披露 + units.md U7/U8。定位仍为「raw → SDTM 映射工厂」，框架结构不变。
- **v2.2.0（2026-10-17 · SDRG/ADRG 审阅指南草稿生成 U9）**：① 新增 `scripts/reviewers_guide.py`——PhUSE cSDRG v1.3 / ADRG v1.2 章节骨架运行时解析（模板单一事实源）+ 确定性填充 + **[TBC] 硬纪律**（填不了的一律显式标记，经单一出口登记审核清单）+ 四段统计编程审核清单（TBC / 主流校验工具 E/W / 一致性 / 缺失）+ manifest；define.xml 未定型前置拒绝；主流校验工具 输入以本地 U7 报告为主、真实 主流校验工具 导出为可选交叉验证（模糊表头识别，openpyxl 缺失降级）。② 新增 `scripts/rtf_writer.py`（md→RTF，纯 ASCII `\u` 转义 + CJK 字体组 + 真表格）。③ 新增 `references/phuse_sdrg_template.md` / `phuse_adrg_template.md`（含 PROVENANCE）。④ units.md 增 U9；测试 +14 项，既有 123+25 项零退化。审阅指南定位**草稿框架**，不定稿、不替代统计编程审核。

**版本**：v2.9.0 ｜ **License**：MIT ｜ **档位 B（输入涉密）**

---

## AI 生成治理（ct-base §22）

> 本技能受 `ct-base/BASE.md §22`（AI 生成资产治理）约束：生成类能力须满足歧义即停、确定性生成、三层 QC 与可复现、标准版本 pin、ALCOA+ 审计五项义务。

| §22 义务 | 适用项 | 本技能状态 |
|---|---|---|
| §22.1 歧义即停 HITL 闸门 | 生成前 gate、禁 AI 补全口径 | 🟢 已实现——① `reviewers_guide.py` 的 **[TBC] 硬纪律** + define.xml 未定型前置拒绝；② `synthetic_sdtm.py` **生成前 gate**（缺 `--require-approval` 拒绝落盘 + `--validate-config` 契约校验先行）；③ `term_check.py --adjudication-out` **人工裁决清单**（NOTICE/INFO 歧义集中单一出口，decision=PENDING 由人工填，AI 禁止代判） |
| §22.2 确定性生成 + 固定 seed | 合成 SDTM 数据 | 🟢 已实现——`synthetic_sdtm.py`：study_config 契约 → 纯 stdlib `random.Random(seed)` 确定性引擎 → 同配置同 seed **逐字节一致**（`--self-test` 内置重生成 diff + 换 seed 差异校验）；AETERM 不做 MedDRA 编码（synthsdtm stopgap 不照搬，正式编码走主链路 + 人工裁决） |
| §22.3 三层 QC + LINEAGE + 可复现 | T1/T2/T3 + cell 级追溯 + 重生成 diff | 🟢 已实现——形态/合规/跨域由 主流校验工具 五轨（566 条）+ CORE + `define_self_check` 覆盖；cell 级 LINEAGE 由 `audit_trail.json` 承载（source_variable/target_variable/basis/前后值，basis 与 `build_map_provenance` 的 MAP.* 规则 ID 同构）；可复现性由 `sdtm_validate.py --repro-check` 承载（重跑构建→逐文件逐 cell diff，时间戳副产物排除，检出差异 exit 1） |
| §22.4 标准工件版本 pin + CT 离线快照 | SDTMIG / sdtmct 版本 pin | 🟢 已落地——`ct_codelists.json` extensibility 块 + `core_rules_cache.json` publisher_id/scope + §4.5 标准资料索引约定（schema `ct-base/assets/standard_material_index.schema.json`）+ CT 版本字段标注（sdtmig_version/cdisc_ct_version/define_xml_version 写入 manifest）+ 偏离自动标记（ct_deviation）；复用 `artifact_version_pin.schema.json` |
| §22.5 ALCOA+ 审计 | basis + processDefinitionVersion | 🟢 已实现（v2.4.0 补齐）——`audit_trail.json` 每条记录含 `basis`（MAP.SPEC/ALIAS/ENGINE/VALUE-LEVEL/DERIVE/NONE）+ `spec_version` + `engine_version` + `process_definition_version`（`ct-sdtm@版本\|rules@rule_registry\|标准版本` 组合指纹，v1.3.0）；`audit_trail.py --validate` 做 §22.5 字段完备自检 |
| §22.6 Control Mode | CM0–CM4 每步配置 | 🟡 规划——确定性生成/校验步骤默认 CM0，人工确认步骤 CM3（synthetic gate / 裁决清单即 CM3 落点） |
| §22.10 独立 QC 操作隔离 + 规格出发 | QC 侧禁访问生产程序/日志；禁照生产代码倒推 | 🟡 规范已对齐——`ai_suggestion_adjudicate.py` 裁决清单已要求 basis 独立；🔴 引擎层须补：QC 生成入口与生产入口的实例隔离 + 禁倒推断言（规划：`qc_independent_gen.py`，从 spec 生成独立复核程序） |
| §22.11 结构 + 列级值双层验收 | L1 结构 / L2 列级值 / L3 语义断言 | 🟡 部分——`sdtm_validate.py --repro-check` 已做逐 cell diff（含值层）；🔴 须把「列级值匹配率」正式列为验收报告必填指标（现仅 repro-check 内部使用），禁止以结构完整放行 |
| §22.12 QC Trace Tree 前置 | 生成前四元组审计 | 🔴 规划——QC 程序生成前先输出 Trace Tree（spec 来源/派生逻辑/边界/验证状态），命中歧义即停（§22.1）；与 define.xml 未定型前置拒绝衔接 |
| §22.13 复杂度路由 Decision Router | 按域/规格复杂度分级 | 🔴 规划——域级复杂度分级表（低复杂度域自动化、高复杂度域加强人审；ADSL 类参照物）；路由决策写入 audit_trail |
| §22.14 自动 Code Review SOP 前置 | 生成代码先过 SOP 扫描 | 🔴 规划——QC/生成代码入人工审前先过 SOP 规则扫描（编程规范/数据泄漏/结构完整性），高危一票阻断，规则版本入审计 |
| §22.17 确定性层 vs LLM 层分层验证 | 两层分开验收 | 🟢 部分——确定性引擎层（synthetic/build）与 LLM 建议层（term_check/AI 草稿）已分开；🔴 验收报告须分层声明准确率，不得合并单值 |
| §22.16 证据锚点（RAG/抽取引用） | 问题 / 原文位置 / 依据 | 🟡 部分——`audit_trail.json` 的 basis 已是"依据"形态；🔴 凡 AI 建议/抽取值须扩展为「source 变量 + 原文位置」双锚点（参照 MIRROR 每变量回链原文；`ct-base/references/qc_independence_pharmasug2026.md` §5） |
| §22.18 规格就绪度 Gate | 六项评分 + 退回规格作者 | 🔴 规划——SDTM 规格 / spec sheet 构建前先过六项就绪度评分（派生规则显式 / SDTM 源指明 / 边界有文档 / 变量元数据 / 人群 flag / 访视时间定义），缺项拒绝构建并退回规格作者（§22.18；AI-201 实证：全部失配根因均为规格歧义而非算错） |
| §22.19 读答案即泄漏 | 合成 / QC 禁引答案数据 | 🔴 规划——`synthetic_sdtm.py` 合成参数仅许来自 `study_config` 契约，**禁止从目标真实数据集统计反推**；`--repro-check` / QC 入口禁读答案——引用即 HIGH 一票否决（§22.19；AI-201 CL-005 实证：qc_adsl.py 读 ground truth 反推 SITEGR1 规则被静态规则捕获） |
| §22.23 RAG 方案结构化提取 | 方案 PDF → eCRF 骨架自动生成 | 🟡 规划——RAG 提取准确率 89.0% 优先于独立 LLM；覆盖终点/干预/入排/SoA/不良事件/随机化 6 类最低数据集；30s 字段识别+类型映射+单位换算+值域规则|
| §22.26 CDISC 自动建库 | eCRF 智能建库 | 🟡 规划——30s 字段识别/类型映射/单位换算/值域规则自动生成符合 CDASH/SDTM 标准的 EDC 建库文件；DVP 测试覆盖率 ≥90%|
| §22.20 SOP 规则基线 + 100% 追溯 | 最小规则集 + 全量追溯 | 🔴 规划——移植 AI-201 附录 B 最小规则集（HC-001/002/004 硬编码、CL-002/003 顺序 CRIT、CL-005 泄漏）；配 spec-reference allowlist 压误报；audit_trail 派生↔规格追溯覆盖率须 **100%**（论文默认 30% 阈值不采纳） |
| §22.21 失配三类归因 | 每个失配定根因 | 🔴 规划——验收报告每个残余失配归因三类之一（规格歧义附规格位置 / 引擎缺陷附复现路径 / 数据问题）；「生成前已标记」为最高可追溯标准；规格歧义类回流规格作者形成闭环 |

**P2 说明**：findings 通用 builder 已由 `map_generic` + 40+ 域配置驱动架构实现（`references/domains/*.json`，新域零代码）；VS/LB/AE 等专用 mapper 保留（校验更严），其溯源经同一 `build_map_provenance`/audit_trail 机制，不再合并。

**红线**：绝不让 LLM 直接吐 SDTM 行；合成数据必须确定性引擎 + 固定 seed + 生成前 gate（§22.7）。

<!-- auto-improve:IMP-1216-01-doc -->
### SDTM 映射闭环验证的三条出口与熔断（`scripts/core_violation_triage.py`）

AI 生成 SDTM 映射后，先按候选映射生成探针型合成数据（边界日期、混合大小写术语、可选字段缺口）再跑 CDISC CORE，违规按根因合并回馈（如 LBTESTCD 一处错会级联引出 LBTEST/LBORRESU/LBSTRESC，须合并为一条）；三条出口：全部通过 / 达最大迭代次数 / 仅剩「预期不符合」转 cSDRG 文档；连续 `max_attempts` 轮修正失败的根因熔断转人工。

```bash
python scripts/core_violation_triage.py --self-test
python scripts/core_violation_triage.py --input core_violations.json --max-attempts 3
```

纪律：映射漏变量时合成数据不含该变量、对应规则永不触发；本工具不替代 Define-XML 校验。
<!-- /auto-improve:IMP-1216-01-doc -->

<!-- auto-improve:IMP-1224-01-doc -->
### 临床数据层增量 SDTM 转换与数据库锁状态机（scripts/cdl_incremental_sdtm_gate.py）

核查规范文件版本化、能力组件检索与执行分离、每日增量 SDTM 自动转换与端到端可追溯；医学编码分层匹配（精确→同义词→相似度）后强制人工审阅回退；数据库锁由数据集生成/掩码策略注册/揭盲检查/数据经理放行四步状态机驱动，共享单一审计轨迹并以任务令牌挂接人工审阅。

运行自测：`python scripts/cdl_incremental_sdtm_gate.py --self-test`
<!-- /auto-improve:IMP-1224-01-doc -->

<!-- auto-improve:IMP-1225-01-doc -->
### 端到端血缘图与人工审批门控（scripts/lineage_graph_traceability_gate.py）

要求 SAP 要求→ADaM→SDTM→raw 五层血缘显式成图（TLF/REQ/ADaM/SDTM/RAW），每个节点标注置信度（High/Medium/Low）与审批状态（approved/pending_review）；晋升生产库前阻断未审批节点与低置信度节点，边表禁止孤立节点与环路，复核人缺失即报错。依据 PharmaSUG 2026 DS-196（从摩擦到流转）：血缘图是人工审批门的前置产物，AI 可提议映射但不可代替签字。

运行自测：`python scripts/lineage_graph_traceability_gate.py --self-test`
<!-- /auto-improve:IMP-1225-01-doc -->

## 迁移契约（薄挂钩 · 接 ct-sas2r）

- 本技能接受 **SAS 来源输入**（`.sas7bdat` / `.xpt` / PROC / `%macro` / `PROC FORMAT CNTOUT` 等）时，其「SAS 来源形态 → R 等价输出」的**等价层、验证与隐式规则恢复**统一交由枢纽 **ct-sas2r** 处理，本技能不重复实现 SAS→R 翻译。
- **入口约定**：检测到 SAS 源即按 ct-sas2r `references/conversion_contract.md` 的 Tier 0/1/2 路由；本技能负责「领域正确」的 R 产物（见下），ct-sas2r 负责等价证据与回归核验。
- **等价 / 验证对齐**：数值过 ct-sas2r `scripts/equivalence_check.R`；受控术语以 CDISC CT 为真相源；五大分歧（舍入 / ties / 缺失 / 日期原点 / 收敛·自由度）在 ct-sas2r 统一处理。
- **编排**：由 ct-sas2r U8 分域编排驱动本技能完成单域等价迁移并比对。
- **本域 R 产物形态**：SDTM 映射 + 受控术语挂载 + 主流校验工具 校验；XPT/Define 用 `xportr` 回写合规提交物。

<!-- auto-improve:IMP-1221-01-doc -->
<!-- auto-improve:IMP-1221-01-doc -->
### SDTM 规格阶段合成数据 + CORE 验证闭环（scripts/sdtm_synth_core_gate.py）

规格阶段映射须按「元数据提取→映射生成→含边界情形合成 SDTM→CDISC CORE→违规根因去重→定向修订」六阶段闭环执行；级联失败断路器隔离转人工，Define-XML 未覆盖须显式声明。映射漏变量则对应规则永不触发，不得以合成通过替代真实数据转换验收。

运行自测：`python scripts/sdtm_synth_core_gate.py --self-test`
<!-- /auto-improve:IMP-1221-01-doc -->
<!-- /auto-improve:IMP-1221-01-doc -->

<!-- auto-improve:IMP-1221-03-doc -->
<!-- auto-improve:IMP-1221-03-doc -->
### SDTM 确定性逻辑优先分流（scripts/sdtm_function_marker_router.py）

USUBJID/SEQ/DY 等跨 Domain 标准逻辑使用已验证 Function Marker，仅 study-specific 语义派生交 LLM；生成前建立 Code Plan 与 Domain Dependency Graph，执行后 Log Checker 检查 syntax/missing variable/type mismatch，未解决错误不得进入下游。

运行自测：`python scripts/sdtm_function_marker_router.py --self-test`
<!-- /auto-improve:IMP-1221-03-doc -->
<!-- /auto-improve:IMP-1221-03-doc -->

<!-- auto-improve:IMP-1208-02-doc -->
<!-- auto-improve:IMP-1208-02-doc -->
### pharmaversesdtm标准测试数据核查（scripts/pharmaversesdtm_testdata_gate.py）

cdisc_pilot_origin；domain_coverage；license_apache_2；version_pin；downstream_adam_validation。核查清单缺项或命中硬红线闸门时不得通过。

运行自测：`python scripts/pharmaversesdtm_testdata_gate.py --self-test`
<!-- /auto-improve:IMP-1208-02-doc -->
<!-- /auto-improve:IMP-1208-02-doc -->
