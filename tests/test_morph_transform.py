from __future__ import annotations

from bhaashik.morph.algorithms.stem_extraction import (
    GraphemeAwareLCPStrategy,
    MorphTransform,
)


# ---------------------------------------------------------------------------
# MorphTransform.from_pair
# ---------------------------------------------------------------------------

def test_from_pair_with_suffix() -> None:
    mt = MorphTransform.from_pair("घर", "घरों")
    assert mt.common_stem == "घर"
    assert mt.lemma_suffix == ""
    assert mt.surface_suffix == "ों"


def test_from_pair_identical() -> None:
    mt = MorphTransform.from_pair("घर", "घर")
    assert mt.common_stem == "घर"
    assert mt.lemma_suffix == ""
    assert mt.surface_suffix == ""


def test_from_pair_no_common() -> None:
    mt = MorphTransform.from_pair("क", "ख")
    assert mt.common_stem == ""
    assert mt.lemma_suffix == "क"
    assert mt.surface_suffix == "ख"


def test_from_pair_stem_change() -> None:
    # WX: ladZikA → ladZikAeM (suffix added)
    mt = MorphTransform.from_pair("ladZikA", "ladZikAeM")
    assert mt.common_stem == "ladZikA"
    assert mt.lemma_suffix == ""
    assert mt.surface_suffix == "eM"


# ---------------------------------------------------------------------------
# MorphTransform.to_dix_entry
# ---------------------------------------------------------------------------

def test_to_dix_entry_with_suffix() -> None:
    mt = MorphTransform.from_pair("घर", "घरों")
    entry = mt.to_dix_entry()
    assert entry == "<p><l></l><r>ों</r></p>"


def test_to_dix_entry_identical_uses_i_tag() -> None:
    mt = MorphTransform.from_pair("घर", "घर")
    entry = mt.to_dix_entry()
    assert entry == "<i>घर</i>"


def test_to_dix_entry_lemma_suffix_change() -> None:
    # Paradigm where both sides change: "करना" lemma → "करते" surface
    mt = MorphTransform.from_pair("करना", "करते")
    assert mt.common_stem == "कर"
    entry = mt.to_dix_entry()
    assert "<l>ना</l>" in entry
    assert "<r>ते</r>" in entry


# ---------------------------------------------------------------------------
# GraphemeAwareLCPStrategy
# ---------------------------------------------------------------------------

def test_glcp_same_as_lcp_for_ascii() -> None:
    strategy = GraphemeAwareLCPStrategy()
    result = strategy.extract("ghar", "gharon")
    assert result.stem == "ghar"
    assert result.inflected_suffix == "on"


def test_glcp_devanagari_no_split_inside_matra() -> None:
    # "कहनी" clusters: ["क","ह","नी"]  vs  "कहना" clusters: ["क","ह","ना"]
    # Grapheme-LCP = 2 ("क","ह") — the matra bonds न+vowel into one atomic unit,
    # so the strategy cannot split inside "नी"/"ना".  Stem = "कह".
    strategy = GraphemeAwareLCPStrategy()
    result = strategy.extract("कहनी", "कहना")
    assert result.stem == "कह"
    assert result.lemma_suffix == "नी"
    assert result.inflected_suffix == "ना"


def test_glcp_strategy_name() -> None:
    assert "Grapheme" in GraphemeAwareLCPStrategy().get_strategy_name()
