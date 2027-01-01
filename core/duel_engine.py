"""2-Player Turn-Based Duel Engine for Vox Arcana (Phase 3 + Phase 4).

Phase 4 additions:
  - Wizard Classes (Pyromancer, Cryomancer, Stormcaller, Geomancer, Shadowmancer)
    with +15% matching-element damage bonus and +10% extra damage taken from
    weak-element attacks.
  - 8-second turn timer expiration handling with 5 HP fizzle/backlash damage.
  - Per-duel telemetry (top spell, top element, highest roar score) for SQLite history.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Optional

from core.spell_matcher import levenshtein_distance, normalize_text
from core.vocal_cnn import VocalIntensityResult


MAX_HP = 100
FINISH_HP_THRESHOLD = 25
TURN_TIME_LIMIT = 8.0
FIZZLE_BACKLASH_DAMAGE = 5

# Elemental advantage chart (attacker_element -> strong_against_element)
STRONG_AGAINST: dict[str, str] = {
    "Fire": "Ice",
    "Ice": "Earth",
    "Earth": "Lightning",
    "Lightning": "Shadow",
    "Shadow": "Fire",
}

# Wizard class -> affinity element
WIZARD_CLASSES: dict[str, str] = {
    "Pyromancer": "Fire",
    "Cryomancer": "Ice",
    "Stormcaller": "Lightning",
    "Geomancer": "Earth",
    "Shadowmancer": "Shadow",
}

ULTI_PHRASES: tuple[str, ...] = (
    "Ignis Maxima Fulmen",
    "İg-nis Mak-si-ma Ful-men",
)
ULTI_MAX_DISTANCE = 3


def is_ulti_incantation(spoken_text: str) -> tuple[bool, int]:
    """Check whether spoken/typed text matches the 3-word Ulti chant."""
    norm_input = normalize_text(spoken_text, collapse_hyphens=True)
    if not norm_input:
        return False, 999
    best_dist = min(
        levenshtein_distance(norm_input, normalize_text(phrase, collapse_hyphens=True))
        for phrase in ULTI_PHRASES
    )
    return best_dist <= ULTI_MAX_DISTANCE, best_dist


def elemental_multiplier(attacker_el: str, defender_el: Optional[str]) -> tuple[float, str]:
    """Return (multiplier, relation) where relation is 'strong'|'weak'|'neutral'."""
    if not defender_el:
        return 1.0, "neutral"
    if STRONG_AGAINST.get(attacker_el) == defender_el:
        return 1.4, "strong"
    if STRONG_AGAINST.get(defender_el) == attacker_el:
        return 0.75, "weak"
    return 1.0, "neutral"


def class_attack_bonus(wizard_class: str, spell_element: str) -> float:
    """Return damage multiplier bonus for matching wizard class (+15%)."""
    affinity = WIZARD_CLASSES.get(wizard_class)
    if affinity and affinity == spell_element:
        return 1.15
    return 1.0


def class_weakness_penalty(defender_class: str, incoming_element: str) -> float:
    """Return extra damage multiplier if defender's class is weak to incoming element (+10%)."""
    defender_el = WIZARD_CLASSES.get(defender_class)
    if defender_el and STRONG_AGAINST.get(incoming_element) == defender_el:
        return 1.10
    return 1.0


@dataclass
class PlayerState:
    player_id: int  # 1 (Blue) or 2 (Red)
    hp: int = MAX_HP
    wizard_class: str = "Pyromancer"
    shield_element: Optional[str] = None
    last_element: Optional[str] = None


@dataclass
class DuelTurnOutcome:
    """Result returned by DuelEngine after processing a cast or timeout."""

    accepted: bool
    actor: int
    target: int
    spell_name: str
    element: str
    action_type: str  # "attack" | "shield" | "ulti" | "timeout" | "miss"
    raw_damage: int = 0
    final_damage: int = 0
    shield_absorbed: int = 0
    element_relation: str = "neutral"  # "strong" | "weak" | "neutral"
    class_bonus_applied: bool = False
    vocal_tier: str = "normal"
    vocal_multiplier: float = 1.0
    is_ulti: bool = False
    is_ko: bool = False
    winner: Optional[int] = None
    log_key: str = ""
    log_kwargs: dict[str, Any] = field(default_factory=dict)


