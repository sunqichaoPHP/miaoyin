"""
妙音克隆 - TTS 语音合成引擎
基于 MeloTTS，提供中英文语音合成能力。
"""

import os
import io
import re
import torch
import numpy as np
import soundfile as sf

# 添加 MeloTTS 路径
MELO_TTS_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'MeloTTS')
if MELO_TTS_PATH not in __import__('sys').path:
    __import__('sys').path.insert(0, MELO_TTS_PATH)

from melo.api import TTS


class TTSEngine:
    """语音合成引擎，封装 MeloTTS，支持中文和英文"""

    SUPPORTED_LANGUAGES = {
        'zh': '中文',
        'en': '英文',
    }

    # 中文内置音色 ID 及其描述（基于 MeloTTS 预训练的多说话人）
    ZH_SPEAKERS = {
        0: '默认女声',
        1: '温柔女声',
        2: '知性女声',
        3: '沉稳男声',
        4: '阳光男声',
    }

    EN_SPEAKERS = {
        0: '默认美式',
        1: '英伦腔调',
        2: '柔和声线',
    }

    def __init__(self, device: str = 'auto'):
        """
        初始化 TTS 引擎

        Args:
            device: 设备类型 ('auto', 'cpu', 'cuda')
        """
        if device == 'auto':
            device = 'cuda' if torch.cuda.is_available() else 'cpu'

        self.device = device
        self._models = {}
        print(f"[TTS引擎] 设备: {device}", flush=True)

    # 本地模型目录（优先使用，避免网络下载）
    LOCAL_MODEL_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'MeloTTS', 'models')

    # 语言代码到大写语言标识的映射（对应 MeloTTS 内部命名）
    LANG_MAP = {'zh': 'ZH', 'en': 'EN'}

    def _get_local_model_paths(self, language: str):
        """获取本地模型文件路径，不存在则返回 (None, None)"""
        lang_key = self.LANG_MAP.get(language, language.upper())
        model_dir = os.path.join(self.LOCAL_MODEL_DIR, lang_key)
        config_path = os.path.join(model_dir, 'config.json')
        ckpt_path = os.path.join(model_dir, 'checkpoint.pth')
        if os.path.isfile(config_path) and os.path.isfile(ckpt_path):
            return config_path, ckpt_path
        return None, None

    def _load_model(self, language: str) -> TTS:
        """
        按需加载语音模型，优先使用本地模型文件

        Args:
            language: 语言代码 ('zh' 或 'en')

        Returns:
            MeloTTS TTS 实例
        """
        if language not in self._models:
            # MeloTTS 内部使用大写语言代码（如 ZH, EN）
            lang_melo = self.LANG_MAP.get(language, language.upper())
            print(f"[TTS引擎] 加载 {language} ({lang_melo}) 模型...", flush=True)
            config_path, ckpt_path = self._get_local_model_paths(language)
            if config_path and ckpt_path:
                print(f"[TTS引擎] 使用本地模型: {ckpt_path}", flush=True)
                self._models[language] = TTS(
                    language=lang_melo,
                    device=self.device,
                    use_hf=False,
                    config_path=config_path,
                    ckpt_path=ckpt_path,
                )
            else:
                print(f"[TTS引擎] 本地模型不存在，尝试下载...", flush=True)
                self._models[language] = TTS(language=lang_melo, device=self.device, use_hf=False)
            print(f"[TTS引擎] {language} 模型就绪", flush=True)
        return self._models[language]

    def synthesize(
        self,
        text: str,
        language: str = 'zh',
        speaker_id: int = 0,
        speed: float = 1.0,
        noise_scale: float = 0.6,
        noise_scale_w: float = 0.8,
    ) -> tuple:
        """
        将文本合成为语音

        Args:
            text: 要合成的文本
            language: 语言 ('zh' / 'en')
            speaker_id: 说话人 ID
            speed: 语速 (0.5-2.0)
            noise_scale: 噪声调节 (0.0-1.0)，影响音色稳定性
            noise_scale_w: 字间噪声 (0.0-1.0)，影响表现力

        Returns:
            (音频数据 numpy array, 采样率)
        """
        # 参数限制
        speed = max(0.5, min(2.0, speed))
        noise_scale = max(0.0, min(1.0, noise_scale))
        noise_scale_w = max(0.0, min(1.0, noise_scale_w))

        model = self._load_model(language)

        audio = model.tts_to_file(
            text=text,
            speaker_id=speaker_id,
            output_path=None,  # 返回 numpy 数组
            speed=speed,
            noise_scale=noise_scale,
            noise_scale_w=noise_scale_w,
            quiet=True,
        )

        sample_rate = model.hps.data.sampling_rate
        return audio, sample_rate

    def synthesize_to_file(
        self,
        text: str,
        output_path: str,
        language: str = 'zh',
        speaker_id: int = 0,
        speed: float = 1.0,
    ) -> str:
        """
        将文本合成并保存为 WAV 文件

        Args:
            text: 要合成的文本
            output_path: 输出文件路径
            language: 语言
            speaker_id: 说话人 ID
            speed: 语速

        Returns:
            输出文件路径
        """
        audio, sr = self.synthesize(text, language, speaker_id, speed)
        sf.write(output_path, audio, sr)
        return output_path

    def get_speakers(self, language: str) -> dict:
        """
        获取指定语言的可用音色

        Args:
            language: 语言代码

        Returns:
            说话人 ID -> 描述 的字典
        """
        if language == 'zh':
            return self.ZH_SPEAKERS.copy()
        return self.EN_SPEAKERS.copy()

    @staticmethod
    def detect_language(text: str) -> str:
        """
        自动检测文本语言

        Args:
            text: 输入文本

        Returns:
            语言代码 'zh' 或 'en'
        """
        # 统计中文字符
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
        english_chars = len(re.findall(r'[a-zA-Z]', text))

        if chinese_chars >= english_chars:
            return 'zh'
        return 'en'
