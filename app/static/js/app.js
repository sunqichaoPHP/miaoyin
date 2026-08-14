/**
 * 妙音克隆 (MiaoYin Clone) - 前端交互逻辑
 * 处理文件上传、API 调用、音频播放等
 */

// ============ DOM 引用 ============
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

// 克隆页面元素
const textInput = $('#text-input');
const charCount = $('#char-count');
const uploadArea = $('#upload-area');
const refAudioInput = $('#ref-audio-input');
const uploadPlaceholder = $('#upload-placeholder');
const uploadPreview = $('#upload-preview');
const audioName = $('#audio-name');
const clearAudioBtn = $('#clear-audio');
const cloneBtn = $('#clone-btn');
const analyzeBtn = $('#analyze-btn');
const outputPlaceholder = $('#output-placeholder');
const outputResult = $('#output-result');
const clonedAudio = $('#cloned-audio');
const ttsAudioEl = $('#tts-audio');
const downloadBtn = $('#download-cloned');
const voiceProfileEl = $('#voice-profile');
const profilePitch = $('#profile-pitch');
const profileRange = $('#profile-range');

// 高级参数
const blendStrength = $('#blend-strength');
const pitchShift = $('#pitch-shift');
const speedSlider = $('#speed');
const speakerId = $('#speaker-id');
const blendValue = $('#blend-value');
const pitchValue = $('#pitch-value');
const speedValue = $('#speed-value');

// TTS 页面元素
const ttsTextInput = $('#tts-text-input');
const ttsCharCount = $('#tts-char-count');
const ttsSpeakerId = $('#tts-speaker-id');
const ttsSpeed = $('#tts-speed');
const ttsBtn = $('#tts-btn');
const ttsResult = $('#tts-result');
const ttsResultAudio = $('#tts-result-audio');

// 加载动画
const loadingOverlay = $('#loading-overlay');
const loadingText = $('#loading-text');

// 状态
const statusDot = $('#status-dot');
const statusText = $('#status-text');

// 录制相关元素
const modeUploadBtn = $('#mode-upload-btn');
const modeRecordBtn = $('#mode-record-btn');
const recordArea = $('#record-area');
const recordStandby = $('#record-standby');
const recordActiveEl = $('#record-active');
const recordPreviewEl = $('#record-preview');
const recordStartBtn = $('#record-start-btn');
const recordStopBtn = $('#record-stop-btn');
const recordTimer = $('#record-timer');
const recordPreviewAudio = $('#record-preview-audio');
const reRecordBtn = $('#re-record-btn');
const clearRecordBtn = $('#clear-record-btn');
const recordAudioName = $('#record-audio-name');
const recordWaveBars = $('#record-wave-bars');

// ============ 状态管理 ============
let selectedFile = null;
let selectedRecordedBlob = null;
let currentMode = 'upload'; // 'upload' | 'record'
let mediaRecorder = null;
let audioChunks = [];
let recordStartTime = null;
let recordTimerInterval = null;
let analyserNode = null;
let audioContext = null;
let waveAnimInterval = null;

// ============ 工具函数 ============
function showLoading(text = '正在处理...') {
    loadingText.textContent = text;
    loadingOverlay.classList.remove('hidden');
}

function hideLoading() {
    loadingOverlay.classList.add('hidden');
}

function showError(msg) {
    // 网络错误给更友好的提示
    if (msg.includes('Failed to fetch') || msg.includes('NetworkError')) {
        msg = '无法连接到服务器，请检查服务是否正在运行';
    }
    // 显示更详细的错误（支持多行）
    alert('❌ ' + msg);
    hideLoading();
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1048576).toFixed(1) + ' MB';
}

function updateUIState() {
    const hasText = textInput.value.trim().length > 0;
    const hasAudio = selectedFile !== null || selectedRecordedBlob !== null;
    cloneBtn.disabled = !(hasText && hasAudio);
    analyzeBtn.disabled = !hasAudio;
}

// ============ 字符计数 ============
textInput.addEventListener('input', () => {
    const len = textInput.value.length;
    charCount.textContent = `${len}/2000`;
    charCount.className = 'char-count';
    if (len > 1600) charCount.classList.add('warning');
    if (len >= 1900) charCount.classList.add('danger');
    updateUIState();
});

ttsTextInput.addEventListener('input', () => {
    const len = ttsTextInput.value.length;
    ttsCharCount.textContent = `${len}/2000`;
});

// ============ 参数滑块 ============
blendStrength.addEventListener('input', () => {
    blendValue.textContent = blendStrength.value + '%';
});

