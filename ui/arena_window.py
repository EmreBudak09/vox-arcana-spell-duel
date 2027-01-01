"""Live webcam Arena widget with AR effects, Vocal CNN, SFX & 2-Player Duel Mode."""

from __future__ import annotations

from typing import Any, Optional

import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.ar_effects import AREffectsEngine
from core.audio_listener import AudioListenerThread
from core.duel_engine import (
    TURN_TIME_LIMIT,
    WIZARD_CLASSES,
    DuelEngine,
    DuelTurnOutcome,
    is_ulti_incantation,
)
from core.history_db import DuelHistoryDB
from core.i18n import I18n
from core.sfx import SoundEffectsEngine
from core.spell_matcher import SpellMatcher, SpellMatchResult
from core.vocal_cnn import VocalIntensityAnalyzer, VocalIntensityResult
from ui.styles import get_element_style


FRAME_WIDTH = 960
FRAME_HEIGHT = 540
ELEMENTS_ORDER = ["Fire", "Ice", "Lightning", "Earth", "Shadow"]
CLASS_NAMES = list(WIZARD_CLASSES.keys())


class ArenaWidget(QWidget):
    """Displays a mirrored live webcam feed with AR effects, Vocal CNN & 2-Player Duel."""

    def __init__(
        self,
        spells: list[dict[str, Any]],
        matcher: SpellMatcher,
        i18n: I18n,
        voice_available: bool,
        sfx: Optional[SoundEffectsEngine] = None,
        history_db: Optional[DuelHistoryDB] = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.spells = spells
        self.matcher = matcher
        self.i18n = i18n
        self.voice_available = voice_available
        self.sfx = sfx or SoundEffectsEngine()
        self.history_db = history_db

        self.effects = AREffectsEngine(duration=2.6)
        self.vocal_analyzer = VocalIntensityAnalyzer()
        self.duel = DuelEngine()
        self.submode: str = "free"  # "free" | "duel"
        self._last_pcm: bytes = b""
        self._duel_recorded: bool = False

        # 8-second turn timer
        self.turn_time_remaining: float = TURN_TIME_LIMIT
        self._turn_timer = QTimer(self)
        self._turn_timer.setInterval(100)
        self._turn_timer.timeout.connect(self._on_turn_timer_tick)

        self.capture: cv2.VideoCapture | None = None
        self.camera_available = False
        self.listener_thread: AudioListenerThread | None = None

        self.last_spell_name: str = ""
        self.last_element: str = ""
        self.last_confidence: float = 0.0
        self.last_vocal: VocalIntensityResult | None = None
        self.last_feedback_key: str = "arena_ready_prompt"
        self.last_feedback_kwargs: dict[str, Any] = {}

        self._fallback_base = self._build_fallback_canvas(FRAME_WIDTH, FRAME_HEIGHT)
        self._frame_timer = QTimer(self)
        self._frame_timer.setInterval(33)  # ~30 FPS
        self._frame_timer.timeout.connect(self._update_frame)

        self._build_ui()
        self.retranslate_ui()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # Sub-mode bar + Camera status + Vocal CNN meter
        top_strip = QHBoxLayout()
        top_strip.setSpacing(8)

        self.submode_group = QButtonGroup(self)
        self.submode_group.setExclusive(True)

        self.free_mode_btn = QPushButton("", objectName="ModeBtn")
        self.free_mode_btn.setCheckable(True)
        self.free_mode_btn.setChecked(True)
        self.free_mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.free_mode_btn.clicked.connect(lambda: self._switch_submode("free"))

        self.duel_mode_btn = QPushButton("", objectName="ModeBtn")
        self.duel_mode_btn.setCheckable(True)
        self.duel_mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.duel_mode_btn.clicked.connect(lambda: self._switch_submode("duel"))

        self.submode_group.addButton(self.free_mode_btn)
        self.submode_group.addButton(self.duel_mode_btn)
        top_strip.addWidget(self.free_mode_btn)
        top_strip.addWidget(self.duel_mode_btn)

        # Compact Vocal CNN power meter
        vocal_box = QHBoxLayout()
        vocal_box.setSpacing(6)
        self.vocal_title_label = QLabel("", objectName="SectionLabel")
        self.vocal_bar = QProgressBar(objectName="VocalBar")
        self.vocal_bar.setRange(0, 100)
        self.vocal_bar.setValue(0)
        self.vocal_bar.setMinimumWidth(180)
        self.vocal_tier_label = QLabel("—", objectName="MetricValue")
        vocal_box.addWidget(self.vocal_title_label)
        vocal_box.addWidget(self.vocal_bar)
        vocal_box.addWidget(self.vocal_tier_label)
        top_strip.addStretch(1)
        top_strip.addLayout(vocal_box)
        top_strip.addStretch(1)

        self.camera_status_pill = QLabel("", objectName="VoiceStatusPill")
        self.camera_status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_strip.addWidget(self.camera_status_pill)

        self.retry_cam_btn = QPushButton("", objectName="QuickFxBtn")
        self.retry_cam_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retry_cam_btn.clicked.connect(self._retry_camera)
        top_strip.addWidget(self.retry_cam_btn)

        root.addLayout(top_strip)

        # Duel HUD Bar (hidden in Free Cast mode)
        self.duel_bar = self._build_duel_bar()
        self.duel_bar.setVisible(False)
        root.addWidget(self.duel_bar)

        # Finish / Ulti Ready banner (hidden until opponent HP < 25%)
        self.finish_banner = QLabel("", objectName="FinishBanner")
        self.finish_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.finish_banner.setVisible(False)
        root.addWidget(self.finish_banner)

        # Main middle area: video feed + optional combat log in Duel mode
        middle_row = QHBoxLayout()
        middle_row.setSpacing(10)

        frame_box = QFrame(objectName="ArenaFrame")
        frame_layout = QVBoxLayout(frame_box)
        frame_layout.setContentsMargins(6, 6, 6, 6)

        self.video_label = QLabel(objectName="ArenaVideo")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(620, 300)
        self.video_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        frame_layout.addWidget(self.video_label)
        middle_row.addWidget(frame_box, stretch=4)

        # Combat Log panel (visible in Duel mode)
        self.log_panel = QFrame(objectName="ArenaHudCard")
        self.log_panel.setFixedWidth(255)
        log_layout = QVBoxLayout(self.log_panel)
        log_layout.setContentsMargins(10, 8, 10, 8)
        log_layout.setSpacing(6)
        self.combat_log_title = QLabel("", objectName="SectionLabel")
        self.combat_log = QPlainTextEdit(objectName="CombatLog")
        self.combat_log.setReadOnly(True)
        self.incoming_label = QLabel("", objectName="NoticeBanner")
        self.incoming_label.setWordWrap(True)
        self.incoming_label.setVisible(False)

        self.ulti_btn = QPushButton("", objectName="TestPronunciationBtn")
        self.ulti_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ulti_btn.setVisible(False)
        self.ulti_btn.clicked.connect(self._on_cast_ulti_clicked)

        self.new_duel_btn = QPushButton("", objectName="CheckTextBtn")
        self.new_duel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_duel_btn.clicked.connect(self._reset_duel)

        log_layout.addWidget(self.combat_log_title)
        log_layout.addWidget(self.incoming_label)
        log_layout.addWidget(self.combat_log, stretch=1)
        log_layout.addWidget(self.ulti_btn)
        log_layout.addWidget(self.new_duel_btn)
        self.log_panel.setVisible(False)
        middle_row.addWidget(self.log_panel)

        root.addLayout(middle_row, stretch=1)

        # Bottom Controls Panel
        controls = QFrame(objectName="ArenaControlPanel")
        ctrl_layout = QVBoxLayout(controls)
        ctrl_layout.setContentsMargins(14, 10, 14, 10)
        ctrl_layout.setSpacing(8)

        top_ctrl = QHBoxLayout()
        top_ctrl.setSpacing(10)

        self.cast_voice_btn = QPushButton("", objectName="TestPronunciationBtn")
        self.cast_voice_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cast_voice_btn.clicked.connect(self._on_cast_voice_clicked)
        top_ctrl.addWidget(self.cast_voice_btn)

        self.sim_input = QLineEdit(objectName="SimulatedInput")
        self.sim_input.returnPressed.connect(self._on_cast_text_clicked)
        top_ctrl.addWidget(self.sim_input, stretch=1)

        self.cast_text_btn = QPushButton("", objectName="CheckTextBtn")
        self.cast_text_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cast_text_btn.clicked.connect(self._on_cast_text_clicked)
        top_ctrl.addWidget(self.cast_text_btn)

        ctrl_layout.addLayout(top_ctrl)

        bottom_ctrl = QHBoxLayout()
        bottom_ctrl.setSpacing(8)

        self.quick_test_label = QLabel("", objectName="SectionLabel")
        bottom_ctrl.addWidget(self.quick_test_label)

        self.quick_buttons: dict[str, QPushButton] = {}
        for el in ELEMENTS_ORDER:
            btn = QPushButton(el, objectName="QuickFxBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            style = get_element_style(el)
            btn.setStyleSheet(
                f"QPushButton#QuickFxBtn {{ border-color: {style['border']}; color: {style['dark']}; "
                f"background-color: {style['soft']}; }} "
                f"QPushButton#QuickFxBtn:hover {{ background-color: {style['primary']}; color: #FFFFFF; }}"
            )
            btn.clicked.connect(lambda checked, elem=el: self._trigger_quick_element(elem))
            self.quick_buttons[el] = btn
            bottom_ctrl.addWidget(btn)

        bottom_ctrl.addStretch(1)

        self.feedback_label = QLabel("", objectName="ResultMessage")
        self.feedback_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        bottom_ctrl.addWidget(self.feedback_label)

        ctrl_layout.addLayout(bottom_ctrl)
        root.addWidget(controls)

    def _build_duel_bar(self) -> QFrame:
        bar = QFrame(objectName="DuelBar")
        outer = QVBoxLayout(bar)
        outer.setContentsMargins(14, 7, 14, 7)
        outer.setSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(14)

        # Player 1 (Blue)
        p1_col = QVBoxLayout()
        p1_col.setSpacing(3)
        p1_top = QHBoxLayout()
        self.p1_label = QLabel("", objectName="SectionLabel")
        self.p1_shield_label = QLabel("", objectName="MetricValue")
        p1_top.addWidget(self.p1_label)
        p1_top.addStretch(1)
        p1_top.addWidget(self.p1_shield_label)
        self.p1_hp_bar = QProgressBar(objectName="P1HpBar")
        self.p1_hp_bar.setRange(0, 100)
        self.p1_hp_bar.setValue(100)
        p1_col.addLayout(p1_top)
        p1_col.addWidget(self.p1_hp_bar)

        # Center Turn Badge
        self.turn_badge = QLabel("", objectName="TurnBadge")
        self.turn_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Player 2 (Red)
        p2_col = QVBoxLayout()
        p2_col.setSpacing(3)
        p2_top = QHBoxLayout()
        self.p2_shield_label = QLabel("", objectName="MetricValue")
        self.p2_label = QLabel("", objectName="SectionLabel")
        p2_top.addWidget(self.p2_shield_label)
        p2_top.addStretch(1)
        p2_top.addWidget(self.p2_label)
        self.p2_hp_bar = QProgressBar(objectName="P2HpBar")
        self.p2_hp_bar.setRange(0, 100)
        self.p2_hp_bar.setValue(100)
        p2_col.addLayout(p2_top)
        p2_col.addWidget(self.p2_hp_bar)

        row.addLayout(p1_col, stretch=2)
        row.addWidget(self.turn_badge)
        row.addLayout(p2_col, stretch=2)
        outer.addLayout(row)

        # Wizard Classes + 8-second Turn Timer row
        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)

        self.p1_class_lbl = QLabel("", objectName="SectionLabel")
        self.p1_class_combo = QComboBox(objectName="ClassCombo")
        for cls_name in CLASS_NAMES:
            self.p1_class_combo.addItem(cls_name, cls_name)
        self.p1_class_combo.setCurrentIndex(0)  # Pyromancer
        self.p1_class_combo.currentIndexChanged.connect(
            lambda _i: self._on_class_changed(1)
        )

        self.turn_timer_bar = QProgressBar(objectName="TurnTimerBar")
        self.turn_timer_bar.setRange(0, int(TURN_TIME_LIMIT * 10))
        self.turn_timer_bar.setValue(int(TURN_TIME_LIMIT * 10))
        self.turn_timer_bar.setMinimumWidth(220)

        self.p2_class_lbl = QLabel("", objectName="SectionLabel")
        self.p2_class_combo = QComboBox(objectName="ClassCombo")
        for cls_name in CLASS_NAMES:
            self.p2_class_combo.addItem(cls_name, cls_name)
        self.p2_class_combo.setCurrentIndex(1)  # Cryomancer
        self.p2_class_combo.currentIndexChanged.connect(
            lambda _i: self._on_class_changed(2)
        )

        meta_row.addWidget(self.p1_class_lbl)
        meta_row.addWidget(self.p1_class_combo)
        meta_row.addStretch(1)
        meta_row.addWidget(self.turn_timer_bar)
        meta_row.addStretch(1)
        meta_row.addWidget(self.p2_class_lbl)
        meta_row.addWidget(self.p2_class_combo)
        outer.addLayout(meta_row)

        return bar

    # ------------------------------------------------------------------
    # Lifecycle & Sub-Mode Switching
    # ------------------------------------------------------------------
    def _on_class_changed(self, player_id: int) -> None:
        combo = self.p1_class_combo if player_id == 1 else self.p2_class_combo
        cls_name = combo.currentData()
        if cls_name:
            self.duel.set_player_class(player_id, cls_name)

    def _switch_submode(self, submode: str) -> None:
        self.submode = submode
        is_duel = submode == "duel"
        self.duel_bar.setVisible(is_duel)
        self.log_panel.setVisible(is_duel)
        if is_duel and not self.duel.is_over:
            self._restart_turn_timer()
        else:
            self._turn_timer.stop()
        self._refresh_duel_hud()

    def _restart_turn_timer(self) -> None:
        self.turn_time_remaining = TURN_TIME_LIMIT
        self._update_turn_timer_bar()
        if self.submode == "duel" and not self.duel.is_over:
            if not self._turn_timer.isActive():
                self._turn_timer.start()

    def _update_turn_timer_bar(self) -> None:
        val = max(0, int(round(self.turn_time_remaining * 10)))
        self.turn_timer_bar.setValue(val)
        self.turn_timer_bar.setFormat(
            self.i18n.t("turn_timer_label", sec=max(0.0, self.turn_time_remaining))
        )
        color = "#B57B00" if self.turn_time_remaining > 2.5 else "#C0392B"
        self.turn_timer_bar.setStyleSheet(
            "QProgressBar#TurnTimerBar { border: 1.5px solid #9E7C4F; border-radius: 6px; "
            "background-color: #EAE0CA; text-align: center; color: #1F140B; "
            "font-size: 11px; font-weight: bold; min-height: 16px; max-height: 16px; } "
            f"QProgressBar#TurnTimerBar::chunk {{ background-color: {color}; border-radius: 4px; }}"
        )

    def _on_turn_timer_tick(self) -> None:
        if self.submode != "duel" or self.duel.is_over:
            self._turn_timer.stop()
            return
        self.turn_time_remaining = max(0.0, self.turn_time_remaining - 0.1)
        self._update_turn_timer_bar()
        if self.turn_time_remaining <= 0.0:
            outcome = self.duel.expire_turn()
            self.sfx.play("ko" if outcome.is_ko else "Earth")
            if outcome.is_ko:
                self._record_duel_if_needed()
                self._turn_timer.stop()
                self.feedback_label.setText(
                    self.i18n.t("duel_victory_banner", winner=outcome.winner)
                )
            else:
                self.turn_time_remaining = TURN_TIME_LIMIT
                self._update_turn_timer_bar()
            self._refresh_duel_hud()

    def start_arena(self) -> None:
        if self.capture is None:
            self._open_camera()
        if not self._frame_timer.isActive():
            self._frame_timer.start()
        if self.submode == "duel" and not self.duel.is_over:
            self._turn_timer.start()
        self._update_frame()

    def stop_arena(self) -> None:
        self._stop_listener()
        self._turn_timer.stop()
        if self._frame_timer.isActive():
            self._frame_timer.stop()
        if self.capture is not None:
            self.capture.release()
            self.capture = None
        self.camera_available = False

    def _open_camera(self) -> None:
        try:
            cap = cv2.VideoCapture(0)
            if cap is not None and cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
                ok, _ = cap.read()
                if ok:
                    self.capture = cap
                    self.camera_available = True
                else:
                    cap.release()
                    self.capture = None
                    self.camera_available = False
            else:
                if cap is not None:
                    cap.release()
                self.capture = None
                self.camera_available = False
        except Exception:
            self.capture = None
            self.camera_available = False
        self._update_camera_pill()

    def _retry_camera(self) -> None:
        if self.capture is not None:
            self.capture.release()
            self.capture = None
        self._open_camera()
        self._update_frame()

    # ------------------------------------------------------------------
    # Localization
    # ------------------------------------------------------------------
    def retranslate_ui(self) -> None:
        t = self.i18n.t
        self.free_mode_btn.setText(t("arena_submode_free"))
        self.duel_mode_btn.setText(t("arena_submode_duel"))
        self.vocal_title_label.setText(t("vocal_power_title"))
        self.retry_cam_btn.setText(t("arena_retry_cam"))
        self.sim_input.setPlaceholderText(t("arena_sim_placeholder"))
        self.cast_text_btn.setText(t("arena_cast_text_btn"))
        self.quick_test_label.setText(t("arena_quick_test"))
        self.combat_log_title.setText(t("duel_combat_log_title"))
        self.new_duel_btn.setText(t("duel_new_btn"))
        self.ulti_btn.setText(t("duel_ulti_btn"))
        self.finish_banner.setText(t("duel_finish_banner"))
        self.p1_label.setText(t("duel_p1_label"))
        self.p2_label.setText(t("duel_p2_label"))
        self.p1_class_lbl.setText(t("class_label_p1"))
        self.p2_class_lbl.setText(t("class_label_p2"))

        for idx, cls_name in enumerate(CLASS_NAMES):
            label = self.i18n.class_label(cls_name)
            self.p1_class_combo.setItemText(idx, label)
            self.p2_class_combo.setItemText(idx, label)

        for el, btn in self.quick_buttons.items():
            btn.setText(self.i18n.element_name(el))

        if self.listener_thread is not None and self.listener_thread.isRunning():
            self.cast_voice_btn.setText(t("arena_cast_stop_btn"))
        else:
            self.cast_voice_btn.setText(t("arena_cast_voice_btn"))

        self._update_camera_pill()
        self._update_vocal_hud()
        self._update_turn_timer_bar()
        self._refresh_duel_hud()
        self._refresh_feedback_text()

    def _update_camera_pill(self) -> None:
        if self.camera_available:
            self.camera_status_pill.setText(self.i18n.t("arena_camera_ready"))
            self.camera_status_pill.setStyleSheet(
                "QLabel#VoiceStatusPill { background-color: #E7F4E7; color: #1F5B22; "
                "border: 1.5px solid #6BA66E; border-radius: 12px; padding: 5px 12px; "
                "font-size: 11px; font-weight: bold; }"
            )
        else:
            self.camera_status_pill.setText(self.i18n.t("arena_camera_fallback"))
            self.camera_status_pill.setStyleSheet(
                "QLabel#VoiceStatusPill { background-color: #FDF1DA; color: #7B4E00; "
                "border: 1.5px solid #D1A44B; border-radius: 12px; padding: 5px 12px; "
                "font-size: 11px; font-weight: bold; }"
            )

    def _update_vocal_hud(self) -> None:
        if self.last_vocal is None:
            self.vocal_bar.setValue(0)
            self.vocal_bar.setFormat("—")
            self.vocal_tier_label.setText("—")
            return
        tier_key = f"vocal_tier_{self.last_vocal.tier}"
        tier_text = self.i18n.t(tier_key)
        pct = int(round(self.last_vocal.score * 100))
        self.vocal_bar.setValue(pct)
        self.vocal_bar.setFormat(f"{pct}%")
        self.vocal_tier_label.setText(tier_text)

        color_map = {
            "whisper": "#4A7FA5",
            "normal": "#386B3B",
            "roar": "#C0392B",
        }
        chunk_color = color_map.get(self.last_vocal.tier, "#386B3B")
        self.vocal_bar.setStyleSheet(
            "QProgressBar#VocalBar { border: 1.5px solid #9E7C4F; border-radius: 6px; "
            "background-color: #EAE0CA; text-align: center; color: #1F140B; "
            "font-size: 11px; font-weight: bold; min-height: 18px; max-height: 18px; } "
            f"QProgressBar#VocalBar::chunk {{ background-color: {chunk_color}; border-radius: 4px; }}"
        )

    def _refresh_duel_hud(self) -> None:
        t = self.i18n.t
        p1 = self.duel.players[1]
        p2 = self.duel.players[2]

        self.p1_hp_bar.setValue(p1.hp)
        self.p1_hp_bar.setFormat(t("duel_hp_text", hp=p1.hp))
        self.p2_hp_bar.setValue(p2.hp)
        self.p2_hp_bar.setFormat(t("duel_hp_text", hp=p2.hp))

        self.p1_shield_label.setText(
            t("duel_shield_active", element=self.i18n.element_name(p1.shield_element))
            if p1.shield_element
            else t("duel_shield_none")
        )
        self.p2_shield_label.setText(
            t("duel_shield_active", element=self.i18n.element_name(p2.shield_element))
            if p2.shield_element
            else t("duel_shield_none")
        )

        if self.duel.is_over:
            self.turn_badge.setText(t("duel_victory_banner", winner=self.duel.winner))
            self.turn_badge.setStyleSheet(
                "QLabel#TurnBadge { background-color: #B57B00; color: #FFFFFF; "
                "border-radius: 7px; padding: 5px 12px; font-size: 12px; font-weight: bold; }"
            )
        else:
            turn_color = "#1C4F82" if self.duel.active_player == 1 else "#8F2219"
            self.turn_badge.setText(t("duel_turn_badge", player=self.duel.active_player))
            self.turn_badge.setStyleSheet(
                f"QLabel#TurnBadge {{ background-color: {turn_color}; color: #FFFFFF; "
                "border-radius: 7px; padding: 5px 12px; font-size: 12px; font-weight: bold; }}"
            )

        finish_ready = (
            self.submode == "duel"
            and self.duel.finish_ready_for(self.duel.active_player)
        )
        self.finish_banner.setVisible(finish_ready)
        self.ulti_btn.setVisible(finish_ready)

        if self.duel.pending_incoming_spell and not self.duel.is_over:
            self.incoming_label.setVisible(True)
            self.incoming_label.setText(
                t(
                    "duel_incoming_alert",
                    spell=self.duel.pending_incoming_spell["name"],
                    dmg=self.duel.pending_damage,
                )
            )
        else:
            self.incoming_label.setVisible(False)

        lines: list[str] = []
        for key, kw in self.duel.combat_log[-14:]:
            fmt_kw = dict(kw)
            if "element_raw" in fmt_kw:
                fmt_kw["element"] = self.i18n.element_name(fmt_kw.pop("element_raw"))
            lines.append(t(key, **fmt_kw))
        self.combat_log.setPlainText("\n".join(lines))
        scrollbar = self.combat_log.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _refresh_feedback_text(self) -> None:
        if self.last_feedback_key == "msg_arena_cast":
            kwargs = dict(self.last_feedback_kwargs)
            if "element_raw" in kwargs:
                kwargs["element"] = self.i18n.element_name(kwargs.pop("element_raw"))
            self.feedback_label.setText(self.i18n.t("msg_arena_cast", **kwargs))
        elif self.last_feedback_key:
            self.feedback_label.setText(
                self.i18n.t(self.last_feedback_key, **self.last_feedback_kwargs)
            )

    def _record_duel_if_needed(self) -> None:
        if self._duel_recorded or not self.duel.is_over or self.history_db is None:
            return
        winner_id = self.duel.winner or 1
        loser_id = self.duel.opponent_of(winner_id)
        winner_state = self.duel.players[winner_id]
        loser_state = self.duel.players[loser_id]
        self.history_db.record_duel(
            winner_name=f"Player {winner_id}",
            winner_class=winner_state.wizard_class,
            loser_hp=loser_state.hp,
            total_turns=self.duel.turn_number,
            top_spell=self.duel.top_spell(),
            top_element=self.duel.top_element(),
            highest_roar_score=self.duel.highest_roar_score,
        )
        self._duel_recorded = True

    # ------------------------------------------------------------------
    # Spell Casting & Duel Actions
    # ------------------------------------------------------------------
    def _reset_duel(self) -> None:
        c1 = self.p1_class_combo.currentData() or "Pyromancer"
        c2 = self.p2_class_combo.currentData() or "Cryomancer"
        self.duel.reset(p1_class=c1, p2_class=c2)
        self._duel_recorded = False
        self.effects.clear()
        self.last_spell_name = ""
        self.last_element = ""
        self.last_confidence = 0.0
        self.last_feedback_key = "arena_ready_prompt"
        self.last_feedback_kwargs = {}
        self._restart_turn_timer()
        self._refresh_duel_hud()
        self._refresh_feedback_text()

    def _on_cast_ulti_clicked(self) -> None:
        vocal = VocalIntensityResult(
            tier="roar", multiplier=1.5, ar_scale=1.9, score=1.0, source="text_hint"
        )
        self._execute_ulti(vocal)

    def _execute_ulti(self, vocal: VocalIntensityResult) -> None:
        self.last_vocal = vocal
        self._update_vocal_hud()
        outcome = self.duel.cast_ulti(vocal)
        if outcome.accepted:
            self.last_spell_name = "IGNIS MAXIMA FULMEN"
            self.last_element = "Lightning"
            self.last_confidence = 100.0
            self.effects.trigger(
                "Lightning", FRAME_WIDTH, FRAME_HEIGHT, intensity_scale=1.9, is_ulti=True
            )
            self.sfx.play("ulti")
            self._turn_timer.stop()
            self._record_duel_if_needed()
            self.feedback_label.setText(
                self.i18n.t("duel_victory_banner", winner=outcome.winner)
            )
        self._refresh_duel_hud()

    def _on_cast_text_clicked(self) -> None:
        text = self.sim_input.text().strip()
        if not text:
            self.last_feedback_key = "msg_no_input"
            self.last_feedback_kwargs = {}
            self._refresh_feedback_text()
            return
        vocal = self.vocal_analyzer.analyze_text_fallback(text)
        self._process_incantation(text, vocal)

    def _on_cast_voice_clicked(self) -> None:
        if not self.voice_available:
            text = self.sim_input.text().strip()
            if text:
                self._on_cast_text_clicked()
            else:
                self.sim_input.setFocus()
                self.last_feedback_key = "no_model_hint"
                self.last_feedback_kwargs = {}
                self._refresh_feedback_text()
            return

        if self.listener_thread is not None and self.listener_thread.isRunning():
            self.listener_thread.request_stop()
            return

        self._last_pcm = b""
        self.listener_thread = AudioListenerThread(parent=self)
        self.listener_thread.listening_started.connect(self._on_listening_started)
        self.listener_thread.partial_result.connect(self._on_partial_transcript)
        self.listener_thread.pcm_captured.connect(self._on_pcm_captured)
        self.listener_thread.final_result.connect(self._on_final_transcript)
        self.listener_thread.error_occurred.connect(self._on_listener_error)
        self.listener_thread.listening_stopped.connect(self._on_listening_stopped)
        self.listener_thread.start()

    def _on_listening_started(self) -> None:
        self.cast_voice_btn.setText(self.i18n.t("arena_cast_stop_btn"))
        self.feedback_label.setText(self.i18n.t("listening_message"))

    def _on_partial_transcript(self, partial: str) -> None:
        self.feedback_label.setText(self.i18n.t("hearing_label", text=partial))

    def _on_pcm_captured(self, pcm_bytes: bytes) -> None:
        self._last_pcm = pcm_bytes

    def _on_final_transcript(self, transcript: str) -> None:
        self.sim_input.setText(transcript)
        if self._last_pcm:
            vocal = self.vocal_analyzer.analyze_pcm(self._last_pcm)
        else:
            vocal = self.vocal_analyzer.analyze_text_fallback(transcript)
        self._process_incantation(transcript, vocal)

    def _on_listener_error(self, error_msg: str) -> None:
        self.feedback_label.setText(error_msg)

    def _on_listening_stopped(self) -> None:
        self.cast_voice_btn.setText(self.i18n.t("arena_cast_voice_btn"))

    def _stop_listener(self) -> None:
        if self.listener_thread is not None and self.listener_thread.isRunning():
            self.listener_thread.request_stop()
            self.listener_thread.wait(1500)

    def _trigger_quick_element(self, element: str) -> None:
        sample = next((s for s in self.spells if s["element"] == element), None)
        if sample is None:
            return
        vocal = VocalIntensityResult(
            tier="normal", multiplier=1.0, ar_scale=1.0, score=0.58, source="text_hint"
        )
        self._apply_matched_spell(sample, 100.0, vocal)

    def _process_incantation(self, text: str, vocal: VocalIntensityResult) -> None:
        if self.submode == "duel":
            is_ulti, _dist = is_ulti_incantation(text)
            if is_ulti:
                self._execute_ulti(vocal)
                return

        result: SpellMatchResult = self.matcher.match(text)
        if result.passed and result.matched_spell is not None:
            self._apply_matched_spell(result.matched_spell, result.confidence, vocal)
        else:
            closest = result.matched_phrase or "—"
            self.last_feedback_key = "msg_arena_miss"
            self.last_feedback_kwargs = {
                "text": result.input_text.strip() or "(empty)",
                "closest": closest,
                "distance": result.distance,
                "threshold": result.max_allowed_distance,
            }
            self._refresh_feedback_text()

    def _apply_matched_spell(
        self, spell: dict[str, Any], confidence: float, vocal: VocalIntensityResult
    ) -> None:
        self.last_vocal = vocal
        self._update_vocal_hud()

        self.last_spell_name = spell["name"]
        self.last_element = spell["element"]
        self.last_confidence = confidence
        self.effects.trigger(
            spell["element"],
            FRAME_WIDTH,
            FRAME_HEIGHT,
            intensity_scale=vocal.ar_scale,
            is_ulti=False,
        )

        if self.submode == "duel":
            outcome: DuelTurnOutcome = self.duel.cast_spell(spell, vocal)
            if outcome.is_ko:
                self.sfx.play("ko")
                self._turn_timer.stop()
                self._record_duel_if_needed()
                self._refresh_duel_hud()
                self.feedback_label.setText(
                    self.i18n.t("duel_victory_banner", winner=outcome.winner)
                )
                return
            elif outcome.shield_absorbed > 0 or outcome.action_type == "shield":
                self.sfx.play("shield")
            else:
                self.sfx.play(spell["element"])
            self._restart_turn_timer()
            self._refresh_duel_hud()
        else:
            self.sfx.play(spell["element"])

        self.last_feedback_key = "msg_arena_cast"
        self.last_feedback_kwargs = {
            "spell": spell["name"],
            "element_raw": spell["element"],
            "confidence": confidence,
        }
        self._refresh_feedback_text()

    # ------------------------------------------------------------------
    # Frame Rendering
    # ------------------------------------------------------------------
    def _build_fallback_canvas(self, w: int, h: int) -> np.ndarray:
        canvas = np.zeros((h, w, 3), dtype=np.uint8)
        y, x = np.ogrid[0:h, 0:w]
        cx, cy = w / 2.0, h / 2.0
        dist = np.sqrt(((x - cx) / cx) ** 2 + ((y - cy) / cy) ** 2)
        fade = np.clip(1.0 - dist * 0.65, 0.2, 1.0)
        canvas[:, :, 0] = (46 * fade).astype(np.uint8)
        canvas[:, :, 1] = (28 * fade).astype(np.uint8)
        canvas[:, :, 2] = (32 * fade).astype(np.uint8)

        cv2.circle(canvas, (int(cx), int(cy)), 175, (92, 68, 56), 1, cv2.LINE_AA)
        cv2.circle(canvas, (int(cx), int(cy)), 125, (112, 84, 62), 1, cv2.LINE_AA)
        return canvas

    def _draw_fallback_labels(self, frame: np.ndarray) -> None:
        h, w = frame.shape[:2]
        title = self.i18n.t("arena_fallback_title")
        sub = self.i18n.t("arena_fallback_sub")
        (tw, _), _ = cv2.getTextSize(title, cv2.FONT_HERSHEY_SIMPLEX, 0.9, 2)
        (sw, _), _ = cv2.getTextSize(sub, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
        cv2.putText(
            frame,
            title,
            ((w - tw) // 2, h // 2 - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            (210, 192, 160),
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            sub,
            ((w - sw) // 2, h // 2 + 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (158, 144, 128),
            1,
            cv2.LINE_AA,
        )

    def _draw_hud_overlay(self, frame: np.ndarray) -> None:
        h, w = frame.shape[:2]
        rem = self.effects.remaining_seconds()

        box_w = min(460, w - 28)
        box_h = 84
        overlay = frame.copy()
        cv2.rectangle(overlay, (14, 14), (14 + box_w, 14 + box_h), (20, 16, 18), -1)
        cv2.addWeighted(overlay, 0.62, frame, 0.38, 0, frame)

        border_color = (180, 152, 108)
        if self.last_element:
            hex_col = get_element_style(self.last_element)["primary"].lstrip("#")
            r, g, b = int(hex_col[0:2], 16), int(hex_col[2:4], 16), int(hex_col[4:6], 16)
            border_color = (b, g, r)
        cv2.rectangle(frame, (14, 14), (14 + box_w, 14 + box_h), border_color, 2)

        spell_disp = self.last_spell_name or "—"
        el_disp = self.last_element or "—"
        tier_disp = self.last_vocal.tier.upper() if self.last_vocal else "—"
        cv2.putText(
            frame,
            f"SPELL: {spell_disp}",
            (28, 42),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.66,
            (248, 240, 224),
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            f"EL: {el_disp}  CONF: {self.last_confidence:.1f}%  CNN: {tier_disp}  FX: {rem:.1f}s",
            (28, 72),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.46,
            (225, 212, 186),
            1,
            cv2.LINE_AA,
        )

        # K.O. / Victory center overlay in Duel mode
        if self.submode == "duel" and self.duel.is_over:
            banner = f"K.O.! PLAYER {self.duel.winner} WINS!"
            ov = frame.copy()
            cv2.rectangle(ov, (0, h // 2 - 58), (w, h // 2 + 58), (18, 12, 20), -1)
            cv2.addWeighted(ov, 0.72, frame, 0.28, 0, frame)
            (bw, _), _ = cv2.getTextSize(banner, cv2.FONT_HERSHEY_SIMPLEX, 1.5, 4)
            cv2.putText(
                frame,
                banner,
                ((w - bw) // 2, h // 2 + 16),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.5,
                (70, 215, 255),
                4,
                cv2.LINE_AA,
            )

        if rem > 0.0:
            ratio = 1.0 - self.effects.progress()
            bar_w = int((w - 28) * ratio)
            cv2.rectangle(frame, (14, h - 18), (w - 14, h - 10), (35, 30, 32), -1)
            cv2.rectangle(frame, (14, h - 18), (14 + bar_w, h - 10), border_color, -1)

    def _update_frame(self) -> None:
        if self.camera_available and self.capture is not None:
            ok, raw = self.capture.read()
            if ok and raw is not None:
                frame = cv2.flip(raw, 1)
                frame = cv2.resize(frame, (FRAME_WIDTH, FRAME_HEIGHT))
            else:
                frame = self._fallback_base.copy()
                self._draw_fallback_labels(frame)
        else:
            frame = self._fallback_base.copy()
            self._draw_fallback_labels(frame)

        processed = self.effects.apply(frame)
        self._draw_hud_overlay(processed)

        rgb = cv2.cvtColor(processed, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(qimg)

        target_size = self.video_label.size()
        if target_size.width() > 20 and target_size.height() > 20:
            pixmap = pixmap.scaled(
                target_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        self.video_label.setPixmap(pixmap)
