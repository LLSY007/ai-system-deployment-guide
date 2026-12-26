# Mac 本机一键离线部署指南（1 分钟完成）

本指南适用于 macOS（支持 Apple 芯片 MacBook），全程离线运行、**不需要联网、不需要额外 API 密钥、不安装任何第三方依赖**。

## 一键部署步骤

1. 双击解压本压缩包，打开终端（Terminal），进入解压后的文件夹：
   ```bash
   cd 解压后的文件夹路径
   ```
2. 执行一键部署脚本：
   ```bash
   bash setup_mac.sh
   ```
3. 脚本会自动完成 4 件事：
   - 检查本机 Python 版本（要求 3.9 及以上）；
   - 在当前目录下创建干净的独立虚拟环境 `.venv`（不污染你的系统 Python）；
   - 离线安装经过独立验收的 `fde_layer1_gateway-1.2.0rc2-py3-none-any.whl`；
   - 自动释放宿主套件到 `./my-fde-host-kit` 并打印版本号自检。

## 安装完成后怎么用

* **查看工具版本**：
  ```bash
  ./.venv/bin/fde-gateway --version
  ```
* **如果你同时想用桌面智能体客户端（如 DeepSeek Harness / Claude Code / Cursor）**：
  直接把生成的 `./my-fde-host-kit` 目录挂载给客户端，并让它调用 `./.venv/bin/fde-gateway` 即可。
* **跑一遍本地全量 56 项测试验证本机兼容性（可选）**：
  ```bash
  cd gateway_src
  ../.venv/bin/python -m unittest discover -s tests -v
  ```