pitchShift.addEventListener('input', () => {
    const val = parseInt(pitchShift.value);
    pitchValue.textContent = (val >= 0 ? '+' : '') + val + ' 半音';
});

speedSlider.addEventListener('input', () => {
    speedValue.textContent = parseFloat(speedSlider.value).toFixed(1) + 'x';
});

// ============ 文件上传 ============
uploadArea.addEventListener('click', (e) => {
    if (e.target === clearAudioBtn) return;
    refAudioInput.click();
});

refAudioInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) handleFileSelect(file);
});

// 拖拽上传
uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.classList.add('active');
});

uploadArea.addEventListener('dragleave', () => {
    uploadArea.classList.remove('active');
});

uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.classList.remove('active');
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith('audio/')) {
        handleFileSelect(file);
    }
});

function handleFileSelect(file) {
    selectedFile = file;
    audioName.textContent = `${file.name} (${formatFileSize(file.size)})`;
    uploadPlaceholder.classList.add('hidden');
    uploadPreview.classList.remove('hidden');

    // 预览参考音频
    const url = URL.createObjectURL(file);
    const tempAudio = new Audio(url);
    tempAudio.onloadedmetadata = () => {
        URL.revokeObjectURL(url);
    };
    uploadArea.classList.add('active');
    updateUIState();
}

clearAudioBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    selectedFile = null;
    refAudioInput.value = '';
    uploadPlaceholder.classList.remove('hidden');
    uploadPreview.classList.add('hidden');
    uploadArea.classList.remove('active');
    updateUIState();
});

// ============ 模式切换（上传 / 录制） ============
modeUploadBtn.addEventListener('click', () => switchMode('upload'));
modeRecordBtn.addEventListener('click', () => switchMode('record'));

function switchMode(mode) {
    if (currentMode === mode) return;
    currentMode = mode;

    if (mode === 'upload') {
        modeUploadBtn.classList.add('active');
        modeRecordBtn.classList.remove('active');
        uploadArea.classList.remove('hidden');
        recordArea.classList.add('hidden');
        // 如果有录制文件，保留；如果只有上传文件，保留
    } else {
        modeRecordBtn.classList.add('active');
        modeUploadBtn.classList.remove('active');
        uploadArea.classList.add('hidden');
        recordArea.classList.remove('hidden');
        // 不清除已有录制
    }
    updateUIState();
}

// ============ 实时录制 ============
recordStartBtn.addEventListener('click', async () => {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({
            audio: {
                sampleRate: 22050,
                channelCount: 1,
                echoCancellation: true,
                noiseSuppression: true,
            }
        });

        // 设置 AudioContext 用于波形分析
        audioContext = new (window.AudioContext || window.webkitAudioContext)();
        const source = audioContext.createMediaStreamSource(stream);
        analyserNode = audioContext.createAnalyser();
        analyserNode.fftSize = 256;
        source.connect(analyserNode);

        // 设置 MediaRecorder
        const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
            ? 'audio/webm;codecs=opus'
            : 'audio/webm';
        mediaRecorder = new MediaRecorder(stream, { mimeType });
        audioChunks = [];

        mediaRecorder.ondataavailable = (e) => {
            if (e.data.size > 0) audioChunks.push(e.data);
        };

        mediaRecorder.onstop = () => {
            // 停止音频轨道
            stream.getTracks().forEach(t => t.stop());
            // 创建 Blob
            const blob = new Blob(audioChunks, { type: 'audio/webm' });
            handleRecordedAudio(blob);
        };

        // 开始录制
        mediaRecorder.start(100); // 每 100ms 收集一次数据
        recordStartTime = Date.now();
        startRecordingUI();

    } catch (err) {
        if (err.name === 'NotAllowedError') {
            alert('❌ 麦克风权限被拒绝，请在浏览器设置中允许访问麦克风');
        } else if (err.name === 'NotFoundError') {
            alert('❌ 未检测到麦克风设备');
        } else {
            alert('❌ 无法启动录音: ' + err.message);
        }
    }
});

function startRecordingUI() {
    recordStandby.classList.add('hidden');
    recordActiveEl.classList.remove('hidden');
    recordPreviewEl.classList.add('hidden');

    // 启动计时器
    recordTimerInterval = setInterval(updateTimer, 200);
    updateTimer();

    // 启动波形动画
    startWaveAnimation();
}

function updateTimer() {
    const elapsed = Math.floor((Date.now() - recordStartTime) / 1000);
    const mins = Math.floor(elapsed / 60).toString().padStart(2, '0');
    const secs = (elapsed % 60).toString().padStart(2, '0');
    recordTimer.textContent = `${mins}:${secs}`;
}

