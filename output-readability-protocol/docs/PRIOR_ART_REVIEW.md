# 多元先验项目综述（Multivocal Prior Art Review）：面向人类可读性、可核查性与可终审性的 AI 输出协议

## 1. 核心结论与双阶段演进路线（BLUF）

> **核心命题**：提升人类审查 AI 产出的效率，不是让文字“更流畅”，而是打破流畅度催眠，将“逐字通读”重构为“3 秒扫读骨架 → 聚焦红灯异常 → 句子级溯源 → 留痕终审”。

- ✅ **实证结论**：2024–2026 年工程复盘一致表明，AI 压低了内容生成成本，却将高昂验证成本转嫁给审查者——AI 协作 PR 的问题密度达纯人工的 **1.7 倍** [S41]、审前等待时间延长 **4.6 倍** [S32]，资深开发者在真实仓库中耗时反而增加 **19%** [S37]。
- ✅ **方法范式**：本文采用软件工程多元文献综述（MLR）范式 [S01]，系统整合学术实证 `[T1]`、行业文档规范 `[T2]`、标杆产品 `[T3]` 与工程复盘 `[T4]` 共 **53 条**证据记录（53 条全部核验通过，含 2 条数字书/官方专著 [S02][S03] 与 1 条学术二手转引 [S05]），直接映射至两阶段产品架构。
- ⚠️ **Phase 1 边界**：纯提示词协议（Prompt-as-Spec）可改善文本结构与扫读效率，但正如 Claude Code 官方文档所述，提示指令无法保证 **100%** 确定性执行 [S27]；硬性校验、交互溯源与锁定留痕必须由 Phase 2 承接。

| 演进阶段 | 核心定位 | 负责解决的问题层 | 交付形态 | 确定性边界 |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 1（文本协议层）** | Prompt-as-Spec，零部署验证文本层上限 | 视觉扫读、结论前置、语义状态灯收敛、证据/推论/缺口分栏、骨架先行对话流 | 双档提示词协议（通用核心协议 + 高风险合规扩展包）+ Markdown 模板 | 软约束（依赖模型遵循，无法保证零违规 [S27]） |
| **Phase 2（中间件与前端层）** | 协议解析中间件 + 交互式审核前端 | AST 确定性校验、句子级溯源高亮与原文预览、Diff 差异审阅、人工修改锁定与审计快照 | CommonMark/GFM 兼容扩展 AST 解析器 + 门禁校验器 + 交互式审核工作台 | 硬约束（规则引擎拦截 + 状态机锁定 + 不可变留痕） |

## 2. 问题定义：核查税、审核瓶颈与流畅度催眠

### 2.1 核查税（Verification Tax）：生成变廉价，验证成主成本

生成式 AI 改变了知识工作与软件工程的成本结构：产出端边际成本趋近于零，但审查端必须为“看似正确实则含错”的产物支付隐性核查税。2026 年纵向研究（arXiv 预印本）明确指出，人机协作解题已发生根本转变——验证而非方案生成成为核心瓶颈 [S49]。

- **感知现实倒挂**：METR (2025) 随机对照试验显示，开发者使用 AI 工具完成真实任务耗时反而延长 **19%**，但事前预期提速 **24%**、事后仍主观以为提速 **20%** [S37]。
- **差一点就对**：Stack Overflow 2025 调查指出，**46%** 开发者主动不信任 AI 准确性（高于信任者的 **33%**，高度信任仅 **3%**）；**66%** 将“AI 方案几乎正确但差一点”列为最大困扰，**45%** 指出调试 AI 代码更耗时 [S38]。
- **质量债务堆积**：Uplevel (2024) 追踪近 **800** 名开发者发现 Copilot 未改善效率指标，却使 Bug 引入率上升 **41%** [S39]；GitClear (2025) 分析 2020–2024 年 **2.11 亿**行变更发现，2021–2024 年重构相关行占比从 **25%** 跌至不足 **10%**，复制粘贴行从 **8.3%** 升至 **12.3%** [S31]。Anthropic 工程指南直言，缺少可运行 pass/fail 验证时，“看起来完成了”会迫使人类沦为测试套件 [S33]。

### 2.2 审核瓶颈（Review Bottleneck）：队列积压与信任悖论

当 AI 输出吞吐量远超人类注意力带宽时，审核环节从质量把关退化为流程堵点。

- **排队与低通过**：LinearB (2026) 基准报告显示，AI PR 审前等待时间是人工 PR 的 **4.6 倍**（Agentic AI PR 达 **5.3 倍**），但接受率仅 **32.7%**（人工 PR 为 **84.4%**） [S32]。
- **缺陷与可读性**：CodeRabbit (2026) 对 **470** 个 PR 的统计表明，AI 协作 PR 平均产生 **10.83** 个问题（纯人工 **6.45** 个，高出 **1.7 倍**），其中可读性问题高出 **3.15 倍** [S41]。
- **信任悖论**：Google DORA (2024) 指出 AI 提升个人心流但损害交付稳定性，强调小批量与测试的必要性 [S35]；DORA (2025) 进一步揭示仅 **24%** 高度/非常信任 AI，而 **30%** 几乎不信任或完全不信任 [S36]。Qodo (2025) 报告 **76%** 开发者处于高幻觉低信心的“红区”，即便在低幻觉组中仍有 **75%** 未经人工检查不敢合并 [S40]。

