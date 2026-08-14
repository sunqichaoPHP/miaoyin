#!/usr/bin/env python3
"""妙音克隆 - 启动脚本"""
import sys
import os

# 设置 HuggingFace 镜像（国内加速），用于下载 BERT 等模型
os.environ.setdefault('HF_ENDPOINT', 'https://hf-mirror.com')

# Add MeloTTS to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'MeloTTS'))

from app.main import start

if __name__ == '__main__':
    start()
