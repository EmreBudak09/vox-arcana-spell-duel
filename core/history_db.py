"""Lightweight local SQLite duel history and leaderboard storage."""

from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import sqlite3
from typing import Any, Optional


DEFAULT_DB_PATH = Path("data") / "vox_arcana.db"


@dataclass
class DuelRecord:
    """Single completed duel entry stored in SQLite."""

    id: int
    timestamp: str
    winner_name: str
    winner_class: str
    loser_hp: int
    total_turns: int
    top_spell: str
    top_element: str
    highest_roar_score: float


@dataclass
class LeaderboardStats:
    """Aggregate summary stats displayed in the Leaderboard header."""

    total_duels: int
    highest_roar_score: float
    most_used_element: str


class DuelHistoryDB:
    """Manages local SQLite storage for completed Vox Arcana duels."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        if db_path is None:
            project_root = Path(__file__).resolve().parent.parent
            self.db_path = project_root / DEFAULT_DB_PATH
        else:
            self.db_path = Path(db_path)

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS duels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    winner_name TEXT NOT NULL,
                    winner_class TEXT NOT NULL,
                    loser_hp INTEGER NOT NULL,
                    total_turns INTEGER NOT NULL,
                    top_spell TEXT NOT NULL,
                    top_element TEXT NOT NULL,
                    highest_roar_score REAL NOT NULL
                )
                """
            )
            conn.commit()

    def record_duel(
        self,
        winner_name: str,
        winner_class: str,
        loser_hp: int,
        total_turns: int,
        top_spell: str,
        top_element: str,
        highest_roar_score: float,
        timestamp: Optional[str] = None,
    ) -> int:
        """Insert a completed duel record and return its row ID."""
        ts = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M")
        with closing(self._connect()) as conn:
            cursor = conn.execute(
                """
                INSERT INTO duels (
                    timestamp,
                    winner_name,
                    winner_class,
                    loser_hp,
                    total_turns,
                    top_spell,
                    top_element,
                    highest_roar_score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts,
                    winner_name,
                    winner_class,
                    int(loser_hp),
                    int(total_turns),
                    top_spell,
                    top_element,
                    round(float(highest_roar_score), 3),
                ),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def get_recent_duels(self, limit: int = 25) -> list[DuelRecord]:
        """Return the most recent duel records ordered newest first."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, timestamp, winner_name, winner_class, loser_hp,
                       total_turns, top_spell, top_element, highest_roar_score
                FROM duels
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
        return [
            DuelRecord(
                id=int(r["id"]),
                timestamp=str(r["timestamp"]),
                winner_name=str(r["winner_name"]),
                winner_class=str(r["winner_class"]),
                loser_hp=int(r["loser_hp"]),
                total_turns=int(r["total_turns"]),
                top_spell=str(r["top_spell"]),
                top_element=str(r["top_element"]),
                highest_roar_score=float(r["highest_roar_score"]),
            )
            for r in rows
        ]

    def get_stats(self) -> LeaderboardStats:
        """Compute aggregate stats across all stored duels."""
        with closing(self._connect()) as conn:
            summary = conn.execute(
                """
                SELECT COUNT(*) AS total,
                       COALESCE(MAX(highest_roar_score), 0.0) AS max_roar
                FROM duels
                """
            ).fetchone()
            top_el_row = conn.execute(
                """
                SELECT top_element, COUNT(*) AS cnt
                FROM duels
                WHERE top_element != ''
                GROUP BY top_element
                ORDER BY cnt DESC, top_element ASC
                LIMIT 1
                """
            ).fetchone()

        total = int(summary["total"]) if summary else 0
        max_roar = float(summary["max_roar"]) if summary else 0.0
        most_used = str(top_el_row["top_element"]) if top_el_row else "—"
        return LeaderboardStats(
            total_duels=total,
            highest_roar_score=round(max_roar, 3),
            most_used_element=most_used,
        )

    def clear(self) -> None:
        """Delete all duel records."""
        with closing(self._connect()) as conn:
            conn.execute("DELETE FROM duels")
            conn.commit()