### 2.3 流畅度催眠（Fluency Hypnosis）：越工整、越冗长，越容易放行

人类审查 AI 时最大的认知陷阱不是明显乱码，而是高度流畅、语气笃定的“合理外观”。

- **长度偏误**：Steyvers 等人 (2025) 实验证实，默认解释下用户普遍高估 LLM 准确率，且更长的解释会在不提升准确性的前提下进一步推高用户自信 [S15]。
- **核查交互成本**：NN/G (2025) 指出，提供指向引用段落的深链或原文预览可大幅降低用户纠错的交互成本 [S21]；CodeRabbit (2026) 警告“看似合理的输出是陷阱”，高频正确体验会钝化审查者警惕性 [S41]。
- **成本收益权衡**：Vasconcelos 等人 (2023，5 项研究，N=731) 证明，人类是否核查 AI 取决于认知成本与收益权衡；若呈现形式未能显著压低验证成本，解释便难以遏制过度依赖 [S09]。Ibrahim 等人 (2025/2026，arXiv 预印本) 亦指出，LLM 特性、系统设计特征与用户认知偏差共同引发了实践中严重的过度依赖风险 [S48]。

## 3. 层一：视觉与文字可读层（Readable）

### 3.1 扫读优先与倒金字塔结构：从“逐字通读”转向“3 秒抓骨架”

网页与技术文档的眼动与可用性实证早已证明，人类在屏幕前默认采用扫读而非线性精读。

- **扫读复利收益**：Jakob Nielsen (NN/G, 1997) 实验显示，**79%** 的用户总是扫描新页面，仅 **16%** 逐字通读；精简版可用性提升 **58%**、可扫读版提升 **47%**，结合三项改进写作策略后可用性提升 **124%** [S17]。
- **阻断 F 型漏读**：NN/G 复审证实，F 型扫描对用户和业务均有害，良好排版设计可防止 F 型扫描 [S18]；采用倒金字塔（BLUF）以最重要信息开篇，可确保随时停止阅读的审查者仍能抓住主旨 [S19]。
- **前置与分组**：GOV.UK 指南要求链接文本前置核心词，并检查超过 **25 词**的长句是否可以拆分 [S24]。格式塔接近性原则指出，空间邻近元素会被感知为同一功能或语义组，合理留白可降低扫读负担 [S25]。
- **无障碍与中文排版**：W3C WCAG 2.2 准则 3.1 要求文本可读且易于理解 [S43]，W3C COGA 指南进一步强调使用通俗词汇、短句与短文本块以降低认知负荷 [S44]。在中文技术文档中，W3C CLREQ 规定行内中西文间距应至少为汉字宽度的八分之一 [S45]，《中文文案排版指北》据此约定中英文之间增加空格 [S46]。
- ✅ **经典数字书基石**：Robert E. Horn 的信息映射法（分块、标签化、相关性、一致性与层级五原则，已核验 Internet Archive 数字书扫描原件）[S02] 与 Edward R. Tufte 的数据墨水比（削减非数据视觉噪声，关联官方专著并按终审裁定标为同等可信数字书）[S03]，共同奠定本层模块化与去噪设计原则。

### 3.2 文本信号稀缺性与易辨度：让重点真正跳出来

排版信号的价值建立在对比度之上，过度强调等价于没有强调。

- **文本信号增益**：Robert F. Lorch Jr. (1989) 综述证明，标题、摘要与排版线索在不增加实质内容的前提下，普遍提升被标记信息的记忆效果，且通常不损害未标记信息 [S04]。
- ⚠️ **克制加粗边界**：Lorch (1989) 关于过度标记稀缺效应的细则位于付费正文内，本文仅援引已核验摘要结论 [S04]；“克制加粗与单次加粗字数上限”系基于视觉信号对比度原理确立的**工程基线约束**，非外部规范直接数字引用。
- **易辨度维度**：Robert Waller (2011，引自 Moys, 2017) 将文档视觉可用性拆解为易辨度（字体、对齐与行宽）、图形元素（列表与表格）、结构与整体印象四个维度，强调版式本身即阅读导航工具 [S05]。

### 3.3 列表、层级与表格的确定性语法

AI 默认输出常出现“段落内藏编号”或“深层嵌套列表”，显著抬升扫读负荷。行业规范给出明确的结构切换规则：

- **平行句法结构**：Google 开发者文档规定列表项应尽可能保持一致的平行句法结构，区分有序步骤与无序并列项 [S22]。
- **多维切表阈值**：当每个条目包含 **3 个及以上**关联属性时，Google 规范要求切换为表格而非堆叠长列表 [S23]。
- **嵌套上限设定**：Google 列表规范页未规定具体的数字嵌套上限 [S22]，本项目将其确立为 **≤ 2 层**的工程基线约束，并在 Phase 2 交由 AST 解析器硬性拦截，避免视觉缩进失控。

