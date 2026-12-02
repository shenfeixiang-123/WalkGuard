#!/bin/bash
# WalkGuard — double-click to start on macOS.
cd "$(dirname "$0")" || exit 1
set -e

command -v python3 >/dev/null || { echo "✗ 需要 Python 3.10+：https://www.python.org/downloads/"; read -r -p "按回车退出"; exit 1; }
command -v npm >/dev/null     || { echo "✗ 需要 Node.js 20+：https://nodejs.org"; read -r -p "按回车退出"; exit 1; }

if [ ! -d .venv ]; then
  echo "→ 创建 Python 虚拟环境…"
  python3 -m venv .venv
fi
source .venv/bin/activate

if [ ! -f .venv/.deps-ok ] || [ backend/requirements.txt -nt .venv/.deps-ok ]; then
  echo "→ 安装后端依赖…"
  pip install -q --upgrade pip
  pip install -q -r backend/requirements.txt
  touch .venv/.deps-ok
fi

if [ ! -f frontend/node_modules/.package-lock.json ] || [ frontend/package.json -nt frontend/node_modules/.package-lock.json ] \
   || [ ! -d frontend/node_modules/@fontsource-variable/plus-jakarta-sans ] || [ ! -d frontend/node_modules/maplibre-gl ]; then
  echo "→ 安装前端依赖…"
  (cd frontend && npm install)
  touch frontend/node_modules
fi

echo "→ 构建前端…"
(cd frontend && npm run build)

python run.py "$@"
