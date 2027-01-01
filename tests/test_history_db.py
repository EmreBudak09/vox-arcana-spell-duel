"""Unit tests for SQLite DuelHistoryDB using temporary paths."""

from __future__ import annotations

from pathlib import Path

from core.history_db import DuelHistoryDB


def test_insert_and_query_duels(tmp_path: Path) -> None:
    db = DuelHistoryDB(db_path=tmp_path / "test_vox.db")
    assert db.get_recent_duels() == []
    assert db.get_stats().total_duels == 0

    id1 = db.record_duel(
        winner_name="Player 1",
        winner_class="Pyromancer",
        loser_hp=0,
        total_turns=6,
        top_spell="Ignis Maxima",
        top_element="Fire",
        highest_roar_score=0.92,
        timestamp="2027-01-01 21:00",
    )
    id2 = db.record_duel(
        winner_name="Player 2",
        winner_class="Cryomancer",
        loser_hp=0,
        total_turns=8,
        top_spell="Glacies Aegis",
        top_element="Ice",
        highest_roar_score=0.75,
        timestamp="2027-01-01 21:10",
    )
    assert id2 > id1

    recent = db.get_recent_duels(limit=10)
    assert len(recent) == 2
    assert recent[0].winner_name == "Player 2"
    assert recent[1].top_spell == "Ignis Maxima"

    stats = db.get_stats()
    assert stats.total_duels == 2
    assert stats.highest_roar_score == 0.92


def test_clear_history(tmp_path: Path) -> None:
    db = DuelHistoryDB(db_path=tmp_path / "clear_test.db")
    db.record_duel(
        winner_name="Player 1",
        winner_class="Stormcaller",
        loser_hp=0,
        total_turns=4,
        top_spell="Fulmen Ictus",
        top_element="Lightning",
        highest_roar_score=0.88,
    )
    assert db.get_stats().total_duels == 1
    db.clear()
    assert db.get_stats().total_duels == 0
    assert db.get_recent_duels() == []