### 3.4 双重编码的克制应用：告别装饰性 Emoji，收敛为行首语义状态灯

Allan Paivio (1991) 的双重编码理论表明，言语与非言语视觉表征系统各自具备独特结构与功能属性，共同支撑记忆与认知加工 [S06]。但大模型将这一机制误用为高频装饰性 Emoji，在严肃审查场景产生反效果：

- **程序化讨好**：Zappavigna & Doran (2025) 分析 **100 万**条人机对话发现，聊天机器人常程序化使用过度热情或讨好式 Emoji，重复出现可能被用户感知为虚伪 [S10]；Sun & Wang (CHI 2026) 进一步证实，恭维式顺应立场的 LLM 会降低感知真实性与信任，而中立语气反而同时提升两者 [S47]。
- **语义冲突负荷**：Weissman 等人 (2024) 的 ERP 实验证实，不合理 Emoji 会像词汇一样诱发 **N400** 效应，意外 Emoji 会诱发 **LFP** 效应 [S11]；早期经典研究（Weissman & Tanner, 2018）亦观察到不匹配与反讽 Emoji 诱发 LFP 效应（300–450ms N400 窗未见显著）[S12]。
- **能力感知贬损**：经典组织心理学实验（Glikson 等人, 2018）证明，与真实微笑相反，笑脸表情符号不仅不提升温暖感，反而降低能力感知 [S13]。

因此，本协议彻底禁用装饰性 Emoji，仅保留 **4 枚**固定于行首或表格状态列的语义状态灯，实现零情绪噪声的双重编码：

| 状态灯 | 语义定义 | 合法位置 | 触发审查动作 |
| :--- | :--- | :--- | :--- |
| ✅ | 已核验 / 通过门禁 | 行首或表格状态列 | 扫读跳过，无需优先复核 |
| ⚠️ | 存在缺口 / 待核验 / 低置信度 | 行首或表格状态列 | 黄色高亮聚焦，抽检依据 |
| ❌ | 违背规则 / 事实冲突 / 门禁拦截 | 行首或表格状态列 | 红色阻断，必须修订或驳回 |
| 📌 | 需人类拍板的决策点或锁定项 | 行首或表格状态列 | 终审必看，由人工签署确认 |

## 4. 层二：证据核查与终审层（Verifiable & Finalizable）

### 4.1 恰当依赖与认知强制函数：把审查从“被动信任”拉回“主动核验”

Lee & See (2004) 奠定了自动化信任研究基石：当复杂性与意外情境使人无法完全理解系统时，信任通过分析性、类比性与情感性过程引导依赖，信任失配会导致不恰当依赖 [S07]。

- **认知强制函数**：Buçinca 等人 (2021，N=199) 证明，相比简单可解释 AI 方案，认知强制函数（Cognitive Forcing Functions）可显著降低过度依赖；但减少过度依赖最显著的设计获得最低主观评分 [S08]。
- **工程折中原则**：结合 Vasconcelos 等人 (2023) 的成本收益框架 [S09]，系统不应靠无意义摩擦折磨用户，而应把强制停顿精准放在高风险节点（如骨架确认、红灯异常、终稿签署），同时以结构化呈现压低核查成本。

### 4.2 粗粒度置信度分级与显式留白：严禁伪精准百分比

让 LLM 直接输出“93% 置信度”不仅无益，还会制造危险的精确假象。

- **百分比失准**：Xiong 等人 (ICLR 2024) 证实，LLM 口头输出的置信度扎堆在 **80%–100%** 且多为 **5 的倍数**，即便是 GPT-4 的失败预测平均 AUROC 也仅 **62.7%**（接近 **50%** 随机猜测）[S16]。
- **语言不确定性**：Kim 等人 (FAccT 2024) 证明，第一人称不确定性表达（如“I'm not sure, but...”）能降低用户盲目自信与赞同倾向并提升任务准确率 [S14]；Steyvers 等人 (2025) 进一步验证，将低/中/高粗粒度语言置信度与模型内部置信度对齐可改善人机校准 [S15]。
- **协议落地**：Phase 1 禁止输出未经外部统计计算的置信度百分比，强制采用“高（有直接一手出处）/ 中（多源间接推断）/ 低（存在缺口，显式留白）”三级标签。

### 4.3 证据解耦、句子级溯源与渐进式披露

降低单次核查的交互成本，是将“懒得查”转化为“随手查”的关键。

- **三类信息解耦**：在文本层将已核验事实、逻辑推论与信息缺口分块或加签隔离，避免流畅散文把未验证推论伪装成既定事实。
- **句子级溯源**：NN/G (2025) 指出提供指向引用段落的深链或原文预览可大幅削减验证交互成本 [S21]；Perplexity 官方声明不保证绝对准确，但通过可见引用降低剩余不确定性的核查门槛 [S28]。
- **渐进式披露**：NN/G (2026) 指南要求使用渐进式披露保持对话简短，并禁止流式输出自动滚动至末尾 [S20]；Stripe Docs 借助 Markdoc 的标签切换器与可折叠区块提供了成熟的文档级交互范本 [S26]。

