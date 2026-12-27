# Vox Arcana — Offline Voice-Activated Spellcasting Duel

**Vox Arcana** is an offline, voice-activated spellcasting duel desktop application built with **Python** and **PySide6**. Players browse an illustrated bilingual Grimoire of Latin-inspired elemental spells, practice their phonetic pronunciation, and unleash real-time AR spell effects over a live mirrored webcam feed.

> **Current Status:** Phase 2 complete — *Bilingual TR/EN Support & Live Webcam AR Arena*

---

## Project Architecture

```text
vox-arcana-spell-duel/
├── assets/
│   └── spells.json          # 25 fantasy/Latin spells across 5 elements (TR + EN)
├── core/
│   ├── __init__.py
│   ├── i18n.py              # Bilingual localization module (English / Turkish)
│   ├── spell_matcher.py     # Levenshtein distance fuzzy matching engine
│   ├── audio_listener.py    # Offline mic capture + Vosk STT QThread (with Windows non-ASCII path fix)
│   └── ar_effects.py        # Real-time OpenCV/NumPy AR spell effects engine
├── ui/
│   ├── __init__.py
│   ├── styles.py            # Light/parchment high-contrast Grimoire & Arena QSS theme
│   ├── grimoire_window.py   # Main window with mode switcher, TR/EN toggle & two-page spellbook
│   └── arena_window.py      # Live mirrored webcam Arena with AR HUD & quick-test controls
├── main.py                  # Application entry point
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Phase 1 & Phase 2 Features

### Phase 1 — The Grimoire & Fuzzy Spell Matcher
- **25 Elemental Spells (`assets/spells.json`)** across 5 elements:
  - **Fire** (*Ignis*) — strong vs. Ice, weak vs. Shadow
  - **Ice** (*Glacies*) — strong vs. Earth, weak vs. Fire
  - **Lightning** (*Fulmen*) — strong vs. Shadow, weak vs. Earth
  - **Earth** (*Terra*) — strong vs. Lightning, weak vs. Ice
  - **Shadow** (*Umbra*) — strong vs. Fire, weak vs. Lightning
- **Adaptive Levenshtein Fuzzy Matcher (`core/spell_matcher.py`)**: compares spoken or typed input against Latin spell names and Turkish phonetic readings with dynamic edit-distance tolerance (`1`–`3` edits).
- **Offline Speech Recognition (`core/audio_listener.py`)**: non-blocking `QThread` powered by `vosk` + `sounddevice`, with automatic Windows 8.3 short-path handling for non-ASCII paths and seamless **Demo Text Mode** fallback.
- **Two-Page Parchment Grimoire UI**: spell name, element badge, large phonetic guide, Attack/Shield badge, power bar, elemental affinity, Turkish/English lore, difficulty stars, and live PASS/FAIL pronunciation tester.

### Phase 2 — Bilingual TR/EN Support & Live Webcam AR Effects
- **Dynamic Bilingual Localization (`core/i18n.py`)**:
  - Click the **🇹🇷 TR / 🇬🇧 EN** toggle button in the top header bar to instantly switch all UI labels, buttons, tabs, element badges, status messages, phonetic guides, and spell descriptions between English and Turkish **without restarting the app**.
  - Every spell in `assets/spells.json` now includes `description_en` and `pronunciation_en` alongside `description_tr` and `pronunciation_tr`.
- **Live Webcam & Real-Time AR Spell Effects (`ui/arena_window.py`, `core/ar_effects.py`)**:
  - Switch between **📖 Grimoire** and **🎥 Arena (Live AR)** using the mode switcher in the top header bar.
  - Displays a mirrored live webcam feed (`cv2.VideoCapture`) with a graceful dark styled **Fallback Canvas** when no webcam is detected so every effect can still be tested.
  - **Elemental AR Effects:**
    - **Fire (*Ignis*):** Rising glowing orange/red flame particles and warm screen flash.
    - **Ice (*Glacies*):** Blue crystalline frost borders and falling snow/ice shards.
    - **Lightning (*Fulmen*):** Jagged branching electric bolts across the frame and brief white/cyan flash.
    - **Earth (*Terra*):** Brief camera screen shake + rising rock/dust particles from the bottom.
    - **Shadow (*Umbra*):** Vignette darkening + expanding purple/black energy rings.
  - **On-Screen HUD Overlay:** Shows the last cast spell name, element, match confidence %, and active effect timer bar.

---

## How to Run

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Optional: Enable Offline Voice Recognition (Vosk)

1. Download a lightweight Vosk model (e.g. `vosk-model-small-tr-0.3` or `vosk-model-small-en-us-0.15`) from https://alphacephei.com/vosk/models
2. Extract it into:
   ```text
   vox-arcana-spell-duel/models/vosk-model-small-tr-0.3
   ```
   *(Or set the `VOX_ARCANA_VOSK_MODEL` environment variable.)*
   > The `models/` directory is ignored by Git via `.gitignore`.

### 3. Launch the Application

```bash
python main.py
```

### 4. Switching Modes & Languages
- **Grimoire ↔ Arena:** Use the **📖 Grimoire** / **🎥 Arena (Live AR)** buttons in the top header bar.
- **English ↔ Turkish:** Click the **🇹🇷 TR / 🇬🇧 EN** button in the top header bar at any time.
- **Testing AR Effects Without a Webcam:** Enter Arena mode and cast a spell via voice, type a spell name, or click the quick elemental test buttons (`Fire`, `Ice`, `Lightning`, `Earth`, `Shadow`).

---

## Roadmap

- **Phase 1 (Complete):** Grimoire UI, 25-spell database, Levenshtein fuzzy matcher, and offline Vosk listener wrapper.
- **Phase 2 (Complete):** Dynamic bilingual TR/EN support and Live Webcam AR Spell Effects Arena.
- **Phase 3:** CNN Vocal Intensity Scaling & 2-Player Duel Mode — audio energy/spectral CNN model to scale spell power by vocal delivery, plus turn-based and real-time local 2-player duels.
