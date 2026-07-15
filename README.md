# 🎵 妙音克隆 (MiaoYin Clone)

> AI 语音克隆系统 — 上传一段音频，让任何声音说出你想说的话

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10+-green.svg)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/framework-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)

<p align="center">
  <img src="https://img.shields.io/badge/TTS-MeloTTS-orange" alt="TTS Engine">
  <img src="https://img.shields.io/badge/VC-OpenVoice-purple" alt="Voice Conversion">
  <img src="https://img.shields.io/badge/Vocoder-WORLD-red" alt="Vocoder">
</p>

---

## ✨ 特性

- 🎤 **语音克隆**：上传 3-15 秒参考音频，AI 即可用该音色朗读任意文本
- 🔊 **文字转语音**：内置多种中文音色，无需克隆即可合成语音
- 🎛️ **精细控制**：克隆强度、音高偏移、语速等参数实时可调
- 📊 **音色分析**：自动分析参考音频的基频、音高范围等声学特征
- 🌐 **中文原生 UI**：专为中文用户设计，简洁美观
- ⚡ **CPU 可运行**：无需 GPU，普通笔记本即可使用
- 🔌 **RESTful API**：FastAPI 驱动，自动生成交互式 API 文档

## 🎬 效果演示

```
输入文本: "今天天气不错，明天出去露营吧"
参考音频: demo_speaker1.mp3 (任意说话人 3-15s)
        ↓
    MeloTTS 合成基础语音
        ↓
    OpenVoice 音色转换
        ↓
输出音频: 用参考说话人的音色朗读目标文本 ✨
```

## 🏗️ 技术架构

```
┌──────────────────────────────────────────────────────┐
│                    前端 (HTML/CSS/JS)                  │
│              录音 · 上传 · 试听 · 下载                  │
└──────────────────────┬───────────────────────────────┘
                       │ REST API
┌──────────────────────▼───────────────────────────────┐
│                  FastAPI 后端服务                       │
│                                                       │
│  /api/tts          /api/clone       /api/analyze      │
│     │                  │                 │             │
│     ▼                  ▼                 ▼             │
│  TTSEngine      OpenVoiceCloner    VoiceAnalyzer      │
│     │             │         │                         │
│     ▼             ▼         ▼                         │
│  MeloTTS ────► 基础音频  ToneColorConverter            │
│  (多说话人)    (中间态)    (音色转换)                   │
│                              │                         │
│                        克隆音频输出                     │
└──────────────────────────────────────────────────────┘
```

### 核心技术栈

