# 开发候选 v0.1.1 实测记录

本次只改变版本、许可和依赖公告，增加本目录 .gitignore 和独立 CI；保留 v0.1.0 核心 CLI、宿主适配器、固定合成用例、接口不变。
- 历史 v0.1.0：macOS arm64 Node v24.21.0，两次离线 25/25 通过。旧私有 M03 v0.1.1 的 32/32 验收不是本候选结果。
- v0.1.1：实际测试结果见下方；没有真实读者、事实或产品发布验收。
- Windows 与本发布候选的 Mac CI 尚未运行，标签 NOT_TESTED；须查看对应提交的 workflow 两个标准 runner 状态。CI 不代替真实宿主或人工验收。
- 独立 Actions workflow 仅限指定公开仓及开发分支/对应 PR 路径，10 分钟上限、只读权限、无 artifact/cache/API 模型调用。依据 2027-01-01 打开的官方 [计费条款](https://docs.github.com/en/actions/concepts/billing-and-usage)、[标准运行器说明](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job)，公共仓标准运行器免费；私仓不运行本 CI。原 `.github/workflows/ci.yml` 仍是既有主线 Python CI，不改动。
- 原始基线 commit：c1dbdea02ff854f652cf4cd51280684de1c06426。新增文件树，不合并 main；最终审核人检查跨平台结果。

本轮 v0.1.1 在 Linux x86_64 (Node v24.24.0, npm 11.21.3) 通过 npm ci --offline --ignore-scripts --no-audit --no-fund 与 node --test tests/queue.test.cjs：25/25（退出0）。首次缺少缓存，经免费 npm registry 获取锁定包后，再次离线安装。7 个版权文件与同版安装包逐字节比较。Git Data API 返回基线 tree eb4d4278d80a6ecf3ae2cbe82eca51ba063d3770。YAML 经本地解析及限制字段检查；不是 Actions 已运行的凭证。
