# PhUSE cSDRG 章节骨架（SDRG 模板数据源 · ct-sdtm U9）

> **PROVENANCE（溯源 · ct-base §6.1）**
>
> - **权威出处**：PHUSE（Pharmaceutical Users Software Exchange）Advance Hub 已发布交付物
>   *Clinical Study Data Reviewer's Guide (cSDRG) Package*，**Version 1.3，2018-11-02**
>   （交付物索引：https://advance.hub.phuse.global/wiki/x/BQCzHg ；模板本体位于需登录的附件区，
>   本文件为章节骨架的数据化重建，非官方逐字复制）。
> - **监管定位**：cSDRG 与 ADRG 被 FDA *Study Data Technical Conformance Guide* 与 PMDA
>   《电子递交技术指南》引用；FDA 对审阅指南为**推荐**（不强制固定表单）。递交位置：eCTD Module 5.3.5。
> - **交叉校验**：章节标题与社区工具「SDRG/ADRG 草稿生成工作台」（2026-10，源码级提取）逐条对照一致；
>   其 3.2 子节命名（Dataset Inventory / Key Variable Origins & Derivations）与本骨架相同。
> - ⚠️ **未官方逐字核实**：模板正文逐字措辞以 PHUSE 官方包为准。本文件仅固化**章节骨架 + 填充契约**；
>   生成文档的任何实质断言按 ct-base §17 一律 `[TBC]` 显式标记，不得当作已核实结论。
>
> **运行时数据源**：本文件 `##`/`###`/`####` 标题树 = `scripts/reviewers_guide.py` 的章节骨架
> （运行时解析、单一事实源；带子节的标题为容器节，自身不产内容）。
>
> **指令注释（HTML 注释，Markdown 渲染不可见）**：
> - `<!-- fill: NAME -->`：指定填充器（引擎内 `FILLERS` 注册）；缺省且无子节 → 该节输出默认 `[TBC]`；
> - `<!-- title_zh: ... -->`：中文标题（`--lang zh` 时替换英文标题）；
> - `<!-- src: ... -->`：填充来源溯源说明（仅维护文档用，不进生成文档）。
>
> ⚠️ 修改标题文本会改变输出文档结构，须同步 `tests/test_reviewers_guide.py` 的章节断言。

---

## 1. Introduction
<!-- title_zh: 1. 引言 -->

### 1.1 Purpose
<!-- fill: purpose -->
<!-- title_zh: 1.1 目的 -->
<!-- src: 静态样板句 + 研究标识表（--studyid/--sponsor/--protocol-title 优先，Protocol 文本提取兜底） -->

PhUSE 要求：说明本指南用途（帮助审阅者理解 SDTM 数据组织与合规性）与研究标识。
引擎填充：目的样板句 + 研究标识表（STUDYID / 方案编号 / 方案名称 / 申办方 / 化合物）；逐项缺失即 `[TBC]`。

### 1.2 Acronyms
<!-- fill: acronyms -->
<!-- title_zh: 1.2 缩略语 -->
<!-- src: 静态 CDISC/监管通用缩略语表（确定性知识，不涉研究数据） -->

PhUSE 要求：列出指南用到的缩略语。
引擎填充：静态通用缩略语表（CDISC/SDTM/SDTMIG/CT/Define-XML/主流校验工具/SUPP--/RELREC/CRF/eCRF/TFL/CSR/NMPA 等）。

### 1.3 Study Data Standards and Dictionary Inventory
<!-- fill: standards -->
<!-- title_zh: 1.3 研究数据标准与字典清单 -->
<!-- src: define.xml MetaDataVersion/Standards（SDTMIG 版本、CT 字典版本、DefineVersion）+ ODM 属性 -->

PhUSE 要求：声明数据标准版本（SDTMIG/Define-XML）与受控术语字典版本。
引擎填充：自 define.xml `Standards`（Name/Version/Type）+ `DefineVersion` + MetaDataVersion OID 直读，可 100% 填充。

## 2. Protocol Description
<!-- title_zh: 2. 方案描述 -->

### 2.1 Protocol Number and Title
<!-- fill: protocol_id -->
<!-- title_zh: 2.1 方案编号与名称 -->
<!-- src: --protocol-number/--protocol-title 显式参数优先；Protocol 文本关键词提取兜底；缺失 → [TBC] -->

PhUSE 要求：方案编号与完整名称。
引擎填充：显式 CLI 参数 > Protocol 关键词提取 > `[TBC]`。

### 2.2 Protocol Design
<!-- fill: protocol_design -->
<!-- title_zh: 2.2 方案设计 -->
<!-- src: Protocol 关键词提取（期别/设计/人群）；缺失 → [TBC] -->

PhUSE 要求：研究设计（期别、对照、盲法、人群）概述。
引擎填充：Protocol 文本关键词提取（phase/design/population 句式）；未提取到 → `[TBC]`。

