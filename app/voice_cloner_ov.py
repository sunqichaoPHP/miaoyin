"""
妙音克隆 - OpenVoice 深度学习语音克隆引擎

使用 OpenVoice 的 ToneColorConverter (ReferenceEncoder + Flow-based voice conversion)
替代 WORLD 声码器的信号处理方案，实现真正的音色克隆。

音色分析则复用 WORLD 声码器（DIO + StoneMask + CheapTrick）提取真实的
声学特征（基频统计、频谱包络等），供前端展示。

原理：
  音色转换：
    1. ReferenceEncoder 从参考音频提取 256 维说话人嵌入 (tgt_se)
    2. 同样从 TTS 音频提取源说话人嵌入 (src_se)
    3. PosteriorEncoder + Flow 将 TTS 音频编码到说话人无关的潜在空间
    4. Flow(逆) + Decoder 用目标说话人嵌入重建音频 → 音色被替换

  音色分析：
    使用 pyworld 提取 F0（基频）统计量与频谱包络均值，
    返回结构化字段供前端展示。
"""

import os
import sys
import torch
import numpy as np
import librosa
import soundfile as sf
import tempfile

# 音色分析使用 WORLD 声码器（pyworld）
try:
    import pyworld as pw
    _HAS_PYWORLD = True
except ImportError:
    _HAS_PYWORLD = False

# 添加 OpenVoice 到 Python 路径
_OPENVOICE_PATH = os.path.normpath(os.path.join(
    os.path.dirname(__file__), '..', '..', 'OpenVoice'
))
if _OPENVOICE_PATH not in sys.path:
    sys.path.insert(0, _OPENVOICE_PATH)

from openvoice.api import ToneColorConverter


