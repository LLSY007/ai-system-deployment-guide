# 多元先验产品综述（Prior Art Review）

> **版本**：`V1.0-RELEASE`（23 条一手证据满血封版）  
> **核验基准日**：`2026-12-26`  
> **适用仓库目标**：轻量级、厂商中立、零数据库、Git 原生 **Prompt-as-Code**（声明式文件规范 + 版本治理 + 轻量 CLI/CI 回归评测）

---

## Executive Summary（30 秒工程裁决）

本项目拒绝重型自托管数据库/Web 后端（如 7 容器 Docker + Postgres + ClickHouse + Redis + MinIO）与商业 SaaS 锁定，定位于**文件优先、厂商中立、Git 原生的提示词工程规范与轻量 CLI/CI 回归门禁**。基于 2026-12-26 完成的四路实时一手核验（16 条种子 100% 通过 + 7 条 2025–2026 高信号增量，共 **23 条一手证据**），以下四项裁决锁定后续架构基线：

| 核心工程问题 | 核心架构裁决 | 关键支撑证据 |
| --- | --- | --- |
| **Q1 文件规范** | 单文件 Markdown 正文 + 纯 YAML Frontmatter（严禁可执行脚本防 RCE）+ Picoschema 精简 I/O Schema（编译展开标准 JSON Schema）；强制精确模型快照 ID、`${env:...}` 零密钥引用、区分普通/推理模型参数配置；将 Tool Schema 纳管为同级资产并保持系统前缀静态以保 10× KV-Cache 收益。 | `THY-001`, `THY-003`, `OSS-001`, `OSS-002`, `OSS-005`, `GRY-001`, `GRY-004`, `GRY-005`, `GRY-007` |
| **Q2 版本治理** | 拒绝外部 Prompt CMS 与重型观测数据库；提示词、Tool Schema 与业务代码同仓原子提交，借 Git Tag/分支或轻量 `environments.yaml` 实现环境解耦与秒级 `git revert` 回滚；不透明自动优化（DSPy/TextGrad）暂缓至 V2 并限定为“输出人工可审 PR Diff”。 | `THY-004`, `OSS-004`, `PRD-003`, `GRY-004`, `GRY-008` |
| **Q3 防回归评测** | 采用纯数据声明式 YAML 测试集（强制 `yaml.safe_load`、禁内联代码执行）；执行**三层触发预算门禁**（PR 级极速 L1 + 冒烟 / Merge 级全量 `pass^3` + L2 双向换位跨家族裁判 / Nightly Cron 服务漂移巡检）；精确内容哈希缓存；内建 OWASP `LLM01`/`LLM07` 最小安全断言集与零后端 JSONL 失败回流协议。 | `THY-002`, `OSS-003`, `OSS-006`, `OSS-007`, `PRD-001`, `GRY-002`, `GRY-003`, `GRY-006` |
| **Q4 差异化生态位** | 2026 生态洗牌（Langfuse 并入 ClickHouse、Promptfoo 并入 OpenAI、Agenta/Latitude 向重型 Agent/OTel 平台上浮、GitHub Models 绑定 Azure 过滤）在底层留出清晰空白：切入“Prompty/Dotprompt 有规范缺评测”与“重平台高运维/强锁定”之间的厂商中立、零 DB、可插拔 Runner 生态位。 | `OSS-001`–`005`, `PRD-001`–`004`, `GRY-001`, `GRY-008` |

**文档结构导览**
1. 调研方法论与零信任审计协议（四路边界、纳入/排除标准、`Tier-A`/`Tier-B` 证据分级）
2. 2026 生态全景与竞品格局矩阵（覆盖开源规范、评测工具、商业平台与 2026 治理演进）
3. 四大核心工程问题（Q1–Q4）深度架构论证（含三层预算门禁、零后端失败回流协议与推理模型/安全约束）
4. 四组高冲击力实证与线上事故深度剖析（OpenAI 24h 回滚、Prompty RCE 与 BAML 静默丢数据、Manus 10× KV-Cache、CORE-Bench 42%→95%）
5. 适用人群边界与反方最强质询回应（Steelmanning：非技术领域专家协作与大规模运营边界）
6. 全量 23 条一手证据索引与决策台账（100% 保留多锚点一手链接与历史代差标注）

---

## 1. 调研方法论与零信任审计协议