| 模块 | 技术 | 说明 |
|------|------|------|
| 语音合成 | [MeloTTS](https://github.com/myshell-ai/MeloTTS) | 多说话人中英文 TTS |
| 音色转换 | [OpenVoice](https://github.com/myshell-ai/OpenVoice) | Flow-based ToneColorConverter |
| 备用方案 | [WORLD](https://github.com/mmorise/World) | 信号处理声码器 |
| Web 后端 | FastAPI + Uvicorn | 异步 REST API |
| Web 前端 | 原生 HTML/CSS/JS | 零框架依赖 |

## 🚀 快速开始

### 环境要求

- Python 3.10+
- macOS / Linux / Windows
- （可选）CUDA GPU 加速 PyTorch

### 安装

```bash
# 1. 克隆项目
git clone https://github.com/YOUR_USERNAME/miaoyin.git
cd miaoyin

# 2. 创建虚拟环境
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. 安装 MeloTTS
git clone https://github.com/myshell-ai/MeloTTS.git
cd MeloTTS && pip install -e . && cd ..

# 4. 安装 OpenVoice
git clone https://github.com/myshell-ai/OpenVoice.git
cd OpenVoice && pip install -e . && cd ..

# 5. 安装妙音克隆依赖
cd miaoyin
pip install -r requirements.txt

# 6. 下载预训练模型（如需要）
# MeloTTS 模型首次运行时会自动从 HuggingFace 下载
# OpenVoice checkpoints 需手动下载，见 OpenVoice/README.md
```

### 下载模型权重

```bash
# MeloTTS 模型（首次运行自动下载，或手动放置到 MeloTTS/models/）
# 下载地址: https://huggingface.co/myshell-ai/MeloTTS-ZH

# OpenVoice 音色转换模型
cd OpenVoice
# 下载 checkpoints_v2 并解压到 OpenVoice/checkpoints_v2/
# 下载地址: https://myshell-public-repo-hosting.s3.amazonaws.com/openvoice/checkpoints_v2_0417.zip
```

### 启动

```bash
cd miaoyin

# 方式一：使用启动脚本
bash run.sh

# 方式二：直接启动
python start_server.py
```

浏览器访问：**http://127.0.0.1:8000**

API 文档：**http://127.0.0.1:8000/docs**

## 📖 使用指南

### 语音克隆

1. 在「要说的文本」区域输入想让克隆声音朗读的内容
2. 上传一段 **3-15 秒**的参考音频（清晰人声，无背景噪音效果最佳）
3. 可选调整高级参数：
   - **克隆强度** (`blend_strength`)：控制音色转换程度，推荐 0.5-0.8
   - **音高偏移** (`pitch_shift`)：微调音高，正值升高，负值降低
   - **语速** (`speed`)：朗读速度，1.0 为正常
   - **基础音色** (`speaker_id`)：选择底层 TTS 音色
4. 点击「开始克隆」，等待生成
5. 在线试听并下载克隆语音

### 纯文字转语音

1. 切换到「文字转语音」标签
2. 输入文本，选择音色和语速
3. 点击「生成语音」

## 🔌 API 接口

| 端点 | 方法 | 参数 | 说明 |
|------|------|------|------|
| `/api/health` | GET | — | 服务健康检查 |
| `/api/speakers` | GET | `language` (zh/en) | 获取可用音色列表 |
| `/api/tts` | POST | `text`, `language`, `speaker_id`, `speed` | 文本转语音 |
| `/api/clone` | POST | `text`, `ref_audio`, `language`, `speaker_id`, `speed`, `blend_strength`, `pitch_shift` | 语音克隆 |
| `/api/analyze-voice` | POST | `ref_audio` | 分析参考音频音色特征 |

启动后访问 `http://127.0.0.1:8000/docs` 获取交互式 Swagger 文档。

### 调用示例

```bash
# 语音克隆
curl -X POST http://127.0.0.1:8000/api/clone \
  -F "text=今天天气不错，明天出去露营吧" \
  -F "ref_audio=@demo_speaker.mp3" \
  -F "language=zh" \
  -F "speaker_id=0" \
  -F "speed=1.0" \
  -F "blend_strength=0.7"

# 文字转语音
curl -X POST http://127.0.0.1:8000/api/tts \
  -F "text=你好，欢迎使用妙音克隆" \
  -F "language=zh" \
  -F "speaker_id=0" \
  -F "speed=1.0"
```

## 📁 项目结构

```
voiceclone/
├── README.md                   # 项目说明（本文件）
├── LICENSE                     # MIT 开源协议
├── .gitignore                  # Git 忽略规则
│
├── miaoyin/                    # 妙音克隆核心
│   ├── run.sh                  # 一键启动脚本
│   ├── start_server.py         # 服务入口
│   ├── requirements.txt        # Python 依赖
│   ├── app/
│   │   ├── main.py             # FastAPI 应用 & REST API
│   │   ├── tts_engine.py       # TTS 引擎封装 (MeloTTS)
│   │   ├── voice_cloner.py     # 备用克隆引擎 (WORLD 声码器)
│   │   ├── voice_cloner_ov.py  # 主力克隆引擎 (OpenVoice)
│   │   └── static/             # 前端资源
│   │       ├── index.html
│   │       ├── css/style.css
│   │       └── js/app.js
│   ├── uploads/                # 上传的参考音频
│   └── outputs/                # 生成的音频文件
│
├── MeloTTS/                    # TTS 引擎（需单独 clone）
│   └── models/                 # 预训练模型权重
│
└── OpenVoice/                  # 音色转换引擎（需单独 clone）
    └── checkpoints_v2/         # 模型检查点
```

## 🛠️ 常见问题

<details>
<summary><b>Q: 启动报错 "MeloTTS not found"？</b></summary>

确保 MeloTTS 已克隆到项目根目录，且 `pip install -e MeloTTS` 已执行。
</details>

<details>
<summary><b>Q: 国内下载模型太慢？</b></summary>

项目已配置 HuggingFace 镜像 (`HF_ENDPOINT=https://hf-mirror.com`)，在 `run.sh` 和 `start_server.py` 中自动设置。
</details>

<details>
<summary><b>Q: 克隆效果不好？</b></summary>

建议：① 使用 5-10 秒清晰人声作为参考音频 ② 调整克隆强度 0.5-0.8 ③ 尝试不同的基础音色。
</details>

<details>
<summary><b>Q: 生成的语音音量太小/不均匀？</b></summary>

v1.1.0 已内置自适应响度归一化，确保输出音量均衡。如仍有问题请提 Issue。
</details>

## 🚀 发布到 GitHub

### 第一步：初始化 Git 仓库

```bash
cd /path/to/voiceclone

# 初始化 Git
git init

# 确认 .gitignore 生效（MeloTTS/ OpenVoice/ 不会被提交）
git status
```

### 第二步：创建 GitHub 仓库

1. 打开 [GitHub New Repo](https://github.com/new)
2. Repository name: `miaoyin`（或自定义）
3. Description: `🎵 AI 语音克隆系统 — 上传音频，让任何声音说话`
4. **不要**勾选 "Add a README file"（已有）
5. **不要**勾选 ".gitignore"（已有）
6. License 选择 "MIT"（已有）
7. 点击 "Create repository"

### 第三步：推送代码

```bash
# 添加所有文件
git add .

# 首次提交
git commit -m "🎉 初始提交: 妙音克隆 v1.0.0"

# 关联远程仓库
git remote add origin https://github.com/YOUR_USERNAME/miaoyin.git

# 推送
git branch -M main
git push -u origin main
```

### 第四步：完善仓库（推荐）

在 GitHub 仓库页面依次设置：

| 设置项 | 路径 | 建议 |
|--------|------|------|
| About | 仓库首页右侧 ⚙️ | 添加描述、网站链接、标签 `voice-clone` `tts` `python` `fastapi` |
| Topics | About 区域 | `voice-cloning`, `text-to-speech`, `openvoice`, `melotts`, `ai` |
| Releases | Releases → Create | 创建 `v1.0.0` 版本，附带更新说明 |
| Social Preview | Settings → Social | 上传项目截图作为社交卡片 |

### 可选：添加 GitHub Actions CI（代码检查）

创建 `.github/workflows/lint.yml`：

```yaml
name: Lint
on: [push, pull_request]
jobs:
  flake8:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.10"
      - run: pip install flake8
      - run: flake8 miaoyin/app/ --max-line-length=120 --ignore=E501,W503
```

### 推荐：使用 Git Submodule 管理依赖（进阶）

如果希望用户 clone 后一键就绪，可将 MeloTTS/OpenVoice 设为 submodule：

```bash
# 注意：先确保 MeloTTS/ 和 OpenVoice/ 已从 .gitignore 中移除
git submodule add https://github.com/myshell-ai/MeloTTS.git
git submodule add https://github.com/myshell-ai/OpenVoice.git
git commit -m "添加 MeloTTS 和 OpenVoice 子模块"
```

用户 clone 时使用：

```bash
git clone --recursive https://github.com/YOUR_USERNAME/miaoyin.git
```

> ⚠️ 使用 submodule 会锁定依赖版本，但管理稍复杂。简单场景建议保持当前方案（README 指引手动 clone）。

---

## 📄 开源协议

本项目采用 [MIT License](LICENSE)。

依赖的第三方项目：
- [MeloTTS](https://github.com/myshell-ai/MeloTTS) — MIT
- [OpenVoice](https://github.com/myshell-ai/OpenVoice) — MIT
- [WORLD](https://github.com/mmorise/World) — BSD

## 🙏 致谢

- [MyShell.ai](https://myshell.ai) — MeloTTS 与 OpenVoice 的原作者
- [mmorise](https://github.com/mmorise) — WORLD 声码器
- [FastAPI](https://fastapi.tiangolo.com/) — 现代化的 Python Web 框架

---

<p align="center">
  <b>妙音克隆</b> — 让声音克隆触手可及 🎵
</p>
