"""Two-page open Grimoire window for Vox Arcana Phase 1."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from core.audio_listener import AudioListenerThread, check_voice_availability
from core.spell_matcher import SpellMatcher, SpellMatchResult
from ui.styles import GRIMOIRE_QSS, get_element_style

ELEMENTS = ["All", "Fire", "Ice", "Lightning", "Earth", "Shadow"]


def load_spells(spells_path: Path) -> list[dict[str, Any]]:
    """Load the spell database JSON from disk."""
    with spells_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list) or not data:
        raise ValueError(f"Spell database at '{spells_path}' is empty or invalid.")
    return data


class GrimoireWindow(QMainWindow):
    """Main two-page open spellbook window with fuzzy pronunciation testing."""

    def __init__(self, spells_path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Vox Arcana — The Grimoire (Phase 1)")
        self.resize(1160, 770)
        self.setMinimumSize(980, 670)
        self.setStyleSheet(GRIMOIRE_QSS)

        self.all_spells: list[dict[str, Any]] = load_spells(spells_path)
        self.filtered_spells: list[dict[str, Any]] = list(self.all_spells)
        self.current_index: int = 0
        self.current_element: str = "All"
        self.matcher = SpellMatcher(self.all_spells)

        self.voice_available, self.voice_status_message = check_voice_availability()
        self.listener_thread: AudioListenerThread | None = None

        self._build_ui()
        self._bind_shortcuts()
        self._update_voice_status_ui()
        self._render_current_spell()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget(objectName="CentralCanvas")
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(26, 18, 26, 18)
        root_layout.setSpacing(14)

        root_layout.addLayout(self._build_header())
        root_layout.addLayout(self._build_filter_bar())
        root_layout.addWidget(self._build_open_book(), stretch=1)
        root_layout.addLayout(self._build_navigation_footer())

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("VOX ARCANA  ·  THE GRIMOIRE", objectName="AppTitle")
        subtitle = QLabel(
            "Offline Voice-Activated Spellcasting Duel — Phase 1: Spellbook & Pronunciation Matcher",
            objectName="AppSubtitle",
        )
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col)

        header.addStretch(1)

        self.voice_status_pill = QLabel("", objectName="VoiceStatusPill")
        self.voice_status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self.voice_status_pill)

        return header

    def _build_filter_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(8)

        label = QLabel("ELEMENT FILTER:", objectName="SectionLabel")
        bar.addWidget(label)

        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        self.filter_buttons: dict[str, QPushButton] = {}

        for element in ELEMENTS:
            count = (
                len(self.all_spells)
                if element == "All"
                else sum(1 for s in self.all_spells if s["element"] == element)
            )
            btn = QPushButton(f"{element} ({count})", objectName="FilterBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if element == "All":
                btn.setChecked(True)
            btn.clicked.connect(lambda checked, el=element: self._on_filter_selected(el))
            self.filter_group.addButton(btn)
            self.filter_buttons[element] = btn
            bar.addWidget(btn)

        bar.addStretch(1)
        return bar

    def _build_open_book(self) -> QFrame:
        cover = QFrame(objectName="BookCover")
        cover_layout = QHBoxLayout(cover)
        cover_layout.setContentsMargins(6, 6, 6, 6)

        inner = QFrame(objectName="BookInner")
        inner_layout = QHBoxLayout(inner)
        inner_layout.setContentsMargins(0, 0, 0, 0)
        inner_layout.setSpacing(0)

        left_page = self._build_left_page()
        spine = QFrame(objectName="BookSpine")
        right_page = self._build_right_page()

        inner_layout.addWidget(left_page, stretch=1)
        inner_layout.addWidget(spine)
        inner_layout.addWidget(right_page, stretch=1)

        cover_layout.addWidget(inner)
        return cover

    def _build_left_page(self) -> QFrame:
        page = QFrame(objectName="LeftPage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 26, 30, 26)
        layout.setSpacing(14)

        # Kicker row
        top_row = QHBoxLayout()
        self.left_kicker = QLabel("FOLIO I", objectName="PageKicker")
        self.type_badge = QLabel("ATTACK", objectName="TypeBadge")
        top_row.addWidget(self.left_kicker)
        top_row.addStretch(1)
        top_row.addWidget(self.type_badge)
        layout.addLayout(top_row)

        # Spell title
        self.spell_name_label = QLabel("Ignis Maxima", objectName="SpellTitle")
        self.spell_name_label.setWordWrap(True)
        layout.addWidget(self.spell_name_label)

        # Element badge
        badge_row = QHBoxLayout()
        self.element_badge = QLabel("FIRE · IGNIS")
        self.element_badge.setSizePolicy(
            QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed
        )
        badge_row.addWidget(self.element_badge)
        badge_row.addStretch(1)
        layout.addLayout(badge_row)

        layout.addSpacing(4)

        # BIG phonetic pronunciation guide
        pron_box = QFrame(objectName="PronunciationBox")
        pron_layout = QVBoxLayout(pron_box)
        pron_layout.setContentsMargins(18, 18, 18, 18)
        pron_layout.setSpacing(6)

        pron_header = QLabel("PHONETIC PRONUNCIATION GUIDE (TR)", objectName="SectionLabel")
        pron_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pronunciation_label = QLabel("İg-nis Mak-si-ma", objectName="PronunciationText")
        self.pronunciation_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pronunciation_label.setWordWrap(True)
        pron_hint = QLabel(
            "Speak clearly and emphasize each syllable for the highest match confidence.",
            objectName="PronunciationHint",
        )
        pron_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pron_hint.setWordWrap(True)

        pron_layout.addWidget(pron_header)
        pron_layout.addWidget(self.pronunciation_label)
        pron_layout.addWidget(pron_hint)
        layout.addWidget(pron_box)

        # Power Bar
        power_header = QHBoxLayout()
        power_title = QLabel("ARCANE POWER", objectName="SectionLabel")
        self.power_value_label = QLabel("88 / 100", objectName="MetricValue")
        power_header.addWidget(power_title)
        power_header.addStretch(1)
        power_header.addWidget(self.power_value_label)
        layout.addLayout(power_header)

        self.power_bar = QProgressBar(objectName="PowerBar")
        self.power_bar.setRange(0, 100)
        self.power_bar.setFormat("%v Power")
        layout.addWidget(self.power_bar)

        # Elemental Affinity (Strong vs / Weak vs)
        layout.addSpacing(4)
        affinity_title = QLabel("ELEMENTAL AFFINITY", objectName="SectionLabel")
        layout.addWidget(affinity_title)

        affinity_row = QHBoxLayout()
        affinity_row.setSpacing(12)

        strong_card = QFrame()
        strong_card.setStyleSheet(
            "QFrame { background-color: #EBF5EB; border: 1.5px solid #78AD7A; border-radius: 9px; }"
        )
        strong_layout = QVBoxLayout(strong_card)
        strong_layout.setContentsMargins(12, 10, 12, 10)
        strong_layout.setSpacing(3)
        strong_kicker = QLabel("STRONG AGAINST", objectName="SectionLabel")
        self.strong_label = QLabel("Ice")
        self.strong_label.setStyleSheet("color: #1F5B22; font-size: 15px; font-weight: bold;")
        strong_layout.addWidget(strong_kicker)
        strong_layout.addWidget(self.strong_label)

        weak_card = QFrame()
        weak_card.setStyleSheet(
            "QFrame { background-color: #FBECEB; border: 1.5px solid #CF7E78; border-radius: 9px; }"
        )
        weak_layout = QVBoxLayout(weak_card)
        weak_layout.setContentsMargins(12, 10, 12, 10)
        weak_layout.setSpacing(3)
        weak_kicker = QLabel("WEAK AGAINST", objectName="SectionLabel")
        self.weak_label = QLabel("Shadow")
        self.weak_label.setStyleSheet("color: #8C2318; font-size: 15px; font-weight: bold;")
        weak_layout.addWidget(weak_kicker)
        weak_layout.addWidget(self.weak_label)

        affinity_row.addWidget(strong_card, stretch=1)
        affinity_row.addWidget(weak_card, stretch=1)
        layout.addLayout(affinity_row)

        layout.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        )

        # Left page footer
        self.left_page_num = QLabel("— 1 —", objectName="PageKicker")
        self.left_page_num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.left_page_num)

        return page

    def _build_right_page(self) -> QFrame:
        page = QFrame(objectName="RightPage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 32, 26)
        layout.setSpacing(13)

        # Kicker
        right_kicker = QLabel("LORE & INCANTATION TRIAL", objectName="PageKicker")
        layout.addWidget(right_kicker)

        # Lore box (Turkish description)
        lore_box = QFrame(objectName="LoreBox")
        lore_layout = QVBoxLayout(lore_box)
        lore_layout.setContentsMargins(16, 14, 16, 14)
        lore_layout.setSpacing(6)
        lore_header = QLabel("GRIMOIRE LORE (TR)", objectName="SectionLabel")
        self.lore_label = QLabel("", objectName="LoreText")
        self.lore_label.setWordWrap(True)
        lore_layout.addWidget(lore_header)
        lore_layout.addWidget(self.lore_label)
        layout.addWidget(lore_box)

        # Difficulty stars row
        diff_row = QHBoxLayout()
        diff_title = QLabel("DIFFICULTY:", objectName="SectionLabel")
        self.difficulty_stars = QLabel("★ ★ ★ ☆ ☆", objectName="DifficultyStars")
        self.difficulty_value = QLabel("3 / 5", objectName="DifficultyValue")
        diff_row.addWidget(diff_title)
        diff_row.addSpacing(8)
        diff_row.addWidget(self.difficulty_stars)
        diff_row.addStretch(1)
        diff_row.addWidget(self.difficulty_value)
        layout.addLayout(diff_row)

        # Test Pronunciation Panel
        test_panel = QFrame(objectName="TestPanel")
        test_layout = QVBoxLayout(test_panel)
        test_layout.setContentsMargins(16, 14, 16, 14)
        test_layout.setSpacing(10)

        panel_title = QLabel("TEST PRONUNCIATION", objectName="SectionLabel")
        test_layout.addWidget(panel_title)

        self.notice_banner = QLabel("", objectName="NoticeBanner")
        self.notice_banner.setWordWrap(True)
        test_layout.addWidget(self.notice_banner)

        # Primary button row
        self.test_btn = QPushButton("🎤  Test Pronunciation", objectName="TestPronunciationBtn")
        self.test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_btn.clicked.connect(self._on_test_pronunciation_clicked)
        test_layout.addWidget(self.test_btn)

        # Simulated text input row
        sim_row = QHBoxLayout()
        sim_row.setSpacing(8)
        self.sim_input = QLineEdit(objectName="SimulatedInput")
        self.sim_input.setPlaceholderText(
            "Type or simulate spoken text (e.g. 'ignis maksma')..."
        )
        self.sim_input.returnPressed.connect(self._on_check_simulated_text)

        self.check_text_btn = QPushButton("Check Text", objectName="CheckTextBtn")
        self.check_text_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_text_btn.clicked.connect(self._on_check_simulated_text)

        sim_row.addWidget(self.sim_input, stretch=1)
        sim_row.addWidget(self.check_text_btn)
        test_layout.addLayout(sim_row)

        # Result Card
        self.result_card = QFrame(objectName="ResultCard")
        res_layout = QVBoxLayout(self.result_card)
        res_layout.setContentsMargins(14, 12, 14, 12)
        res_layout.setSpacing(8)

        res_top = QHBoxLayout()
        res_title = QLabel("MATCH RESULT", objectName="SectionLabel")
        self.pass_fail_badge = QLabel("AWAITING INPUT")
        self.pass_fail_badge.setStyleSheet(
            "padding: 4px 12px; border-radius: 6px; font-size: 11px; font-weight: bold; "
            "background-color: #E5DCCB; color: #5C432E; border: 1px solid #BFA882;"
        )
        res_top.addWidget(res_title)
        res_top.addStretch(1)
        res_top.addWidget(self.pass_fail_badge)
        res_layout.addLayout(res_top)

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(12)

        self.recognized_label = QLabel("Recognized: —", objectName="MetricValue")
        self.recognized_label.setWordWrap(True)
        self.distance_label = QLabel("Distance: —", objectName="MetricValue")
        self.confidence_label = QLabel("Confidence: —", objectName="MetricValue")

        metrics_row.addWidget(self.recognized_label, stretch=2)
        metrics_row.addWidget(self.distance_label, stretch=1)
        metrics_row.addWidget(self.confidence_label, stretch=1)
        res_layout.addLayout(metrics_row)

        self.result_message = QLabel(
            "Press 'Test Pronunciation' or enter text above to evaluate your incantation.",
            objectName="ResultMessage",
        )
        self.result_message.setWordWrap(True)
        res_layout.addWidget(self.result_message)

        test_layout.addWidget(self.result_card)
        layout.addWidget(test_panel)

        layout.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        )

        # Right page footer
        self.right_page_num = QLabel("— 2 —", objectName="PageKicker")
        self.right_page_num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.right_page_num)

        return page

    def _build_navigation_footer(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        footer.setSpacing(14)

        self.prev_btn = QPushButton("←  Previous Page", objectName="NavBtn")
        self.prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prev_btn.clicked.connect(self._go_previous)

        self.page_indicator = QLabel("Page 1 of 25", objectName="PageIndicator")
        self.page_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.next_btn = QPushButton("Next Page  →", objectName="NavBtn")
        self.next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_btn.clicked.connect(self._go_next)

        footer.addWidget(self.prev_btn)
        footer.addStretch(1)
        footer.addWidget(self.page_indicator)
        footer.addStretch(1)
        footer.addWidget(self.next_btn)

        return footer

    def _bind_shortcuts(self) -> None:
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, activated=self._go_previous)
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, activated=self._go_next)

    # ------------------------------------------------------------------
    # State & Rendering
    # ------------------------------------------------------------------
    def _update_voice_status_ui(self) -> None:
        if self.voice_available:
            self.voice_status_pill.setText("● Offline Mic Ready (Vosk)")
            self.voice_status_pill.setStyleSheet(
                "QLabel#VoiceStatusPill { background-color: #E7F4E7; color: #1F5B22; "
                "border: 1.5px solid #6BA66E; border-radius: 12px; padding: 5px 12px; "
                "font-size: 11px; font-weight: bold; }"
            )
            self.test_btn.setText("🎤  Test Pronunciation (Listen)")
            self.notice_banner.setText(self.voice_status_message)
        else:
            self.voice_status_pill.setText("● Demo Text Mode (No Vosk Model)")
            self.voice_status_pill.setStyleSheet(
                "QLabel#VoiceStatusPill { background-color: #FDF1DA; color: #7B4E00; "
                "border: 1.5px solid #D1A44B; border-radius: 12px; padding: 5px 12px; "
                "font-size: 11px; font-weight: bold; }"
            )
            self.test_btn.setText("Test Pronunciation (Use Text Input)")
            self.notice_banner.setText(self.voice_status_message)

    def _current_spell(self) -> dict[str, Any]:
        return self.filtered_spells[self.current_index]

    def _render_current_spell(self) -> None:
        spell = self._current_spell()
        element = spell["element"]
        style = get_element_style(element)
        total = len(self.filtered_spells)
        display_idx = self.current_index + 1

        # Left page
        self.left_kicker.setText(f"SPELL {display_idx} OF {total}")
        self.spell_name_label.setText(spell["name"])

        spell_type = spell["type"].upper()
        if spell_type == "ATTACK":
            self.type_badge.setText("⚔  ATTACK")
            self.type_badge.setStyleSheet(
                "QLabel#TypeBadge { background-color: #FBEAE7; color: #8F2219; "
                "border: 1.5px solid #D98279; border-radius: 6px; padding: 5px 12px; "
                "font-size: 12px; font-weight: bold; }"
            )
        else:
            self.type_badge.setText("🛡  SHIELD")
            self.type_badge.setStyleSheet(
                "QLabel#TypeBadge { background-color: #E8F4FA; color: #124C6A; "
                "border: 1.5px solid #7EB4CE; border-radius: 6px; padding: 5px 12px; "
                "font-size: 12px; font-weight: bold; }"
            )

        latin = spell.get("element_latin", style["latin"])
        self.element_badge.setText(f"  {element.upper()} · {latin.upper()}  ")
        self.element_badge.setStyleSheet(
            f"background-color: {style['primary']}; color: #FFFBF2; "
            f"border: 1.5px solid {style['dark']}; border-radius: 7px; "
            "padding: 5px 12px; font-size: 12px; font-weight: bold; letter-spacing: 1px;"
        )

        self.pronunciation_label.setText(spell["pronunciation_tr"])

        power = int(spell["power"])
        self.power_bar.setValue(power)
        self.power_value_label.setText(f"{power} / 100")
        self.power_bar.setStyleSheet(
            f"QProgressBar#PowerBar {{ border: 1.5px solid {style['border']}; "
            "border-radius: 8px; background-color: #EAE0CA; text-align: center; "
            "color: #1F140B; font-size: 12px; font-weight: bold; min-height: 24px; max-height: 24px; } "
            f"QProgressBar#PowerBar::chunk {{ background-color: {style['primary']}; border-radius: 6px; }}"
        )

        strong_el = spell["strong_against"]
        weak_el = spell["weak_against"]
        strong_latin = get_element_style(strong_el)["latin"]
        weak_latin = get_element_style(weak_el)["latin"]
        self.strong_label.setText(f"{strong_el} ({strong_latin})")
        self.weak_label.setText(f"{weak_el} ({weak_latin})")

        # Right page
        self.lore_label.setText(spell["description_tr"])
        diff = max(1, min(5, int(spell["difficulty"])))
        stars = " ".join(["★"] * diff + ["☆"] * (5 - diff))
        self.difficulty_stars.setText(stars)
        self.difficulty_value.setText(f"{diff} / 5")

        # Page numbers & navigation state
        left_num = display_idx * 2 - 1
        right_num = display_idx * 2
        self.left_page_num.setText(f"— {left_num} —")
        self.right_page_num.setText(f"— {right_num} —")
        self.page_indicator.setText(
            f"Spell {display_idx} of {total}"
            + (f"  ({self.current_element})" if self.current_element != "All" else "")
        )
        self.prev_btn.setEnabled(self.current_index > 0)
        self.next_btn.setEnabled(self.current_index < total - 1)

        self._reset_match_result()

    def _reset_match_result(self) -> None:
        self.pass_fail_badge.setText("AWAITING INPUT")
        self.pass_fail_badge.setStyleSheet(
            "padding: 4px 12px; border-radius: 6px; font-size: 11px; font-weight: bold; "
            "background-color: #E5DCCB; color: #5C432E; border: 1px solid #BFA882;"
        )
        self.recognized_label.setText("Recognized: —")
        self.distance_label.setText("Distance: —")
        self.confidence_label.setText("Confidence: —")
        self.result_message.setText(
            "Press 'Test Pronunciation' or type an incantation above to test fuzzy matching."
        )
        self.result_card.setStyleSheet(
            "QFrame#ResultCard { background-color: #FAF5E8; border: 1.5px solid #C7B08A; border-radius: 9px; }"
        )

    def _display_match_result(self, result: SpellMatchResult) -> None:
        shown_text = result.input_text.strip() or "(empty)"
        self.recognized_label.setText(f"Recognized: \"{shown_text}\"")
        if result.normalized_input:
            self.distance_label.setText(
                f"Distance: {result.distance} / {result.max_allowed_distance}"
            )
            self.confidence_label.setText(f"Confidence: {result.confidence:.1f}%")
        else:
            self.distance_label.setText("Distance: —")
            self.confidence_label.setText("Confidence: 0.0%")

        self.result_message.setText(result.message)

        if result.passed:
            self.pass_fail_badge.setText("✓  PASS")
            self.pass_fail_badge.setStyleSheet(
                "padding: 4px 12px; border-radius: 6px; font-size: 11px; font-weight: bold; "
                "background-color: #1F6E2A; color: #FFFFFF; border: 1.5px solid #144B1C;"
            )
            self.result_card.setStyleSheet(
                "QFrame#ResultCard { background-color: #EDF7ED; border: 2px solid #5B9E62; border-radius: 9px; }"
            )
        else:
            self.pass_fail_badge.setText("✗  FAIL")
            self.pass_fail_badge.setStyleSheet(
                "padding: 4px 12px; border-radius: 6px; font-size: 11px; font-weight: bold; "
                "background-color: #A62619; color: #FFFFFF; border: 1.5px solid #75180E;"
            )
            self.result_card.setStyleSheet(
                "QFrame#ResultCard { background-color: #FCEDEC; border: 2px solid #C96A62; border-radius: 9px; }"
            )

    # ------------------------------------------------------------------
    # Event Handlers
    # ------------------------------------------------------------------
    def _on_filter_selected(self, element: str) -> None:
        self._stop_listener_if_running()
        self.current_element = element
        if element == "All":
            self.filtered_spells = list(self.all_spells)
        else:
            self.filtered_spells = [
                s for s in self.all_spells if s["element"] == element
            ]
        self.current_index = 0
        self._render_current_spell()

    def _go_previous(self) -> None:
        if self.current_index > 0:
            self._stop_listener_if_running()
            self.current_index -= 1
            self.sim_input.clear()
            self._render_current_spell()

    def _go_next(self) -> None:
        if self.current_index < len(self.filtered_spells) - 1:
            self._stop_listener_if_running()
            self.current_index += 1
            self.sim_input.clear()
            self._render_current_spell()

    def _on_check_simulated_text(self) -> None:
        text = self.sim_input.text().strip()
        result = self.matcher.match_against_spell(text, self._current_spell())
        self._display_match_result(result)

    def _on_test_pronunciation_clicked(self) -> None:
        # If voice isn't available, evaluate text if entered; otherwise focus input.
        if not self.voice_available:
            text = self.sim_input.text().strip()
            if text:
                self._on_check_simulated_text()
            else:
                self.sim_input.setFocus()
                self.result_message.setText(
                    "Vosk offline model is not installed. Type the spell name or phonetic reading "
                    "in the box above and press Enter or 'Check Text'."
                )
            return

        if self.listener_thread is not None and self.listener_thread.isRunning():
            self.listener_thread.request_stop()
            return

        self.listener_thread = AudioListenerThread(parent=self)
        self.listener_thread.listening_started.connect(self._on_listening_started)
        self.listener_thread.partial_result.connect(self._on_partial_transcript)
        self.listener_thread.final_result.connect(self._on_final_transcript)
        self.listener_thread.error_occurred.connect(self._on_listener_error)
        self.listener_thread.listening_stopped.connect(self._on_listening_stopped)
        self.listener_thread.start()

    def _on_listening_started(self) -> None:
        self.test_btn.setText("⏹  Listening... (Click to Stop)")
        self.pass_fail_badge.setText("LISTENING...")
        self.pass_fail_badge.setStyleSheet(
            "padding: 4px 12px; border-radius: 6px; font-size: 11px; font-weight: bold; "
            "background-color: #B57B00; color: #FFFFFF; border: 1.5px solid #805600;"
        )
        self.result_message.setText("Speak the spell incantation clearly into your microphone...")

    def _on_partial_transcript(self, partial: str) -> None:
        self.recognized_label.setText(f"Hearing: \"{partial}\"")

    def _on_final_transcript(self, transcript: str) -> None:
        self.sim_input.setText(transcript)
        result = self.matcher.match_against_spell(transcript, self._current_spell())
        self._display_match_result(result)

    def _on_listener_error(self, error_msg: str) -> None:
        self.result_message.setText(error_msg)
        self.pass_fail_badge.setText("MIC ERROR")
        self.pass_fail_badge.setStyleSheet(
            "padding: 4px 12px; border-radius: 6px; font-size: 11px; font-weight: bold; "
            "background-color: #A62619; color: #FFFFFF; border: 1.5px solid #75180E;"
        )

    def _on_listening_stopped(self) -> None:
        self._update_voice_status_ui()

    def _stop_listener_if_running(self) -> None:
        if self.listener_thread is not None and self.listener_thread.isRunning():
            self.listener_thread.request_stop()
            self.listener_thread.wait(1500)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._stop_listener_if_running()
        super().closeEvent(event)