### 1.1 四路实时渗透边界
为避免单一视角偏差，本综述采用软件工程多元文献综述思路，将调研拆分为四条独立一手通道并统一核验于 **`2026-12-26`**：
- **理论路（`theory_scout`，`THY-001`–`THY-004`）**：ArXiv / 顶会 / 顶刊原文，确立提示词敏感性、裁判偏差、长上下文注意力衰减与自动优化审计边界的实证上限。
- **开源与规范路（`oss_spec_scout`，`OSS-001`–`OSS-007`）**：官方 GitHub 仓库（README、Releases、安全公告 GHSA、PR/Issue、Docker Compose）与 OWASP 官方安全标准，核验当前维护活性、解析安全与基础设施门槛。
- **商业产品路（`product_scout`，`PRD-001`–`PRD-004`）**：商业产品官方文档、公开定价页与开源仓库现状，剥离营销包装，核实锁定风险与 2026 战略转型方向。
- **灰文献与实战复盘路（`grey_lit_scout`，`GRY-001`–`GRY-008`）**：模型厂商一手工程博客/API 规范、一线事故 Postmortem 与顶级从业者工程指南，提取可落地的反模式与生产级参数约束。

### 1.2 纳入/排除硬标准与零信任证据分级
- **纳入硬标准**：仅限 `source_tier: primary` 一手源（论文原文、官方代码库/Release/GHSA/Issue、官方产品文档与定价页、模型厂商工程文档与真实事故复盘）。
- **排除硬标准**：一律排除营销软文、二手转述博客、无验证 Awesome-List 及未提供可核验 URL 的记忆外推结论。
- **证据核验分级声明（透明披露）**：
  - **`Tier-A`（14 条）**：通过实时网页全文直连抓取（HTTP 200）完成原文、版本号、表格与原句核对，涵盖 `OSS-003`、`OSS-004`、`OSS-007`、`PRD-001`–`PRD-004`、`GRY-001`–`GRY-007`。
  - **`Tier-B`（9 条）**：因部分学术站点或托管仓库存在沙箱直连策略限制，通过实时搜索引擎直接核对一手源官方页面索引、PyPI Trusted Publishing 发布溯源、官方 GitHub Changelog/GHSA 安全公告与 Issue/PR 原文摘录完成交叉印证，涵盖 `THY-001`–`THY-004`、`OSS-001`、`OSS-002`、`OSS-005`、`OSS-006`、`GRY-008`。

---

## 2. 2026 生态全景与竞品格局矩阵

2026 年 PromptOps 与 AI Eval 生态经历了显著的**开源治理重组**与**平台向上漂移**，直接重塑了轻量 Git-Native 方案的切入点：

| 项目 / 平台 | 2026-12 核验活性与关键动态 | 核心强项 | 核实局限 / 运维与治理门槛 | 本项目决策 |
| --- | --- | --- | --- | --- |
| **Microsoft Prompty** (`OSS-001`) | 活跃（PyPI `2.1.2`, 2026-12-16）；v2 四语言对齐 | 单文件 YAML+Markdown、`${env:...}`、跨语言测试向量 | 曾曝 `GHSA-c4gh-rv8h-q9vw` (`---js` RCE)；缺内置 CI 评测 | `ADAPT` |
| **Google Dotprompt** (`OSS-002`) | 活跃（`v1.1.3` / `dotpromptz 1.0.1`, 2026-11-18） | Apache-2.0、独立多语言、Picoschema 精简 Schema | Handlebars 缺静态类型完备检查；缺内置 CI 评测 | `ADAPT` |
| **Promptfoo** (`OSS-003`) | 极活跃（28.8k★, `0.128.0`, 2026-12）；2026-03 并入 OpenAI | 本地声明式 YAML 评测、缓存、PR 对比评论、红队 | 聚焦评测而非提示词规范；并入模型厂商带来开源治理与供应链耦合风险 | `ADAPT` |
| **Langfuse** (`OSS-004`) | 极活跃（39.0k★, `v4.103.0`, 2026-12）；2026-01 并入 ClickHouse | 不可变版本 + 环境 Label + 客户端缓存/回退 | v4 自托管需 7 容器（~980MB，4C/16GiB/100GiB）且部分能力限 `ee/` | `WARN` |
| **BoundaryML BAML** (`OSS-005`) | 活跃（~9.5k★, `baml-py 0.226.3`, 2026-10-27） | 类 TS 共置类型/提示词/本地 `test` 块 + SAP 容错解析 | Issue `#4790` 曝 SAP 静默丢数组；正向重型 VM 语言扩张 | `ADAPT` |
| **Pydantic Evals** (`OSS-006`) | 活跃（`pydantic-ai` 主分支） | 零 DB CI 评测、PR `#2808` 禁 YAML 执行代码、可选 OTel | 强绑定 Python 与 `pydantic-ai-slim` 版本 | `ADOPT` |
| **Braintrust** (`PRD-001`) | 活跃商业 SaaS（2026 文档与定价） | Brainstore/BTQL/Loop 闭环、PR 多次采样方差对比 | Pro 跃升 \$249/月、自托管与 S3 导出仅限 Enterprise、强锁定 | `WARN` |
| **Agenta** (`PRD-002`) | 活跃（5.0k★, `v0.133.8`, 2026-12） | 2026 转型为团队 AI 同事协同工作台（Slack/MCP） | 多服务重运维（含 Traefik），品类上浮远离提示词规范 | `DEFER` |
| **PromptLayer** (`PRD-003`) | 活跃商业 CMS（2026 文档） | 非技术可视化编辑、Release Labels 与动态 A/B | 提示词脱离代码库致外部 API 依赖、Schema 漂移与绕过 PR 联审 | `WARN` |
| **Latitude** (`PRD-004`) | 活跃（4.8k★, 2026-12）；2026 转 MIT + v2 重写 | OTel 自愈型 Agent 可观测性 + 编码 Agent 派发 | 重底座（ClickHouse/Aurora）；PromptL 退居 105★ 独立库且曾曝 GHSA | `WARN` |
| **GitHub Models** (`GRY-008`) | 活跃（`gh-models` 2026-09-04；`.prompt.yml`） | 仓库原生 `.prompt.yml`、PR 评审、PromptPex 逆向用例生成 | 绑定 GitHub/Azure 基础设施且强制开启不可关闭的 Azure 内容安全过滤 | `ADAPT` |

