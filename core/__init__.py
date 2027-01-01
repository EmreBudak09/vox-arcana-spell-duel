"""Core spell matching, i18n, AR effects, vocal CNN, duel engine, SFX, DB, and audio."""

from .spell_matcher import SpellMatcher, SpellMatchResult, levenshtein_distance
from .i18n import I18n
from .vocal_cnn import VocalIntensityCNN, VocalIntensityAnalyzer, VocalIntensityResult
from .duel_engine import DuelEngine, DuelTurnOutcome, WIZARD_CLASSES, is_ulti_incantation
from .sfx import SoundEffectsEngine
from .history_db import DuelHistoryDB, DuelRecord, LeaderboardStats

try:
    from .audio_listener import AudioListenerThread, check_voice_availability
except ImportError:  # pragma: no cover - allows headless unit tests without PySide6
    AudioListenerThread = None  # type: ignore[assignment,misc]
    check_voice_availability = None  # type: ignore[assignment]

try:
    from .ar_effects import AREffectsEngine
except ImportError:  # pragma: no cover - allows headless unit tests without OpenCV
    AREffectsEngine = None  # type: ignore[assignment,misc]

__all__ = [
    "SpellMatcher",
    "SpellMatchResult",
    "levenshtein_distance",
    "AudioListenerThread",
    "check_voice_availability",
    "I18n",
    "AREffectsEngine",
    "VocalIntensityCNN",
    "VocalIntensityAnalyzer",
    "VocalIntensityResult",
    "DuelEngine",
    "DuelTurnOutcome",
    "WIZARD_CLASSES",
    "is_ulti_incantation",
    "SoundEffectsEngine",
    "DuelHistoryDB",
    "DuelRecord",
    "LeaderboardStats",
]
