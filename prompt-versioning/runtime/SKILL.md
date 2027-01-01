---
name: m04-prompt-versions
description: 在本机离线保存合成提示词版本、按外部留存的哈希恢复副本，或读取 M04-EVAL 的确定性评分回执；不执行提示词。
---
1. 从可信项目目录启动本模块，令宿主用参数数组调用 Node 24，不拼接 shell 字符串。准备 UTF-8/LF 的 Markdown，参考 examples/v1.md；存储目录与输入分离。不得输入真实个人资料、密钥或私有提示词。
2. 保存用 node bin/m04-snapshot.mjs --input FILE --store DIRECTORY。先看 exit，再解析 JSON；exit 1 的快照不能晋升，exit 2 不重试。把成功回执中的 raw_sha256 另存到可信任务票，与版本一同交接。
3. 要撤销某一版时先导出旧版本到新的文件：node restore.mjs STORE ID VERSION PIN NEW_FILE。明确比对差异后，由人决定 Git 工作树所用版本，不自动覆盖、部署或回滚标签。
4. 确认旧评分回执时，用 node eval-receipt.mjs RECEIPT SCORE RECEIPT_PIN；PIN 必须来自另存的可信来源。它没有重新评测，不将结构门禁解释为质量提升。
5. 同一工作目录、受信任文件系统和操作者；遇到陈旧锁、目标已存在、权限不足即停，保留证据，不清锁。