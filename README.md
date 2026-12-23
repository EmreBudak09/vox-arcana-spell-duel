# Vox Arcana — Offline Voice-Activated Spellcasting Duel

**Vox Arcana** is an offline, voice-activated spellcasting duel desktop application built with **Python** and **PySide6**. Players browse an illustrated Grimoire of Latin-inspired elemental spells, practice their phonetic pronunciation, and cast spells using offline speech recognition with adaptive fuzzy matching.

> **Current Status:** Phase 1 complete — *The Grimoire & Fuzzy Spell Matcher*

---

## Project Architecture

```text
vox-arcana-spell-duel/
├── assets/
│   └── spells.json          # 25 fantasy/Latin spells across 5 elements
├── core/
│   ├── __init__.py
│   ├── spell_matcher.py     # Levenshtein distance fuzzy matching engine
│   └── audio_listener.py    # Offline mic capture + Vosk STT QThread (with demo fallback)
├── ui/
│   ├── __init__.py
│   ├── styles.py            # Light/parchment high-contrast Grimoire QSS theme
│   └── grimoire_window.py   # Two-page open spellbook UI with page flipping & mic test
├── main.py                  # Application entry point
├── requirements.txt
└── README.md
```

---

## Phase 1 Features

- **25 Elemental Spells (`assets/spells.json`)** across 5 elements:
  - **Fire** (*Ignis*) — strong vs. Ice, weak vs. Shadow
  - **Ice** (*Glacies*) — strong vs. Earth, weak vs. Fire
  - **Lightning** (*Fulmen*) — strong vs. Shadow, weak vs. Earth
  - **Earth** (*Terra*) — strong vs. Lightning, weak vs. Ice
  - **Shadow** (*Umbra*) — strong vs. Fire, weak vs. Lightning
  - Each entry contains: `id`, `name`, `pronunciation_tr`, `element`, `element_latin`, `type` (`attack`/`shield`), `power` (1–100), `strong_against`, `weak_against`, `description_tr`, and `difficulty` (1–5).
- **Adaptive Levenshtein Fuzzy Matcher (`core/spell_matcher.py`)**:
  - Compares spoken or typed text against both the Latin spell name and its Turkish phonetic pronunciation guide.
  - Folds Turkish characters (`İ`, `ı`, `ğ`, `ş`, `ç`, `ö`, `ü`) and strips hyphens/punctuation cleanly.
  - Dynamic edit-distance tolerance: `1` edit for short spells, `2` edits for normal spells, and up to `3` edits for very long/high-difficulty spells.
  - Rejects unrelated words and reports exact edit distance, confidence percentage, and PASS/FAIL status.
- **Offline Speech Recognition Wrapper (`core/audio_listener.py`)**:
  - Non-blocking `QThread` powered by `vosk` + `sounddevice`.
  - Gracefully falls back to **Demo Text Mode** when `vosk` or the local model directory is not installed, allowing immediate testing of the fuzzy matcher.
- **Two-Page Parchment Grimoire UI (`ui/grimoire_window.py`, `ui/styles.py`)**:
  - Light/parchment cream open-book layout with high-contrast ink typography and distinct elemental colors.
  - **Left Page:** Spell name, element badge, large phonetic pronunciation guide, Attack/Shield type, power bar, and elemental strengths/weaknesses.
  - **Right Page:** Turkish lore description, difficulty stars, interactive **Test Pronunciation** panel (mic or simulated text input) with live PASS/FAIL result card, edit distance, and confidence percentage.
  - Element filter bar (`All`, `Fire`, `Ice`, `Lightning`, `Earth`, `Shadow`) and Previous/Next page navigation (plus `Left` / `Right` arrow key shortcuts).

---

## How to Run

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Optional: Enable Offline Voice Recognition (Vosk)

Vox Arcana runs immediately in **Demo Text Mode** without a speech model. To enable live offline microphone recognition:

1. Download a lightweight Vosk model (for example, `vosk-model-small-en-us-0.15`) from the official Vosk models page: https://alphacephei.com/vosk/models
2. Extract it into:
   ```text
   vox-arcana-spell-duel/models/vosk-model-small-en-us-0.15
   ```
   *(Or set the `VOX_ARCANA_VOSK_MODEL` environment variable to point to your model directory.)*

### 3. Launch the Application

```bash
python main.py
```

---

## Roadmap

- **Phase 1 (Complete):** Grimoire UI, 25-spell database, Levenshtein fuzzy matcher, and offline Vosk listener wrapper with demo text fallback.
- **Phase 2:** Live Webcam & AR Spell Effects — real-time hand/pose tracking with dynamic OpenCV/particle elemental visuals synced to cast spells.
- **Phase 3:** CNN Vocal Intensity Scaling & 2-Player Duel Mode — audio energy/spectral CNN model to scale spell power by vocal delivery, plus turn-based and real-time local 2-player duels.