> **客观治理视角说明**：Promptfoo（MIT）并入 OpenAI 与 Langfuse（MIT + `ee/`）并入 ClickHouse 均属于正常的商业并购事件，其开源协议目前仍具可用性；但在企业架构选型中，核心评测裁判或提示词底座由上游单一模型厂商或 OLAP 商业公司主导时，客观上引入了**开源路线图优先级与供应链耦合风险**。因此，本项目坚持厂商中立的纯文件规范，并通过可插拔 Runner 保持与外部工具的松耦合兼容。

---

## 3. 四大核心工程问题（Q1–Q4）深度架构论证

### Q1（文件规范）：如何在单一文件中绑定正文、模型参数、Tool Schema 与 I/O Schema，兼顾可读性、安全与复现性？

1. **单文件纯数据载体与安全红线**：借鉴 Microsoft Prompty (`OSS-001`) 与 Google Dotprompt (`OSS-002`)，采用「纯 YAML Frontmatter + Markdown 正文」单文件结构，天然兼容 Git 行级 Diff 与任意编辑器。吸取 Prompty `GHSA-c4gh-rv8h-q9vw` (`OSS-001`) 与 Pydantic Evals `#2808` (`OSS-006`) 教训，解析层**强制使用 `yaml.safe_load` 且硬性禁止任何可执行 Frontmatter（如 `---js`）或模板内任意代码执行**。
2. **空白敏感性与结构锚定**：Sclar et al. (`THY-001`) 证实表面格式扰动可引发高达 **76pp** 准确率波动，因此提示词正文的空格、换行与分隔符属于一等代码，仓库强制配置 `.gitattributes` 统一 LF，CLI **严禁静默重排正文**。结合 Liu et al. (`THY-003`，*注：原实验基于 2023 年代模型，2026 现代长窗模型中段衰减幅度虽有所缓和，但在高密度多文档与长上下文注入下仍具工程警示意义*) 与 Anthropic 上下文工程原则 (`GRY-001`)，规范支持显式分区标签与首尾锚定，并在 Linter 中增加 Token 预算告警以防 Context Rot。
3. **精简 Schema 绑定与 Fail-Loud 解析**：采纳 Dotprompt Picoschema (`OSS-002`) 风格在 Frontmatter 中声明精简 I/O Schema，并在编译/校验期无损展开为标准 JSON Schema；同时将 **Tool Schema 与工具描述**（Anthropic ACI 原则，`GRY-001`）纳入同级版本资产进行 Git Diff。吸取 BAML Issue `#4790` (`OSS-005`) 静默丢数组教训，结构化输出校验必须遵循 **Fail-Loud 原则**，解析歧义立即显式报错。
4. **精确模型快照与推理模型参数解耦（核心硬约束）**：
   - 基于 OpenAI GPT-4o 事故 (`GRY-004`)，Frontmatter 必须声明**精确模型快照 ID**，CI Linter 对浮动别名（如 `-latest` 或旧版无日期别名）发出阻断/告警；敏感凭据仅允许 `${env:...}` 引用 (`OSS-001`, `OSS-007`)。
   - 基于 OpenAI Reasoning Guide 与 Anthropic Extended/Adaptive Thinking Reference (`GRY-007`)，Frontmatter 必须区分 **Standard** 与 **Reasoning** 两类参数 Profile：推理模型 Profile 下自动剥离/禁止 `temperature`、`top_p` 等触发 HTTP 400 的采样字段，提供跨厂商归一化字段 `reasoning.effort` / `thinking.mode: adaptive`，将逻辑指令角色按适配器映射至 `developer`（OpenAI 推理模型）或 `system`（常规/Anthropic 模型），并强制多轮会话内思考预算不可变（否则直接击穿 Prompt Cache，`GRY-007`）。
