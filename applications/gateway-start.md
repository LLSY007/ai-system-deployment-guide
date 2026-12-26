# 输入网关 · v1.2.0-rc2

下载并解压 gateway.zip，在解压后的 gateway 目录打开终端。需要 Python 3.9–3.12，离线演示仅使用标准库。

```sh
python3 -m fde_gateway --version
python3 -m examples.quickstart_offline
python3 -m examples.simulate_host_app_agent_cli
```

前两种工作流示例使用模拟数据。真实任务需要宿主 Agent 或人工审核。先在新目录生成宿主规则和五份角色卡。

```sh
python3 -m fde_gateway init-host --target ./my-host
python3 -m fde_gateway --help
```

让宿主读取 my-host/AGENTS.md 和 my-host/SKILL.md，运行命令时保留 gateway 为工作目录。执行规则见 docs/AI_SYSTEM_SPEC.md。确认宿主能独立审核且有相应权限，无法满足时转人工。不要用示例中的模拟批准代替真实决定。

例如，用户先说“调研献血意愿”，又限定“只看西城区居民，不给干预建议”。保留两次原话，把地域、对象和禁止项写入候选任务单。经确认后，将版本、目标、受众、材料、约束、验收标准与未决项交给信息收集模块。后续扩大地域时先列差异，再请求决定。

Offline kit · Unzip and run the commands above from gateway/. The examples use synthetic data. For real work, configure your host using the generated role cards and require independent review or human approval.
