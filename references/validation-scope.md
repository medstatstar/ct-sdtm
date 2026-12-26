# 验证范围三层显式化（SDTMIG v3.4 合规）

> ct-sdtm 的验证能力按三层分级，每层有不同的结论边界与适用范围。**默认只跑第一层**，用户明确要求时才扩展到第二层或第三层。

## 三层架构

> 规则轨维度（与三层正交）：本技能全部校验规则按五轨登记于
> `references/rule_registry.json`（由 `scripts/build_rule_registry.py` 生成）：
> **CG**（技能自有映射规则）、**CORE/CUSTOM**（CDISC CORE 与用户自定义）、
> **P21-SDTM / P21-DEFINE**（主流校验工具 数据集 / Define-XML 规则）。
> 五轨并列登记、互不替代；同一合规关注点可能被多轨覆盖。

```
┌──────────────────────────────────────────┐
│  第三层：完整 Submission                  │
│  范围：XPT / Define-XML / aCRF / SDRG /  │
│        Production / QC / Source Recon /  │
│        适用规则版本                       │
│  结论：只有这一层才能说「submission 可交付」│
│  协同：ct-submission 技能                 │
├──────────────────────────────────────────┤
│  第二层：Source 追溯                      │
│  范围：raw 记录数 ↔ domain 记录数        │
│        + reject / 筛选逻辑               │
│  结论：解释每条记录的最终去向            │
│  依赖：独立复算 + 项目 raw / spec        │
├──────────────────────────────────────────┤
│  第一层：Dataset 内容（默认）            │
│  范围：已生成 SDTM dataset 结构 / 取值   │
│        / 跨域一致性                      │
│  结论：零异常 ≠ submission 可交付        │
│  工具：CORE 规则集 / validate_sdtm_gates │
└──────────────────────────────────────────┘
```

## 第一层：Dataset 内容验证

### 覆盖范围
- 已生成的 SDTM dataset（任何格式：CSV / XPT / SAS7BDAT）
- 变量名、标签、长度、类型合规
- 受控术语（CT）取值一致性
- 跨域一致性（如 DM 的 USUBJID 在所有域中存在）

### 检查工具
- `sdtm_build.validate_sdtm_gates`：CG.* 自有映射规则（71 条，映射期执行）
- `sdtm_validate.core_check`：CORE 规则子集（50 条，ore_rules_cache.json）+ CUSTOM 自定义规则合并执行
- `sdtm_build.py` 内置的 CT 校验
- 规则清单与可执行性注见见 `references/rule_registry.json`
- **只读查看语义层**：`dataset_viewer.py`（ct-base 共享注入）——核对时须同时给出
  变量名 / Label / Format，缺失码分列计数，精度核对用原始值而非格式化值

### 数据查看口径（2026-12-06 新增 · §21 语义层吸收）

生成结果核对必须走统一语义层，不得各技能自建分叉：

| 项 | 要求 |
|---|---|
| 三行表头 | 变量名 / Label / SAS Format 同屏展示 |
| 缺失码 | `._ < . < .A…< .Z` 分开计数，不合并为一个「缺失数」 |
| 日期显示 | 格式化值用于业务阅读；**精度核对必须切回原始值**（SAS 日期=相对 1960-01-01 天数） |
| 筛选 | WHERE 子集 fail-closed，语法错直接报错不静默 |
| Format | Catalog 仅显示层；统计/导出依据原始值 |

调用：`python dataset_viewer.py preview --input <域>.xpt --where "..." --cols ...`

### 结论边界
- **零异常只证明「已执行的 dataset 内容检查没有发现异常」**
- **不证明** source 完整性或 mapping 正确
- **不证明** submission 可交付

### 适用场景
- 第二条提示词：「只检查这份 AE dataset 的结构、取值和跨域一致性」
- 快速回归检查（dataset 变更后）

## 第二层：Source 追溯验证

### 覆盖范围
- raw 记录数 ↔ SDTM domain 记录数
- reject 数 / 筛选逻辑 / 派生规则
- 每条记录的最终去向追踪

### 检查工具
- 独立复算路径（不依赖 Original 代码路径）
- project raw + spec + 标准证据 → 正向映射 → 与 Original 结果比较

### 结论边界
- 解释每条记录的最终去向（AE domain / reject / 其他 domain）
- 可回溯到具体筛选规则或 reject 原因

### 适用场景
- 第三条提示词：「AE 比 raw 少 12 条，追查记录去向」
- 数据完整性核查

## 第三层：完整 Submission 验证

