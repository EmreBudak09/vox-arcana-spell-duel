"""Unit tests for the 2-Player Duel Engine (Phase 3 & Phase 4)."""

from __future__ import annotations

import json
from pathlib import Path

from core.duel_engine import (
    FIZZLE_BACKLASH_DAMAGE,
    DuelEngine,
    class_attack_bonus,
    class_weakness_penalty,
    elemental_multiplier,
    is_ulti_incantation,
)
from core.vocal_cnn import VocalIntensityResult


SPELLS_PATH = Path(__file__).resolve().parent.parent / "assets" / "spells.json"


def _spells_by_id() -> dict[str, dict]:
    data = json.loads(SPELLS_PATH.read_text(encoding="utf-8"))
    return {s["id"]: s for s in data}


def _normal_vocal() -> VocalIntensityResult:
    return VocalIntensityResult(
        tier="normal", multiplier=1.0, ar_scale=1.0, score=0.55, source="text_hint"
    )


def _roar_vocal() -> VocalIntensityResult:
    return VocalIntensityResult(
        tier="roar", multiplier=1.5, ar_scale=1.55, score=0.92, source="text_hint"
    )


def test_elemental_advantage_multipliers() -> None:
    mult_strong, rel_strong = elemental_multiplier("Fire", "Ice")
    assert mult_strong == 1.4 and rel_strong == "strong"

    mult_weak, rel_weak = elemental_multiplier("Ice", "Fire")
    assert mult_weak == 0.75 and rel_weak == "weak"

    mult_neu, rel_neu = elemental_multiplier("Fire", "Earth")
    assert mult_neu == 1.0 and rel_neu == "neutral"


def test_wizard_class_bonuses_and_weaknesses() -> None:
    assert class_attack_bonus("Pyromancer", "Fire") == 1.15
    assert class_attack_bonus("Pyromancer", "Ice") == 1.0
    # Cryomancer (Ice) is weak to Fire -> +10% incoming damage
    assert class_weakness_penalty("Cryomancer", "Fire") == 1.10
    assert class_weakness_penalty("Geomancer", "Fire") == 1.0


def test_matching_shield_absorbs_up_to_85_percent() -> None:
    spells = _spells_by_id()
    duel = DuelEngine(p1_class="Pyromancer", p2_class="Pyromancer")

    duel.cast_spell(spells["ignis_orbis"], _normal_vocal())  # P1 hits P2
    shield_out = duel.cast_spell(spells["cineris_murus"], _normal_vocal())  # P2 Fire shield
    assert shield_out.action_type == "shield"
    assert duel.players[2].shield_element == "Fire"

    hit = duel.cast_spell(spells["ignis_maxima"], _normal_vocal())  # P1 Fire vs Fire shield
    assert hit.shield_absorbed > 0
    assert round(hit.shield_absorbed / hit.raw_damage, 2) >= 0.80
    assert duel.players[2].shield_element is None


def test_finish_bar_and_unblockable_ulti() -> None:
    duel = DuelEngine()
    assert duel.finish_ready_for(1) is False

    # Locked Ulti fails cleanly
    locked = duel.cast_ulti(_roar_vocal())
    assert locked.accepted is False
    assert duel.is_over is False

    # Drop P2 below 25 HP -> Ulti unlocks
    duel.players[2].hp = 20
    duel.players[2].shield_element = "Lightning"
    duel.active_player = 1
    assert duel.finish_ready_for(1) is True

    ok_ulti, dist = is_ulti_incantation("İg-nis Mak-si-ma Ful-men")
    assert ok_ulti is True and dist == 0

    ko = duel.cast_ulti(_roar_vocal())
    assert ko.accepted is True
    assert ko.is_ulti is True
    assert ko.is_ko is True
    assert ko.winner == 1
    assert duel.players[2].hp == 0


def test_turn_timer_expiration_applies_backlash_and_switches_turn() -> None:
    duel = DuelEngine()
    assert duel.active_player == 1
    outcome = duel.expire_turn()
    assert outcome.action_type == "timeout"
    assert duel.players[1].hp == 100 - FIZZLE_BACKLASH_DAMAGE
    assert duel.active_player == 2


def test_turn_timer_expiration_can_ko_player() -> None:
    duel = DuelEngine()
    duel.players[1].hp = 3
    outcome = duel.expire_turn()
    assert outcome.is_ko is True
    assert outcome.winner == 2
    assert duel.is_over is True
