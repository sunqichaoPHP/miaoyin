"""
妙音克隆 (MiaoYin Clone) - FastAPI 后端服务
提供 REST API 接口，支持文本转语音与语音克隆功能。
"""

import os
import uuid
import time
import hashlib
import asyncio
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf
import librosa
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from .tts_engine import TTSEngine
from .voice_cloner_ov import OpenVoiceCloner


def load_audio_safe(file_path, sr=22050, mono=True):
    """安全加载音频文件，自动处理 webm 等非标准格式"""
    ext = os.path.splitext(str(file_path))[1].lower()

    # 优先使用 pydub + ffmpeg 处理非标准格式（webm, ogg 等）
    if ext in ('.webm', '.ogg', '.opus', '.m4a', '.aac', '.flac'):
        try:
            from pydub import AudioSegment
            audio_seg = AudioSegment.from_file(str(file_path), format=ext.lstrip('.'))
            if audio_seg.channels > 1 and mono:
                audio_seg = audio_seg.set_channels(1)
            if audio_seg.frame_rate != sr:
                audio_seg = audio_seg.set_frame_rate(sr)
            samples = np.array(audio_seg.get_array_of_samples(), dtype=np.float32)
            # 归一化到 [-1, 1] 范围
            max_val = float(1 << (8 * audio_seg.sample_width - 1))
            samples = samples / max_val
            return samples, sr
        except Exception as e:
            logger.warning(f"pydub 加载 {ext} 失败: {e}，尝试 librosa")

    # 使用 librosa 加载（支持 wav, mp3 等常见格式）
    try:
        audio, sample_rate = librosa.load(str(file_path), sr=sr, mono=mono)
        return audio, sample_rate
    except Exception:
        pass

    # 最后回退到 pydub
    try:
        from pydub import AudioSegment
        audio_seg = AudioSegment.from_file(str(file_path), format=ext.lstrip('.'))
        if audio_seg.channels > 1 and mono:
            audio_seg = audio_seg.set_channels(1)
        if audio_seg.frame_rate != sr:
            audio_seg = audio_seg.set_frame_rate(sr)
        samples = np.array(audio_seg.get_array_of_samples(), dtype=np.float32)
        max_val = float(1 << (8 * audio_seg.sample_width - 1))
        samples = samples / max_val
        return samples, sr
    except Exception as e:
        raise ValueError(f"无法加载音频文件 (格式不支持: {ext}): {e}")


# ============= 日志与重试 =============
logger = logging.getLogger("miaoyin")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


async def retry_async(func, *args, max_retries: int = 2, delay: float = 1.0,
                      label: str = "操作", **kwargs):
    """
    异步重试包装器。

    对可能因瞬时问题（GPU 内存、模型加载竞争等）失败的操作进行重试。
    仅对非 ValueError（参数错误）重试。

    Args:
        func: 可 await 的函数或普通函数
        max_retries: 最大重试次数（不含首次）
        delay: 重试间隔（秒）
        label: 操作名称（用于日志）
    """
    last_exc = None
    for attempt in range(max_retries + 1):
        try:
            result = func(*args, **kwargs)
            if asyncio.iscoroutine(result):
                result = await result
            if attempt > 0:
                logger.info(f"[{label}] 第 {attempt} 次重试成功")
            return result
        except ValueError:
            # 参数错误不重试
            raise
        except Exception as e:
            last_exc = e
            if attempt < max_retries:
                logger.warning(f"[{label}] 第 {attempt + 1} 次失败: {e}，{delay}s 后重试...")
                await asyncio.sleep(delay)
            else:
                logger.error(f"[{label}] 重试 {max_retries} 次后仍失败: {e}")
    raise last_exc

