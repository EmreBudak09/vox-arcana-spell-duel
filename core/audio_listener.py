"""Offline microphone capture and Vosk speech-to-text wrapper.

Runs recognition in a non-blocking QThread so the PySide6 UI stays responsive.
If `vosk`, `sounddevice`, or the local Vosk model directory is unavailable,
the module reports a clear status message so the app seamlessly falls back
to simulated text input for testing the spell matcher.
"""

from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import queue
import sys
import time
from typing import Optional

from PySide6.QtCore import QThread, Signal

try:
    import sounddevice as sd
except ImportError:  # pragma: no cover - optional dependency
    sd = None

try:
    from vosk import KaldiRecognizer, Model, SetLogLevel
except ImportError:  # pragma: no cover - optional dependency
    KaldiRecognizer = None
    Model = None
    SetLogLevel = None


DEFAULT_SAMPLE_RATE = 16000
DEFAULT_MODEL_RELATIVE_PATH = Path("models") / "vosk-model-small-tr-0.3"


def _to_vosk_safe_path(model_path: Path) -> str:
    """Return an ASCII-safe path string for Vosk on Windows.

    Vosk's C++ loader fails with 'Failed to create a model' when a Windows
    path contains non-ASCII characters (e.g. 'Masaüstü'). Using the Windows
    8.3 short path (or an ASCII relative path fallback) avoids the issue
    without requiring the user to move the project folder.
    """
    resolved = model_path.resolve()
    path_str = str(resolved)
    if sys.platform != "win32" or path_str.isascii():
        return path_str

    buffer = ctypes.create_unicode_buffer(1024)
    length = ctypes.windll.kernel32.GetShortPathNameW(path_str, buffer, 1024)
    if length and buffer.value.isascii():
        return buffer.value

    try:
        rel_path = os.path.relpath(resolved, Path.cwd())
        if rel_path.isascii():
            return rel_path
    except ValueError:
        pass

    return path_str


def resolve_vosk_model_path(custom_path: Optional[str | Path] = None) -> Path:
    """Resolve the expected Vosk model directory path."""
    if custom_path:
        return Path(custom_path)
    env_path = os.environ.get("VOX_ARCANA_VOSK_MODEL")
    if env_path:
        return Path(env_path)
    project_root = Path(__file__).resolve().parent.parent
    return project_root / DEFAULT_MODEL_RELATIVE_PATH


def check_voice_availability(
    model_path: Optional[str | Path] = None,
) -> tuple[bool, str]:
    """Check whether offline voice recognition is ready to run.

    Returns:
        (is_available, status_message)
    """
    if sd is None:
        return (
            False,
            "Demo Text Mode: 'sounddevice' is not installed. "
            "Run 'pip install sounddevice' to enable microphone capture.",
        )
    if Model is None or KaldiRecognizer is None:
        return (
            False,
            "Demo Text Mode: 'vosk' is not installed. "
            "Run 'pip install vosk' and download a Vosk model to enable offline voice.",
        )

    resolved = resolve_vosk_model_path(model_path)
    if not resolved.exists() or not resolved.is_dir():
        return (
            False,
            f"Demo Text Mode: Vosk model not found at '{resolved}'. "
            "Download a model (e.g. vosk-model-small-en-us-0.15) into the 'models/' "
            "folder or type an incantation below to test the matcher.",
        )

    return (True, f"Offline Mic Ready (Vosk: {resolved.name})")


class AudioListenerThread(QThread):
    """Non-blocking QThread that captures microphone audio and runs Vosk STT."""

    listening_started = Signal()
    partial_result = Signal(str)
    pcm_captured = Signal(bytes)
    final_result = Signal(str)
    error_occurred = Signal(str)
    listening_stopped = Signal()

    def __init__(
        self,
        model_path: Optional[str | Path] = None,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        listen_timeout: float = 6.0,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.model_path = resolve_vosk_model_path(model_path)
        self.sample_rate = sample_rate
        self.listen_timeout = listen_timeout
        self._stop_requested = False
        self._audio_queue: queue.Queue[bytes] = queue.Queue()

    def request_stop(self) -> None:
        """Signal the listener loop to stop gracefully."""
        self._stop_requested = True

    def _audio_callback(self, indata, frames, time_info, status) -> None:  # noqa: ARG002
        if not self._stop_requested:
            self._audio_queue.put(bytes(indata))

    def run(self) -> None:
        """Capture mic audio and emit recognized text without blocking the UI."""
        self._stop_requested = False
        available, reason = check_voice_availability(self.model_path)
        if not available:
            self.error_occurred.emit(reason)
            self.listening_stopped.emit()
            return

        # Clear any stale queued frames.
        while not self._audio_queue.empty():
            try:
                self._audio_queue.get_nowait()
            except queue.Empty:
                break

        try:
            if SetLogLevel is not None:
                SetLogLevel(-1)
            safe_model_path = _to_vosk_safe_path(self.model_path)
            model = Model(safe_model_path)
            recognizer = KaldiRecognizer(model, self.sample_rate)

            self.listening_started.emit()
            start_time = time.monotonic()
            recognized_text = ""
            captured_chunks: list[bytes] = []

            with sd.RawInputStream(
                samplerate=self.sample_rate,
                blocksize=4000,
                dtype="int16",
                channels=1,
                callback=self._audio_callback,
            ):
                while not self._stop_requested:
                    if time.monotonic() - start_time >= self.listen_timeout:
                        break
                    try:
                        data = self._audio_queue.get(timeout=0.15)
                    except queue.Empty:
                        continue

                    captured_chunks.append(data)

                    if recognizer.AcceptWaveform(data):
                        result_json = json.loads(recognizer.Result())
                        text = result_json.get("text", "").strip()
                        if text:
                            recognized_text = text
                            break
                    else:
                        partial_json = json.loads(recognizer.PartialResult())
                        partial_text = partial_json.get("partial", "").strip()
                        if partial_text:
                            self.partial_result.emit(partial_text)

                if not recognized_text:
                    final_json = json.loads(recognizer.FinalResult())
                    recognized_text = final_json.get("text", "").strip()

            if captured_chunks:
                self.pcm_captured.emit(b"".join(captured_chunks))
            self.final_result.emit(recognized_text)
        except Exception as exc:
            self.error_occurred.emit(f"Microphone / Vosk error: {exc}")
        finally:
            self.listening_stopped.emit()