### 4.4 骨架先行、Diff 差异优先与定稿留痕闭环

终审层的核心目标是让人类始终掌握文档主权，避免在多轮 AI 改写中丧失修改上下文。

- **先审骨架**：Claude Code 的 Plan Mode 在人类批准计划前默认阻断文件写入，并支持按 `Ctrl+G` 直接编辑提案计划后再继续执行 [S42]，防止方向偏差在后续步骤复利放大 [S34]。
- **Diff 与解决率**：Cursor 以“合并时解决率（Resolution rate）”检验标记问题是否在最终代码中被真正修复 [S29]；Qodo (2025) 报告引入 AI 代码审查闭环的团队有 **81%** 实现质量提升，高于无审查快节奏团队的 **55%** [S40]。
- **锁定与问责闭环**：Anthropic 工程指南强调可运行的 pass/fail 验证闭环，避免人类沦为肉眼测试套件 [S33]；Linear Agent 交互规范明确规定任务委派给 Agent 后人类仍为主要负责人，Agent 仅作协作者 [S53]。在通用文档场景中，Phase 2 需将人类确认或手改段落设为只读锁定区，并在定稿时生成包含证据版本、Diff 记录与签署状态的不可变审计快照。

## 5. 标杆先验拆解矩阵

本矩阵按统一维度拆解 **11 类**代表性行业规范与标杆产品，明确其优势、边界及对 Phase 1 / Phase 2 的具体映射。

| 先验对象 | 来源层 | 核心强项 | 明显局限 | Phase 1 借鉴（纯提示词/Markdown） | Phase 2 借鉴（中间件/审核前端） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Google Docs & GOV.UK 规范** [S22][S23][S24] | `[T2]` | 列表平行句法与 ≥3 属性切表阈值明确；链接前置核心词、拆分超 25 词长句 | 面向人工静态写作，未涵盖 AI 幻觉、不确定性表达与动态溯源 | 内化为 Prompt 排版规则（列表平行句法、≥3 维切表、前置核心词与控句长） | 转化为 AST 静态规则校验器，自动检测嵌套超限与多维长列表违规 |
| **NN/G GenAI UX 指南** [S17][S18][S19][S20][S21] | `[T2]` | 具备网页扫读实证（+124% 可用性）及渐进式披露、防自动滚屏与深链预览指南 | 偏重通用界面原则，缺少面向 Markdown 文本协议的细粒度语法规范 | 强制首屏 BLUF 结论块、短段落与结论前置标题，阻断 F 型漏读 | 实现折叠式渐进披露、禁止流式强制滚底、引用悬停原文预览 |
| **Stripe Docs (Markdoc)** [S26] | `[T3]` | 可扩展自定义标签体系，原生支持标签切换器与可折叠区块，扫读体验极佳 | 面向确定性人工 API 文档，无 AI 事实核查、置信度与终稿审批流 | 在 Markdown 中约定固定区块头（如 BLUF、缺口声明）模拟结构化组件 | 采用类似 Markdoc 的 AST 解析中间件校验协议块并渲染交互式折叠组件 |
| **Claude Code** [S27][S33][S42] | `[T3][T4]` | Output Styles 压低废话；Plan Mode 先审骨架再写入；明确区分软提示与硬门禁 | Output Styles 无法保证 100% 遵循；CLI 交互面向代码仓库而非通用文档 | 借鉴简洁输出指令消除铺垫；在对话流中先输出大纲骨架待确认再展开 | 借鉴确定性 pass/fail 门禁与独立上下文 QA 机制，用规则引擎补齐 Prompt 软约束 |
| **Perplexity** [S28] | `[T3]` | 可见引用大幅降低剩余不确定性的核查门槛 | 官方声明不保证绝对准确；缺少面向终稿的 Diff 锁定与审批留痕 | 强制在每个事实性论断句末紧跟 `[S编号]` 行内锚点，文末附统一索引表 | 实现点击 `[S编号]` 侧栏高亮 `verbatim_snippet` 原文并标出引用闭环状态 |
| **Cursor** [S29] | `[T3]` | 以“合并时解决率”量化审查闭环，确保标记问题在终稿中被真正修复 | 深度绑定代码仓与 Git PR 语义，难以直接迁移至长文报告或合规文本 | 修订轮次中强制 AI 先输出“变更摘要列表”，明确标出增删改位置 | 构建文档级 Diff 审核视图，支持逐段接受/拒绝变更并统计问题解决率 |
| **Harvey AI** [S30] | `[T3]` | 垂直高风险法律场景，提供 US Case Law Citator 与 Brief Cite Check 专用核验工具 | 强依赖封闭法律数据库与领域工作流，通用写作与开源项目无法直接复用 | 强制输出仅引用当前证据池内的已核验事实，未核验项显式标黄留白 | 构建可插拔的证据池绑定与引文核验中间件，支持终稿审批与审计快照导出 |
| **OpenAI Canvas** [S50] | `[T3]` | 结合完整项目上下文提供类似编辑/代码审查者的行内反馈与局部修改建议 | 官方发布页未提供文档级逐行 diff 对比视图与外部证据池核验机制 | 在修订提示中要求 AI 针对指定段落输出局部批注而非整篇重写 | 在审核前端提供行内批注定位，并补齐逐行 Diff 与证据池高亮联动 |
| **GitHub Copilot Coding Agent** [S51] | `[T3]` | 异步拟定计划、独立分支修改、自动运行测试/检查并创建 PR 标记人类审查 | 强依赖代码仓库与自动化测试套件，难直接迁移至无单测的通用文档 | 借鉴“先计划再执行”与清单自检步骤，在正文前强制输出执行大纲 | 将文档门禁接入类 CI 流水线，确定性检查通过后才提交人类终审 |
| **Notion AI** [S52] | `[T3]` | 块级页面编辑后提供接受（accept）、放弃（discard）或重试的轻量审核交互 | 缺乏变更前后的细粒度 diff 对比与多源事实冲突核验流程 | 修订输出中显式列出变更段落，方便人工决定采纳或退回 | 在前端提供块级接受/拒绝按钮，并叠加 Diff 高亮与人工锁定保护 |
| **Linear (Agent Guidelines)** [S53] | `[T3]` | 清晰界定人机问责边界：人类始终为主要负责人，Agent 仅作协作者参与 | 面向研发任务流转设计，未直接解决长文档正文核查与引用闭环 | 在协议尾注明确标出需人类拍板的决策点，禁止 AI 代替人类做终审决定 | 在审计快照中强制记录人类终审签署人与 Agent 协作者元数据 |

