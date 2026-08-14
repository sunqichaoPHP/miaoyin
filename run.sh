#!/bin/bash
# 妙音克隆 (MiaoYin Clone) - 启动脚本
# 用法: cd miaoyin && bash run.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV_DIR="$SCRIPT_DIR/../OpenVoice/.venv"

echo "=========================================="
echo "  🎵 妙音克隆 (MiaoYin Clone) v1.0.0"
echo "=========================================="
echo ""

# 检查虚拟环境
if [ ! -d "$VENV_DIR" ]; then
    echo "❌ 虚拟环境未找到: $VENV_DIR"
    echo "   请先运行 OpenVoice 的环境安装"
    exit 1
fi

# 检查 MeloTTS
if [ ! -d "$SCRIPT_DIR/../MeloTTS/melo" ]; then
    echo "❌ MeloTTS 未找到，请确保 MeloTTS 已安装"
    exit 1
fi

cd "$SCRIPT_DIR"

# 使用 HuggingFace 镜像加速（国内用户）
export HF_ENDPOINT="${HF_ENDPOINT:-https://hf-mirror.com}"

echo "📦 使用虚拟环境: $VENV_DIR"
echo "🌐 启动服务..."
echo ""
echo "   访问地址: http://127.0.0.1:8000"
echo "   API 文档: http://127.0.0.1:8000/docs"
echo ""

exec $VENV_DIR/bin/python3 start_server.py
