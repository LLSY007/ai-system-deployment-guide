#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo ">>> [1/4] 检查 Python 3.9+ 环境..."
if ! command -v python3 >/dev/null 2>&1; then
  echo "错误：未找到 python3，请先在 Mac 安装 Python 3.9 及以上版本。"
  exit 1
fi
python3 -c 'import sys; assert sys.version_info >= (3, 9), f"需要 Python 3.9+，当前为 {sys.version}"'
python3 --version

echo ">>> [2/4] 创建隔离虚拟环境 .venv ..."
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

echo ">>> [3/4] 离线安装已验收的 RC2 安装包..."
WHL_FILE="$(ls wheels/fde_layer1_gateway-1.2.0rc2-*.whl | head -n 1)"
./.venv/bin/python -m pip install --no-deps --no-index --force-reinstall "$WHL_FILE"

echo ">>> [4/4] 释放宿主套件并执行版本自检..."
./.venv/bin/fde-gateway --version
./.venv/bin/fde-gateway init-host --target ./my-fde-host-kit

echo ""
echo "部署完成！常用入口："
echo "  - 命令行工具：./.venv/bin/fde-gateway --help"
echo "  - 宿主套件目录：./my-fde-host-kit"
echo "  - 可选跑本机全量自检：cd gateway_src && ../.venv/bin/python -m unittest discover -s tests -v"