## 6. 证据到设计规则映射与参考文献索引

### 6.1 核心设计规则与反模式映射表

| 规则 ID | 硬规则描述 | 先验依据 | Phase 1 落地（Prompt-as-Spec） | Phase 2 落地（中间件/前端） | 反模式 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **R-TXT-01** | 首屏必须提供 BLUF 结论块，所有章节标题自带核心论点或具体对象 | [S17][S18][S19][S24] | Prompt 强制首段输出结论与双阶段摘要，禁用“概述/分析/其他”空壳标题 | AST 校验首节点是否为结论块，正则拦截黑名单空壳标题 | ❌ 开篇冗长铺垫或使用“一、概述”“二、分析”等无信息量标题 |
| **R-TXT-02** | 严格区分数字顺序列表与圆点并列列表，保持平行句法，禁止段落内隐藏编号 | [S22] | Prompt 规定步骤用数字、并列用圆点，禁用段内“第一……第二……第三……” | 正则与 AST 规则检测段内隐藏编号并触发自动打回 | ❌ 在大段连续文字中堆叠“第一、……第二、……第三、”形成文字墙 |
| **R-TXT-03** | 列表嵌套深度 ≤ 2 层；单条目包含 ≥ 3 个关联属性时强制切换为 Markdown 表格 | [S22][S23]（≤2 层为工程基线） | Prompt 设定 2 层嵌套红线与 ≥3 属性切表规则，控制表格列数紧凑 | AST 遍历列表节点深度，超过 2 层直接报错阻断发布 | ❌ 出现 3–4 层深缩进列表，或用冗长无序列表硬塞 5 维对比信息 |
| **R-TXT-04** | 克制加粗，单次加粗仅限核心数字、关键术语或 2–8 字短导语，严禁整句加粗；控制长句与中西文空格 | [S04][S05][S24][S25][S43][S44][S45][S46]（加粗字数上限为工程基线） | Prompt 禁止整句加粗与连续长段落，要求利用留白与分组呈现层次 | 解析器统计单段加粗占比与字符长度，超阈值触发可读性黄灯告警 | ❌ 全文满屏加粗整句，导致视觉信号稀释与重点失效 |
| **R-ICO-01** | 禁用所有装饰性 Emoji 与讨好式语气，全文仅允许 4 枚语义状态灯且仅位于行首或表格状态列 | [S06][S10][S11][S12][S13][S47] | Prompt 内置 4 枚状态灯白名单与行首位置约束，禁止任何情绪化表情 | 字符级正则白名单门禁，检出白名单外或行中图标立即拦截 | ❌ 在标题或句中穿插火箭、灯泡、笑脸等装饰性 Emoji 制造视觉噪声 |
| **R-VER-01** | 强制分离“已核验事实 / 逻辑推论 / 信息缺口”，严禁输出未经计算的置信度百分比 | [S14][S15][S16][S38] | Prompt 要求事实附出处、缺口显式标黄，仅用高/中/低粗粒度置信度 | 结构化 Schema 校验字段类型，正则拦截无来源的“XX% 置信度”表述 | ❌ 用流畅语气混写事实与猜测，或编造“95% 确定”等伪精准数字 |
| **R-VER-02** | 每个外部事实与统计数字必须在句末紧跟行内 `[S编号]` 锚点，并与文末索引 100% 闭环 | [S09][S21][S28][S30] | Prompt 强制依据证据池填写 `[S编号]`，未核验项降级为定性陈述并标黄 | 校验脚本核对正文引用集与文末索引表完全一致，前端提供悬停原文预览 | ❌ 脱离证据池引用外部数字，或出现死链、占位符链接及悬空编号 |
| **R-FIN-01** | 高风险或长文档任务采用“先审骨架、再填正文”及渐进式披露，阻断方向漂移 | [S08][S20][S34][S42] | Prompt 要求先输出目录与核心命题供人工确认，再展开详细章节 | 前端以状态机隔离“骨架审批态”与“正文生成态”，默认折叠次要详情 | ❌ 未确认结构直接倾泻数千字长文，或流式输出强制滚底打断阅读 |
| **R-FIN-02** | 修订环节执行 Diff 差异优先、人工修改锁定、人类主责问责、独立上下文 QA 与定稿审计快照 | [S29][S32][S33][S40][S41][S50][S51][S52][S53] | Prompt 要求改稿时先列变更清单，由独立会话对照检查清单对抗质检 | 前端提供逐块 Diff 接受/拒绝、人工锁定区只读保护与不可变审计快照导出 | ❌ 每轮改稿全量重写覆盖人工微调，或由同一上下文自审掩盖盲区 |