function startWaveAnimation() {
    waveAnimInterval = setInterval(() => {
        if (!analyserNode) return;
        const dataArray = new Uint8Array(analyserNode.frequencyBinCount);
        analyserNode.getByteFrequencyData(dataArray);

        const bars = recordWaveBars.querySelectorAll('.wave-bar');
        bars.forEach((bar, i) => {
            // 从不同频段取值
            const idx = Math.floor(i * dataArray.length / bars.length);
            const val = dataArray[idx] || 0;
            const scale = Math.max(0.15, val / 255);
            bar.style.transform = `scaleY(${scale})`;
            bar.style.opacity = 0.3 + scale * 0.7;
        });
    }, 80);
}

function stopWaveAnimation() {
    if (waveAnimInterval) {
        clearInterval(waveAnimInterval);
        waveAnimInterval = null;
    }
    // 重置波形条
    const bars = recordWaveBars.querySelectorAll('.wave-bar');
    bars.forEach(bar => {
        bar.style.transform = 'scaleY(0.5)';
        bar.style.opacity = '0.5';
    });
}

recordStopBtn.addEventListener('click', () => {
    stopRecording();
});

function stopRecording() {
    if (mediaRecorder && mediaRecorder.state === 'recording') {
        mediaRecorder.stop();
    }
    if (recordTimerInterval) {
        clearInterval(recordTimerInterval);
        recordTimerInterval = null;
    }
    stopWaveAnimation();
    if (audioContext) {
        audioContext.close().catch(() => {});
        audioContext = null;
        analyserNode = null;
    }
}

function handleRecordedAudio(blob) {
    selectedRecordedBlob = blob;

    const duration = Math.floor((Date.now() - recordStartTime) / 1000);
    const mins = Math.floor(duration / 60).toString().padStart(2, '0');
    const secs = (duration % 60).toString().padStart(2, '0');
    recordAudioName.textContent = `录制音频 (${mins}:${secs}, ${formatFileSize(blob.size)})`;

    // 设置预览音频
    const url = URL.createObjectURL(blob);
    recordPreviewAudio.src = url;
    recordPreviewAudio.load();

    // 切换 UI
    recordActiveEl.classList.add('hidden');
    recordPreviewEl.classList.remove('hidden');

    updateUIState();
}

// 重新录制
reRecordBtn.addEventListener('click', () => {
    // 清理旧数据
    if (recordPreviewAudio.src) {
        URL.revokeObjectURL(recordPreviewAudio.src);
    }
    recordPreviewAudio.src = '';
    selectedRecordedBlob = null;

    // 回到待录制界面
    recordPreviewEl.classList.add('hidden');
    recordActiveEl.classList.add('hidden');
    recordStandby.classList.remove('hidden');

    updateUIState();
});

// 清除录制
clearRecordBtn.addEventListener('click', () => {
    if (recordPreviewAudio.src) {
        URL.revokeObjectURL(recordPreviewAudio.src);
    }
    recordPreviewAudio.src = '';
    selectedRecordedBlob = null;

    recordPreviewEl.classList.add('hidden');
    recordActiveEl.classList.add('hidden');
    recordStandby.classList.remove('hidden');

    updateUIState();
});

// ============ 语音克隆 ============
cloneBtn.addEventListener('click', async () => {
    const hasAudio = selectedFile !== null || selectedRecordedBlob !== null;
    if (!hasAudio || !textInput.value.trim()) return;

    showLoading('正在克隆语音中...\n提取音色特征 → 合成 TTS → 声码器转换');

    const formData = new FormData();
    formData.append('text', textInput.value.trim());

    // 根据模式选择音频源
    if (currentMode === 'record' && selectedRecordedBlob) {
        const ext = selectedRecordedBlob.type.includes('webm') ? 'webm' : 'wav';
        formData.append('ref_audio', selectedRecordedBlob, `recorded.${ext}`);
    } else if (selectedFile) {
        formData.append('ref_audio', selectedFile);
    }

    formData.append('language', 'auto');
    formData.append('speaker_id', speakerId.value);
    formData.append('speed', speedSlider.value);
    formData.append('blend_strength', (parseInt(blendStrength.value) / 100).toString());
    formData.append('pitch_shift', pitchShift.value);

    try {
        const resp = await fetch('/api/clone', {
            method: 'POST',
            body: formData,
        });

        if (!resp.ok) {
            const err = await resp.json();
            throw new Error(err.detail || '克隆失败');
        }

        const data = await resp.json();
        displayCloneResult(data);
    } catch (err) {
        showError(err.message);
    }
});

