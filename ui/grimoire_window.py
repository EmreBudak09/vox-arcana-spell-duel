"""Main window for Vox Arcana: Phase 1 Grimoire + Phase 2 Bilingual & Live AR Arena."""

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
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.audio_listener import AudioListenerThread, check_voice_availability
from core.history_db import DuelHistoryDB
from core.i18n import I18n
from core.sfx import SoundEffectsEngine
from core.spell_matcher import SpellMatcher, SpellMatchResult
from ui.arena_window import ArenaWidget
from ui.history_dialog import HistoryDialog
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
    """Main window hosting the two-page Grimoire spellbook and Live AR Arena."""

    def __init__(self, spells_path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.resize(1200, 800)
        self.setMinimumSize(1000, 690)
        self.setStyleSheet(GRIMOIRE_QSS)

        self.i18n = I18n(lang="en")
        self.sfx = SoundEffectsEngine()
        self.history_db = DuelHistoryDB()
        self.all_spells: list[dict[str, Any]] = load_spells(spells_path)
        self.filtered_spells: list[dict[str, Any]] = list(self.all_spells)
        self.current_index: int = 0
        self.current_element: str = "All"
        self.current_mode: str = "grimoire"
        self.matcher = SpellMatcher(self.all_spells)

        self.voice_available, self.voice_status_message = check_voice_availability()
        self.listener_thread: AudioListenerThread | None = None
        self.last_match_result: SpellMatchResult | None = None

        self._build_ui()
        self._bind_shortcuts()
        self.retranslate_ui()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget(objectName="CentralCanvas")
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(26, 18, 26, 18)
        root_layout.setSpacing(12)

        root_layout.addLayout(self._build_header())

        self.stack = QStackedWidget()
        self.grimoire_page = self._build_grimoire_view()
        self.arena_widget = ArenaWidget(
            spells=self.all_spells,
            matcher=self.matcher,
            i18n=self.i18n,
            voice_available=self.voice_available,
            sfx=self.sfx,
            history_db=self.history_db,
            parent=self,
        )
        self.stack.addWidget(self.grimoire_page)
        self.stack.addWidget(self.arena_widget)
        root_layout.addWidget(self.stack, stretch=1)

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.app_title_label = QLabel("", objectName="AppTitle")
        self.app_subtitle_label = QLabel("", objectName="AppSubtitle")
        title_col.addWidget(self.app_title_label)
        title_col.addWidget(self.app_subtitle_label)
        header.addLayout(title_col)

        header.addStretch(1)

        # Mode switcher (Grimoire / Arena)
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)

        self.grimoire_mode_btn = QPushButton("", objectName="ModeBtn")
        self.grimoire_mode_btn.setCheckable(True)
        self.grimoire_mode_btn.setChecked(True)
        self.grimoire_mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.grimoire_mode_btn.clicked.connect(lambda: self._switch_mode("grimoire"))

        self.arena_mode_btn = QPushButton("", objectName="ModeBtn")
        self.arena_mode_btn.setCheckable(True)
        self.arena_mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.arena_mode_btn.clicked.connect(lambda: self._switch_mode("arena"))

        self.mode_group.addButton(self.grimoire_mode_btn)
        self.mode_group.addButton(self.arena_mode_btn)
        header.addWidget(self.grimoire_mode_btn)
        header.addWidget(self.arena_mode_btn)

        # History / Leaderboard button
        self.history_btn = QPushButton("", objectName="ModeBtn")
        self.history_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.history_btn.clicked.connect(self._on_open_history)
        header.addWidget(self.history_btn)

        # SFX mute/unmute toggle
        self.sfx_toggle_btn = QPushButton("", objectName="ModeBtn")
        self.sfx_toggle_btn.setCheckable(True)
        self.sfx_toggle_btn.setChecked(True)
        self.sfx_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sfx_toggle_btn.clicked.connect(self._on_toggle_sfx)
        header.addWidget(self.sfx_toggle_btn)

        # Language toggle (TR / EN)
        self.lang_toggle_btn = QPushButton("EN / TR", objectName="LangToggleBtn")
        self.lang_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_toggle_btn.clicked.connect(self._on_toggle_language)
        header.addWidget(self.lang_toggle_btn)

        # Voice status pill
        self.voice_status_pill = QLabel("", objectName="VoiceStatusPill")
        self.voice_status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self.voice_status_pill)

        return header

    def _build_grimoire_view(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        layout.addLayout(self._build_filter_bar())
        layout.addWidget(self._build_open_book(), stretch=1)
        layout.addLayout(self._build_navigation_footer())
        return page

    def _build_filter_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(8)

        self.filter_label = QLabel("", objectName="SectionLabel")
        bar.addWidget(self.filter_label)

        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        self.filter_buttons: dict[str, QPushButton] = {}

        for element in ELEMENTS:
            btn = QPushButton("", objectName="FilterBtn")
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

        top_row = QHBoxLayout()
        self.left_kicker = QLabel("", objectName="PageKicker")
        self.type_badge = QLabel("", objectName="TypeBadge")
        top_row.addWidget(self.left_kicker)
        top_row.addStretch(1)
        top_row.addWidget(self.type_badge)
        layout.addLayout(top_row)

        self.spell_name_label = QLabel("", objectName="SpellTitle")
        self.spell_name_label.setWordWrap(True)
        layout.addWidget(self.spell_name_label)

        badge_row = QHBoxLayout()
        self.element_badge = QLabel("")
        self.element_badge.setSizePolicy(
            QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed
        )
        badge_row.addWidget(self.element_badge)
        badge_row.addStretch(1)
        layout.addLayout(badge_row)

        layout.addSpacing(4)

        pron_box = QFrame(objectName="PronunciationBox")
        pron_layout = QVBoxLayout(pron_box)
        pron_layout.setContentsMargins(18, 18, 18, 18)
        pron_layout.setSpacing(6)

        self.pron_header_label = QLabel("", objectName="SectionLabel")
        self.pron_header_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pronunciation_label = QLabel("", objectName="PronunciationText")
        self.pronunciation_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pronunciation_label.setWordWrap(True)
        self.pron_hint_label = QLabel("", objectName="PronunciationHint")
        self.pron_hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pron_hint_label.setWordWrap(True)

        pron_layout.addWidget(self.pron_header_label)
        pron_layout.addWidget(self.pronunciation_label)
        pron_layout.addWidget(self.pron_hint_label)
        layout.addWidget(pron_box)

        power_header = QHBoxLayout()
        self.power_title_label = QLabel("", objectName="SectionLabel")
        self.power_value_label = QLabel("", objectName="MetricValue")
        power_header.addWidget(self.power_title_label)
        power_header.addStretch(1)
        power_header.addWidget(self.power_value_label)
        layout.addLayout(power_header)

        self.power_bar = QProgressBar(objectName="PowerBar")
        self.power_bar.setRange(0, 100)
        layout.addWidget(self.power_bar)

        layout.addSpacing(4)
        self.affinity_title_label = QLabel("", objectName="SectionLabel")
        layout.addWidget(self.affinity_title_label)

        affinity_row = QHBoxLayout()
        affinity_row.setSpacing(12)

        strong_card = QFrame()
        strong_card.setStyleSheet(
            "QFrame { background-color: #EBF5EB; border: 1.5px solid #78AD7A; border-radius: 9px; }"
        )
        strong_layout = QVBoxLayout(strong_card)
        strong_layout.setContentsMargins(12, 10, 12, 10)
        strong_layout.setSpacing(3)
        self.strong_kicker_label = QLabel("", objectName="SectionLabel")
        self.strong_label = QLabel("")
        self.strong_label.setStyleSheet("color: #1F5B22; font-size: 15px; font-weight: bold;")
        strong_layout.addWidget(self.strong_kicker_label)
        strong_layout.addWidget(self.strong_label)

        weak_card = QFrame()
        weak_card.setStyleSheet(
            "QFrame { background-color: #FBECEB; border: 1.5px solid #CF7E78; border-radius: 9px; }"
        )
        weak_layout = QVBoxLayout(weak_card)
        weak_layout.setContentsMargins(12, 10, 12, 10)
        weak_layout.setSpacing(3)
        self.weak_kicker_label = QLabel("", objectName="SectionLabel")
        self.weak_label = QLabel("")
        self.weak_label.setStyleSheet("color: #8C2318; font-size: 15px; font-weight: bold;")
        weak_layout.addWidget(self.weak_kicker_label)
        weak_layout.addWidget(self.weak_label)

        affinity_row.addWidget(strong_card, stretch=1)
        affinity_row.addWidget(weak_card, stretch=1)
        layout.addLayout(affinity_row)

        layout.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        )

        self.left_page_num = QLabel("— 1 —", objectName="PageKicker")
        self.left_page_num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.left_page_num)
        return page

    def _build_right_page(self) -> QFrame:
        page = QFrame(objectName="RightPage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 32, 26)
        layout.setSpacing(13)

        self.right_kicker_label = QLabel("", objectName="PageKicker")
        layout.addWidget(self.right_kicker_label)

        lore_box = QFrame(objectName="LoreBox")
        lore_layout = QVBoxLayout(lore_box)
        lore_layout.setContentsMargins(16, 14, 16, 14)
        lore_layout.setSpacing(6)
        self.lore_header_label = QLabel("", objectName="SectionLabel")
        self.lore_label = QLabel("", objectName="LoreText")
        self.lore_label.setWordWrap(True)
        lore_layout.addWidget(self.lore_header_label)
        lore_layout.addWidget(self.lore_label)
        layout.addWidget(lore_box)

        diff_row = QHBoxLayout()
        self.diff_title_label = QLabel("", objectName="SectionLabel")
        self.difficulty_stars = QLabel("", objectName="DifficultyStars")
        self.difficulty_value = QLabel("", objectName="DifficultyValue")
        diff_row.addWidget(self.diff_title_label)
        diff_row.addSpacing(8)
        diff_row.addWidget(self.difficulty_stars)
        diff_row.addStretch(1)
        diff_row.addWidget(self.difficulty_value)
        layout.addLayout(diff_row)

        test_panel = QFrame(objectName="TestPanel")
        test_layout = QVBoxLayout(test_panel)
        test_layout.setContentsMargins(16, 14, 16, 14)
        test_layout.setSpacing(10)

        self.test_panel_title = QLabel("", objectName="SectionLabel")
        test_layout.addWidget(self.test_panel_title)

        self.notice_banner = QLabel("", objectName="NoticeBanner")
        self.notice_banner.setWordWrap(True)
        test_layout.addWidget(self.notice_banner)

        self.test_btn = QPushButton("", objectName="TestPronunciationBtn")
        self.test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_btn.clicked.connect(self._on_test_pronunciation_clicked)
        test_layout.addWidget(self.test_btn)

        sim_row = QHBoxLayout()
        sim_row.setSpacing(8)
        self.sim_input = QLineEdit(objectName="SimulatedInput")
        self.sim_input.returnPressed.connect(self._on_check_simulated_text)

        self.check_text_btn = QPushButton("", objectName="CheckTextBtn")
        self.check_text_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_text_btn.clicked.connect(self._on_check_simulated_text)

        sim_row.addWidget(self.sim_input, stretch=1)
        sim_row.addWidget(self.check_text_btn)
        test_layout.addLayout(sim_row)

        self.result_card = QFrame(objectName="ResultCard")
        res_layout = QVBoxLayout(self.result_card)
        res_layout.setContentsMargins(14, 12, 14, 12)
        res_layout.setSpacing(8)

        res_top = QHBoxLayout()
        self.result_title_label = QLabel("", objectName="SectionLabel")
        self.pass_fail_badge = QLabel("")
        res_top.addWidget(self.result_title_label)
        res_top.addStretch(1)
        res_top.addWidget(self.pass_fail_badge)
        res_layout.addLayout(res_top)

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(12)

        self.recognized_label = QLabel("", objectName="MetricValue")
        self.recognized_label.setWordWrap(True)
        self.distance_label = QLabel("", objectName="MetricValue")
        self.confidence_label = QLabel("", objectName="MetricValue")

        metrics_row.addWidget(self.recognized_label, stretch=2)
        metrics_row.addWidget(self.distance_label, stretch=1)
        metrics_row.addWidget(self.confidence_label, stretch=1)
        res_layout.addLayout(metrics_row)

        self.result_message = QLabel("", objectName="ResultMessage")
        self.result_message.setWordWrap(True)
        res_layout.addWidget(self.result_message)

        test_layout.addWidget(self.result_card)
        layout.addWidget(test_panel)

        layout.addSpacerItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        )

        self.right_page_num = QLabel("— 2 —", objectName="PageKicker")
        self.right_page_num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.right_page_num)
        return page

    def _build_navigation_footer(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        footer.setSpacing(14)

        self.prev_btn = QPushButton("", objectName="NavBtn")
        self.prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prev_btn.clicked.connect(self._go_previous)

        self.page_indicator = QLabel("", objectName="PageIndicator")
        self.page_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.next_btn = QPushButton("", objectName="NavBtn")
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
    # Language & Mode Switching
    # ------------------------------------------------------------------
    def _on_toggle_language(self) -> None:
        self.i18n.toggle()
        self.retranslate_ui()

    def _on_toggle_sfx(self) -> None:
        muted = self.sfx.toggle_mute()
        self.sfx_toggle_btn.setChecked(not muted)
        self.sfx_toggle_btn.setText(self.i18n.t("sfx_off" if muted else "sfx_on"))

    def _on_open_history(self) -> None:
        dialog = HistoryDialog(self.history_db, self.i18n, parent=self)
        dialog.exec()

    def _switch_mode(self, mode: str) -> None:
        if mode == self.current_mode:
            return
        self.current_mode = mode
        if mode == "arena":
            self._stop_listener_if_running()
            self.stack.setCurrentWidget(self.arena_widget)
            self.arena_widget.start_arena()
        else:
            self.arena_widget.stop_arena()
            self.stack.setCurrentWidget(self.grimoire_page)
        self._update_header_title()

    def _update_header_title(self) -> None:
        key = "app_title_arena" if self.current_mode == "arena" else "app_title"
        self.app_title_label.setText(self.i18n.t(key))

    def retranslate_ui(self) -> None:
        t = self.i18n.t
        self.setWindowTitle(t("window_title"))
        self._update_header_title()
        self.app_subtitle_label.setText(t("app_subtitle"))

        self.grimoire_mode_btn.setText(t("mode_grimoire"))
        self.arena_mode_btn.setText(t("mode_arena"))
        self.history_btn.setText(t("history_btn"))
        self.sfx_toggle_btn.setText(t("sfx_off" if self.sfx.muted else "sfx_on"))
        self.sfx_toggle_btn.setToolTip(t("sfx_toggle_tooltip"))
        self.lang_toggle_btn.setText("🇹🇷 TR" if self.i18n.lang == "en" else "🇬🇧 EN")
        self.lang_toggle_btn.setToolTip(t("lang_toggle_tooltip"))

        self.filter_label.setText(t("element_filter"))
        for element, btn in self.filter_buttons.items():
            count = (
                len(self.all_spells)
                if element == "All"
                else sum(1 for s in self.all_spells if s["element"] == element)
            )
            btn.setText(f"{self.i18n.element_name(element)} ({count})")

        self.pron_header_label.setText(t("pronunciation_header"))
        self.pron_hint_label.setText(t("pronunciation_hint"))
        self.power_title_label.setText(t("arcane_power"))
        self.affinity_title_label.setText(t("elemental_affinity"))
        self.strong_kicker_label.setText(t("strong_against"))
        self.weak_kicker_label.setText(t("weak_against"))

        self.right_kicker_label.setText(t("right_kicker"))
        self.lore_header_label.setText(t("lore_header"))
        self.diff_title_label.setText(t("difficulty"))
        self.test_panel_title.setText(t("test_pronunciation_header"))
        self.sim_input.setPlaceholderText(t("sim_placeholder"))
        self.check_text_btn.setText(t("check_text_btn"))
        self.result_title_label.setText(t("match_result_header"))
        self.prev_btn.setText(t("prev_page"))
        self.next_btn.setText(t("next_page"))

        self._update_voice_status_ui()
        self._render_current_spell(preserve_result=True)
        self.arena_widget.retranslate_ui()

    # ------------------------------------------------------------------
    # State & Rendering
    # ------------------------------------------------------------------
    def _update_voice_status_ui(self) -> None:
        t = self.i18n.t
        if self.voice_available:
            self.voice_status_pill.setText(t("voice_ready_pill"))
            self.voice_status_pill.setStyleSheet(
                "QLabel#VoiceStatusPill { background-color: #E7F4E7; color: #1F5B22; "
                "border: 1.5px solid #6BA66E; border-radius: 12px; padding: 5px 12px; "
                "font-size: 11px; font-weight: bold; }"
            )
            if self.listener_thread is not None and self.listener_thread.isRunning():
                self.test_btn.setText(t("test_btn_stop"))
            else:
                self.test_btn.setText(t("test_btn_listen"))
            self.notice_banner.setText(self.voice_status_message)
        else:
            self.voice_status_pill.setText(t("voice_demo_pill"))
            self.voice_status_pill.setStyleSheet(
                "QLabel#VoiceStatusPill { background-color: #FDF1DA; color: #7B4E00; "
                "border: 1.5px solid #D1A44B; border-radius: 12px; padding: 5px 12px; "
                "font-size: 11px; font-weight: bold; }"
            )
            self.test_btn.setText(t("test_btn_text"))
            self.notice_banner.setText(t("voice_missing_model"))

    def _current_spell(self) -> dict[str, Any]:
        return self.filtered_spells[self.current_index]

    def _render_current_spell(self, preserve_result: bool = False) -> None:
        t = self.i18n.t
        spell = self._current_spell()
        element = spell["element"]
        style = get_element_style(element)
        total = len(self.filtered_spells)
        display_idx = self.current_index + 1

        self.left_kicker.setText(t("spell_kicker", current=display_idx, total=total))
        self.spell_name_label.setText(spell["name"])

        spell_type = spell["type"].upper()
        if spell_type == "ATTACK":
            self.type_badge.setText(t("type_attack"))
            self.type_badge.setStyleSheet(
                "QLabel#TypeBadge { background-color: #FBEAE7; color: #8F2219; "
                "border: 1.5px solid #D98279; border-radius: 6px; padding: 5px 12px; "
                "font-size: 12px; font-weight: bold; }"
            )
        else:
            self.type_badge.setText(t("type_shield"))
            self.type_badge.setStyleSheet(
                "QLabel#TypeBadge { background-color: #E8F4FA; color: #124C6A; "
                "border: 1.5px solid #7EB4CE; border-radius: 6px; padding: 5px 12px; "
                "font-size: 12px; font-weight: bold; }"
            )

        latin = spell.get("element_latin", style["latin"])
        el_display = self.i18n.element_name(element).upper()
        self.element_badge.setText(f"  {el_display} · {latin.upper()}  ")
        self.element_badge.setStyleSheet(
            f"background-color: {style['primary']}; color: #FFFBF2; "
            f"border: 1.5px solid {style['dark']}; border-radius: 7px; "
            "padding: 5px 12px; font-size: 12px; font-weight: bold; letter-spacing: 1px;"
        )

        self.pronunciation_label.setText(self.i18n.spell_pronunciation(spell))

        power = int(spell["power"])
        self.power_bar.setValue(power)
        self.power_bar.setFormat(t("power_unit", value=power))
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
        self.strong_label.setText(f"{self.i18n.element_name(strong_el)} ({strong_latin})")
        self.weak_label.setText(f"{self.i18n.element_name(weak_el)} ({weak_latin})")

        self.lore_label.setText(self.i18n.spell_description(spell))
        diff = max(1, min(5, int(spell["difficulty"])))
        stars = " ".join(["★"] * diff + ["☆"] * (5 - diff))
        self.difficulty_stars.setText(stars)
        self.difficulty_value.setText(f"{diff} / 5")

        left_num = display_idx * 2 - 1
        right_num = display_idx * 2
        self.left_page_num.setText(f"— {left_num} —")
        self.right_page_num.setText(f"— {right_num} —")
        indicator = t("page_indicator", current=display_idx, total=total)
        if self.current_element != "All":
            indicator += f"  ({self.i18n.element_name(self.current_element)})"
        self.page_indicator.setText(indicator)
        self.prev_btn.setEnabled(self.current_index > 0)
        self.next_btn.setEnabled(self.current_index < total - 1)

        if preserve_result and self.last_match_result is not None:
            self._display_match_result(self.last_match_result)
        else:
            self._reset_match_result()

    def _reset_match_result(self) -> None:
        t = self.i18n.t
        self.last_match_result = None
        self.pass_fail_badge.setText(t("badge_awaiting"))
        self.pass_fail_badge.setStyleSheet(
            "padding: 4px 12px; border-radius: 6px; font-size: 11px; font-weight: bold; "
            "background-color: #E5DCCB; color: #5C432E; border: 1px solid #BFA882;"
        )
        self.recognized_label.setText(t("recognized_empty"))
        self.distance_label.setText(t("distance_empty"))
        self.confidence_label.setText(t("confidence_empty"))
        self.result_message.setText(t("awaiting_message"))
        self.result_card.setStyleSheet(
            "QFrame#ResultCard { background-color: #FAF5E8; border: 1.5px solid #C7B08A; border-radius: 9px; }"
        )

    def _localized_match_message(self, result: SpellMatchResult) -> str:
        t = self.i18n.t
        if not result.normalized_input:
            return t("msg_no_input")
        if result.passed:
            if result.distance == 0:
                return t("msg_exact_match", phrase=result.matched_phrase)
            return t(
                "msg_close_match",
                phrase=result.matched_phrase,
                distance=result.distance,
                threshold=result.max_allowed_distance,
            )
        target_name = result.target_spell["name"] if result.target_spell else ""
        if result.closest_other_spell is not None:
            return t(
                "msg_wrong_spell",
                other=result.closest_other_spell["name"],
                target=target_name,
            )
        return t(
            "msg_too_far",
            target=target_name,
            distance=result.distance,
            threshold=result.max_allowed_distance,
        )

    def _display_match_result(self, result: SpellMatchResult) -> None:
        t = self.i18n.t
        self.last_match_result = result
        shown_text = result.input_text.strip() or "(empty)"
        self.recognized_label.setText(t("recognized_label", text=shown_text))
        if result.normalized_input:
            self.distance_label.setText(
                t("distance_label", distance=result.distance, allowed=result.max_allowed_distance)
            )
            self.confidence_label.setText(t("confidence_label", confidence=result.confidence))
        else:
            self.distance_label.setText(t("distance_empty"))
            self.confidence_label.setText(t("confidence_label", confidence=0.0))

        self.result_message.setText(self._localized_match_message(result))

        if result.passed:
            self.pass_fail_badge.setText(t("badge_pass"))
            self.pass_fail_badge.setStyleSheet(
                "padding: 4px 12px; border-radius: 6px; font-size: 11px; font-weight: bold; "
                "background-color: #1F6E2A; color: #FFFFFF; border: 1.5px solid #144B1C;"
            )
            self.result_card.setStyleSheet(
                "QFrame#ResultCard { background-color: #EDF7ED; border: 2px solid #5B9E62; border-radius: 9px; }"
            )
        else:
            self.pass_fail_badge.setText(t("badge_fail"))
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
        if self.current_mode != "grimoire":
            return
        if self.current_index > 0:
            self._stop_listener_if_running()
            self.current_index -= 1
            self.sim_input.clear()
            self.sfx.play("page_turn")
            self._render_current_spell()

    def _go_next(self) -> None:
        if self.current_mode != "grimoire":
            return
        if self.current_index < len(self.filtered_spells) - 1:
            self._stop_listener_if_running()
            self.current_index += 1
            self.sim_input.clear()
            self.sfx.play("page_turn")
            self._render_current_spell()

    def _on_check_simulated_text(self) -> None:
        text = self.sim_input.text().strip()
        result = self.matcher.match_against_spell(text, self._current_spell())
        self._display_match_result(result)

    def _on_test_pronunciation_clicked(self) -> None:
        if not self.voice_available:
            text = self.sim_input.text().strip()
            if text:
                self._on_check_simulated_text()
            else:
                self.sim_input.setFocus()
                self.result_message.setText(self.i18n.t("no_model_hint"))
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
        self.test_btn.setText(self.i18n.t("test_btn_stop"))
        self.pass_fail_badge.setText(self.i18n.t("badge_listening"))
        self.pass_fail_badge.setStyleSheet(
            "padding: 4px 12px; border-radius: 6px; font-size: 11px; font-weight: bold; "
            "background-color: #B57B00; color: #FFFFFF; border: 1.5px solid #805600;"
        )
        self.result_message.setText(self.i18n.t("listening_message"))

    def _on_partial_transcript(self, partial: str) -> None:
        self.recognized_label.setText(self.i18n.t("hearing_label", text=partial))

    def _on_final_transcript(self, transcript: str) -> None:
        self.sim_input.setText(transcript)
        result = self.matcher.match_against_spell(transcript, self._current_spell())
        self._display_match_result(result)

    def _on_listener_error(self, error_msg: str) -> None:
        self.result_message.setText(error_msg)
        self.pass_fail_badge.setText(self.i18n.t("badge_mic_error"))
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
        self.arena_widget.stop_arena()
        super().closeEvent(event)
