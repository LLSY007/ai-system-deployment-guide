# 提示词规则检查

仅检查指令中的装饰人设、情绪胁迫和覆盖旧要求等原版 A5 规则，命中后交人工复核。不能识别全部表述。

原始依据为 FDE Gateway RC2 / guardrails.py · lint_prompt_a5。本地验收版，不包含外部服务。环境要求为 Python >=3.10, jsonschema >=4.18,<5。进入本目录，使用已有环境或在独立虚拟环境中安装 requirements.txt。测试使用合成输入。

```sh
STATE=$(mktemp -d)/task.sqlite
python3 cli.py run examples/pass.json --state "$STATE"
python3 cli.py run examples/fail.json --state "$STATE"  # 预期退出 1
python3 cli.py history --state "$STATE"
python3 cli.py rollback --revision 1 --state "$STATE"
python3 cli.py resume --state "$STATE"
python3 tests/check.py
```

0 表示通过，1 表示已记录拒绝，2 表示调用或环境错误。history 返回当前模组的版本摘要。每个任务单独使用一个 SQLite 文件，只有本 CLI 写入。输入原件由宿主保管，库中只留摘要及规则输出。重启可读取已提交结果，未提交任务用原输入重跑。回滚以新修订追加旧结果，保留历史。仅支持相同契约版本，不承诺运行中间步骤续算。禁止跨模组导入 engine。脱敏后再交接。