### 2.3 Trial Design Datasets
<!-- fill: trial_design -->
<!-- title_zh: 2.3 试验设计数据集 -->
<!-- src: define.xml Trial Design 类域清单（TA/TE/TI/TS/TV/TM/TX）+ --datasets 目录 TV 访视摘要（可选） -->

PhUSE 要求：说明试验设计类数据集（TA/TE/TI/TS/TV 等）及其内容。
引擎填充：define.xml 中 Trial Design 类 ItemGroupDef 清单（域 + 标签 + 结构）；`--datasets` 提供时附 TV 访视摘要；否则 `[TBC]`。

## 3. Subject Data Description
<!-- title_zh: 3. 主题数据描述 -->

### 3.1 Overview
<!-- fill: subject_overview -->
<!-- title_zh: 3.1 概述 -->
<!-- src: define.xml ItemGroupDef 分类统计（按 Class/Structure）+ --datasets 行数（可选）+ DM 受试者数（可选） -->

PhUSE 要求：提交数据的总体概述（域数量、主题级/事件级构成、受试者数）。
引擎填充：define.xml 域清单按 Class/Structure 统计；`--datasets` 提供时附记录数与 DM 受试者数，否则该项 `[TBC]`。

### 3.2 Subject Data Description
<!-- title_zh: 3.2 主题数据描述 -->

#### Dataset Inventory
<!-- fill: dataset_inventory -->
<!-- title_zh: 数据集清单 -->
<!-- src: define.xml ItemGroupDef × ItemRef × ItemDef（域/标签/类/结构/变量数/记录数） -->

PhUSE 要求：逐域清单（域、标签、类、结构、变量数、记录数）。
引擎填充：define.xml 全量 ItemGroupDef 表；记录数仅 `--datasets` 提供时可得，否则列示「—」。

#### Key Variable Origins and Derivations (excerpt)
<!-- fill: key_variables -->
<!-- title_zh: 关键变量来源与推导（节选） -->
<!-- src: ItemDef@Origin（Type/Source）+ MethodDef（MethodOID 派生链）；节选上限 25 行，完整列表见 define.xml -->

PhUSE 要求：关键变量（标识变量、序列变量、派生变量）的来源与推导说明。
引擎填充：标识/键变量（KeySequence 排序）+ `def:Origin@Type/Source` + MethodDef 派生链；节选 25 行，其余指向 define.xml。

## 4. Data Conformance Summary
<!-- title_zh: 4. 数据合规性汇总 -->

### 4.1 Conformance Inputs
<!-- fill: conformance_inputs -->
<!-- title_zh: 4.1 合规性输入 -->
<!-- src: --主流校验工具-report（本地 U7 p21_check 输出）优先；--主流校验工具-xlsx（真实 主流校验工具 导出）交叉验证；规则快照 SHA256 -->

PhUSE 要求：声明验证工具、规则集版本、验证日期与结论。
引擎填充：输入清单表（本地 主流校验工具 口径报告 / 外部 主流校验工具 报告 / define.xml / 标准版本 / 校验日期）；无任何 主流校验工具 输入 → `[TBC]`。

### 4.2 Issues Summary
<!-- fill: conformance_issues -->
<!-- title_zh: 4.2 问题汇总 -->
<!-- src: 主流校验工具 findings 按四档严重级（Reject/Error/Warning/Notice）汇总 + 未执行规则披露 -->

PhUSE 要求：验证发现的问题汇总及处理说明。
引擎填充：严重级计数表 + 主要发现表（code/severity/dataset/variable/detail，上限 20 条）+ 未执行规则披露；
无输入 → `[TBC]`。

## 5. Supplemental Qualifiers and Relationship Records
<!-- title_zh: 5. 补充限定与关联记录 -->

### SUPP-- Datasets
<!-- fill: supp_datasets -->
<!-- title_zh: SUPP-- 补充限定数据集 -->
<!-- src: define.xml 中以 SUPP 开头（或 IsNonStandard=Yes）的 ItemGroupDef -->

PhUSE 要求：说明各 SUPP 域的 QNAM/QVAL 含义及与父域关系。
引擎填充：SUPP 域清单表（域/父域/变量数）；QNAM 语义说明统一 `[TBC]`（逐域撰写不属确定性范围）。

### RELREC Records
<!-- fill: relrec_records -->
<!-- title_zh: RELREC 关联记录 -->
<!-- src: define.xml RELREC ItemGroupDef 存在性 + 变量清单 -->

PhUSE 要求：说明 RELREC 关联记录的用途与维护方式。
引擎填充：RELREC 存在性 + 变量清单；关联语义描述 `[TBC]`；define.xml 无 RELREC 时如实说明并 `[TBC]`。
