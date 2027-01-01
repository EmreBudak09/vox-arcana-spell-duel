"""Unit tests for the Levenshtein fuzzy spell matching engine."""

from __future__ import annotations

import json
from pathlib import Path

from core.spell_matcher import SpellMatcher, levenshtein_distance, normalize_text


SPELLS_PATH = Path(__file__).resolve().parent.parent / "assets" / "spells.json"


def _load_matcher() -> SpellMatcher:
    spells = json.loads(SPELLS_PATH.read_text(encoding="utf-8"))
    return SpellMatcher(spells)


def test_levenshtein_basic() -> None:
    assert levenshtein_distance("ignis", "ignis") == 0
    assert levenshtein_distance("ignis", "igniz") == 1
    assert levenshtein_distance("maxima", "maksma") == 2
    assert levenshtein_distance("", "abc") == 3


def test_normalize_turkish_and_hyphens() -> None:
    assert normalize_text("İg-nis Mak-si-ma") == "ignis maksima"
    assert normalize_text("  Gla-si-yes E-jis! ") == "glasiyes ejis"


def test_exact_spell_match() -> None:
    matcher = _load_matcher()
    res = matcher.match("Ignis Maxima")
    assert res.passed is True
    assert res.distance == 0
    assert res.confidence == 100.0
    assert res.matched_spell is not None
    assert res.matched_spell["id"] == "ignis_maxima"


def test_fuzzy_tolerance_one_to_two_edits() -> None:
    matcher = _load_matcher()
    res1 = matcher.match("ignis maksma")
    assert res1.passed is True
    assert res1.distance == 1
    assert res1.matched_spell is not None
    assert res1.matched_spell["id"] == "ignis_maxima"

    res2 = matcher.match("fulmn ictus")
    assert res2.passed is True
    assert res2.distance == 1
    assert res2.matched_spell is not None
    assert res2.matched_spell["id"] == "fulmen_ictus"


def test_unrelated_words_rejected() -> None:
    matcher = _load_matcher()
    for bogus in ("banana pancake", "hello world", "quantum toaster", ""):
        res = matcher.match(bogus)
        assert res.passed is False
        assert res.matched_spell is None


def test_long_spell_allows_three_edits() -> None:
    spells = json.loads(SPELLS_PATH.read_text(encoding="utf-8"))
    matcher = SpellMatcher(spells)
    solaris = next(s for s in spells if s["id"] == "solaris_cataclysmus")
    res = matcher.match_against_spell("solars cataclsms", solaris)
    assert res.max_allowed_distance == 3
    assert res.passed is True