class OpenVoiceCloner:
    """
    基于 OpenVoice 深度学习模型的语音克隆引擎。

    使用方法:
        cloner = OpenVoiceCloner(device='auto')
        cloned_audio = cloner.clone_voice(tts_audio, ref_audio, tts_sr=44100)
        # cloned_audio 采样率为 22050 Hz
    """

    # 模型输出采样率（固定为 22050 Hz）
    OUTPUT_SAMPLE_RATE = 22050

    def __init__(self, device: str = 'auto'):
        """
        Args:
            device: 'auto', 'cpu', 'cuda', 或 'mps'
        """
        if device == 'auto':
            if torch.cuda.is_available():
                device = 'cuda'
            elif torch.backends.mps.is_available():
                device = 'mps'
            else:
                device = 'cpu'

        self.device = device
        self._converter: ToneColorConverter | None = None
        self._loaded = False

    def _ensure_model(self):
        """延迟加载模型（首次调用时加载）"""
        if self._loaded:
            return

        base_dir = os.path.join(_OPENVOICE_PATH, 'checkpoints', 'converter')
        config_path = os.path.join(base_dir, 'config.json')
        ckpt_path = os.path.join(base_dir, 'checkpoint.pth')

        print(f"[OpenVoiceCloner] 加载 ToneColorConverter ...", flush=True)
        print(f"[OpenVoiceCloner] 设备: {self.device}", flush=True)

        self._converter = ToneColorConverter(
            config_path,
            device=self.device,
            enable_watermark=False,  # 不使用数字水印
        )
        self._converter.load_ckpt(ckpt_path)
        self._loaded = True
        print(f"[OpenVoiceCloner] 模型加载完成", flush=True)

    def _preprocess_audio(self, audio: np.ndarray, orig_sr: int) -> np.ndarray:
        """预处理音频：转单声道 + 重采样到 22050 Hz"""
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        if orig_sr != self.OUTPUT_SAMPLE_RATE:
            audio = librosa.resample(
                audio.astype(np.float64),
                orig_sr=orig_sr,
                target_sr=self.OUTPUT_SAMPLE_RATE,
            )
        return audio.astype(np.float64)

    def _extract_se_from_array(self, audio: np.ndarray) -> torch.Tensor:
        """从 numpy 音频中提取说话人嵌入向量"""
        # 保存到临时文件（ToneColorConverter.extract_se 需要文件路径）
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
            tmp_path = f.name
        sf.write(tmp_path, audio, self.OUTPUT_SAMPLE_RATE)
        try:
            se = self._converter.extract_se([tmp_path])
        finally:
            os.unlink(tmp_path)
        return se

    def clone_voice(
        self,
        tts_audio: np.ndarray,
        ref_audio: np.ndarray,
        tts_sr: int = 44100,
        ref_sr: int = 22050,
    ) -> np.ndarray:
        """
        将 TTS 音频转换为参考说话人的音色。

        Args:
            tts_audio: TTS 合成的原始音频 (numpy array)
            tts_sr:    TTS 音频的采样率（MeloTTS 默认 44100）
            ref_audio: 参考音频（要克隆的音色）
            ref_sr:    参考音频的采样率

        Returns:
            克隆后的音频 (numpy array, float32, 22050 Hz)
        """
        self._ensure_model()

        # ---- 预处理 ----
        tts_audio = self._preprocess_audio(tts_audio, tts_sr)
        ref_audio = self._preprocess_audio(ref_audio, ref_sr)

        # ---- 提取说话人嵌入 ----
        print(f"[OpenVoiceCloner] 提取参考音色特征...", flush=True)
        tgt_se = self._extract_se_from_array(ref_audio)

        print(f"[OpenVoiceCloner] 提取 TTS 音色特征...", flush=True)
        src_se = self._extract_se_from_array(tts_audio)

        # ---- 音色转换 ----
        # 保存 TTS 音频为临时文件（convert 方法需要文件路径）
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
            tts_tmp_path = f.name
        sf.write(tts_tmp_path, tts_audio, self.OUTPUT_SAMPLE_RATE)

        try:
            print(f"[OpenVoiceCloner] 执行音色转换...", flush=True)
            cloned = self._converter.convert(
                audio_src_path=tts_tmp_path,
                src_se=src_se,
                tgt_se=tgt_se,
                output_path=None,
                tau=0.3,
                message="default",
            )
        finally:
            os.unlink(tts_tmp_path)

        # ---- 滑动窗口 RMS 归一化：防止 Flow 部分坍缩导致某些片段过轻 ----
        cloned = self._normalize_loudness(cloned, self.OUTPUT_SAMPLE_RATE)

        print(f"[OpenVoiceCloner] 克隆完成! 输出采样率: {self.OUTPUT_SAMPLE_RATE} Hz", flush=True)
        return cloned.astype(np.float32)

    @staticmethod
    def _normalize_loudness(audio: np.ndarray, sr: int,
                            window_ms: int = 200,
                            max_gain: float = 8.0) -> np.ndarray:
        """
        滑动窗口 RMS 归一化，使整段音频音量更加均匀。

        Args:
            audio:      输入音频 (numpy array)
            sr:         采样率
            window_ms:  分析窗口时长 (毫秒)
            max_gain:   最大增益倍数（防止静音段被过度放大）

        Returns:
            音量均衡后的音频
        """
        window_samples = int(sr * window_ms / 1000)
        hop = max(window_samples // 4, 1)

        gains = np.zeros(len(audio), dtype=np.float64)
        weights = np.zeros(len(audio), dtype=np.float64)

        # 目标 RMS：全局 RMS，但对过短的静音段做防护
        target_rms = max(np.sqrt(np.mean(audio ** 2)), 1e-6)

        hann = np.hanning(window_samples)

        for i in range(0, len(audio) - window_samples, hop):
            window = audio[i:i + window_samples]
            rms = np.sqrt(np.mean(window ** 2))
            if rms > target_rms * 0.05:  # 跳过近乎静音的窗口
                gain = np.clip(target_rms / rms, 1.0 / max_gain, max_gain)
            else:
                gain = 1.0

            gains[i:i + window_samples] += gain * hann
            weights[i:i + window_samples] += hann

        # 处理尾部
        tail_start = len(audio) - window_samples
        if tail_start > 0:
            window = audio[tail_start:]
            rms = np.sqrt(np.mean(window ** 2))
            if rms > target_rms * 0.05:
                gain = np.clip(target_rms / rms, 1.0 / max_gain, max_gain)
            else:
                gain = 1.0
            gains[tail_start:] += gain * hann[:len(audio) - tail_start]
            weights[tail_start:] += hann[:len(audio) - tail_start]

        # 避免除零
        weights[weights < 1e-6] = 1.0
        audio = audio * (gains / weights)

        # 最终峰值归一化
        peak = np.abs(audio).max()
        if peak > 1e-6:
            audio = audio / peak * 0.95

        return audio.astype(np.float64)

    def quick_clone(
        self,
        tts_audio: np.ndarray,
        ref_audio: np.ndarray,
        tts_sr: int = 44100,
        ref_sr: int = 22050,
        **kwargs,
    ) -> np.ndarray:
        """与旧 VoiceCloner 兼容的快捷接口"""
        return self.clone_voice(tts_audio, ref_audio, tts_sr=tts_sr, ref_sr=ref_sr)

    def compute_voice_profile(self, audio: np.ndarray) -> dict:
        """
        分析参考音频的音色特征。

        使用 pyworld（WORLD 声码器）提取基频 F0 的统计量，
        以及频谱包络的均值，返回结构化字段供前端展示。
        当 pyworld 不可用时，回退为基础统计信息。

        返回字段（前端使用）：
            - pitch_mean_hz:  有声音段基频均值 (Hz)
            - pitch_min_hz:   有声音段基频最小值 (Hz)
            - pitch_max_hz:   有声音段基频最大值 (Hz)
            - pitch_range:    音高范围字符串 "min ~ max Hz"
            - pitch_hz:       同 pitch_mean_hz（前端克隆结果兼容字段）
            - duration_seconds: 音频时长 (秒)
            - sample_rate:    采样率
            - model:          分析模型标识
        """
        audio = self._preprocess_audio(audio, self.OUTPUT_SAMPLE_RATE)
        duration = len(audio) / self.OUTPUT_SAMPLE_RATE

        profile = {
            'sample_rate': self.OUTPUT_SAMPLE_RATE,
            'duration_seconds': round(duration, 1),
            'model': 'OpenVoice',
            # 兼容前端克隆结果展示
            'pitch_hz': None,
            'pitch_range': None,
            'pitch_mean_hz': None,
            'pitch_min_hz': None,
            'pitch_max_hz': None,
        }

        if not _HAS_PYWORLD:
            return profile

        try:
            audio_f64 = audio.astype(np.float64)
            # DIO 提取 F0
            f0, t = pw.dio(audio_f64, self.OUTPUT_SAMPLE_RATE, frame_period=5.0)
            # StoneMask 细化 F0
            f0 = pw.stonemask(audio_f64, f0, t, self.OUTPUT_SAMPLE_RATE)

            voiced = f0 > 1.0
            voiced_f0 = f0[voiced]
            if len(voiced_f0) == 0:
                return profile

            f0_mean = float(np.mean(voiced_f0))
            f0_min = float(np.min(voiced_f0))
            f0_max = float(np.max(voiced_f0))

            profile.update({
                'pitch_mean_hz': round(f0_mean, 1),
                'pitch_min_hz': round(f0_min, 1),
                'pitch_max_hz': round(f0_max, 1),
                'pitch_range': f"{round(f0_min, 1)} ~ {round(f0_max, 1)} Hz",
                'pitch_hz': round(f0_mean, 1),
            })
        except Exception as e:
            print(f"[OpenVoiceCloner] 音色分析失败: {e}", flush=True)

        return profile
