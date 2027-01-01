"""Leaderboard / Duel History modal dialog backed by SQLite."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.history_db import DuelHistoryDB
from core.i18n import I18n


class HistoryDialog(QDialog):
    """Displays recent completed duels and aggregate leaderboard stats."""

    def __init__(
        self,
        db: DuelHistoryDB,
        i18n: I18n,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.i18n = i18n
        self.setObjectName("HistoryDialog")
        self.resize(780, 460)
        self.setMinimumSize(640, 380)

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # Stats summary row
        stats_row = QHBoxLayout()
        stats_row.setSpacing(10)
        self.stat_total = self._make_stat_pill()
        self.stat_roar = self._make_stat_pill()
        self.stat_element = self._make_stat_pill()
        stats_row.addWidget(self.stat_total, stretch=1)
        stats_row.addWidget(self.stat_roar, stretch=1)
        stats_row.addWidget(self.stat_element, stretch=1)
        layout.addLayout(stats_row)

        # Empty label
        self.empty_label = QLabel("")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet("color: #5C432E; font-size: 13px; padding: 14px;")
        layout.addWidget(self.empty_label)

        # Table
        self.table = QTableWidget(0, 7, objectName="HistoryTable")
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table, stretch=1)

        # Footer buttons
        btn_row = QHBoxLayout()
        self.clear_btn = QPushButton("", objectName="NavBtn")
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.clicked.connect(self._on_clear)

        self.close_btn = QPushButton("", objectName="CheckTextBtn")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self.accept)

        btn_row.addWidget(self.clear_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self.close_btn)
        layout.addLayout(btn_row)

    def _make_stat_pill(self) -> QLabel:
        lbl = QLabel("")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(
            "background-color: #FBF6EA; border: 1.5px solid #B59569; "
            "border-radius: 8px; padding: 9px 10px; font-weight: bold; "
            "color: #2B1D12; font-size: 12px;"
        )
        return lbl

    def refresh(self) -> None:
        t = self.i18n.t
        self.setWindowTitle(t("history_title"))
        self.clear_btn.setText(t("history_clear_btn"))
        self.close_btn.setText(t("history_close_btn"))
        self.empty_label.setText(t("history_empty"))

        stats = self.db.get_stats()
        top_el = (
            self.i18n.element_name(stats.most_used_element)
            if stats.most_used_element != "—"
            else "—"
        )
        self.stat_total.setText(t("history_total_duels", count=stats.total_duels))
        self.stat_roar.setText(t("history_max_roar", score=stats.highest_roar_score))
        self.stat_element.setText(t("history_top_element", element=top_el))

        headers = [
            t("history_col_time"),
            t("history_col_winner"),
            t("history_col_class"),
            t("history_col_loser_hp"),
            t("history_col_turns"),
            t("history_col_spell"),
            t("history_col_roar"),
        ]
        self.table.setHorizontalHeaderLabels(headers)

        records = self.db.get_recent_duels(limit=30)
        has_rows = len(records) > 0
        self.empty_label.setVisible(not has_rows)
        self.table.setVisible(has_rows)
        self.table.setRowCount(len(records))

        for row_idx, rec in enumerate(records):
            values = [
                rec.timestamp,
                rec.winner_name,
                rec.winner_class,
                str(rec.loser_hp),
                str(rec.total_turns),
                rec.top_spell,
                f"{rec.highest_roar_score:.0%}",
            ]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row_idx, col_idx, item)

    def _on_clear(self) -> None:
        self.db.clear()
        self.refresh()
