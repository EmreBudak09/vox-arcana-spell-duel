"""Procedural synthesized sound effects engine for Vox Arcana.

Generates clean in-memory NumPy audio waveforms for elemental casts,
shield blocks, Ulti explosions, K.O. fanfares, and Grimoire page turns.
Plays asynchronously via `sounddevice` and degrades gracefully when audio
output is unavailable or muted.
"""

from __future__ import annotations

import threading
from typing import Optional

import numpy as np

try:
    import sounddevice as sd
except ImportError:  # pragma: no cover - optional dependency
    sd = None


SAMPLE_RATE = 22050


def _fade_envelope(length: int, attack: float = 0.04, release: float = 0.25) -> np.ndarray:
    """Create a smooth attack/release amplitude envelope."""
    env = np.ones(length, dtype=np.float32)
    a = max(1, int(length * attack))
    r = max(1, int(length * release))
    env[:a] = np.linspace(0.0, 1.0, a, dtype=np.float32)
    env[-r:] = np.linspace(1.0, 0.0, r, dtype=np.float32)
    return env


def _synth_fire_whoosh(rng: np.random.Generator) -> np.ndarray:
    dur = 0.55
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    # Simple moving-average lowpass for warm flame rush
    kernel = np.ones(22, dtype=np.float32) / 22.0
    whoosh = np.convolve(noise, kernel, mode="same")
    sweep = np.sin(2 * np.pi * (95 + 140 * (1.0 - t / dur)) * t) * 0.28
    env = _fade_envelope(n, attack=0.08, release=0.45)
    return np.clip((whoosh * 1.9 + sweep) * env * 0.45, -1.0, 1.0)


def _synth_ice_chime() -> np.ndarray:
    dur = 0.65
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    freqs = (1046.5, 1318.5, 1568.0, 2093.0)
    wave = np.zeros(n, dtype=np.float32)
    for idx, freq in enumerate(freqs):
        decay = np.exp(-t * (4.5 + idx * 1.4))
        wave += np.sin(2 * np.pi * freq * t) * decay * (0.28 / (1.0 + idx * 0.3))
    env = _fade_envelope(n, attack=0.015, release=0.35)
    return np.clip(wave * env * 0.55, -1.0, 1.0)


def _synth_lightning_crack(rng: np.random.Generator) -> np.ndarray:
    dur = 0.48
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    crack = rng.normal(0.0, 1.0, n).astype(np.float32)
    burst = np.exp(-t * 14.0) + 0.55 * np.exp(-np.maximum(0.0, t - 0.11) * 18.0) * (t >= 0.11)
    zap = np.sin(2 * np.pi * (1800 * np.exp(-t * 7.0) + 120) * t) * 0.35
    return np.clip((crack * 0.65 + zap) * burst * 0.50, -1.0, 1.0)


def _synth_earth_rumble(rng: np.random.Generator) -> np.ndarray:
    dur = 0.65
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    sub = np.sin(2 * np.pi * (58 - 18 * (t / dur)) * t) * 0.65
    grit = rng.normal(0.0, 0.5, n).astype(np.float32)
    kernel = np.ones(45, dtype=np.float32) / 45.0
    rumble = np.convolve(grit, kernel, mode="same") * 2.2
    env = _fade_envelope(n, attack=0.05, release=0.45)
    return np.clip((sub + rumble) * env * 0.55, -1.0, 1.0)


def _synth_shadow_hum() -> np.ndarray:
    dur = 0.70
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    base = np.sin(2 * np.pi * 110.0 * t)
    detune = np.sin(2 * np.pi * 113.5 * t)
    sub = np.sin(2 * np.pi * 55.0 * t) * 0.5
    mod = 0.65 + 0.35 * np.sin(2 * np.pi * 5.0 * t)
    env = _fade_envelope(n, attack=0.14, release=0.40)
    return np.clip(((base + detune) * 0.35 + sub) * mod * env * 0.45, -1.0, 1.0)


def _synth_shield_block() -> np.ndarray:
    dur = 0.32
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    chord = (
        np.sin(2 * np.pi * 523.25 * t)
        + 0.7 * np.sin(2 * np.pi * 783.99 * t)
        + 0.4 * np.sin(2 * np.pi * 1046.5 * t)
    )
    decay = np.exp(-t * 9.0)
    env = _fade_envelope(n, attack=0.01, release=0.30)
    return np.clip(chord * decay * env * 0.35, -1.0, 1.0)


def _synth_ulti_explosion(rng: np.random.Generator) -> np.ndarray:
    dur = 1.05
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    boom = np.sin(2 * np.pi * (120 * np.exp(-t * 3.8) + 34) * t) * 0.85
    shimmer = np.sin(2 * np.pi * (880 * np.exp(-t * 2.2) + 220) * t) * 0.25
    env = np.exp(-t * 2.6)
    return np.clip((boom + noise * 0.55 + shimmer) * env * 0.62, -1.0, 1.0)


def _synth_ko_fanfare() -> np.ndarray:
    notes = (392.0, 523.25, 659.25, 783.99)
    step_dur = 0.14
    chunks: list[np.ndarray] = []
    for i, freq in enumerate(notes):
        dur = 0.42 if i == len(notes) - 1 else step_dur
        n = int(SAMPLE_RATE * dur)
        t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
        tone = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t)
        env = _fade_envelope(n, attack=0.03, release=0.45)
        chunks.append(np.clip(tone * env * 0.32, -1.0, 1.0))
    return np.concatenate(chunks)


def _synth_page_turn(rng: np.random.Generator) -> np.ndarray:
    dur = 0.20
    n = int(SAMPLE_RATE * dur)
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    # High-ish rustle via first difference
    rustle = np.diff(noise, prepend=0.0)
    env = _fade_envelope(n, attack=0.18, release=0.48)
    return np.clip(rustle * env * 0.16, -1.0, 1.0)


class SoundEffectsEngine:
    """Synthesizes and plays lightweight procedural SFX asynchronously."""

    def __init__(self, muted: bool = False) -> None:
        self.muted = muted
        self._available = sd is not None
        rng = np.random.default_rng(42)
        self._bank: dict[str, np.ndarray] = {
            "Fire": _synth_fire_whoosh(rng),
            "Ice": _synth_ice_chime(),
            "Lightning": _synth_lightning_crack(rng),
            "Earth": _synth_earth_rumble(rng),
            "Shadow": _synth_shadow_hum(),
            "shield": _synth_shield_block(),
            "ulti": _synth_ulti_explosion(rng),
            "ko": _synth_ko_fanfare(),
            "page_turn": _synth_page_turn(rng),
        }

    def set_muted(self, muted: bool) -> None:
        self.muted = bool(muted)

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted

    def get_waveform(self, key: str) -> Optional[np.ndarray]:
        """Return the synthesized float32 waveform array for testing/inspection."""
        return self._bank.get(key)

    def play(self, key: str) -> None:
        """Play a sound effect asynchronously without blocking the UI thread."""
        if self.muted or not self._available or sd is None:
            return
        wave = self._bank.get(key)
        if wave is None:
            return

        def _worker() -> None:
            try:
                sd.play(wave, samplerate=SAMPLE_RATE, blocking=True)
            except Exception:
                # Gracefully ignore missing/busy audio output devices
                pass

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
