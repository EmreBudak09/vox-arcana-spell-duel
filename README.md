# Vox Arcana — Offline Voice-Activated Spellcasting Duel

[![Tests](https://github.com/EmreBudak09/vox-arcana-spell-duel/actions/workflows/tests.yml/badge.svg)](https://github.com/EmreBudak09/vox-arcana-spell-duel/actions/workflows/tests.yml)

**Vox Arcana** is an offline, voice-activated spellcasting duel desktop application built with **Python**, **PySide6**, **Vosk**, **OpenCV**, **PyTorch**, and **SQLite**. Players study spells in a bilingual parchment Grimoire, practice phonetic pronunciation with fuzzy matching, unleash real-time AR spell effects over a live webcam feed, and battle in a local 2-player turn-based duel where vocal intensity scales spell damage.

> **Current Status:** Phase 4 complete — *Procedural SFX, Wizard Classes, Turn Timer, Magic Circle AR, SQLite History, CNN Trainer & GitHub Actions CI*

---

## Screenshots

### Grimoire Mode — English & Turkish (Live TR/EN Toggle)
| English (`Ignis Maxima` — Fuzzy Match PASS) | Turkish (`Glacies Aegis` — Exact Match) |
| :---: | :---: |
| ![Grimoire English](docs/screenshots/grimoire_en.png) | ![Grimoire Turkish](docs/screenshots/grimoire_tr.png) |

### Live AR Arena — Vocal Intensity CNN & 2-Player Duel Mode
| Free Cast — Fire AR + Roar CNN (`1.5x`) | 2-Player Duel — Finish / Ulti Ready + Lightning AR |
| :---: | :---: |
| ![Arena Fire AR](docs/screenshots/arena_fire_ar.png) | ![Arena 2-Player Duel](docs/screenshots/arena_duel_ulti.png) |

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
│   ├── audio_listener.py    # Offline mic capture + Vosk STT QThread (with raw PCM emission)
│   ├── ar_effects.py        # Real-time OpenCV/NumPy AR spell effects (scaled by CNN tier & Ulti)
│   ├── vocal_cnn.py         # PyTorch 2D VocalIntensityCNN + hybrid RMS/spectral fallback
│   └── duel_engine.py       # 2-player turn-based duel engine, shields, Finish Bar & Ulti
├── ui/
│   ├── __init__.py
│   ├── styles.py            # Light/parchment Grimoire & Arena QSS theme
│   ├── grimoire_window.py   # Main window with mode switcher, TR/EN toggle & two-page spellbook
│   └── arena_window.py      # Live webcam Arena with Free Cast & 2-Player Duel HUD
├── main.py                  # Application entry point
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Features by Phase

### Phase 1 — The Grimoire & Fuzzy Spell Matcher
- **25 Elemental Spells (`assets/spells.json`)** across **Fire (*Ignis*)**, **Ice (*Glacies*)**, **Lightning (*Fulmen*)**, **Earth (*Terra*)**, and **Shadow (*Umbra*)**.
- **Adaptive Levenshtein Fuzzy Matcher (`core/spell_matcher.py`)**: compares spoken/typed input against Latin names and phonetic readings (`1`–`3` edit tolerance).
- **Offline Speech Recognition (`core/audio_listener.py`)**: non-blocking `QThread` powered by `vosk` + `sounddevice` with Windows non-ASCII path handling and **Demo Text Mode** fallback.
- **Two-Page Parchment Grimoire UI**: spell name, element badge, large phonetic guide, Attack/Shield badge, power bar, affinity, lore, difficulty stars, and live PASS/FAIL pronunciation tester.

### Phase 2 — Bilingual TR/EN Support & Live Webcam AR Effects
- **Dynamic Bilingual Localization (`core/i18n.py`)**: instant **🇹🇷 TR / 🇬🇧 EN** toggle updates every UI element, spell description, phonetic guide, and combat log message without restarting.
- **Real-Time AR Spell Effects (`core/ar_effects.py`)**: mirrored live webcam feed (`cv2.VideoCapture`) with dark styled **Fallback Canvas** when no camera is attached.
  - **Fire:** rising glowing flame particles & warm flash
  - **Ice:** blue crystalline frost borders & falling snow/ice shards
  - **Lightning:** jagged branching electric bolts & cyan/white flash
  - **Earth:** camera screen shake & rising rock/dust particles
  - **Shadow:** purple vignette darkening & expanding energy rings

### Phase 3 — CNN Vocal Intensity Scaling, 2-Player Duel & Ulti Finisher
- **CNN Vocal Intensity Scaling (`core/vocal_cnn.py`)**:
  - Lightweight PyTorch 2D CNN (`VocalIntensityCNN`) operating on `(1, 64, 64)` log-Mel spectrogram patches extracted from raw mic PCM audio.
  - 3 intensity tiers:
    - **Whisper / Low:** `0.7x` damage & smaller AR effect
    - **Normal / Clear:** `1.0x` damage & standard AR effect
    - **Roar / Critical:** `1.5x` damage & massive intensified AR effect
  - Gracefully uses a hybrid normalized RMS + spectral energy fallback when no pre-trained `models/vocal_cnn.pt` weights file is present.
  - Displays a live **Vocal Power (CNN)** meter inside the Arena header.
- **2-Player Turn-Based Duel Engine (`core/duel_engine.py`)**:
  - Player 1 (**Blue**) vs. Player 2 (**Red**), **100 HP** each, active turn indicator, incoming spell alert, and bilingual **Combat Log**.
  - **Elemental Advantage:** strong element = `1.4x`, weak element = `0.75x`.
  - **Elemental Shields:** matching or counter shield absorbs up to **85%** of incoming attack damage (non-matching absorbs `35%`).
- **Finish Bar & Unblockable Ulti:**
  - When a player's HP drops below **25%**, the glowing **FINISH / ULTI READY!** banner activates for their opponent.
  - Speaking or typing the 3-word Ulti chant **`"Ignis Maxima Fulmen"`** (or clicking **Cast Ulti!**) triggers an unblockable combined AR finisher, ending the match with a **K.O. / Victory** overlay and **New Duel** button.

### Phase 4 — Procedural SFX, Gameplay Depth, SQLite History, CNN Trainer & CI
- **Procedural Sound Effects (`core/sfx.py`)**: synthesized in-memory NumPy audio played asynchronously via `sounddevice` (Fire whoosh, Ice chime, Lightning crack, Earth rumble, Shadow hum, Shield block, Ulti explosion, K.O. fanfare, and Grimoire page turn) with a **🔊 SFX / 🔇 Muted** toggle in the header.
- **Wizard Classes & 8-Second Turn Timer (`core/duel_engine.py`, `ui/arena_window.py`)**:
  - Choose between **Pyromancer**, **Cryomancer**, **Stormcaller**, **Geomancer**, and **Shadowmancer** before/during duels (`+15%` matching-element attack bonus, `+10%` extra damage taken from weak-element attacks).
  - Live **8-second countdown bar** during Duel Mode; running out of time triggers **5 HP** fizzle backlash and passes the turn.
- **Magic Circle AR Overlay (`core/ar_effects.py`)**: rotating glowing geometric rune circle colored by the cast element and scaled by vocal intensity / Ulti.
- **SQLite Duel History & Leaderboard (`core/history_db.py`, `ui/history_dialog.py`)**: local `data/vox_arcana.db` (gitignored) storing completed duels, accessible via the **🏆 History** header button with aggregate stats (Total Duels, Highest Roar Score, Most Used Element).
- **Standalone CNN Trainer (`scripts/train_vocal_cnn.py`)**: train `VocalIntensityCNN` using either synthetic Mel-spectrogram patches (`--synthetic`) or your own microphone recordings (`--record`).
- **Automated Unit Tests & CI (`tests/`, `.github/workflows/tests.yml`)**: `pytest` suite covering pure core logic (`spell_matcher`, `duel_engine`, `vocal_cnn`, `history_db`), automatically run on push/PR to `main`.

---

## Testing & CNN Training

### Run Unit Tests
```bash
pytest -v
```

### Train VocalIntensityCNN
```bash
# Quick synthetic pipeline check (saves assets/vocal_cnn.pt)
python scripts/train_vocal_cnn.py --synthetic --epochs 6

# Record your own Whisper / Normal / Roar clips and train
python scripts/train_vocal_cnn.py --record --samples-per-class 5 --epochs 12
```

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

### 3. Launch Vox Arcana

```bash
python main.py
```

### 4. Controls & Modes
- **Grimoire ↔ Arena:** Use the **📖 Grimoire** / **🎥 Arena (Live AR)** buttons in the top header.
- **Free Cast ↔ 2-Player Duel:** Inside Arena mode, toggle between **Free Cast (Practice)** and **2-Player Duel**.
- **English ↔ Turkish:** Click **🇹🇷 TR / 🇬🇧 EN** in the top header at any time.
- **Simulated Delivery Intensity (text mode):**
  - `ignis maxima!` or `IGNIS MAXIMA` → **Roar / Critical (`1.5x`)**
  - `(ignis maxima)` or `ignis maxima...` → **Whisper (`0.7x`)**
  - `ignis maxima` → **Normal (`1.0x`)**
