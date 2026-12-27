"""2-Player Turn-Based Duel Engine for Vox Arcana Phase 3."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from core.spell_matcher import levenshtein_distance, normalize_text
from core.vocal_cnn import VocalIntensityResult


MAX_HP = 100
FINISH_HP_THRESHOLD = 25

# Elemental advantage chart (attacker_element -> strong_against_element)
STRONG_AGAINST: dict[str, str] = {
    "Fire": "Ice",
    "Ice": "Earth",
    "Earth": "Lightning",
    "Lightning": "Shadow",
    "Shadow": "Fire",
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


@dataclass
class PlayerState:
    player_id: int  # 1 (Blue) or 2 (Red)
    hp: int = MAX_HP
    shield_element: Optional[str] = None
    last_element: Optional[str] = None


@dataclass
class DuelTurnOutcome:
    """Result returned by DuelEngine after processing a cast."""

    accepted: bool
    actor: int
    target: int
    spell_name: str
    element: str
    action_type: str  # "attack" | "shield" | "ulti" | "miss"
    raw_damage: int = 0
    final_damage: int = 0
    shield_absorbed: int = 0
    element_relation: str = "neutral"  # "strong" | "weak" | "neutral"
    vocal_tier: str = "normal"
    vocal_multiplier: float = 1.0
    is_ulti: bool = False
    is_ko: bool = False
    winner: Optional[int] = None
    log_key: str = ""
    log_kwargs: dict[str, Any] = field(default_factory=dict)


class DuelEngine:
    """Manages state for a local 2-player turn-based Vox Arcana duel."""

    def __init__(self) -> None:
        self.players: dict[int, PlayerState] = {1: PlayerState(1), 2: PlayerState(2)}
        self.active_player: int = 1
        self.pending_incoming_spell: Optional[dict[str, Any]] = None
        self.pending_damage: int = 0
        self.winner: Optional[int] = None
        self.turn_number: int = 1
        self.combat_log: list[tuple[str, dict[str, Any]]] = []

    def reset(self) -> None:
        """Start a fresh duel with both players at 100 HP."""
        self.players = {1: PlayerState(1), 2: PlayerState(2)}
        self.active_player = 1
        self.pending_incoming_spell = None
        self.pending_damage = 0
        self.winner = None
        self.turn_number = 1
        self.combat_log.clear()

    @property
    def is_over(self) -> bool:
        return self.winner is not None

    def opponent_of(self, player_id: int) -> int:
        return 2 if player_id == 1 else 1

    def finish_ready_for(self, player_id: int) -> bool:
        """True if `player_id` can cast the unblockable Ulti finisher."""
        if self.is_over:
            return False
        opp = self.players[self.opponent_of(player_id)]
        return opp.hp < FINISH_HP_THRESHOLD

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

        if spell_type == "shield":
            attacker_state.shield_element = element
            # If there was a pending incoming attack, raising a shield clears the warning
            # and visually confirms readiness for the next hit.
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

        # Attack calculation: scale base power to balanced duel HP (100 max)
        scaled_base = max(8, round(base_power * 0.30))
        ref_el = defender_state.shield_element or defender_state.last_element
        el_mult, el_rel = elemental_multiplier(element, ref_el)
        raw_damage = max(5, round(scaled_base * vocal.multiplier * el_mult))

        shield_absorbed = 0
        if defender_state.shield_element is not None:
            if defender_state.shield_element == element or STRONG_AGAINST.get(
                defender_state.shield_element
            ) == element:
                absorb_ratio = 0.85  # matching / counter shield absorbs up to 85%
            else:
                absorb_ratio = 0.35
            shield_absorbed = int(round(raw_damage * absorb_ratio))
            defender_state.shield_element = None  # shield breaks after absorbing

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