function displayCloneResult(data) {
    // 使用时间戳避免浏览器缓存
    const ts = Date.now();

    // 设置音频源
    clonedAudio.src = data.cloned_audio_url + '?t=' + ts;
    clonedAudio.load();

    if (data.tts_audio_url) {
        ttsAudioEl.src = data.tts_audio_url + '?t=' + ts;
        ttsAudioEl.load();
    }

    // 显示音色特征
    if (data.voice_profile) {
        const vp = data.voice_profile;
        profilePitch.textContent = vp.pitch_hz != null ? vp.pitch_hz + ' Hz' : '--';
        profileRange.textContent = vp.pitch_range != null ? vp.pitch_range : '--';
        voiceProfileEl.classList.remove('hidden');
    }

    // 切换显示
    outputPlaceholder.classList.add('hidden');
    outputResult.classList.remove('hidden');

    // 下载按钮
    downloadBtn.onclick = () => {
        const a = document.createElement('a');
        a.href = data.cloned_audio_url;
        a.download = `miaoyin_cloned_${data.file_id}.wav`;
        a.click();
    };

    // 自动播放
    setTimeout(() => {
        clonedAudio.play().catch(() => {});
    }, 300);

    hideLoading();
}

// ============ 音色分析 ============
analyzeBtn.addEventListener('click', async () => {
    const hasAudio = selectedFile !== null || selectedRecordedBlob !== null;
    if (!hasAudio) return;

    showLoading('正在分析音色特征...');

    const formData = new FormData();

    if (currentMode === 'record' && selectedRecordedBlob) {
        const ext = selectedRecordedBlob.type.includes('webm') ? 'webm' : 'wav';
        formData.append('ref_audio', selectedRecordedBlob, `recorded.${ext}`);
    } else if (selectedFile) {
        formData.append('ref_audio', selectedFile);
    }

    try {
        const resp = await fetch('/api/analyze-voice', {
            method: 'POST',
            body: formData,
        });

        if (!resp.ok) {
            const err = await resp.json();
            throw new Error(err.detail || '分析失败');
        }

        const data = await resp.json();
        const p = data.profile;

        profilePitch.textContent = p.pitch_mean_hz != null ? p.pitch_mean_hz + ' Hz' : '--';
        if (p.pitch_min_hz != null && p.pitch_max_hz != null) {
            profileRange.textContent = p.pitch_min_hz + ' ~ ' + p.pitch_max_hz + ' Hz';
        } else {
            profileRange.textContent = '--';
        }

        voiceProfileEl.classList.remove('hidden');
        outputResult.classList.remove('hidden');
        outputPlaceholder.classList.add('hidden');

        hideLoading();
    } catch (err) {
        showError(err.message);
    }
});

// ============ TTS 合成 ============
ttsBtn.addEventListener('click', async () => {
    const text = ttsTextInput.value.trim();
    if (!text) return;

    showLoading('正在合成语音...');

    const formData = new FormData();
    formData.append('text', text);
    formData.append('language', 'auto');
    formData.append('speaker_id', ttsSpeakerId.value);
    formData.append('speed', ttsSpeed.value);

    try {
        const resp = await fetch('/api/tts', {
            method: 'POST',
            body: formData,
        });

        if (!resp.ok) {
            const err = await resp.json();
            throw new Error(err.detail || '合成失败');
        }

        const data = await resp.json();
        ttsResultAudio.src = data.audio_url;
        ttsResultAudio.load();
        ttsResult.classList.remove('hidden');

        setTimeout(() => {
            ttsResultAudio.play().catch(() => {});
        }, 300);

        hideLoading();
    } catch (err) {
        showError(err.message);
    }
});

// ============ 导航滚动 ============
document.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', (e) => {
        e.preventDefault();
        const targetId = link.getAttribute('href').slice(1);
        const target = document.getElementById(targetId);
        if (target) {
            target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }

        // 更新激活状态
        document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
        link.classList.add('active');
    });
});

// ============ 健康检查 ============
async function checkHealth() {
    try {
        const resp = await fetch('/api/health');
        if (resp.ok) {
            statusDot.classList.remove('error');
            statusText.textContent = '服务就绪';
        }
    } catch {
        statusDot.classList.add('error');
        statusText.textContent = '服务离线';
    }
}

// 定时检查
checkHealth();
setInterval(checkHealth, 30000);

// ============ 初始化 ============
console.log('🎵 妙音克隆 (MiaoYin Clone) - 前端已就绪');
updateUIState();
