"""Fuzzy spell matching engine using Levenshtein edit distance.

Compares spoken or simulated text input against every spell's Latin name
and Turkish phonetic pronunciation, with adaptive tolerance based on
spell length and difficulty.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata
from typing import Any


# Explicit Turkish character folding before ASCII normalization.
_TURKISH_TRANSLATION = str.maketrans(
    {
        "İ": "i",
        "I": "i",
        "ı": "i",
        "Ğ": "g",
        "ğ": "g",
        "Ş": "s",
        "ş": "s",
        "Ç": "c",
        "ç": "c",
        "Ö": "o",
        "ö": "o",
        "Ü": "u",
        "ü": "u",
    }
)


def normalize_text(text: str, collapse_hyphens: bool = True) -> str:
    """Normalize text for case-, accent-, and punctuation-insensitive matching.

    Args:
        text: Raw spoken or written input string.
        collapse_hyphens: When True, hyphens are removed directly so phonetic
            guides like "İg-nis Mak-si-ma" become "ignis maksima".
    """
    if not text:
        return ""

    cleaned = text.strip().translate(_TURKISH_TRANSLATION).lower()
    if collapse_hyphens:
        cleaned = cleaned.replace("-", "")
    else:
        cleaned = cleaned.replace("-", " ")

    # Strip remaining diacritics (accents).
    cleaned = unicodedata.normalize("NFKD", cleaned)
    cleaned = "".join(ch for ch in cleaned if not unicodedata.combining(ch))

    # Keep only ASCII letters, digits, and single spaces.
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def levenshtein_distance(source: str, target: str) -> int:
    """Compute the exact Levenshtein edit distance between two strings."""
    if source == target:
        return 0
    if not source:
        return len(target)
    if not target:
        return len(source)

    # Keep the shorter string across the row to minimize memory use.
    if len(source) < len(target):
        source, target = target, source

    previous_row = list(range(len(target) + 1))
    for i, src_char in enumerate(source, start=1):
        current_row = [i]
        for j, tgt_char in enumerate(target, start=1):
            insert_cost = current_row[j - 1] + 1
            delete_cost = previous_row[j] + 1
            replace_cost = previous_row[j - 1] + (0 if src_char == tgt_char else 1)
            current_row.append(min(insert_cost, delete_cost, replace_cost))
        previous_row = current_row

    return previous_row[-1]


def calculate_confidence(source: str, target: str, distance: int) -> float:
    """Convert an edit distance into a 0.0–100.0 confidence percentage."""
    max_len = max(len(source), len(target))
    if max_len == 0:
        return 0.0
    score = max(0.0, (1.0 - (distance / max_len)) * 100.0)
    return round(score, 1)


def get_allowed_distance(normalized_target: str, difficulty: int = 1) -> int:
    """Determine the maximum allowed Levenshtein edit distance for a spell.

    Policy:
      - Short spells (<= 10 chars): up to 1 edit
      - Normal spells (11–17 chars): up to 2 edits
      - Very long / high-difficulty spells (>= 18 chars or difficulty >= 5
        with length >= 15): up to 3 edits
    """
    length = len(normalized_target.replace(" ", ""))
    if length <= 10:
        return 1
    if length >= 18 or (difficulty >= 5 and length >= 15):
        return 3
    return 2


@dataclass
class SpellMatchResult:
    """Outcome of matching spoken or simulated text against the Grimoire."""

    input_text: str
    normalized_input: str
    matched_spell: dict[str, Any] | None
    matched_phrase: str
    match_source: str  # "name" | "pronunciation" | "none"
    distance: int
    max_allowed_distance: int
    confidence: float
    passed: bool
    message: str
    target_spell: dict[str, Any] | None = None
    closest_other_spell: dict[str, Any] | None = None


class SpellMatcher:
    """Matches voice transcripts against the loaded Grimoire spell list."""

    MIN_CONFIDENCE_FOR_PASS = 60.0

    def __init__(self, spells: list[dict[str, Any]]) -> None:
        self.spells = spells

    def _evaluate_spell(
        self, normalized_input: str, spell: dict[str, Any]
    ) -> tuple[int, str, str, int, float]:
        """Return (distance, matched_phrase, source, threshold, confidence)."""
        difficulty = int(spell.get("difficulty", 1))
        name = spell.get("name", "")
        pron = spell.get("pronunciation_tr", "")

        candidates = [
            (name, "name", normalize_text(name, collapse_hyphens=True)),
            (pron, "pronunciation", normalize_text(pron, collapse_hyphens=True)),
        ]

        best: tuple[int, str, str, int, float] | None = None
        for raw_phrase, source, norm_phrase in candidates:
            if not norm_phrase:
                continue
            dist = levenshtein_distance(normalized_input, norm_phrase)
            threshold = get_allowed_distance(norm_phrase, difficulty=difficulty)
            conf = calculate_confidence(normalized_input, norm_phrase, dist)

            # Prefer smaller distance, then higher confidence, then "name" on ties.
            candidate_tuple = (dist, raw_phrase, source, threshold, conf)
            if best is None:
                best = candidate_tuple
            elif dist < best[0]:
                best = candidate_tuple
            elif dist == best[0] and conf > best[4]:
                best = candidate_tuple

        if best is None:
            return (999, "", "none", 1, 0.0)
        return best

    def match(self, spoken_text: str) -> SpellMatchResult:
        """Compare spoken input against all spells and return the best match."""
        normalized_input = normalize_text(spoken_text, collapse_hyphens=True)
        if not normalized_input:
            return SpellMatchResult(
                input_text=spoken_text,
                normalized_input="",
                matched_spell=None,
                matched_phrase="",
                match_source="none",
                distance=0,
                max_allowed_distance=0,
                confidence=0.0,
                passed=False,
                message="No speech or text detected. Please try again.",
            )

        best_spell: dict[str, Any] | None = None
        best_eval: tuple[int, str, str, int, float] | None = None

        for spell in self.spells:
            evaluation = self._evaluate_spell(normalized_input, spell)
            if best_eval is None:
                best_spell = spell
                best_eval = evaluation
            elif evaluation[0] < best_eval[0]:
                best_spell = spell
                best_eval = evaluation
            elif evaluation[0] == best_eval[0] and evaluation[4] > best_eval[4]:
                best_spell = spell
                best_eval = evaluation

        assert best_spell is not None and best_eval is not None
        distance, phrase, source, threshold, confidence = best_eval
        passed = distance <= threshold and confidence >= self.MIN_CONFIDENCE_FOR_PASS

        if passed:
            message = (
                f"Matched '{best_spell['name']}' via {source} "
                f"(distance {distance}/{threshold}, {confidence:.1f}% confidence)."
            )
        else:
            message = (
                f"No valid spell match. Closest was '{best_spell['name']}' "
                f"(distance {distance}, max allowed {threshold}, {confidence:.1f}% confidence)."
            )

        return SpellMatchResult(
            input_text=spoken_text,
            normalized_input=normalized_input,
            matched_spell=best_spell if passed else None,
            matched_phrase=phrase,
            match_source=source,
            distance=distance,
            max_allowed_distance=threshold,
            confidence=confidence,
            passed=passed,
            message=message,
        )

    def match_against_spell(
        self, spoken_text: str, target_spell: dict[str, Any]
    ) -> SpellMatchResult:
        """Check whether spoken input matches a specific target spell.

        Also checks the full grimoire so the user receives helpful feedback
        if they accidentally cast a different spell.
        """
        normalized_input = normalize_text(spoken_text, collapse_hyphens=True)
        if not normalized_input:
            return SpellMatchResult(
                input_text=spoken_text,
                normalized_input="",
                matched_spell=None,
                matched_phrase="",
                match_source="none",
                distance=0,
                max_allowed_distance=0,
                confidence=0.0,
                passed=False,
                message="Please enter or speak a spell incantation first.",
                target_spell=target_spell,
            )

        distance, phrase, source, threshold, confidence = self._evaluate_spell(
            normalized_input, target_spell
        )
        passed = distance <= threshold and confidence >= self.MIN_CONFIDENCE_FOR_PASS

        closest_other: dict[str, Any] | None = None
        if not passed:
            overall = self.match(spoken_text)
            if (
                overall.passed
                and overall.matched_spell is not None
                and overall.matched_spell.get("id") != target_spell.get("id")
            ):
                closest_other = overall.matched_spell

        if passed:
            if distance == 0:
                message = f"Flawless incantation! Exact match on '{phrase}'."
            else:
                message = (
                    f"Spell accepted! Close match on '{phrase}' "
                    f"({distance} edit{'s' if distance != 1 else ''} allowed: ≤ {threshold})."
                )
        elif closest_other is not None:
            message = (
                f"That sounded like '{closest_other['name']}', not '{target_spell['name']}'."
            )
        else:
            message = (
                f"Pronunciation too far from '{target_spell['name']}' "
                f"(edit distance {distance}, max allowed {threshold})."
            )

        return SpellMatchResult(
            input_text=spoken_text,
            normalized_input=normalized_input,
            matched_spell=target_spell if passed else None,
            matched_phrase=phrase,
            match_source=source,
            distance=distance,
            max_allowed_distance=threshold,
            confidence=confidence,
            passed=passed,
            message=message,
            target_spell=target_spell,
            closest_other_spell=closest_other,
        )
