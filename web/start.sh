#!/usr/bin/env bash
# 星穹铁道剧情查看器 - FastAPI 版启动脚本
# 用法: bash web/start.sh [端口号]

set -e
PORT="${1:-8501}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(dirname "$SCRIPT_DIR")"
cd "$BASE_DIR"

echo "================================================"
echo "  ★ 星穹铁道剧情查看器 (FastAPI + HTMX)"
echo "================================================"
echo "  端口: $PORT"
echo "  访问: http://localhost:$PORT"
echo ""

# 找 Python
if [ -x "$(command -v python3)" ]; then
    PY=python3
elif [ -x "$(command -v python)" ]; then
    PY=python
else
    echo "  [ERROR] Python not found"
    exit 1
fi

# 确保依赖
$PY -c "import fastapi, uvicorn, jinja2" 2>/dev/null || {
    echo "  [INFO] 安装依赖..."
    $PY -m pip install fastapi uvicorn jinja2
}

echo "  启动中..."
exec $PY -m uvicorn web.server:app --host 0.0.0.0 --port "$PORT"