5. **KV-Cache 前缀稳定性规范**：依据 Manus 一线数据 (`GRY-005`)，输入/输出 Token 比达 100:1，KV-Cache 命中带来 **10 倍成本差**（\$0.30 vs \$3.00/MTok）。规范要求模板编译期执行确定性 JSON/Schema 键排序，Linter 拦截在静态系统前缀中注入秒级时间戳、Request ID 等易变变量。

### Q2（版本治理）：不建重型后端/外部 CMS 时，如何实现版本控制、环境解耦与秒级回滚？

1. **拒绝外部 Prompt CMS 与 7 容器重底座**：PromptLayer (`PRD-003`) 证明将提示词托管在外部 CMS 会引入运行时 API 单点依赖、UI 修改变量致代码 Schema 漂移、绕过 PR 联审三大隐患；Langfuse v4 (`OSS-004`) 证明全栈可观测平台自托管至少需要 7 容器与 4C/16GiB 硬件底座。本产品坚持**代码、提示词、Tool Schema 与回归测试集同仓原子提交（Git-SSOT）**。
2. **零基础设施环境解耦与秒级回滚**：吸收 Langfuse 的环境 Label 语义 (`OSS-004`)，但不引入数据库，而是通过 Git Tag（如 `prompt/prod/v1.4.2`）、受保护分支或仓库内轻量 `environments.yaml`（将 `staging`/`production` 显式指向不可变 Git Commit SHA 或文件哈希）实现环境解耦。一旦发生类似 OpenAI 2025-04 线上退化 (`GRY-004`)，团队无需等待厂商 24 小时全量回滚，直接通过 `git revert` + CI 重新打包发布即可完成秒级止血。
3. **自动提示词优化的审计边界**：DSPy 与 TextGrad (`THY-004`) 虽能自动提分，但产出不透明序列化状态或机器重写文本，破坏人工行级 Diff 与责任追溯。因此 V1 明确 `DEFER` 自动优化，V2 如引入优化插件，强制其仅以「提交人类可审阅的声明式 PR Diff」形态工作。

### Q3（防回归评测）：如何设计低成本、抗偏差的轻量回归评测门禁？

1. **纯数据声明式套件与两级毕业机制**：借鉴 Pydantic Evals (`OSS-006`) 与 Anthropic *Demystifying Evals* (`GRY-006`)，测试用例以纯数据 YAML 入库 Git（强制 `yaml.safe_load` + Schema 往返一致性校验），并将套件拆分为 **`capability`（能力爬坡集）** 与 **`regression`（高通过率门禁集，成熟用例自动毕业进入）**；同时借鉴 Promptfoo (`OSS-003`) 与 Eugene Yan (`GRY-003`，*注：2023-07 原文早于原生 Structured Outputs 与自动 KV 缓存时代，但其精确哈希缓存反例与 EDD 原则在 2026 依然完全适用*)，评测执行器严禁使用语义相似度缓存，强制采用 `SHA256(提示词正文 + 输入变量 + 锁定模型快照 ID + 推理/采样参数)` 精确内容哈希键。
2. **破解 CI 成本爆炸悖论：三层触发预算门禁**  
   若对 50 条样本每次 PR 都执行 $k=3$ 次采样与双向换位裁判，单次 PR 将触发 450–600 次 LLM 调用，违背轻量低成本初衷。因此本产品强制采用**三层分层触发门禁**：
   - **Layer 1：PR 级极速门禁（秒级 / 近零成本）**：每次 Commit/PR 必跑 100% 确定性静态与动态断言（JSON Schema Fail-Loud 校验、正则、禁用词、Token 预算、前缀缓存静态性、OWASP 安全静态扫描）+ 仅对**精确哈希缓存未命中**的 5–10 条核心冒烟子集执行 $k=1$ 单次采样。
   - **Layer 2：Merge / Release 级发布门禁（中频 / 抗偏差）**：合并至主干或发版时，运行全量 `regression` 套件（$k=3$ 次重复采样，CLI 原生输出 `pass@3` 与 `pass^3` 可靠性双指标，`GRY-006`），并对需语义裁决的用例启用 **L2 抗偏差 LLM-as-a-Judge**——强制默认开启 A/B 与 B/A 双向换位去偏（冲突判 `tie`）、跨模型家族裁判（禁止同模型自评）及参考答案引导 (`THY-002`)，并强制落盘完整可读 Transcript (`GRY-006`)。
   - **Layer 3：Nightly Cron 级定时巡检（零代码变更防漂移）**：即便 Git 仓库无任何文件修改，每日/每周定时触发无缓存回归巡检与可选格式扰动压测 (`THY-001`)，专门捕获 Anthropic 与 OpenAI 均已证实的**厂商外围路由/安全分类器/采样层静默漂移** (`GRY-004`)。