### 6.2 人类终审已锁定架构决策

- ✅ **经典专著核验结论**：`S02`（Horn 1989）已直接核验 Internet Archive 数字书扫描原件中的五项原则；`S03`（Tufte 1983/2001）已关联官方专著目录并标为**数字书（与纸质原书同等可信力）**，证据池 53/53 全部核验闭环。
- ✅ **Phase 1 协议分档**：采用**双档拆分架构**——“通用核心协议（轻量低 Token）”+“高风险合规扩展包（完整溯源与审计标签）”。
- ✅ **Phase 2 AST 语法选型**：优先采用**标准 CommonMark/GFM 兼容扩展**，确保最低迁移成本与最广开源生态兼容性。

### 6.3 完整参考文献与证据核验索引表

| 编号 | 层级 | 作者与年份 | 文献/来源标题 | 原始链接或 DOI | 核验状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **S01** | `[T1 学术实证]` | Garousi, Felderer, & Mäntylä (2019) | Guidelines for including grey literature and conducting multivocal literature reviews in software engineering | https://doi.org/10.1016/j.infsof.2018.09.006 | ✅ 已核验 |
| **S02** | `[T1 学术实证]` | Robert E. Horn (1989) | Mapping Hypertext: The Analysis, Organization, and Display of Knowledge for the Next Generation of On-Line Text and Graphics | https://ia800706.us.archive.org/26/items/mappinghypertext0000horn/mappinghypertext0000horn.pdf | ✅ 已核验（数字书） |
| **S03** | `[T1 学术实证]` | Edward R. Tufte (1983/2001) | The Visual Display of Quantitative Information | https://www.edwardtufte.com/book/the-visual-display-of-quantitative-information/ | ✅ 已核验（数字书） |
| **S04** | `[T1 学术实证]` | Robert F. Lorch Jr. (1989) | Text-signaling devices and their effects on reading and memory processes | https://doi.org/10.1007/BF01320135 | ✅ 已核验 |
| **S05** | `[T1 学术实证]` | Robert Waller (2011; cited in Moys, 2017) | What makes a good document? The criteria we use (Simplification Centre Technical Papers 2) | https://centaur.reading.ac.uk/69200/3/JLMoys_credibility_v3.pdf | ✅ 已核验 |
| **S06** | `[T1 学术实证]` | Allan Paivio (1991) | Dual coding theory: Retrospect and current status | https://doi.org/10.1037/h0084295 | ✅ 已核验 |
| **S07** | `[T1 学术实证]` | John D. Lee & Katrina A. See (2004) | Trust in automation: designing for appropriate reliance | https://doi.org/10.1518/hfes.46.1.50_30392 | ✅ 已核验 |
| **S08** | `[T1 学术实证]` | Zana Buçinca, Maja Barbara Malaya, & Krzysztof Z. Gajos (2021) | To Trust or to Think: Cognitive Forcing Functions Can Reduce Overreliance on AI in AI-assisted Decision-making | https://doi.org/10.1145/3449287 | ✅ 已核验 |
| **S09** | `[T1 学术实证]` | Helena Vasconcelos et al. (2023) | Explanations Can Reduce Overreliance on AI Systems During Decision-Making | https://doi.org/10.1145/3579605 | ✅ 已核验 |
| **S10** | `[T1 学术实证]` | Michele Zappavigna & Y. J. Doran (2025) | Emoji as interpersonal resources in LLM chatbot conversations: a social semiotic analysis of tenor and affiliation in human–AI interaction | https://doi.org/10.1080/10350330.2025.2570317 | ✅ 已核验 |
| **S11** | `[T1 学术实证]` | Benjamin Weissman, Neil Cohn, & Darren Tanner (2024) | The electrophysiology of lexical prediction of emoji and text | https://doi.org/10.1016/j.neuropsychologia.2024.108881 | ✅ 已核验 |
| **S12** | `[T1 学术实证]` | Benjamin Weissman & Darren Tanner (2018) | A strong wink between verbal and emoji-based irony: How the brain processes ironic emojis during language comprehension | https://doi.org/10.1371/journal.pone.0201727 | ✅ 已核验 |
| **S13** | `[T1 学术实证]` | Ella Glikson, Arik Cheshin, & Gerben A. van Kleef (2018) | The Dark Side of a Smiley: Effects of Smiling Emoticons on Virtual First Impressions | https://doi.org/10.1177/1948550617720269 | ✅ 已核验 |
| **S14** | `[T1 学术实证]` | Sunnie S. Y. Kim et al. (2024) | "I'm Not Sure, But...": Examining the Impact of Large Language Models' Uncertainty Expression on User Reliance and Trust | https://doi.org/10.1145/3630106.3658941 | ✅ 已核验 |
| **S15** | `[T1 学术实证]` | Mark Steyvers et al. (2025) | What large language models know and what people think they know | https://doi.org/10.1038/s42256-024-00976-7 | ✅ 已核验 |
| **S16** | `[T1 学术实证]` | Miao Xiong et al. (2024) | Can LLMs Express Their Uncertainty? An Empirical Evaluation of Confidence Elicitation in LLMs | https://arxiv.org/html/2306.13063v2 | ✅ 已核验 |
| **S17** | `[T2 行业规范]` | Jakob Nielsen / NN/G (1997) | How Users Read on the Web - NN/G | https://www.nngroup.com/articles/how-users-read-on-the-web/ | ✅ 已核验 |
| **S18** | `[T2 行业规范]` | Kara Pernice / NN/G (2017, reviewed 2026) | F-Shaped Pattern of Reading on the Web: Misunderstood, But Still Relevant (Even on Mobile) | https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/ | ✅ 已核验 |
| **S19** | `[T2 行业规范]` | Amy Schade / NN/G (2018) | Inverted Pyramid: Writing for Comprehension - NN/G | https://www.nngroup.com/articles/inverted-pyramid/ | ✅ 已核验 |
| **S20** | `[T2 行业规范]` | Georgia Kenderova, Maria Rosala, & Tanner Kohler / NN/G (2026) | 10 Guidelines for Designing Your Site's AI Chatbots - NN/G | https://www.nngroup.com/articles/ai-chatbots-design-guidelines/ | ✅ 已核验 |
| **S21** | `[T2 行业规范]` | Pavel Samsonov / NN/G (2025) | AI Chatbots Discourage Error Checking - NN/G | https://www.nngroup.com/articles/ai-chatbots-discourage-error-checking/ | ✅ 已核验 |
| **S22** | `[T2 行业规范]` | Google for Developers (updated Oct 2026) | Lists \| Google developer documentation style guide | https://developers.google.com/style/lists | ✅ 已核验 |
| **S23** | `[T2 行业规范]` | Google for Developers (updated Mar 2025) | Tables \| Google developer documentation style guide | https://developers.google.com/style/tables | ✅ 已核验 |
| **S24** | `[T2 行业规范]` | UK Government Digital Service (GOV.UK) | A to Z style guide - GOV.UK content and publishing guidance | https://www.gov.uk/guidance/style-guide/a-to-z | ✅ 已核验 |
| **S25** | `[T2 行业规范]` | Aurora Harley / NN/G (2020) | Proximity Principle in Visual Design - NN/G | https://www.nngroup.com/articles/gestalt-proximity/ | ✅ 已核验 |
| **S26** | `[T3 标杆产品]` | Ryan Paul / Stripe (2022) | How Stripe builds interactive docs with Markdoc \| Stripe Dot Dev Blog | https://stripe.com/blog/markdoc | ✅ 已核验 |
| **S27** | `[T3 标杆产品]` | Anthropic (2026) | Output styles - Claude Code Docs | https://docs.anthropic.com/en/docs/claude-code/output-styles | ✅ 已核验 |
| **S28** | `[T3 标杆产品]` | Perplexity (Sep 2026) | How to Spot AI Hallucinations: 7 Red Flags - Perplexity | https://www.perplexity.ai/hub/blog/ai-hallucination | ✅ 已核验 |
| **S29** | `[T3 标杆产品]` | Cursor / Anysphere, Inc. (Aug 2026) | AI code review: more context, fewer bugs · Cursor | https://cursor.com/guides/ai-code-review | ✅ 已核验 |
| **S30** | `[T3 标杆产品]` | Harvey AI Corporation (2026) | Harvey Knowledge \| Legal Research & Knowledge Management | https://www.harvey.ai/platform/knowledge | ✅ 已核验 |
| **S31** | `[T4 工程复盘]` | GitClear (2025) | AI Copilot Code Quality: 2025 Look Back at 12 Months of Data | https://www.gitclear.com/ai_assistant_code_quality_2025_research | ✅ 已核验 |
| **S32** | `[T4 工程复盘]` | LinearB (2026) | 2026 Software Engineering Benchmarks Report | https://linearb.io/resources/software-engineering-benchmarks-report | ✅ 已核验 |
| **S33** | `[T4 工程复盘]` | Anthropic (2026) | Best practices for Claude Code | https://www.anthropic.com/engineering/claude-code-best-practices | ✅ 已核验 |
| **S34** | `[T4 工程复盘]` | Anthropic / Thariq Shihipar (2025) | Building agents with the Claude Agent SDK | https://claude.com/resources/articles/building-agents-with-the-claude-agent-sdk | ✅ 已核验 |
| **S35** | `[T4 工程复盘]` | Google Cloud DORA (2024) | Accelerate State of DevOps Report 2024 | https://dora.dev/research/2024/dora-report/ | ✅ 已核验 |
| **S36** | `[T4 工程复盘]` | Google Cloud DORA / Ryan J. Salva (2025) | How are developers using AI? Inside Google's 2025 DORA report | https://blog.google/innovation-and-ai/technology/developers-tools/dora-report-2025/ | ✅ 已核验 |
| **S37** | `[T4 工程复盘]` | METR / Joel Becker et al. (2025) | Measuring the Impact of Early-2025 AI on Experienced Open-Source Developer Productivity | https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/ | ✅ 已核验 |
| **S38** | `[T4 工程复盘]` | Stack Overflow (2025) | AI \| 2025 Stack Overflow Developer Survey | https://survey.stackoverflow.co/2025/ai | ✅ 已核验 |
| **S39** | `[T4 工程复盘]` | Uplevel / Nick Moore (2024) | AI Won't Solve Your Developer Productivity Problems for You | https://uplevelteam.com/blog/ai-for-developer-productivity | ✅ 已核验 |
| **S40** | `[T4 工程复盘]` | Qodo (2025) | State of AI code quality in 2025 | https://www.qodo.ai/reports/state-of-ai-code-quality/ | ✅ 已核验 |
| **S41** | `[T4 工程复盘]` | CodeRabbit / Brandon Gubitosa (2026) | AI pair programming in the agentic SDLC: When review becomes the bottleneck | https://www.coderabbit.ai/guides/ai-pair-programming | ✅ 已核验 |
| **S42** | `[T4 工程复盘]` | Anthropic / Claude Code Docs (2026) | Choose a permission mode - Claude Code Docs | https://code.claude.com/docs/en/permission-modes | ✅ 已核验 |
| **S43** | `[T2 行业规范]` | W3C (2023; updated 2024) | Web Content Accessibility Guidelines (WCAG) 2.2 | https://www.w3.org/TR/WCAG22/ | ✅ 已核验 |
| **S44** | `[T2 行业规范]` | W3C COGA Task Force (2021) | Making Content Usable for People with Cognitive and Learning Disabilities | https://www.w3.org/TR/coga-usable/ | ✅ 已核验 |
| **S45** | `[T2 行业规范]` | W3C (2026 working draft) | Requirements for Chinese Text Layout - 中文排版需求 | https://www.w3.org/TR/clreq/ | ✅ 已核验 |
| **S46** | `[T2 行业规范]` | sparanoid / GitHub contributors | 中文文案排版指北 (sparanoid/chinese-copywriting-guidelines) | https://github.com/sparanoid/chinese-copywriting-guidelines | ✅ 已核验 |
| **S47** | `[T1 学术实证]` | Sun & Wang (CHI 2026 / arXiv 2025) | Be Friendly, Not Friends: How LLM Sycophancy Shapes User Trust | https://doi.org/10.1145/3772318.3791079 | ✅ 已核验 |
| **S48** | `[T1 学术实证]` | Ibrahim et al. (2025; revised 2026) | Measuring and mitigating overreliance to build human-compatible AI | https://doi.org/10.48550/arXiv.2509.08010 | ✅ 已核验 |
| **S49** | `[T1 学术实证]` | Huemmer et al. (2026) | AI, Metacognition, and the Verification Bottleneck: A Three-Wave Longitudinal Study of Human Problem-Solving | https://doi.org/10.48550/arXiv.2601.17055 | ✅ 已核验 |
| **S50** | `[T3 标杆产品]` | OpenAI (2024) | Introducing canvas \| OpenAI | https://openai.com/index/introducing-canvas/ | ✅ 已核验 |
| **S51** | `[T3 标杆产品]` | GitHub (2025) | The difference between coding agent and agent mode in GitHub Copilot | https://blog.github.com/developer-skills/github/less-todo-more-done-the-difference-between-coding-agent-and-agent-mode-in-github-copilot/ | ✅ 已核验 |
| **S52** | `[T3 标杆产品]` | Notion (2026) | What is Notion AI? FAQs \| Notion Help | https://www.notion.com/help/notion-ai-faqs | ✅ 已核验 |
| **S53** | `[T3 标杆产品]` | Linear (2025) | Agent Interaction Guidelines and SDK – Changelog | https://linear.app/changelog/2025-07-30-agent-interaction-guidelines-and-sdk | ✅ 已核验 |
