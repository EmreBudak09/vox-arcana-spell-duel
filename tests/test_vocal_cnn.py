"""Unit tests for VocalIntensityCNN and hybrid audio intensity analyzer."""

from __future__ import annotations

import numpy as np
import torch

from core.vocal_cnn import (
    VocalIntensityAnalyzer,
    VocalIntensityCNN,
    compute_mel_spectrogram_patch,
)


def _synth_pcm(amplitude: float, duration: float = 0.4, sr: int = 16000) -> bytes:
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    wave = np.clip(amplitude * np.sin(2 * np.pi * 440.0 * t), -1.0, 1.0)
    return (wave * 32767.0).astype(np.int16).tobytes()


def test_cnn_tensor_input_output_shape() -> None:
    model = VocalIntensityCNN(num_classes=3)
    model.eval()
    x = torch.randn(4, 1, 64, 64)
    with torch.no_grad():
        logits = model(x)
    assert logits.shape == (4, 3)


def test_mel_spectrogram_patch_shape() -> None:
    pcm = _synth_pcm(0.2)
    patch, rms, spec_energy = compute_mel_spectrogram_patch(pcm)
    assert patch.shape == (64, 64)
    assert rms > 0.0
    assert spec_energy > 0.0


def test_three_tier_pcm_intensity_classification() -> None:
    analyzer = VocalIntensityAnalyzer(weights_path="nonexistent_weights.pt")
    assert analyzer.using_cnn_weights is False

    whisper = analyzer.analyze_pcm(_synth_pcm(0.01))
    normal = analyzer.analyze_pcm(_synth_pcm(0.08))
    roar = analyzer.analyze_pcm(_synth_pcm(0.75))

    assert whisper.tier == "whisper" and whisper.multiplier == 0.7
    assert normal.tier == "normal" and normal.multiplier == 1.0
    assert roar.tier == "roar" and roar.multiplier == 1.5


def test_text_fallback_hints() -> None:
    analyzer = VocalIntensityAnalyzer(weights_path="nonexistent_weights.pt")
    assert analyzer.analyze_text_fallback("(ignis orbis)").tier == "whisper"
    assert analyzer.analyze_text_fallback("ignis orbis").tier == "normal"
    assert analyzer.analyze_text_fallback("IGNIS MAXIMA!").tier == "roar"
