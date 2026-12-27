"""Live webcam Arena widget with real-time AR spell effects for Vox Arcana Phase 2."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.ar_effects import AREffectsEngine
from core.audio_listener import AudioListenerThread
from core.i18n import I18n
from core.spell_matcher import SpellMatcher, SpellMatchResult
from ui.styles import get_element_style


FRAME_WIDTH = 960
FRAME_HEIGHT = 540
ELEMENTS_ORDER = ["Fire", "Ice", "Lightning", "Earth", "Shadow"]


class ArenaWidget(QWidget):
    """Displays a mirrored live webcam feed (or styled fallback canvas) with AR effects."""

    def __init__(
        self,
        spells: list[dict[str, Any]],
        matcher: SpellMatcher,
        i18n: I18n,
        voice_available: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.spells = spells
        self.matcher = matcher
        self.i18n = i18n
        self.voice_available = voice_available

        self.effects = AREffectsEngine(duration=2.6)
        self.capture: cv2.VideoCapture | None = None
        self.camera_available = False
        self.listener_thread: AudioListenerThread | None = None

        self.last_spell_name: str = ""
        self.last_element: str = ""
        self.last_confidence: float = 0.0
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
        root.setSpacing(12)

        # Top HUD info strip
        hud_row = QHBoxLayout()
        hud_row.setSpacing(10)

        self.hud_spell_title, self.hud_spell_val, spell_card = self._make_hud_card()
        self.hud_el_title, self.hud_el_val, el_card = self._make_hud_card()
        self.hud_conf_title, self.hud_conf_val, conf_card = self._make_hud_card()
        self.hud_timer_title, self.hud_timer_val, timer_card = self._make_hud_card()

        hud_row.addWidget(spell_card, stretch=2)
        hud_row.addWidget(el_card, stretch=1)
        hud_row.addWidget(conf_card, stretch=1)
        hud_row.addWidget(timer_card, stretch=1)

        self.camera_status_pill = QLabel("", objectName="VoiceStatusPill")
        self.camera_status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hud_row.addWidget(self.camera_status_pill)

        self.retry_cam_btn = QPushButton("", objectName="QuickFxBtn")
        self.retry_cam_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retry_cam_btn.clicked.connect(self._retry_camera)
        hud_row.addWidget(self.retry_cam_btn)

        root.addLayout(hud_row)

        # Main live webcam frame
        frame_box = QFrame(objectName="ArenaFrame")
        frame_layout = QVBoxLayout(frame_box)
        frame_layout.setContentsMargins(6, 6, 6, 6)

        self.video_label = QLabel(objectName="ArenaVideo")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(640, 360)
        self.video_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        frame_layout.addWidget(self.video_label)
        root.addWidget(frame_box, stretch=1)

        # Controls Panel
        controls = QFrame(objectName="ArenaControlPanel")
        ctrl_layout = QVBoxLayout(controls)
        ctrl_layout.setContentsMargins(16, 12, 16, 12)
        ctrl_layout.setSpacing(10)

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

    def _make_hud_card(self) -> tuple[QLabel, QLabel, QFrame]:
        card = QFrame(objectName="ArenaHudCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 7, 12, 7)
        layout.setSpacing(2)
        title = QLabel("", objectName="SectionLabel")
        value = QLabel("—", objectName="ArenaHudValue")
        layout.addWidget(title)
        layout.addWidget(value)
        return title, value, card

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start_arena(self) -> None:
        """Open the webcam (if present) and start the rendering loop."""
        if self.capture is None:
            self._open_camera()
        if not self._frame_timer.isActive():
            self._frame_timer.start()
        self._update_frame()

    def stop_arena(self) -> None:
        """Release camera and stop listening thread when leaving Arena mode."""
        self._stop_listener()
        if self._frame_timer.isActive():
            self._frame_timer.stop()
        if self.capture is not None:
            self.capture.release()
            self.capture = None
        self.camera_available = False

    def set_voice_availability(self, available: bool) -> None:
        self.voice_available = available
        self.retranslate_ui()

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
        self.hud_spell_title.setText(t("arena_last_cast"))
        self.hud_el_title.setText(t("arena_element_label"))
        self.hud_conf_title.setText(t("arena_confidence_label"))
        self.hud_timer_title.setText(t("arena_effect_timer"))

        self.hud_spell_val.setText(self.last_spell_name or t("arena_none"))
        if self.last_element:
            self.hud_el_val.setText(self.i18n.element_name(self.last_element))
            self.hud_conf_val.setText(f"{self.last_confidence:.1f}%")
        else:
            self.hud_el_val.setText("—")
            self.hud_conf_val.setText("—")

        self.retry_cam_btn.setText(t("arena_retry_cam"))
        self.sim_input.setPlaceholderText(t("arena_sim_placeholder"))
        self.cast_text_btn.setText(t("arena_cast_text_btn"))
        self.quick_test_label.setText(t("arena_quick_test"))

        for el, btn in self.quick_buttons.items():
            btn.setText(self.i18n.element_name(el))

        if self.listener_thread is not None and self.listener_thread.isRunning():
            self.cast_voice_btn.setText(t("arena_cast_stop_btn"))
        else:
            self.cast_voice_btn.setText(t("arena_cast_voice_btn"))

        self._update_camera_pill()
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

    # ------------------------------------------------------------------
    # Spell Casting Actions
    # ------------------------------------------------------------------
    def _on_cast_text_clicked(self) -> None:
        text = self.sim_input.text().strip()
        if not text:
            self.last_feedback_key = "msg_no_input"
            self.last_feedback_kwargs = {}
            self._refresh_feedback_text()
            return
        result = self.matcher.match(text)
        self._handle_match_result(result)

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

        self.listener_thread = AudioListenerThread(parent=self)
        self.listener_thread.listening_started.connect(self._on_listening_started)
        self.listener_thread.partial_result.connect(self._on_partial_transcript)
        self.listener_thread.final_result.connect(self._on_final_transcript)
        self.listener_thread.error_occurred.connect(self._on_listener_error)
        self.listener_thread.listening_stopped.connect(self._on_listening_stopped)
        self.listener_thread.start()

    def _on_listening_started(self) -> None:
        self.cast_voice_btn.setText(self.i18n.t("arena_cast_stop_btn"))
        self.feedback_label.setText(self.i18n.t("listening_message"))

    def _on_partial_transcript(self, partial: str) -> None:
        self.feedback_label.setText(self.i18n.t("hearing_label", text=partial))

    def _on_final_transcript(self, transcript: str) -> None:
        self.sim_input.setText(transcript)
        result = self.matcher.match(transcript)
        self._handle_match_result(result)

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
        self._activate_spell_effect(sample, 100.0)

    def _handle_match_result(self, result: SpellMatchResult) -> None:
        if result.passed and result.matched_spell is not None:
            self._activate_spell_effect(result.matched_spell, result.confidence)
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

    def _activate_spell_effect(self, spell: dict[str, Any], confidence: float) -> None:
        self.last_spell_name = spell["name"]
        self.last_element = spell["element"]
        self.last_confidence = confidence
        self.effects.trigger(spell["element"], FRAME_WIDTH, FRAME_HEIGHT)

        self.hud_spell_val.setText(self.last_spell_name)
        self.hud_el_val.setText(self.i18n.element_name(self.last_element))
        self.hud_conf_val.setText(f"{confidence:.1f}%")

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
        # Subtle dark arcane radial gradient
        y, x = np.ogrid[0:h, 0:w]
        cx, cy = w / 2.0, h / 2.0
        dist = np.sqrt(((x - cx) / cx) ** 2 + ((y - cy) / cy) ** 2)
        fade = np.clip(1.0 - dist * 0.65, 0.2, 1.0)
        canvas[:, :, 0] = (46 * fade).astype(np.uint8)  # B
        canvas[:, :, 1] = (28 * fade).astype(np.uint8)  # G
        canvas[:, :, 2] = (32 * fade).astype(np.uint8)  # R

        # Subtle arcane circle rings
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
        self.hud_timer_val.setText(f"{rem:.1f}s" if rem > 0 else "0.0s")

        # Translucent top-left HUD bar inside video frame
        box_w = min(430, w - 28)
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
            f"ELEMENT: {el_disp}   CONF: {self.last_confidence:.1f}%   FX: {rem:.1f}s",
            (28, 72),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (225, 212, 186),
            1,
            cv2.LINE_AA,
        )

        # Bottom active effect progress bar
        if rem > 0.0:
            ratio = 1.0 - self.effects.progress()
            bar_w = int((w - 28) * ratio)
            cv2.rectangle(frame, (14, h - 18), (w - 14, h - 10), (35, 30, 32), -1)
            cv2.rectangle(frame, (14, h - 18), (14 + bar_w, h - 10), border_color, -1)

    def _update_frame(self) -> None:
        if self.camera_available and self.capture is not None:
            ok, raw = self.capture.read()
            if ok and raw is not None:
                frame = cv2.flip(raw, 1)  # mirror webcam feed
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