### 覆盖范围
- XPT / Define-XML / aCRF / SDRG
- Production / QC / Source reconciliation
- 适用规则版本一致性

### 检查工具
- `p21_check.py`：主流校验工具 SDTM 数据集规则（SD*/CT* 566 条，--market 口径 + Data Fitness Score）
- `define_self_check.py`：主流校验工具 Define-XML 规则（OD*/DD* 167 条，三通道：结构 / 共享件 / define↔dataset 接口）
- ct-submission 技能协同
- 跨技能验证链

### 结论边界
- **只有这一层才能说「submission 可交付」**
- 需要 ct-submission / ct-datacheck / ct-adam 多技能协同

### 适用场景
- 第四条提示词：「完整 submission 验证」
- 监管申报前最终核查

## 选择规则

| 场景 | 默认范围 | 扩展条件 |
|---|---|---|
| 日常检查 | 第一层 | — |
| 问题追查（记录缺失） | 第一层 → 第二层 | 用户明确要求 source 追溯 |
| 申报前验证 | 第一层 → 第二层 → 第三层 | 用户明确要求完整 submission |
| 快速回归 | 第一层 | — |

> U6 验证范围选择单元（`references/units.md`）实现本节的分支路由逻辑；
> U7（主流校验工具 机构口径校验）/U8（Define-XML 元数据自检）为第三层的工程化落地单元。

## 输出规范

每层输出末尾附：
- `EXECUTION BLOCKER` 清单（缺失输入）
- `CHECKED`（已执行检查项）
- `UNCHECKED`（本次未覆盖范围）

### 诚实覆盖率披露（主流校验工具 轨强制）

`p21_check` / `define_self_check` 报告必须区分三类规则计数，不得殊罷为“全部通过”：

| 类别 | 含义 | 不构成“通过”结论 |
|---|---|---|
| executed | 引擎本次实际执行的规则 | — |
| skipped_no_data | 有检查器但条件不适用（非 SDTM 提交 / 未提供 --sdtm-dir / 市场不适用） | 是 |
| unexecuted | 需外部资源或域特定语义（XSD schema / MedDRA、WHODrug / NCI ExtCodeID / CRF 页标注 / ADaM 分析元数据等） | 是 |

> 已知生成器偏差（define_xml_kit 与 主流校验工具 v2.1 口径已知差距，如 DD0073 Origin 词汇、DD0055 SUPPQUAL Class）
> 在报告中分组显示且仍计入就绪度评分；修正需上游 ct-base 支持（同步闸门保护）。

## 与 ct-base / 文章的关系

- 本文件与 ct-base/BASE.md §6.4「证据-决策循环」一致
- 文章 S01E04 提出的三层验证范围是本文件的工程化落地
- 公众号文章的四条 AE 提示词分别对应本文件的三层选择
- **S01E06 六步文档驱动方法论**（读工作流 → 懂 raw → 查 Domain 知识 → 组织 Mapping → 生成程序 → 独立 QC）是 `ct-base/docs/15-data-transformation-blueprint.md`（§24）理论来源；六步经本技能以 `references/units.md` + `mapping_spec.py` + `sdtm_build.py` 工程化实现。

## CORE V1.0 口径注记（2026-12-23）

> 来源：Jianhui Yao《聊聊 CDISC CORE》（DMxAI，2026-12-22，https://mp.weixin.qq.com/s/_6MM5EGrfdteEeeI6LQIcg）。仅作时点与口径参考，不改本技能规则数据层。

- **版本时点**：CDISC CORE 于 2026-11-03 发布 V1.0（首个 production release）；官方开源规则集（抓取于 2026-10-23，早于 V1.0）已统一部署于 V2 引擎后端，技能包不再本地分发，由后端规则缓存统一维护与同步。
- **双引擎**：V1.0 为重构后基于 PostgreSQL 的 SQL 引擎（覆盖 SDTMIG 与 FDA Business Rules）；TIG、USDM 规则仍在原 Pandas 引擎，官方计划后续合并。
- **编号体系**：官方 Open Rules 为 6 位编号（如 CORE-000022 ↔ CG0041 / TIG0320，多标准共用同一条）；本地 `references/core_rules_cache.json` 的 `CORE-001..050` 为简写子集编号并锚定 CG 家族，两者不可混写，对外引用以官方 6 位编号为准。每条规则含 `Executability` 字段，非 Fully Executable 者可能多报/漏报，须人工判读。
- **结论边界**：通过 conformance validation ≠ 数据临床/科学合理；sponsor-defined rules 不自动成为 CDISC 官方规则，亦不由 CDISC Library 维护。与本节三层验证范围一致。
