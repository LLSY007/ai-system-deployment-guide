# 提示词版本化：可运行的第一步
用途：把同一提示词的不同版本固定下来；需要回退时取出**精确的旧字节**，而不是请模型重新写一遍。本运行目录包含源码与原许可保留的 yaml 2.9.1 依赖，可全离线使用，无需 npm 安装。需要 Node.js 24 及支持硬链接的本地文件系统。以下命令在模块目录运行（Windows、macOS 同样的 argv）。

```
node bin/m04-snapshot.mjs --input examples/v1.md --store prompt-store
node bin/m04-snapshot.mjs --input examples/v2.md --store prompt-store
node restore.mjs prompt-store syn-brief 1.0.0 b1ce34f40f1e96b1124550556b86118c87e27c64d0f7291d7e523b73b68c66d7 old-v1.md
node tests.mjs
```

第三行 PIN 对应本包示例；其他输入必须使用归档回执另外保存的 raw_sha256。恢复只创建新副本，绝不改动现用版本或覆盖已有文件；检查差异后，按所在项目流程人工 commit/revert。不要把目标文件放入 store。Git 负责团队版本晋升，模块本身不创建 commit/tag。当前不提供 UI、模型调用、真实宿主安装、质量提升证据或真实账号测试。

**已有工程如何复用**：复用团队 M04 v0.1.3 的快照 CLI 和库（只调整库的依赖导入路径）（契约 1.2.0），没有重写 YAML 解析或不可变存储。新增 restore、EVAL 回执读取适配器、可执行入门示例及离线冒烟测试。评分器本体未附带，因原件明确没有授予其公共分发许可。已经拥有 M04-EVAL v0.1.0 的用户可使用独立保管的固定回执哈希接入其 receipt.json 与 score.json，见 SKILL.md。其固定输出对照不表示哪版提示词更好。

**限制**：仅作合成演示；凭据检查是启发式，不要输入真实数据；snapshot 有恶劣输入、文件系统错误等边界，见 SNAPSHOT-CONTRACT.md。恢复核原始字节的外部固定哈希和版本 ref，不替代全库审计，不承诺恶意并发、掉电或网络文件系统可靠。失败返回固定 JSON，无实际调用者身份认证。Windows 和实际宿主尚待独立验证，不能视作通过。建议使用支持硬链接的本地 NTFS，并确认 ACL；POSIX 权限位不等于 Windows ACL。MCP 真宿主未测试。详见 mod.json、PROVENANCE.md、THIRD-PARTY-NOTICES.md。

许可仅覆盖此运行目录中有权公开的项目自有实现；vendor/yaml 保留原 ISC 许可。参见 LICENSE 与 THIRD-PARTY-NOTICES.md。
