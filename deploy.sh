#!/usr/bin/env bash
# 星穹铁道剧情档案室 — 一键部署脚本 (Linux/macOS)
# 用法: bash deploy.sh
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "╔══════════════════════════════════════════════╗"
echo "║  ★ 星穹铁道剧情档案室 — 一键部署            ║"
echo "║  FastAPI + HTMX + Jinja2 · v3.0              ║"
echo "╚══════════════════════════════════════════════╝"
echo ""

# ===== 1. 检查 Python =====
echo "[1/4] 检查 Python 环境..."
if command -v python3 &>/dev/null; then
    PY=python3
elif command -v python &>/dev/null; then
    PY=python
else
    echo ""
    echo "[错误] 未找到 Python！"
    echo "请安装 Python 3.10+:"
    echo "  Ubuntu/Debian: sudo apt install python3 python3-venv python3-pip"
    echo "  macOS:         brew install python"
    echo ""
    exit 1
fi
PYVER=$($PY --version 2>&1 | awk '{print $2}')
echo "  ✓ Python $PYVER"

# ===== 2. 创建虚拟环境 =====
echo ""
echo "[2/4] 创建虚拟环境..."
if [ ! -f ".venv/bin/python" ]; then
    $PY -m venv .venv
    echo "  ✓ 虚拟环境已创建"
else
    echo "  ✓ 虚拟环境已存在"
fi

# 激活虚拟环境
source .venv/bin/activate

# ===== 3. 安装依赖 =====
echo ""
echo "[3/4] 安装依赖..."
python -m pip install --upgrade pip -q
pip install -r requirements.txt -q
echo "  ✓ 依赖安装完成"

# ===== 4. 启动服务器 =====
echo ""
echo "[4/4] 启动服务器..."
echo ""
echo "══════════════════════════════════════════════"
echo "  端口: 8615"
echo "  访问: http://localhost:8615"
echo "  按 Ctrl+C 停止"
echo "══════════════════════════════════════════════"
echo ""

# 尝试打开浏览器
if command -v xdg-open &>/dev/null; then
    xdg-open http://localhost:8615 2>/dev/null || true
elif command -v open &>/dev/null; then
    open http://localhost:8615 2>/dev/null || true
fi

# 启动服务器
exec python -m uvicorn web.server:app --host 0.0.0.0 --port 8615