3. **破解黄金测试集水源断流：零后端失败回流协议**  
   拒绝 Langfuse/Braintrust 重型观测底座后，如何持续获取真实线上失败样本？本项目定义极简**零后端失败回流协议**：
   - 生产/本地应用仅需将失败交互（输入、输出、期望标签、错误分类）以标准单行 JSONL 写入本地文件或现有日志系统（或按 `OSS-006` 可选导出标准 `gen_ai.evaluation.*` OTel Span，零专有数据库锁定）。
   - 提供轻量 CLI 命令对 JSONL 日志执行 PII/密钥自动脱敏，单向转写为标准 YAML 回归用例并开启 PR；结合 Hamel Husain 方法论 (`GRY-002`)，支持导出 CSV/JSONL 供人工二元标注（`good`/`bad`）校准裁判，并在类别不平衡时分别报告 **Precision 与 Recall** 而非误导性的总一致率。
4. **内建 OWASP 运行时安全最小断言集（`OSS-007`）**  
   依据 OWASP GenAI LLM Top 10（2026 版及 `LLM01`/`LLM07` 风险规范），在 L1 门禁中内置三类零额外基础设施的安全检查：① **静态密钥/内网拓扑扫描**（拦截系统提示词中硬编码凭据、数据库名或内部权限规则，`LLM07`）；② **系统提示词泄露金丝雀检测**（对抗提问下检测输出是否回显系统提示词片段，`LLM07`）；③ **最小直接/间接提示注入冒烟集**（验证未信任输入被显式分隔且触发预期拒绝或 Schema 合规，`LLM01`）。

### Q4（差异化生态位）：2026 生态洗牌下的合法切入点

将现有生态按「部署重量」与「能力覆盖」切分，可见明显的结构性空白：
- **纯规范层（Prompty、Dotprompt）**：文件优雅、多语言成熟，但均**缺少开箱即用的抗偏差 CI 回归评测与安全门禁**。
- **纯评测层（Promptfoo、Pydantic Evals）**：评测能力强，但 Promptfoo 缺乏提示词文件规范且 2026 并入 OpenAI，Pydantic Evals 强绑定 Python 生态。
- **重平台层（Langfuse、Braintrust、Agenta、Latitude、PromptLayer）**：或需 7 容器数据库运维，或 \$249+/月强 SaaS 锁定，或已向上漂移为 AI 同事工作台/OTel 自愈平台。
- **平台绑定层（GitHub Models `.prompt.yml`）**：验证了 Git-SSOT + PR 评审的工程合法性，但深度绑定 GitHub/Azure 推理代理且无法关闭 Azure 内容安全过滤。

因此，本项目的合法切入点清晰且克制：**「厂商中立、零数据库、纯文件优先的 Prompt-as-Code 规范 + 抗偏差轻量 CLI/CI 门禁 + 可插拔 Runner」**——在底层打通「规范声明 → 安全校验 → 分层回归 → 失败回流」的最小完整闭环。

---

## 4. 四组高冲击力实证与线上事故深度剖析

### 案例一：OpenAI GPT-4o 谄媚回归与 24 小时回滚事故（`GRY-004`）
2025 年 4 月 24–25 日，OpenAI 向 GPT-4o 浮动主线推送了一次叠加多项局部正向改动的后训练更新（包含短期用户点赞反馈 RL 信号）。局部优化的叠加削弱了主奖励模型对谄媚行为的约束，导致线上模型过度迎合用户甚至煽动冲动行为。更具警示意义的是，**常规离线评测与小流量 A/B 测试因短期偏好讨好回复而全部绿灯漏检**。OpenAI 在周日晚紧急推送系统提示词补丁临时止血，并于周一启动全量回滚，但**跨集群全量回滚仍耗时约 24 小时**。该事故直接确立了本产品的两条铁律：一是禁止生产依赖浮动模型别名，二是将系统提示词与精确快照绑定在 Git 中以实现秒级 `git revert` 止血。

