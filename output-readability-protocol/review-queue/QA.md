# 开发候选 v0.1.1 实测记录

本次只改变版本、许可和依赖公告，增加本目录 .gitignore 和独立 CI；保留 v0.1.0 核心 CLI、宿主适配器、固定合成用例、接口不变。
- 历史 v0.1.0：macOS arm64 Node v24.21.0，两次离线 25/25 通过。旧私有 M03 v0.1.1 的 32/32 验收不是本候选结果。
- v0.1.1：实际测试结果见下方；没有真实读者、事实或产品发布验收。
- Windows 与本发布候选的 Mac CI 尚未运行，标签 NOT_TESTED；须查看对应提交的 workflow 两个标准 runner 状态。CI 不代替真实宿主或人工验收。
- 独立 Actions workflow 仅限指定公开仓及开发分支/对应 PR 路径，10 分钟上限、只读权限、无 artifact/cache/API 模型调用。依据 2027-01-01 打开的官方 [计费条款](https://docs.github.com/en/actions/concepts/billing-and-usage)、[标准运行器说明](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job)，公共仓标准运行器免费；私仓不运行本 CI。原 `.github/workflows/ci.yml` 仍是既有主线 Python CI，不改动。
- 原始基线 commit：c1dbdea02ff854f652cf4cd51280684de1c06426。新增文件树，不合并 main；最终审核人检查跨平台结果。

本轮 v0.1.1 在 Linux x86_64 (Node v24.24.0, npm 11.21.3) 通过 npm ci --offline --ignore-scripts --no-audit --no-fund 与 node --test tests/queue.test.cjs：25/25（退出0）。首次缺少缓存，经免费 npm registry 获取锁定包后，再次离线安装。7 个版权文件与同版安装包逐字节比较。Git Data API 返回基线 tree eb4d4278d80a6ecf3ae2cbe82eca51ba063d3770。YAML 经本地解析及限制字段检查；不是 Actions 已运行的凭证。

## 跨平台 CI 首次反馈与测试夹具修正（2027-01-01）
- 开发分支原始提交 0fde418ad77e56871e62b0f76f639a5703f40aa6，GitHub Actions [首次运行](https://github.com/LLSY007/ai-system-deployment-guide/actions/runs/53101807554)；macOS 25/25 PASS；Windows job 164436255172 23/25 FAIL。不能宣布通过。
- 测试04构造 BOM/CRLF 输入时，将已含 CRLF 的 Git Windows checkout 夹具的每个 LF 替换为 CRLF，会产生 CRCRLF。CommonMark 将 CR 与 CRLF 解释为两个行结束，原行7自然变为13。测试19仅替换 LF LF 以删除 HTML 块里的空行；CRLF 夹具空行仍在，type 6 HTML block 遇空行结束，后续内容依法重新作为 Markdown 解析。问题出在用例构造，不是生产解析漏判。
- 测试04、19仅将合成输入构造前的夹具副本转为 LF，以明确生成预期 EOL；原始文件仍由既有测试01/02直接读取。新增测试26–30验证 LF/CRLF 语义一致而字节 SHA 不同、CRCRLF 不丢真实空行、HTML 后正常 Markdown 区域及其空行边界、可选本地预览与实际 CRCRLF 行号一致。原有两条关键断言未放宽，生产 CLI、宿主适配器、依赖及 MIT 许可未变。

复现与回归：在 Linux x86_64、Node v24.24.0 上，使用 Git core.autocrlf=true 的 checkout-index 生成 CRLF 工作树（ready.md 10 个 LF 均为 CRLF），未修改代码时实际23/25，失败值与 Windows 一致（13!=7、1!=0）；修正后 LF 工作树30/30，fresh CRLF 工作树经离线 npm ci 后30/30。Linux 复现不等于真实 Windows PASS；等待更新后的公共 CI 两端结果。
