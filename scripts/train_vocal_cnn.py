"""Standalone PyTorch training script for Vox Arcana's VocalIntensityCNN.

Supports two modes:
  1. --synthetic : Generates synthetic (1, 64, 64) Mel-spectrogram patches for
                   fast end-to-end pipeline verification and saves model weights.
  2. --record    : Captures short Whisper / Normal / Roar microphone clips into
                   data/vocal_samples/ and trains on your own voice.

Usage:
    python scripts/train_vocal_cnn.py --synthetic --epochs 6
    python scripts/train_vocal_cnn.py --record --samples-per-class 5 --epochs 12
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import time

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

# Allow running directly via `python scripts/train_vocal_cnn.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.vocal_cnn import TIER_NAMES, VocalIntensityCNN, compute_mel_spectrogram_patch


DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "assets" / "vocal_cnn.pt"
DEFAULT_SAMPLES_DIR = PROJECT_ROOT / "data" / "vocal_samples"
SAMPLE_RATE = 16000


def generate_synthetic_dataset(
    samples_per_class: int = 80, seed: int = 42
) -> tuple[np.ndarray, np.ndarray]:
    """Generate realistic synthetic log-Mel patches for Whisper/Normal/Roar."""
    rng = np.random.default_rng(seed)
    xs: list[np.ndarray] = []
    ys: list[int] = []

    class_profiles = [
        (0.35, 0.22, 0.12),  # whisper: low energy, mostly soft noise
        (1.35, 0.45, 0.22),  # normal: mid energy, clear formant band
        (2.85, 0.65, 0.35),  # roar: high broadband energy + strong harmonics
    ]

    for label, (base_amp, spread, noise_std) in enumerate(class_profiles):
        for _ in range(samples_per_class):
            patch = rng.normal(0.0, noise_std, size=(64, 64)).astype(np.float32)
            # Energy envelope across time
            t = np.linspace(0, np.pi, 64, dtype=np.float32)[None, :]
            env = np.maximum(0.0, np.sin(t)) ** 0.7
            # Frequency band emphasis
            f = np.linspace(0, 1, 64, dtype=np.float32)[:, None]
            band = np.exp(-((f - (0.18 + 0.16 * label)) ** 2) / (2 * spread * spread))
            amp = base_amp * rng.uniform(0.78, 1.22)
            patch = np.clip(patch + amp * band * env, 0.0, None)
            xs.append(patch[None, :, :])
            ys.append(label)

    x_arr = np.stack(xs, axis=0).astype(np.float32)
    y_arr = np.array(ys, dtype=np.int64)
    return x_arr, y_arr


def record_dataset(
    samples_per_class: int = 5,
    clip_seconds: float = 1.6,
    samples_dir: Path = DEFAULT_SAMPLES_DIR,
) -> tuple[np.ndarray, np.ndarray]:
    """Capture short Whisper / Normal / Roar microphone clips for personal training."""
    try:
        import sounddevice as sd
    except ImportError as exc:
        raise RuntimeError("sounddevice is required for --record mode.") from exc

    samples_dir.mkdir(parents=True, exist_ok=True)
    xs: list[np.ndarray] = []
    ys: list[int] = []

    print(f"Recording {samples_per_class} clips per class ({clip_seconds:.1f}s each).")
    for label, tier in enumerate(TIER_NAMES):
        tier_dir = samples_dir / tier
        tier_dir.mkdir(parents=True, exist_ok=True)
        for i in range(samples_per_class):
            input(f"[{tier.upper()} {i + 1}/{samples_per_class}] Press Enter and speak...")
            print("  Recording...")
            audio = sd.rec(
                int(clip_seconds * SAMPLE_RATE),
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="int16",
            )
            sd.wait()
            pcm_bytes = audio.tobytes()
            clip_path = tier_dir / f"{tier}_{int(time.time())}_{i + 1}.npy"
            np.save(str(clip_path), audio)
            mel, _rms, _spec = compute_mel_spectrogram_patch(
                pcm_bytes, sample_rate=SAMPLE_RATE
            )
            xs.append(mel[None, :, :])
            ys.append(label)
            print(f"  Saved {clip_path.name}")

    return np.stack(xs, axis=0).astype(np.float32), np.array(ys, dtype=np.int64)


def train_model(
    x: np.ndarray,
    y: np.ndarray,
    epochs: int = 8,
    batch_size: int = 16,
    lr: float = 1e-3,
    output_path: Path = DEFAULT_OUTPUT_PATH,
) -> Path:
    """Train VocalIntensityCNN and save its PyTorch state_dict."""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    dataset = TensorDataset(torch.from_numpy(x), torch.from_numpy(y))
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=True)

    model = VocalIntensityCNN(num_classes=3).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    print(f"Training VocalIntensityCNN on {device} ({len(dataset)} samples, {epochs} epochs)...")
    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        correct = 0
        total = 0

        for bx, by in loader:
            bx = bx.to(device)
            by = by.to(device)
            optimizer.zero_grad()
            logits = model(bx)
            loss = criterion(logits, by)
            loss.backward()
            optimizer.step()

            running_loss += float(loss.item()) * bx.size(0)
            preds = logits.argmax(dim=1)
            correct += int((preds == by).sum().item())
            total += int(by.size(0))

        avg_loss = running_loss / max(1, total)
        acc = (correct / max(1, total)) * 100.0
        print(f"  Epoch {epoch:02d}/{epochs:02d} — loss: {avg_loss:.4f}  acc: {acc:.1f}%")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.cpu().state_dict(), str(output_path))
    print(f"Saved trained weights to: {output_path}")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train Vox Arcana's VocalIntensityCNN model."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--synthetic",
        action="store_true",
        help="Generate synthetic Mel-spectrogram patches for quick pipeline verification.",
    )
    mode.add_argument(
        "--record",
        action="store_true",
        help="Record Whisper / Normal / Roar audio clips from your microphone.",
    )
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--samples-per-class", type=int, default=80)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.synthetic:
        x, y = generate_synthetic_dataset(samples_per_class=args.samples_per_class)
    else:
        count = min(args.samples_per_class, 15) if args.samples_per_class == 80 else args.samples_per_class
        x, y = record_dataset(samples_per_class=count)

    train_model(
        x,
        y,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        output_path=args.output,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