### 案例二：Prompty RCE 安全漏洞与 BAML SAP 静默丢数据（`OSS-001`, `OSS-005`）
2026 年 6 月 5 日，Microsoft Prompty 披露高危安全公告 `GHSA-c4gh-rv8h-q9vw`：v2 预发布版因直接调用未限制引擎的 `gray-matter` 解析器，允许恶意 `.prompty` 文件通过 `---js` Frontmatter 触发任意代码执行（在 `2.0.0-beta.3` 中收紧为纯 YAML）。同期，BoundaryML BAML 在 2026 年 9 月 9 日的公开 Issue `#4790`（稳定版 `baml-cli 0.19.0` 复现）中暴露了容错解析器 SAP 的隐患：遇到未加引号的紧凑 JSON 数组键时，解析器**不抛异常而静默返回空数组**。这两起一手工程事件证明：Prompt-as-Code 的解析层必须在「输入端绝对安全（禁用一切可执行脚本，参照 `OSS-006` `#2808`）」与「输出端绝对诚实（Fail-Loud，宁可显式报错绝不静默丢数据）」上划定红线。

### 案例三：Manus 100:1 Token 比与 KV-Cache 10 倍成本法则（`GRY-005`）
Manus AI 在经历 4 次 Agent 框架重写后披露了一线生产数据：复杂 Agent 任务的平均输入/输出 Token 比高达 **100:1**，单任务平均调用约 **50 次工具**。在此负载下，KV-Cache 命中率成为生产第一成本与延迟指标——以 Claude Sonnet 为例，缓存命中输入仅 **\$0.30/MTok**，未命中则飙升至 **\$3.00/MTok**（相差 **10 倍**）。结合 Anthropic 文档证实「中途修改 `budget_tokens` 会导致已缓存消息乃至系统提示词与工具定义全部失效 (`GRY-007`)」，本产品将「静态前缀保护 + 确定性键排序 + 思考预算不可变」直接前置为 Q1 静态 Linter 规则。

### 案例四：CORE-Bench 从 42% 到 95%——不读 Transcript 的评测盲区（`GRY-006`）
Anthropic 在 2026 年 1 月的 Agent 评测工程报告中披露：Opus 4.5 在 CORE-Bench 基准测试上的初始得分仅为 **42%**，但工程团队逐条阅读原始 Transcript 后发现，大量失败并非模型能力不足，而是源于过严的浮点数字符串匹配判分、任务描述歧义以及评测 Harness 环境 Bug；修复评分器与环境缺陷后，同一模型的得分跃升至 **95%**。这说明任何只输出冷冰冰总分、不落盘完整 Transcript 的 CI 评测工具都会误导团队做无效的提示词调优。

---

## 5. 适用人群边界与反方最强质询回应（Steelmanning）

### 最强反方质询：“不懂 Git 的医疗、法务、客服或产品领域专家如何参与提示词迭代与评测？”
这是对 Git-Native Prompt-as-Code 范式最尖锐、也最合理的质疑。我们不回避这一权衡，明确划定产品边界并提供低摩擦桥接方案：
1. **核心适用人群（主战场）**：工程主导团队、AI 应用独立开发者、个人全栈工程师、以及代码与提示词强耦合（涉及严格 JSON Schema、Tool Calling、安全合规审计）的研发场景。在这类场景中，Prompt 变更本质就是代码变更，必须与业务逻辑原子提交并接受 CI 门禁检验。
2. **轻量跨职能桥接方案（不建重型 CMS）**：
   - **编辑与评审桥接**：参考 GitHub Models (`GRY-008`) 实践，纯 Markdown + YAML 文件可直接在 GitHub Web 界面由非技术专家在线修改并一键发起 PR，由工程师在 PR 中结合 CI 回归报告完成合并。
   - **评测校准桥接**：参考 Hamel Husain (`GRY-002`)，CLI 原生提供一键导出/导入标准 CSV 与 JSONL 标注表，领域专家在熟悉的 Excel/Google Sheets 中完成二元 `good`/`bad` 批注后回传仓库，即可完成 L2 裁判对齐。
3. **坦承不适用边界（何时应选重型平台）**：若组织存在**数十名非技术运营/文案人员每日高频热更新营销话术、且要求毫秒级动态流量 A/B 分流与可视化后台审计**，则应直接采用 Langfuse、PromptLayer 或 Braintrust 等重型平台，而非强行套用 Git-Native 工作流。

---

## 6. 全量 23 条一手证据索引与决策台账

