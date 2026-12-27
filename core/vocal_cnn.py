"""Lightweight PyTorch 2D CNN for vocal intensity & delivery scaling.

Classifies raw PCM microphone audio into 3 spellcasting intensity tiers:
  - whisper (0.7x damage & smaller AR effect)
  - normal  (1.0x damage & standard AR effect)
  - roar    (1.5x damage & massive intensified AR effect)

If no pre-trained `.pt` weights file is present, the analyzer gracefully
falls back to a hybrid normalized RMS + spectral-energy heuristic so
intensity scaling works reliably out of the box.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np

try:
    import torch
    import torch.nn as nn
except ImportError:  # pragma: no cover - optional fallback
    torch = None
    nn = None


TIER_MULTIPLIERS: dict[str, float] = {
    "whisper": 0.7,
    "normal": 1.0,
    "roar": 1.5,
}

TIER_AR_SCALES: dict[str, float] = {
    "whisper": 0.65,
    "normal": 1.0,
    "roar": 1.55,
}

TIER_NAMES: tuple[str, ...] = ("whisper", "normal", "roar")


@dataclass
class VocalIntensityResult:
    """Output of vocal intensity classification."""

    tier: str  # "whisper" | "normal" | "roar"
    multiplier: float
    ar_scale: float
    score: float  # 0.0 to 1.0 normalized vocal power
    source: str  # "cnn" | "hybrid_rms" | "text_hint"
    rms: float = 0.0
    spectral_energy: float = 0.0


if nn is not None:

    class VocalIntensityCNN(nn.Module):
        """Compact 2D CNN over (1, 64, 64) log-Mel spectrogram patches."""

        def __init__(self, num_classes: int = 3) -> None:
            super().__init__()
            self.features = nn.Sequential(
                nn.Conv2d(1, 16, kernel_size=3, padding=1),
                nn.BatchNorm2d(16),
                nn.ReLU(inplace=True),
                nn.MaxPool2d(2),  # 32x32
                nn.Conv2d(16, 32, kernel_size=3, padding=1),
                nn.BatchNorm2d(32),
                nn.ReLU(inplace=True),
                nn.MaxPool2d(2),  # 16x16
                nn.Conv2d(32, 64, kernel_size=3, padding=1),
                nn.BatchNorm2d(64),
                nn.ReLU(inplace=True),
                nn.AdaptiveAvgPool2d((4, 4)),
            )
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Linear(64 * 4 * 4, 64),
                nn.ReLU(inplace=True),
                nn.Dropout(0.2),
                nn.Linear(64, num_classes),
            )

        def forward(self, x: "torch.Tensor") -> "torch.Tensor":
            feat = self.features(x)
            return self.classifier(feat)

else:

    class VocalIntensityCNN:  # type: ignore[no-redef]
        """Stub class when PyTorch is not installed."""

        def __init__(self, num_classes: int = 3) -> None:
            self.num_classes = num_classes


def _hz_to_mel(hz: float | np.ndarray) -> float | np.ndarray:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def _mel_to_hz(mel: float | np.ndarray) -> float | np.ndarray:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def _build_mel_filterbank(
    sample_rate: int = 16000, n_fft: int = 512, n_mels: int = 64
) -> np.ndarray:
    """Create a triangular Mel filterbank matrix of shape (n_mels, n_fft // 2 + 1)."""
    low_mel = _hz_to_mel(40.0)
    high_mel = _hz_to_mel(sample_rate / 2.0)
    mel_points = np.linspace(low_mel, high_mel, n_mels + 2)
    hz_points = _mel_to_hz(mel_points)
    bins = np.floor((n_fft + 1) * hz_points / sample_rate).astype(int)

    n_freqs = n_fft // 2 + 1
    fbank = np.zeros((n_mels, n_freqs), dtype=np.float32)
    for m in range(1, n_mels + 1):
        left, center, right = bins[m - 1], bins[m], bins[m + 1]
        if center == left:
            center += 1
        if right == center:
            right += 1
        for k in range(max(0, left), min(n_freqs, center)):
            fbank[m - 1, k] = (k - left) / max(1, center - left)
        for k in range(max(0, center), min(n_freqs, right)):
            fbank[m - 1, k] = (right - k) / max(1, right - center)
    return fbank


def compute_mel_spectrogram_patch(
    pcm_bytes: bytes,
    sample_rate: int = 16000,
    n_fft: int = 512,
    hop_length: int = 160,
    n_mels: int = 64,
    target_frames: int = 64,
) -> tuple[np.ndarray, float, float]:
    """Compute a (n_mels, target_frames) log-Mel patch plus RMS & spectral energy."""
    if not pcm_bytes:
        return np.zeros((n_mels, target_frames), dtype=np.float32), 0.0, 0.0

    audio = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    if audio.size == 0:
        return np.zeros((n_mels, target_frames), dtype=np.float32), 0.0, 0.0

    rms = float(np.sqrt(np.mean(audio * audio) + 1e-12))

    # Pad short utterances so at least one STFT frame exists.
    if audio.size < n_fft:
        audio = np.pad(audio, (0, n_fft - audio.size))

    window = np.hanning(n_fft).astype(np.float32)
    num_frames = 1 + (audio.size - n_fft) // hop_length
    frames = np.lib.stride_tricks.as_strided(
        audio,
        shape=(num_frames, n_fft),
        strides=(audio.strides[0] * hop_length, audio.strides[0]),
    ).copy()
    frames *= window

    spectrum = np.abs(np.fft.rfft(frames, n=n_fft, axis=1)) ** 2
    spectral_energy = float(np.mean(spectrum))

    fbank = _build_mel_filterbank(sample_rate=sample_rate, n_fft=n_fft, n_mels=n_mels)
    mel_spec = np.matmul(spectrum, fbank.T).T  # (n_mels, num_frames)
    log_mel = np.log1p(mel_spec * 100.0).astype(np.float32)

    # Resize/pad time axis to fixed `target_frames` width.
    if log_mel.shape[1] < target_frames:
        pad_w = target_frames - log_mel.shape[1]
        log_mel = np.pad(log_mel, ((0, 0), (0, pad_w)), mode="constant")
    elif log_mel.shape[1] > target_frames:
        indices = np.linspace(0, log_mel.shape[1] - 1, target_frames).astype(int)
        log_mel = log_mel[:, indices]

    return log_mel, rms, spectral_energy


class VocalIntensityAnalyzer:
    """Runs VocalIntensityCNN when weights exist, otherwise hybrid RMS + spectral energy."""

    def __init__(self, weights_path: Optional[str | Path] = None) -> None:
        self.weights_path = (
            Path(weights_path)
            if weights_path is not None
            else Path(__file__).resolve().parent.parent / "models" / "vocal_cnn.pt"
        )
        self.model: Optional[VocalIntensityCNN] = None
        self.using_cnn_weights = False
        self._try_load_model()

    def _try_load_model(self) -> None:
        if torch is None or nn is None:
            return
        self.model = VocalIntensityCNN(num_classes=3)
        self.model.eval()
        if self.weights_path.exists() and self.weights_path.is_file():
            try:
                state = torch.load(str(self.weights_path), map_location="cpu")
                self.model.load_state_dict(state)
                self.model.eval()
                self.using_cnn_weights = True
            except Exception:
                self.using_cnn_weights = False

    def analyze_pcm(
        self, pcm_bytes: bytes, sample_rate: int = 16000
    ) -> VocalIntensityResult:
        """Analyze raw int16 PCM bytes and return the vocal intensity tier."""
        mel_patch, rms, spec_energy = compute_mel_spectrogram_patch(
            pcm_bytes, sample_rate=sample_rate
        )

        # If pre-trained CNN weights are available, run PyTorch inference.
        if self.using_cnn_weights and self.model is not None and torch is not None:
            with torch.no_grad():
                tensor = torch.from_numpy(mel_patch).unsqueeze(0).unsqueeze(0)
                logits = self.model(tensor)
                probs = torch.softmax(logits, dim=1).squeeze(0).cpu().numpy()
                idx = int(np.argmax(probs))
                tier = TIER_NAMES[idx]
                score = float(np.clip((idx * 0.45) + float(probs[idx]) * 0.55, 0.0, 1.0))
            return VocalIntensityResult(
                tier=tier,
                multiplier=TIER_MULTIPLIERS[tier],
                ar_scale=TIER_AR_SCALES[tier],
                score=round(score, 3),
                source="cnn",
                rms=round(rms, 4),
                spectral_energy=round(spec_energy, 4),
            )

        # Hybrid fallback: normalized RMS loudness + spectral energy.
        rms_norm = float(np.clip(rms / 0.14, 0.0, 1.0))
        spec_norm = float(np.clip(np.log1p(spec_energy * 6.0) / 3.2, 0.0, 1.0))
        score = float(np.clip(0.68 * rms_norm + 0.32 * spec_norm, 0.0, 1.0))

        if score < 0.30:
            tier = "whisper"
        elif score < 0.68:
            tier = "normal"
        else:
            tier = "roar"

        return VocalIntensityResult(
            tier=tier,
            multiplier=TIER_MULTIPLIERS[tier],
            ar_scale=TIER_AR_SCALES[tier],
            score=round(score, 3),
            source="hybrid_rms",
            rms=round(rms, 4),
            spectral_energy=round(spec_energy, 4),
        )

    def analyze_text_fallback(self, text: str) -> VocalIntensityResult:
        """Estimate vocal delivery when casting via simulated text input.

        - Text with `!` or mostly UPPERCASE (len >= 5) -> roar
        - Text wrapped in parentheses/ellipsis -> whisper
        - Otherwise -> normal
        """
        raw = (text or "").strip()
        letters = [ch for ch in raw if ch.isalpha()]
        upper_ratio = (
            sum(1 for ch in letters if ch.isupper()) / len(letters) if letters else 0.0
        )

        if "!" in raw or (len(letters) >= 5 and upper_ratio >= 0.75):
            tier, score = "roar", 0.90
        elif (raw.startswith("(") and raw.endswith(")")) or raw.endswith("..."):
            tier, score = "whisper", 0.20
        else:
            tier, score = "normal", 0.56

        return VocalIntensityResult(
            tier=tier,
            multiplier=TIER_MULTIPLIERS[tier],
            ar_scale=TIER_AR_SCALES[tier],
            score=score,
            source="text_hint",
        )