# ============= 配置 =============
BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / 'uploads'
OUTPUT_DIR = BASE_DIR / 'outputs'
STATIC_DIR = Path(__file__).resolve().parent / 'static'

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# ============= 应用初始化 =============
app = FastAPI(
    title="妙音克隆 MiaoYin Clone",
    description="基于 WORLD 声码器与 MeloTTS 的语音克隆系统",
    version="1.0.0",
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载静态文件目录
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
# 挂载输出目录（供前端访问生成的音频）
app.mount("/outputs", StaticFiles(directory=str(OUTPUT_DIR)), name="outputs")

# ============= 引擎初始化 =============
print("=" * 50, flush=True)
print("🎵 妙音克隆 (MiaoYin Clone) v1.0.0", flush=True)
print("=" * 50, flush=True)

tts_engine = None
voice_cloner = None
download_lock = asyncio.Lock()


async def get_tts_engine() -> TTSEngine:
    """延迟初始化 TTS 引擎"""
    global tts_engine
    if tts_engine is None:
        async with download_lock:
            if tts_engine is None:
                tts_engine = TTSEngine(device='auto')
    return tts_engine


async def get_voice_cloner() -> OpenVoiceCloner:
    """延迟初始化语音克隆器（基于 OpenVoice 深度学习模型）"""
    global voice_cloner
    if voice_cloner is None:
        async with download_lock:
            if voice_cloner is None:
                voice_cloner = OpenVoiceCloner(device='auto')
    return voice_cloner


# ============= API 路由 =============

@app.get("/", response_class=HTMLResponse)
async def index():
    """首页"""
    html_path = STATIC_DIR / 'index.html'
    if html_path.exists():
        return html_path.read_text(encoding='utf-8')
    return HTMLResponse("<h1>妙音克隆 - 首页加载失败</h1>", status_code=500)


@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {
        "status": "ok",
        "service": "妙音克隆 MiaoYin Clone",
        "version": "1.0.0",
    }


@app.get("/api/speakers")
async def list_speakers(language: str = "zh"):
    """获取可用音色列表"""
    engine = await get_tts_engine()
    speakers = engine.get_speakers(language)
    return {
        "language": language,
        "speakers": [{"id": k, "name": v} for k, v in speakers.items()],
    }


@app.post("/api/tts")
async def text_to_speech(
    text: str = Form(..., description="要合成的文本"),
    language: str = Form("auto", description="语言 (zh/en/auto)"),
    speaker_id: int = Form(0, description="音色 ID"),
    speed: float = Form(1.0, description="语速 (0.5-2.0)"),
):
    """
    纯文本转语音（不含音色克隆）
    """
    if not text or len(text.strip()) == 0:
        raise HTTPException(status_code=400, detail="请输入要合成的文本")

    if len(text) > 2000:
        raise HTTPException(status_code=400, detail="文本长度不能超过 2000 字")

    engine = await get_tts_engine()

    # 自动检测语言
    if language == 'auto':
        language = TTSEngine.detect_language(text)

    if language not in TTSEngine.SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=400, detail=f"不支持的语言: {language}")

    # 生成唯一文件名
    file_id = uuid.uuid4().hex[:12]
    output_path = OUTPUT_DIR / f"tts_{file_id}.wav"

    try:
        audio, sr = await retry_async(
            engine.synthesize,
            text=text,
            language=language,
            speaker_id=speaker_id,
            speed=speed,
            max_retries=2,
            delay=1.0,
            label="TTS合成",
        )
        sf.write(str(output_path), audio, sr)
    except Exception as e:
        import traceback
        logger.error(f"语音合成失败: {type(e).__name__}: {e}\n{traceback.format_exc()}")
        detail = str(e) or type(e).__name__
        raise HTTPException(status_code=500, detail=f"语音合成失败: {detail}")

    return {
        "success": True,
        "file_id": file_id,
        "audio_url": f"/outputs/tts_{file_id}.wav",
        "language": language,
        "text": text,
    }


