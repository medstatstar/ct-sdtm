# PhUSE ADRG 章节骨架（ADRG 模板数据源 · ct-sdtm U9）

> **PROVENANCE（溯源 · ct-base §6.1）**
>
> - **权威出处**：PHUSE Advance Hub 已发布交付物
>   *Analysis Data Reviewer's Guide (ADRG) Package*，**Version 1.2，2019-07-18**
>   （交付物索引：https://advance.hub.phuse.global/wiki/x/BQCzHg ；模板本体位于需登录的附件区，
>   本文件为章节骨架的数据化重建，非官方逐字复制）。
> - **监管定位**：ADRG 与 cSDRG 被 FDA *Study Data Technical Conformance Guide* 与 PMDA
>   《电子递交技术指南》引用；FDA 为**推荐**（不强制固定表单）。递交位置：eCTD Module 5.3.5。
> - **交叉校验**：章节标题与社区工具「SDRG/ADRG 草稿生成工作台」（2026-10，源码级提取）逐条对照一致；
>   该工具将 Analysis Populations 作 2.2 子节（###），本骨架按官方模板层级设为 **2.3**，
>   属版本差异，已在 `references/units.md` U9 备注。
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
<!-- fill: purpose_adam -->
<!-- title_zh: 1.1 目的 -->
<!-- src: 静态样板句 + 研究标识表（--studyid/--sponsor/--protocol-title 优先，Protocol 提取兜底） -->

PhUSE 要求：说明本指南用途（帮助审阅者理解 ADaM 分析数据组织与合规性）与研究标识。
引擎填充：目的样板句 + 研究标识表；逐项缺失即 `[TBC]`。

### 1.2 Acronyms
<!-- fill: acronyms -->
<!-- title_zh: 1.2 缩略语 -->
<!-- src: 静态 CDISC/监管通用缩略语表（含 ADaM/ADaMIG/BDS/OCCDS 等分析标准术语） -->

PhUSE 要求：列出指南用到的缩略语。
引擎填充：静态通用缩略语表。

### 1.3 Study Data Standards and Dictionary Inventory
<!-- fill: standards -->
<!-- title_zh: 1.3 研究数据标准与字典清单 -->
<!-- src: define.xml MetaDataVersion/Standards（ADaMIG 版本、CT 字典版本、DefineVersion）+ ODM 属性 -->

PhUSE 要求：声明数据标准版本（ADaMIG/Define-XML）与受控术语字典版本。
引擎填充：自 define.xml `Standards` + `DefineVersion` + MetaDataVersion OID 直读，可 100% 填充。

### 1.4 Source Data Used for Analysis Dataset Creation
<!-- fill: adam_source -->
<!-- title_zh: 1.4 分析数据集创建的源数据 -->
<!-- src: --define 上游 SDTM define.xml 路径（--sdtm-define）+ --datasets 目录（可选）+ 上游数据集计数 -->

PhUSE 要求：说明分析数据集的源数据（SDTM 数据集）与追溯路径。
引擎填充：上游 SDTM define.xml 路径 + 上游域清单摘要；`--datasets` 提供时附记录数；缺失 `[TBC]`。

## 2. Protocol Description
<!-- title_zh: 2. 方案描述 -->

### 2.1 Protocol Number and Title
<!-- fill: protocol_id -->
<!-- title_zh: 2.1 方案编号与名称 -->
<!-- src: --protocol-number/--protocol-title 显式参数优先；Protocol 关键词提取兜底；缺失 → [TBC] -->

PhUSE 要求：方案编号与完整名称。
引擎填充：显式 CLI 参数 > Protocol 关键词提取 > `[TBC]`。

### 2.2 Protocol Design in Relation to ADaM Concepts
<!-- fill: protocol_design_adam -->
<!-- title_zh: 2.2 与 ADaM 概念相关的方案设计 -->
<!-- src: Protocol 关键词提取（期别/设计/人群）+ ADaM 结构提示（BDS/OCCDS 域计数，可选） -->

PhUSE 要求：方案设计与 ADaM 概念（参数、分析变量、结构）的对应关系。
引擎填充：Protocol 设计关键词 + define.xml ADaM 结构统计（BDS/OCCDS 域数）；设计语义映射 `[TBC]`。

### 2.3 Analysis Populations
<!-- fill: analysis_populations -->
<!-- title_zh: 2.3 分析人群 -->
<!-- src: --sap 文本关键词提取（ITT/PP/mITT/FAS/PPS/SS 等人群定义句）；缺失 → [TBC] -->

PhUSE 要求：分析人群定义（ITT/PP/安全性等）及其在 ADaM 中的落实。
引擎填充：SAP 关键词提取（人群缩写 + 定义句）；未提取到 → `[TBC]`。

## 3. Analysis Considerations Related to Multiple Analysis Datasets
<!-- title_zh: 3. 多分析数据集相关的分析考量 -->
PhUSE 要求：跨数据集分析约定（基线定义、访视窗口、访视映射、参数间一致性）。
引擎策略：无确定性填充器 → 默认 `[TBC]`（该节必须由统计编程依据 SAP 撰写）。

## 4. Analysis Data Creation and Processing Issues
<!-- fill: adam_creation -->
<!-- title_zh: 4. 分析数据创建与处理问题 -->
<!-- src: define.xml MethodDef 派生规则清单（OID/名称/类型/描述节选）+ 已知问题 [TBC] -->

PhUSE 要求：分析数据集的创建过程、派生逻辑与已知处理问题。
引擎填充：MethodDef 派生规则清单（节选 20 条）；创建过程叙述与已知问题 `[TBC]`。

## 5. Analysis Dataset Descriptions
<!-- fill: adam_datasets -->
<!-- title_zh: 5. 分析数据集描述 -->
<!-- src: define.xml ADaM ItemGroupDef（域/标签/类/结构/变量数）+ --datasets 记录数（可选） -->

PhUSE 要求：逐分析数据集描述（结构、关键变量、记录数）。
引擎填充：ADaM 域清单表；记录数仅 `--datasets` 提供时可得，否则「—」；逐域语义描述 `[TBC]`。

## 6. Data Conformance Summary
<!-- title_zh: 6. 数据合规性汇总 -->

### 6.1 Conformance Inputs
<!-- fill: conformance_inputs -->
<!-- title_zh: 6.1 合规性输入 -->
<!-- src: --主流校验工具-report（本地 U7 p21_check 输出）优先；--主流校验工具-xlsx（真实 主流校验工具 导出）交叉验证；规则快照 SHA256 -->

PhUSE 要求：声明验证工具、规则集版本、验证日期与结论。
引擎填充：输入清单表；无任何 主流校验工具 输入 → `[TBC]`。

### 6.2 Issues Summary
<!-- fill: conformance_issues -->
<!-- title_zh: 6.2 问题汇总 -->
<!-- src: 主流校验工具 findings 按四档严重级（Reject/Error/Warning/Notice）汇总 + 未执行规则披露 -->

PhUSE 要求：验证发现的问题汇总及处理说明。
引擎填充：严重级计数表 + 主要发现表（上限 20 条）+ 未执行规则披露；无输入 → `[TBC]`。

## 7. Submission of Programs
<!-- title_zh: 7. 程序递交 -->
PhUSE 要求：说明是否递交分析程序（SAS/R）及程序组织方式。
引擎策略：无确定性填充器 → 默认 `[TBC]`（申办方递交策略须人工确认）。