class DuelEngine:
    """Manages state for a local 2-player turn-based Vox Arcana duel."""

    def __init__(
        self,
        p1_class: str = "Pyromancer",
        p2_class: str = "Cryomancer",
    ) -> None:
        self.players: dict[int, PlayerState] = {
            1: PlayerState(1, wizard_class=p1_class),
            2: PlayerState(2, wizard_class=p2_class),
        }
        self.active_player: int = 1
        self.pending_incoming_spell: Optional[dict[str, Any]] = None
        self.pending_damage: int = 0
        self.winner: Optional[int] = None
        self.turn_number: int = 1
        self.combat_log: list[tuple[str, dict[str, Any]]] = []
        self.spell_counts: Counter[str] = Counter()
        self.element_counts: Counter[str] = Counter()
        self.highest_roar_score: float = 0.0

    def set_player_class(self, player_id: int, wizard_class: str) -> None:
        if player_id in self.players and wizard_class in WIZARD_CLASSES:
            self.players[player_id].wizard_class = wizard_class

    def reset(
        self,
        p1_class: Optional[str] = None,
        p2_class: Optional[str] = None,
    ) -> None:
        """Start a fresh duel with both players at 100 HP."""
        c1 = p1_class if p1_class in WIZARD_CLASSES else self.players[1].wizard_class
        c2 = p2_class if p2_class in WIZARD_CLASSES else self.players[2].wizard_class
        self.players = {
            1: PlayerState(1, wizard_class=c1),
            2: PlayerState(2, wizard_class=c2),
        }
        self.active_player = 1
        self.pending_incoming_spell = None
        self.pending_damage = 0
        self.winner = None
        self.turn_number = 1
        self.combat_log.clear()
        self.spell_counts.clear()
        self.element_counts.clear()
        self.highest_roar_score = 0.0

    @property
    def is_over(self) -> bool:
        return self.winner is not None

    def opponent_of(self, player_id: int) -> int:
        return 2 if player_id == 1 else 1

    def top_spell(self) -> str:
        if not self.spell_counts:
            return "—"
        return self.spell_counts.most_common(1)[0][0]

    def top_element(self) -> str:
        if not self.element_counts:
            return "—"
        return self.element_counts.most_common(1)[0][0]

    def finish_ready_for(self, player_id: int) -> bool:
        """True if `player_id` can cast the unblockable Ulti finisher."""
        if self.is_over:
            return False
        opp = self.players[self.opponent_of(player_id)]
        return opp.hp < FINISH_HP_THRESHOLD

    def expire_turn(self, backlash_damage: int = FIZZLE_BACKLASH_DAMAGE) -> DuelTurnOutcome:
        """Handle turn-timer expiration: apply fizzle backlash and pass turn."""
        if self.is_over:
            return DuelTurnOutcome(
                accepted=False,
                actor=self.active_player,
                target=self.opponent_of(self.active_player),
                spell_name="",
                element="",
                action_type="miss",
                log_key="duel_log_match_over",
                log_kwargs={"winner": self.winner},
            )

        actor = self.active_player
        other = self.opponent_of(actor)
        dmg = max(0, int(backlash_damage))
        self.players[actor].hp = max(0, self.players[actor].hp - dmg)

        is_ko = self.players[actor].hp <= 0
        if is_ko:
            self.winner = other
            log_key = "duel_log_timeout_ko"
        else:
            log_key = "duel_log_timeout"

        log_kwargs = {"actor": actor, "damage": dmg, "winner": other}
        outcome = DuelTurnOutcome(
            accepted=True,
            actor=actor,
            target=actor,
            spell_name="Fizzle",
            element="",
            action_type="timeout",
            raw_damage=dmg,
            final_damage=dmg,
            is_ko=is_ko,
            winner=self.winner,
            log_key=log_key,
            log_kwargs=log_kwargs,
        )
        self.combat_log.append((outcome.log_key, outcome.log_kwargs))
        if not is_ko:
            self._advance_turn()
        return outcome

    def cast_ulti(self, vocal: VocalIntensityResult) -> DuelTurnOutcome:
        """Execute the unblockable 3-word Ulti finisher if eligible."""
        actor = self.active_player
        target = self.opponent_of(actor)
        if not self.finish_ready_for(actor):
            outcome = DuelTurnOutcome(
                accepted=False,
                actor=actor,
                target=target,
                spell_name="Ignis Maxima Fulmen",
                element="Lightning",
                action_type="miss",
                vocal_tier=vocal.tier,
                vocal_multiplier=vocal.multiplier,
                log_key="duel_log_ulti_locked",
                log_kwargs={"actor": actor, "threshold": FINISH_HP_THRESHOLD},
            )
            self.combat_log.append((outcome.log_key, outcome.log_kwargs))
            return outcome

        dmg = self.players[target].hp
        self.players[target].hp = 0
        self.players[target].shield_element = None
        self.pending_incoming_spell = None
        self.pending_damage = 0
        self.winner = actor
        self.spell_counts["Ignis Maxima Fulmen"] += 1
        self.element_counts["Lightning"] += 1
        self.highest_roar_score = max(self.highest_roar_score, float(vocal.score))

        outcome = DuelTurnOutcome(
            accepted=True,
            actor=actor,
            target=target,
            spell_name="Ignis Maxima Fulmen",
            element="Lightning",
            action_type="ulti",
            raw_damage=dmg,
            final_damage=dmg,
            shield_absorbed=0,
            element_relation="strong",
            vocal_tier="roar",
            vocal_multiplier=max(1.5, vocal.multiplier),
            is_ulti=True,
            is_ko=True,
            winner=actor,
            log_key="duel_log_ulti_ko",
            log_kwargs={"actor": actor, "target": target, "damage": dmg},
        )
        self.combat_log.append((outcome.log_key, outcome.log_kwargs))
        return outcome

    def cast_spell(
        self, spell: dict[str, Any], vocal: VocalIntensityResult
    ) -> DuelTurnOutcome:
        """Apply a matched spell for the active player and advance the turn."""
        if self.is_over:
            return DuelTurnOutcome(
                accepted=False,
                actor=self.active_player,
                target=self.opponent_of(self.active_player),
                spell_name=spell["name"],
                element=spell["element"],
                action_type="miss",
                log_key="duel_log_match_over",
                log_kwargs={"winner": self.winner},
            )

        actor = self.active_player
        target = self.opponent_of(actor)
        attacker_state = self.players[actor]
        defender_state = self.players[target]

        element = spell["element"]
        spell_type = spell["type"]
        base_power = int(spell["power"])
        attacker_state.last_element = element

        # Track duel telemetry
        self.spell_counts[spell["name"]] += 1
        self.element_counts[element] += 1
        self.highest_roar_score = max(self.highest_roar_score, float(vocal.score))

        if spell_type == "shield":
            attacker_state.shield_element = element
            outcome = DuelTurnOutcome(
                accepted=True,
                actor=actor,
                target=target,
                spell_name=spell["name"],
                element=element,
                action_type="shield",
                vocal_tier=vocal.tier,
                vocal_multiplier=vocal.multiplier,
                log_key="duel_log_shield",
                log_kwargs={
                    "actor": actor,
                    "spell": spell["name"],
                    "element_raw": element,
                    "tier": vocal.tier,
                },
            )
            self.combat_log.append((outcome.log_key, outcome.log_kwargs))
            self._advance_turn()
            return outcome

        # Attack calculation with elemental advantage + wizard class bonuses
        scaled_base = max(8, round(base_power * 0.30))
        ref_el = defender_state.shield_element or defender_state.last_element
        el_mult, el_rel = elemental_multiplier(element, ref_el)
        cls_atk_mult = class_attack_bonus(attacker_state.wizard_class, element)
        cls_weak_mult = class_weakness_penalty(defender_state.wizard_class, element)

        raw_damage = max(
            5, round(scaled_base * vocal.multiplier * el_mult * cls_atk_mult * cls_weak_mult)
        )

        shield_absorbed = 0
        if defender_state.shield_element is not None:
            if defender_state.shield_element == element or STRONG_AGAINST.get(
                defender_state.shield_element
            ) == element:
                absorb_ratio = 0.85
            else:
                absorb_ratio = 0.35
            shield_absorbed = int(round(raw_damage * absorb_ratio))
            defender_state.shield_element = None

        final_damage = max(1, raw_damage - shield_absorbed)
        defender_state.hp = max(0, defender_state.hp - final_damage)

        self.pending_incoming_spell = spell
        self.pending_damage = final_damage

        is_ko = defender_state.hp <= 0
        if is_ko:
            self.winner = actor
            log_key = "duel_log_attack_ko"
        elif shield_absorbed > 0:
            log_key = "duel_log_attack_blocked"
        else:
            log_key = "duel_log_attack"

        log_kwargs = {
            "actor": actor,
            "target": target,
            "spell": spell["name"],
            "element_raw": element,
            "damage": final_damage,
            "absorbed": shield_absorbed,
            "tier": vocal.tier,
            "mult": f"{vocal.multiplier:.1f}x",
        }
        outcome = DuelTurnOutcome(
            accepted=True,
            actor=actor,
            target=target,
            spell_name=spell["name"],
            element=element,
            action_type="attack",
            raw_damage=raw_damage,
            final_damage=final_damage,
            shield_absorbed=shield_absorbed,
            element_relation=el_rel,
            class_bonus_applied=cls_atk_mult > 1.0,
            vocal_tier=vocal.tier,
            vocal_multiplier=vocal.multiplier,
            is_ko=is_ko,
            winner=self.winner,
            log_key=log_key,
            log_kwargs=log_kwargs,
        )
        self.combat_log.append((outcome.log_key, outcome.log_kwargs))
        if not is_ko:
            self._advance_turn()
        return outcome

    def _advance_turn(self) -> None:
        self.active_player = self.opponent_of(self.active_player)
        self.turn_number += 1
