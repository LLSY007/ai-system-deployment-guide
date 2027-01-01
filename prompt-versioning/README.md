# 提示词版本化（Prompt Versioning）

> **所属仓库**：`ai-system-deployment-guide` 新系统模块  
> **当前阶段**：`V1.0-RELEASE` 架构凭证与先验综述封版（`2026-12-26`）  
> **核心定位**：轻量级、厂商中立、零数据库、Git 原生 **Prompt-as-Code** 工程规范与轻量 CLI/CI 回归评测工具链。

---

## 先验产品综述与架构凭证（Prior Art Review）

在动手编写任何规范或代码之前，我们完成了针对 Prompt-as-Code 与 AI Eval 生态的**零信任一手调研**（核验基准日：`2026-12-26`，收录并核验 **23 条一手证据**：4 篇学术论文、7 项开源规范/安全基准、4 款商业平台及 8 篇厂商工程文档/真实线上事故复盘）。

完整架构论证请阅读：**[`docs/PRIOR_ART_REVIEW.md`](docs/PRIOR_ART_REVIEW.md)**（`V1.0-RELEASE`），全量 12 字段标准核验证据卡见 [`workspace/verified_cards/`](workspace/verified_cards/)。

### 为什么再造一个轻量级、Git 原生方案？
- **2026 生态空白**：Prompty 与 Dotprompt 解决了提示词文件格式，但缺少内置抗偏差 CI 回归评测；Promptfoo（2026-03 并入 OpenAI）与 Langfuse（2026-01 并入 ClickHouse，v4 自托管需 7 容器 / 16 GiB RAM）面临治理耦合或重运维门槛；Agenta 与 Latitude 已向上转型为重型 Agent/OTel 平台；GitHub Models 绑定 GitHub/Azure 基础设施与强制内容过滤。
- **核心架构裁决（Q1–Q4）**：
  - **Q1 文件规范**：单文件纯 YAML Frontmatter（禁用可执行脚本防 RCE）+ Markdown 正文 + Picoschema 精简 Schema；强制精确模型快照 ID、区分普通/推理模型参数 Profile、纳管 Tool Schema 并保持静态前缀以保 10× KV-Cache 收益。
  - **Q2 版本治理**：零数据库、零外部 Prompt CMS，提示词与业务代码同仓原子提交，通过 Git Tag/轻量环境映射实现环境解耦与秒级 `git revert` 回滚。
  - **Q3 防回归评测**：纯数据 YAML 测试集（`yaml.safe_load`）+ **三层触发预算门禁**（PR 极速 L1 冒烟 / Merge 全量 `pass^3` + 双向换位跨家族裁判 / Nightly Cron 服务漂移巡检）+ OWASP `LLM01`/`LLM07` 最小安全断言 + 零后端 JSONL 失败回流协议。
  - **Q4 差异化生态位**：厂商中立、零后端、纯文件优先、评测 Runner 可插拔，专注工程主导与全栈开发者场景（并通过 GitHub Web PR 与 CSV/JSONL 校准表轻量桥接领域专家协作）。

---

## 目录结构

```text
prompt-versioning/
├── README.md                            # 模块主页与综述导读
├── docs/
│   └── PRIOR_ART_REVIEW.md              # 《多元先验产品综述》（V1.0-RELEASE，23 条一手证据满血终稿）
└── workspace/
    └── verified_cards/                  # 全量 23 张标准 12 字段 YAML 证据卡 + all_23_cards.yaml
```

## 本地可运行候选（开发分支）

[提示词快照、旧版恢复与评测回执](runtime/README.md)：Node 24 离线 CLI。只进行确定性验证；不代表提示词质量提升。Windows 实测待验证。
