"""
妙音克隆 - 语音克隆引擎
基于 WORLD 声码器的音色特征提取与转换。
与 OpenVoice 的深度学习方案不同，本模块采用信号处理与声码器技术，
通过分析-合成框架实现语音音色迁移。
"""

import os
import numpy as np
import librosa
import pyworld as pw
import soundfile as sf
from scipy.interpolate import interp1d
from scipy.signal import resample


class VoiceCloner:
    """
    语音克隆核心引擎

    工作原理：
    1. 提取参考音频的声学特征（基频、频谱包络、非周期分量）
    2. 计算参考人声的特征统计量
    3. 对目标 TTS 音频进行 WORLD 分析
    4. 将 TTS 音频的特征映射到参考人声的特征空间
    5. 用 WORLD 合成器重建音频，实现音色迁移
    """

    def __init__(self, sample_rate: int = 22050):
        """
        初始化语音克隆引擎

        Args:
            sample_rate: 目标采样率（WORLD 通常使用 16000 或 22050）
        """
        self.sample_rate = sample_rate
        self._voice_profiles = {}  # 缓存的音色特征

    def extract_features(self, audio: np.ndarray) -> dict:
        """
        使用 WORLD 声码器提取音频的声学特征

        Args:
            audio: 音频数据 (float64, 单声道)

        Returns:
            包含 f0, sp, ap 的字典
        """
        # 确保是 float64（WORLD 要求）
        audio = audio.astype(np.float64)

        # 使用 DIO 算法提取基频 (F0)
        f0, t = pw.dio(
            audio, self.sample_rate,
            frame_period=5.0,  # 5ms 帧移
        )

        # 使用 StoneMask 细化 F0
        f0 = pw.stonemask(audio, f0, t, self.sample_rate)

        # 提取频谱包络 (Spectral Envelope)
        sp = pw.cheaptrick(audio, f0, t, self.sample_rate)

        # 提取非周期分量 (Aperiodicity)
        ap = pw.d4c(audio, f0, t, self.sample_rate)

        return {
            'f0': f0,
            'sp': sp,
            'ap': ap,
            'time_axis': t,
        }

    def compute_voice_profile(self, audio: np.ndarray) -> dict:
        """
        计算参考人声的音色特征摘要

        包括：基频统计、频谱包络均值、能量包络等

        Args:
            audio: 参考音频

        Returns:
            音色特征字典
        """
        features = self.extract_features(audio)
        f0 = features['f0']
        sp = features['sp']

        # 仅使用有声音段（F0 > 0）
        voiced_mask = f0 > 1.0
        voiced_f0 = f0[voiced_mask]

        if len(voiced_f0) == 0:
            raise ValueError("参考音频中未检测到有声音段，请确保音频包含清晰的人声")

        # F0 统计
        f0_mean = np.mean(voiced_f0)
        f0_std = np.std(voiced_f0)
        f0_median = np.median(voiced_f0)
        f0_min = np.min(voiced_f0)
        f0_max = np.max(voiced_f0)
        f0_range = f0_max - f0_min

        # 频谱包络均值（仅有声音段）
        sp_voiced = sp[voiced_mask]
        sp_mean = np.mean(sp_voiced, axis=0)

        # 能量包络
        energy = np.sqrt(np.sum(sp ** 2, axis=1))
        energy_mean = np.mean(energy[voiced_mask])

        profile = {
            'f0_mean': float(f0_mean),
            'f0_std': float(f0_std),
            'f0_median': float(f0_median),
            'f0_min': float(f0_min),
            'f0_max': float(f0_max),
            'f0_range': float(f0_range),
            'sp_mean': sp_mean.tolist(),
            'energy_mean': float(energy_mean),
            'sample_rate': self.sample_rate,
        }

        return profile

    def apply_voice_transform(
        self,
        tts_audio: np.ndarray,
        profile: dict,
        blend_strength: float = 0.7,
        pitch_shift_semitones: float = 0.0,
    ) -> np.ndarray:
        """
        将目标音频转换为参考人声的音色

        工作流程：
        1. 分析 TTS 音频的 WORLD 特征
        2. 调整 F0 到参考人声的范围
        3. 混合频谱包络
        4. WORLD 合成输出

        Args:
            tts_audio: 待转换的 TTS 音频
            profile: 参考人声的音色特征
            blend_strength: 音色融合强度 (0.0-1.0)
            pitch_shift_semitones: 额外音高偏移 (半音)

        Returns:
            转换后的音频
        """
        tts_audio = tts_audio.astype(np.float64)

        # 重采样到 WORLD 采样率
        if self.sample_rate != profile.get('sample_rate', self.sample_rate):
            tts_audio = librosa.resample(
                tts_audio,
                orig_sr=profile.get('sample_rate', 22050),
                target_sr=self.sample_rate,
            )

        # 提取 TTS 音频的特征
        features = self.extract_features(tts_audio)
        f0_tts = features['f0']
        sp_tts = features['sp']
        ap_tts = features['ap']

        # ---- F0 转换 ----
        # 将 TTS 的 F0 映射到参考人声的 F0 范围
        f0_tts_mean = np.mean(f0_tts[f0_tts > 1.0]) if np.any(f0_tts > 1.0) else 200.0
        f0_target_mean = profile['f0_mean']

        if np.any(f0_tts > 1.0):
            # 比例缩放 F0
            ratio = f0_target_mean / max(f0_tts_mean, 1.0)
            ratio = np.clip(ratio, 0.5, 2.0)  # 限制变化范围

            # 应用半音偏移
            semitone_shift = 2 ** (pitch_shift_semitones / 12.0)
            ratio *= semitone_shift

            # 调整 F0
            f0_new = f0_tts.copy()
            voiced = f0_tts > 1.0
            f0_new[voiced] = f0_tts[voiced] * ratio

            # 平滑处理：限制在参考人声的合理范围内
            f0_new[voiced] = np.clip(
                f0_new[voiced],
                profile['f0_min'] * 0.7,
                profile['f0_max'] * 1.3,
            )
        else:
            f0_new = f0_tts.copy()

        # ---- 频谱包络转换 ----
        # 将 TTS 频谱包络向参考人声的频谱包络混合
        sp_new = sp_tts.copy()

        if blend_strength > 0:
            sp_ref_mean = np.array(profile['sp_mean'])

            # 确保维度匹配
            n_mcep_tts = sp_tts.shape[1]
            n_mcep_ref = sp_ref_mean.shape[0]

            if n_mcep_tts == n_mcep_ref:
                # 逐帧混合
                for i in range(sp_tts.shape[0]):
                    sp_new[i] = (1 - blend_strength) * sp_tts[i] + blend_strength * sp_ref_mean

        # ---- WORLD 合成 ----
        synthesized = pw.synthesize(
            f0_new,
            sp_new,
            ap_tts,
            self.sample_rate,
            frame_period=5.0,
        )

        # 归一化防止削波
        max_val = np.max(np.abs(synthesized))
        if max_val > 0.99:
            synthesized = synthesized / max_val * 0.95

        return synthesized.astype(np.float32)

    def quick_clone(
        self,
        tts_audio: np.ndarray,
        ref_audio: np.ndarray,
        blend_strength: float = 0.7,
        pitch_shift: float = 0.0,
    ) -> np.ndarray:
        """
        快速克隆：一次性完成特征提取和转换

        Args:
            tts_audio: TTS 生成的音频
            ref_audio: 参考音频（要克隆的音色）
            blend_strength: 音色融合强度 (0.0-1.0)
            pitch_shift: 音高偏移 (半音)

        Returns:
            克隆后的音频
        """
        # 确保参考音频是单声道
        if ref_audio.ndim > 1:
            ref_audio = ref_audio.mean(axis=1)

        # 提取参考音色
        profile = self.compute_voice_profile(ref_audio)

        # 应用转换
        return self.apply_voice_transform(
            tts_audio, profile,
            blend_strength=blend_strength,
            pitch_shift_semitones=pitch_shift,
        )

    def load_or_compute_profile(self, audio_path: str, cache_key: str = None) -> dict:
        """
        加载或计算音频的音色特征（带缓存）

        Args:
            audio_path: 参考音频文件路径
            cache_key: 缓存键（通常为文件路径的 hash）

        Returns:
            音色特征字典
        """
        if cache_key and cache_key in self._voice_profiles:
            return self._voice_profiles[cache_key]

        audio, sr = librosa.load(audio_path, sr=self.sample_rate, mono=True)
        profile = self.compute_voice_profile(audio)

        if cache_key:
            self._voice_profiles[cache_key] = profile

        return profile