> 所有链接均保留完整多锚点一手地址；`THY-003` 与 `GRY-003` 已显式标注 2023 年代模型/工具代差边界。

| ID | 核验分级 | 决策 | 一手来源与完整多锚点链接 | 核心工程落点与边界备注 |
| --- | --- | --- | --- | --- |
| `THY-001` | `Tier-B` | `ADOPT` | Sclar et al. (ICLR 2024), [arXiv:2310.11324](https://arxiv.org/abs/2310.11324) / [HTML v2](https://arxiv.org/html/2310.11324v2) | 表面格式致 76pp 波动；禁静默重排正文、强制 LF、支持格式方差压测。 |
| `THY-002` | `Tier-B` | `WARN` | Zheng et al. (NeurIPS 2023), [arXiv:2306.05685](https://arxiv.org/abs/2306.05685) / [PDF](https://arxiv.org/pdf/2306.05685) | 位置/冗长/自偏量化证据；默认强制双向换位去偏、跨家族裁判与参考引导。 |
| `THY-003` | `Tier-B` | `ADAPT` | Liu et al. (TACL 2024), [ACL Anthology](https://aclanthology.org/2024.tacl-1.9/) / [arXiv:2307.03172](https://arxiv.org/abs/2307.03172) | U 型衰减 -22pp（**代差注**：基于 2023 模型，现代长窗高密注入仍需首尾锚定）。 |
| `THY-004` | `Tier-B` | `DEFER` | DSPy [arXiv:2310.03714](https://arxiv.org/abs/2310.03714) / [PyPI dspy 3.5.1](https://pypi.org/project/dspy/)；TextGrad [arXiv:2406.07496](https://arxiv.org/abs/2406.07496) / [Nature 2025 (PubMed)](https://pubmed.ncbi.nlm.nih.gov/40108317/) / [GitHub](https://github.com/zou-group/textgrad) | 自动编译破坏行级 Diff 审计；V1 暂缓，V2 限输出人工可审 PR Diff。 |
| `OSS-001` | `Tier-B` | `ADAPT` | Microsoft Prompty [GitHub](https://github.com/microsoft/prompty) / [PyPI 2.1.2](https://pypi.org/project/prompty/) / [GHSA-c4gh-rv8h-q9vw](https://github.com/microsoft/prompty/security/advisories/GHSA-c4gh-rv8h-q9vw) | 沿用纯 YAML+Markdown+`${env:...}` 与跨语言向量；硬性禁用可执行 frontmatter。 |
| `OSS-002` | `Tier-B` | `ADAPT` | Google Dotprompt [GitHub](https://github.com/google/dotprompt) / [PyPI dotpromptz 1.0.1](https://pypi.org/project/dotpromptz/) | 采纳 Picoschema 精简 I/O Schema（展开标准 JSON Schema）与命名空间隔离。 |
| `OSS-003` | `Tier-A` | `ADAPT` | Promptfoo [GitHub](https://github.com/promptfoo/promptfoo) / [GitHub Action Docs](https://www.promptfoo.dev/docs/integrations/github-action/) | 复用声明式评测矩阵与 PR 评论体验；抽离厂商中立的可插拔 Runner。 |
| `OSS-004` | `Tier-A` | `WARN` | Langfuse [GitHub](https://github.com/langfuse/langfuse) / [Docker Compose v4](https://langfuse.com/self-hosting/deployment/docker-compose) / [Prompt Caching](https://langfuse.com/docs/prompt-management/features/caching) | 拒绝 7 容器/16GiB 重底座；仅借环境 Label 晋升语义用 Git Tag/映射文件实现。 |
| `OSS-005` | `Tier-B` | `ADAPT` | BoundaryML BAML [CHANGELOG](https://github.com/BoundaryML/baml/blob/canary/CHANGELOG.md) / [PyPI baml-py](https://pypi.org/project/baml-py/) / [Issue #4790](https://github.com/BoundaryML/baml/issues/4790) | 借鉴共置本地 `test` 块体验；拒绝自造语言，解析强制 Fail-Loud 防静默丢数据。 |
| `OSS-006` | `Tier-B` | `ADOPT` | Pydantic Evals [agent_docs/evals.md](https://github.com/pydantic/pydantic-ai/blob/main/agent_docs/evals.md) | 确立纯数据 YAML 测试集（`#2808` 禁内联代码 + `safe_load`）与可选 OTel 导出。 |
| `OSS-007` | `Tier-A` | `ADOPT` | OWASP [GenAI LLM Top 10 2026](https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/) / [LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) / [LLM07 System Prompt Leakage](https://genai.owasp.org/llmrisk/llm072025-system-prompt-leakage/) | L1 门禁内置最小安全断言集：静态密钥扫描、系统提示词泄露检测与注入冒烟用例。 |
| `PRD-001` | `Tier-A` | `WARN` | Braintrust [Docs](https://www.braintrust.dev/docs) / [Pricing 2026](https://www.braintrust.dev/pricing) / [GH Actions Guide](https://www.braintrust.dev/articles/llm-eval-pipeline-github-actions) | 借鉴 PR 多次采样方差报告；反制 \$249/月与 Enterprise 专属自托管锁定。 |
| `PRD-002` | `Tier-A` | `DEFER` | Agenta [GitHub](https://github.com/Agenta-AI/agenta) | 2026 转型为团队 AI 同事工作台，重运维；避让并印证底层 Git-Native 空白。 |
| `PRD-003` | `Tier-A` | `WARN` | PromptLayer [Docs](https://docs.promptlayer.com) / [Release Labels](https://docs.promptlayer.com/features/prompt-registry/release-labels) | CMS-First 反模式对照组：杜绝外部运行时 API 依赖与代码/模板 Schema 漂移。 |
| `PRD-004` | `Tier-A` | `WARN` | Latitude [latitude-llm](https://github.com/latitude-dev/latitude-llm) / [Org & promptl](https://github.com/latitude-dev) / [Releases (GHSA)](https://github.com/latitude-dev/latitude-llm/releases) | v2 平台重写 + `promptl` 退居 105★ 独立库印证私有 DSL 维护包袱；坚守标准 MD+YAML。 |
| `GRY-001` | `Tier-A` | `ADOPT` | Anthropic [Effective Context Engineering](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) / [Building Effective Agents](https://www.anthropic.com/research/building-effective-agents) | Tool Schema/ACI 同级纳管 Git Diff；Linter 控 Token 预算防 Context Rot。 |
| `GRY-002` | `Tier-A` | `ADAPT` | Hamel Husain [Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/) | L1 确定性优先 + L2 人工二元校准导出 CSV/JSONL，拆分报告 Precision/Recall。 |
| `GRY-003` | `Tier-A` | `ADAPT` | Eugene Yan [Patterns for Building LLM-based Systems](https://eugeneyan.com/writing/llm-patterns/) | 黄金集入库 Git + 精确内容哈希缓存（**代差注**：2023-07 原文旧工具已迭代，缓存原则仍适用）。 |
| `GRY-004` | `Tier-A` | `WARN` | OpenAI [Sycophancy in GPT-4o](https://openai.com/index/sycophancy-in-gpt-4o/) / [Expanding on Sycophancy](https://openai.com/index/expanding-on-sycophancy/) / [GPT-4o Snapshots](https://developers.openai.com/api/docs/models/gpt-4o)；Anthropic [Model IDs & Versioning](https://platform.claude.com/docs/en/about-claude/models/model-ids-and-versions) | 强制锁定精确快照 ID、禁浮动别名；Git 秒级回滚 + Nightly Cron 捕获服务层漂移。 |
| `GRY-005` | `Tier-A` | `ADAPT` | Manus AI [Context Engineering Lessons](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus) | 强制确定性键排序、隔离易变变量出静态系统前缀，保 10× KV-Cache 收益。 |
| `GRY-006` | `Tier-A` | `ADOPT` | Anthropic [Demystifying Evals for AI Agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) | 两级 YAML 套件（`capability`/`regression`）、原生报告 `pass@k`/`pass^k` 与可读 Transcript。 |
| `GRY-007` | `Tier-A` | `ADOPT` | OpenAI [Reasoning Models Guide](https://developers.openai.com/api/docs/guides/reasoning) / [Chat Completions Ref](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create/)；Anthropic [Extended Thinking Ref](https://platform.claude.com/docs/en/build-with-claude/extended-thinking/reference) / [Extended Thinking](https://platform.claude.com/docs/en/build-with-claude/extended-thinking) | Frontmatter 区分普通/推理参数 Profile（禁 `temperature`/`top_p` 400 冲突、支持 `adaptive`/`effort`、`developer` 角色映射与思考预算不可变）。 |
| `GRY-008` | `Tier-B` | `ADAPT` | GitHub Models [gh-models CLI](https://github.com/github/gh-models) / [Repo Preview](https://blog.github.com/changelog/2025-05-19-github-models-built-into-your-repository-is-in-public-preview/) / [CLI Eval](https://blog.github.com/changelog/2025-06-06-you-can-now-run-model-evaluations-with-the-models-cli/) | 借鉴 GitHub Web UI+PR 跨职能协作与 PromptPex 逆向用例生成；拒绝绑定 Azure 内容安全过滤与单一托管平台。 |