@app.post("/api/clone")
async def clone_voice(
    text: str = Form(..., description="要说的文本"),
    ref_audio: UploadFile = File(..., description="参考音频（要克隆的音色）"),
    language: str = Form("auto", description="语言 (zh/en/auto)"),
    speaker_id: int = Form(0, description="基础音色 ID"),
    speed: float = Form(1.0, description="语速 (0.5-2.0)"),
    blend_strength: float = Form(0.7, description="克隆强度 (0.0-1.0)"),
    pitch_shift: float = Form(0.0, description="音高偏移 (-12~12 半音)"),
):
    """
    语音克隆：输入文本 + 参考音频 → 克隆后的语音

    处理流程：
    1. 上传参考音频 → 提取音色特征
    2. 文本 → MeloTTS 合成基础语音
    3. WORLD 声码器 → 音色转换
    4. 返回克隆后的音频
    """
    if not text or len(text.strip()) == 0:
        raise HTTPException(status_code=400, detail="请输入要合成的文本")

    if len(text) > 2000:
        raise HTTPException(status_code=400, detail="文本长度不能超过 2000 字")

    # 参数范围限制
    blend_strength = max(0.0, min(1.0, blend_strength))
    pitch_shift = max(-12.0, min(12.0, pitch_shift))
    speed = max(0.5, min(2.0, speed))

    # 保存参考音频
    ref_ext = os.path.splitext(ref_audio.filename or "audio.wav")[1] or ".wav"
    file_id = uuid.uuid4().hex[:12]
    ref_path = UPLOAD_DIR / f"ref_{file_id}{ref_ext}"
    tts_path = OUTPUT_DIR / f"tts_raw_{file_id}.wav"
    output_path = OUTPUT_DIR / f"cloned_{file_id}.wav"

    try:
        # 保存上传的参考音频
        ref_content = await ref_audio.read()
        with open(ref_path, 'wb') as f:
            f.write(ref_content)

        # 自动检测语言
        if language == 'auto':
            language = TTSEngine.detect_language(text)

        # TTS 合成基础语音（带重试）
        engine = await get_tts_engine()
        tts_audio, tts_sr = await retry_async(
            engine.synthesize,
            text=text,
            language=language,
            speaker_id=speaker_id,
            speed=speed,
            max_retries=2,
            delay=1.0,
            label="TTS合成",
        )

        # 保存原始 TTS 音频
        sf.write(str(tts_path), tts_audio, tts_sr)

        # 加载参考音频用于音色提取
        ref_audio_np, _ = load_audio_safe(str(ref_path), sr=22050, mono=True)

        # 检查参考音频最小时长
        ref_duration = len(ref_audio_np) / 22050
        if ref_duration < 0.5:
            raise HTTPException(status_code=400, detail=f"参考音频过短 ({ref_duration:.1f}s)，请录制至少 0.5 秒")

        logger.info(f"参考音频加载成功: {len(ref_audio_np)} 样本, {ref_duration:.1f}s")

        # 语音克隆（OpenVoice 深度学习方案，带重试）
        cloner = await get_voice_cloner()
        logger.info(f"开始音色转换: TTS {len(tts_audio)} 样本, 参考 {len(ref_audio_np)} 样本")
        cloned_audio = await retry_async(
            cloner.clone_voice,
            tts_audio=tts_audio,
            ref_audio=ref_audio_np,
            tts_sr=tts_sr,
            ref_sr=22050,
            max_retries=1,
            delay=1.0,
            label="音色转换",
        )

        # 保存克隆后的音频（OpenVoice 输出为 22050 Hz）
        sf.write(str(output_path), cloned_audio, OpenVoiceCloner.OUTPUT_SAMPLE_RATE)

        # 音色特征分析（WORLD 声码器提取 F0 统计量）
        profile = cloner.compute_voice_profile(ref_audio_np)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"音频处理失败: {str(e)}")
    except Exception as e:
        import traceback
        logger.error(f"克隆失败: {type(e).__name__}: {e}\n{traceback.format_exc()}")
        detail = str(e) or type(e).__name__
        raise HTTPException(status_code=500, detail=f"克隆失败: {detail}")

    return {
        "success": True,
        "file_id": file_id,
        "cloned_audio_url": f"/outputs/cloned_{file_id}.wav",
        "tts_audio_url": f"/outputs/tts_raw_{file_id}.wav",
        "language": language,
        "text": text,
        "voice_profile": {
            "pitch_hz": profile.get('pitch_hz'),
            "pitch_range": profile.get('pitch_range'),
            "pitch_mean_hz": profile.get('pitch_mean_hz'),
            "pitch_min_hz": profile.get('pitch_min_hz'),
            "pitch_max_hz": profile.get('pitch_max_hz'),
            "duration_seconds": profile.get('duration_seconds', 0),
            "model": profile.get('model', 'OpenVoice'),
        },
        "params": {
            "blend_strength": blend_strength,
            "pitch_shift": pitch_shift,
            "speed": speed,
        },
    }


@app.post("/api/analyze-voice")
async def analyze_voice(
    ref_audio: UploadFile = File(..., description="要分析的参考音频"),
):
    """
    分析参考音频的音色特征
    """
    ref_ext = os.path.splitext(ref_audio.filename or "audio.wav")[1] or ".wav"
    file_id = uuid.uuid4().hex[:12]
    ref_path = UPLOAD_DIR / f"analyze_{file_id}{ref_ext}"

    try:
        ref_content = await ref_audio.read()
        with open(ref_path, 'wb') as f:
            f.write(ref_content)

        ref_audio_np, _ = load_audio_safe(str(ref_path), sr=22050, mono=True)
        cloner = await get_voice_cloner()
        profile = cloner.compute_voice_profile(ref_audio_np)

    except Exception as e:
        import traceback
        logger.error(f"音频分析失败: {type(e).__name__}: {e}\n{traceback.format_exc()}")
        detail = str(e) or type(e).__name__
        raise HTTPException(status_code=500, detail=f"音频分析失败: {detail}")

    return {
        "success": True,
        "file_id": file_id,
        "profile": {
            "pitch_mean_hz": profile.get('pitch_mean_hz'),
            "pitch_min_hz": profile.get('pitch_min_hz'),
            "pitch_max_hz": profile.get('pitch_max_hz'),
            "duration_seconds": profile.get('duration_seconds', 0),
            "sample_rate": profile.get('sample_rate'),
            "model": profile.get('model', 'OpenVoice'),
        },
    }


# ============= 启动入口 =============

def start():
    """启动服务"""
    import uvicorn
    print("=" * 50, flush=True)
    print("🎵 妙音克隆服务已就绪", flush=True)
    print("📍 访问地址: http://127.0.0.1:8000", flush=True)
    print("📖 API 文档: http://127.0.0.1:8000/docs", flush=True)
    print("=" * 50, flush=True)
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
        log_level="info",
    )


if __name__ == '__main__':
    start()
