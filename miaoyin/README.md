# 🎵 妙音克隆 (MiaoYin Clone)

> 基于 WORLD 声码器的 AI 语音克隆系统 — 让任何声音说出你想说的话

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10+-green.svg)](https://www.python.org/)

## ✨ 特性

- 🎤 **语音克隆**：上传一段参考音频，让 AI 用这个声音朗读任意文本
- 🔊 **文字转语音**：内置多种中文音色，无需克隆即可合成语音
- 🎛️ **精细控制**：支持克隆强度、音高偏移、语速等参数的实时调节
- 📊 **音色分析**：自动分析参考音频的基频、音高范围等声学特征
- 🎨 **中文原生 UI**：专为中文用户设计的交互界面，简洁美观
- ⚡ **轻量高效**：基于信号处理技术，无需 GPU 也能运行

## 🔬 技术原理

妙音克隆采用与传统深度学习方案不同的技术路线：

```
参考音频 → WORLD 声码器分析 → 提取声学特征（F0·频谱包络）
                              ↓
目标文本 → MeloTTS 合成 → 基础语音 → WORLD 声码器转换 → 克隆语音
```

### 核心技术栈

| 模块 | 技术 | 说明 |
|------|------|------|
| 音色提取 | WORLD 声码器 | DIO + StoneMask F0 提取、CheapTrick 频谱分析 |
| 语音合成 | MeloTTS | 多说话人中文 TTS 引擎 |
| 音色转换 | 特征映射 | 基于声学统计量的 F0 缩放 & 频谱包络混合 |
| Web 后端 | FastAPI | 高性能异步 REST API |
| Web 前端 | 原生 HTML/CSS/JS | 无框架依赖，极致轻量 |

### 与 OpenVoice 的区别

| 维度 | OpenVoice | 妙音克隆 |
|------|-----------|----------|
| 音色转换方案 | 深度学习 ToneColorConverter | WORLD 声码器信号处理 |
| 前端框架 | Gradio (Python) | 原生 HTML/CSS/JS |
| 语言支持 | 中英文 | 中文优先，中英文 |
| UI 设计 | 英文界面 | 全中文原创设计 |
| 架构 | 单文件 Gradio App | FastAPI 前后端分离 |

## 🚀 快速开始

### 环境要求

- Python 3.10+
- macOS / Linux / Windows
- （可选）CUDA GPU 加速

### 安装

```bash
# 克隆项目
git clone https://github.com/yourusername/miaoyin.git
cd miaoyin

# 安装 MeloTTS
git clone https://github.com/myshell-ai/MeloTTS.git
cd MeloTTS && pip install -e . && cd ..

# 安装依赖
pip install -r requirements.txt
```

### 启动

```bash
# 方式一：使用启动脚本
bash run.sh

# 方式二：直接运行
python -m app.main
```

启动后访问：**http://127.0.0.1:8000**

## 📖 使用指南

### 语音克隆

1. 在「要说的文本」中输入你想让克隆声音朗读的内容
2. 上传一段 3-15 秒的参考音频（建议为清晰人声）
3. （可选）调整高级参数：
   - **克隆强度**：控制音色转换的程度，50%-80% 效果最佳
   - **音高偏移**：微调输出音高，正数升高，负数降低
   - **语速**：控制朗读速度
   - **基础音色**：选择 TTS 底层音色
4. 点击「开始克隆」，等待生成
5. 试听并下载克隆后的语音

### 文字转语音

1. 切换到「文字转语音」面板
2. 输入文本，选择音色和语速
3. 点击「生成语音」

## 📁 项目结构

```
miaoyin/
├── app/
│   ├── __init__.py          # 包初始化
│   ├── main.py              # FastAPI 应用入口 & REST API
│   ├── tts_engine.py        # TTS 引擎封装 (MeloTTS)
│   ├── voice_cloner.py      # 语音克隆引擎 (WORLD 声码器)
│   └── static/
│       ├── index.html       # 前端页面
│       ├── css/
│       │   └── style.css    # 样式
│       └── js/
│           └── app.js       # 交互逻辑
├── uploads/                  # 参考音频上传目录
├── outputs/                  # 生成音频输出目录
├── requirements.txt          # Python 依赖
├── run.sh                    # 启动脚本
└── README.md                 # 项目说明
```

## 🔌 API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/speakers` | GET | 获取可用音色列表 |
| `/api/tts` | POST | 纯文本转语音 |
| `/api/clone` | POST | 语音克隆（文本 + 参考音频） |
| `/api/analyze-voice` | POST | 分析参考音频音色特征 |

详细文档请访问：http://127.0.0.1:8000/docs

## 📄 开源协议

MIT License — 可自由使用、修改和分发。

## 🙏 致谢

- [MeloTTS](https://github.com/myshell-ai/MeloTTS) - 高质量中文 TTS 引擎
- [WORLD](https://github.com/mmorise/World) - 声码器分析合成系统
- [pyworld](https://github.com/JeremyCCHsu/Python-Wrapper-for-World-Vocoder) - WORLD 的 Python 封装

---

**妙音克隆** — 让声音克隆触手可及 🎵
