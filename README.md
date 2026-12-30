[LLSY007](https://github.com/LLSY007)　/　AI 工程

# AI 系统部署指南

从一条口头需求出发，练习把任务拆成可以确认、执行和检查的步骤。

[English](README.en.md) · [模块总览](MODULES.md) · [信息收集指南](01_给AI初学者的信息收集指南/信息收集指南.md)

## 按能力查找

| 方向 | 可查看的内容 | 当前进度 |
|---|---|---|
| 指令检查 | [提示词规则检查](mods/prompt-lint/) | 离线 CLI，可恢复和回滚 |
| 需求分析 | [输入网关](layer1-input-gateway/) | RC2，有离线示例 |
| 信息收集 | [执行协议](applications/information-gathering.md) | 可复制的工作流程 |
| 提示词版本管理 | [版本控制与回归评测](prompt-versioning/) | 研究与设计 |
| 输出审查 | [可读性协议](output-readability-protocol/docs/PRIOR_ART_REVIEW.md) | 研究与证据材料 |

## 先试一个范围变更

最初的任务是“调研献血意愿”。后来补充“只看西城区居民，不给干预建议”。如果有人再要求扩大至全北京，应该先展示范围变化，等负责人确认后再更新任务版本。

| 你手头有什么 | 从哪里开始 | 得到什么 |
|---|---|---|
| 零散要求 | [离线包](applications/gateway.zip) · [启动说明](applications/gateway-start.md) | 带版本、约束与待确认项的任务单 |
| 已确认的任务单 | [信息收集协议](applications/information-gathering.md) | 人读说明、AI 执行规则、专家流程和评价表 |
| 要检查设计依据 | [设计综述](layer1-input-gateway/docs/SYSTEM_CONSTITUTION_v3.2-rc2.md) · [使用指南](layer1-input-gateway/docs/HUMAN_GUIDE.md) | 设计理由、使用示例与限制 |

## 运行离线示例

解压后在 gateway 目录下使用 Python 3.9–3.12 执行以下命令。

```sh
python3 -m fde_gateway --version
python3 -m examples.quickstart_offline
```

输入网关 v1.2.0-rc2 是候选版本。离线示例使用模拟数据，真实业务仍需人工确认或独立审核。历史基准不能代表当前版本表现。

## 开发进度

- [输入网关](layer1-input-gateway/)已有本地 CLI 和宿主规则。
- 信息收集已有执行协议，专项综述待补。
- 系统设置与运行优化仍待集成。

[延伸阅读 · 大模型从训练到落地](大模型从训练到落地-深度学习手册.md)

欢迎提交脱敏的失败案例，附上预期行为、实际结果与复现步骤。

[查看此前的完整导读](https://github.com/LLSY007/ai-system-deployment-guide/blob/6242e6a54e2f8bea10518ac9a0324014d8ba9afc/README.md)
