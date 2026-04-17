from __future__ import annotations

from bhaashik.morph.util.graphemes import (
    extract_stem_by_grapheme_length,
    extract_suffix_by_grapheme_length,
    find_longest_common_prefix_graphemes,
    grapheme_length,
    grapheme_substring,
    split_into_graphemes,
)


# ---------------------------------------------------------------------------
# split_into_graphemes
# ---------------------------------------------------------------------------

def test_split_ascii() -> None:
    assert split_into_graphemes("abc") == ["a", "b", "c"]


def test_split_empty() -> None:
    assert split_into_graphemes("") == []


def test_split_devanagari_consonants_only() -> None:
    # घर = घ + र — two base consonants, no combining marks → two clusters
    assert split_into_graphemes("घर") == ["घ", "र"]


def test_split_devanagari_with_matra() -> None:
    # की = क + ī-matra (U+0940, Mc) — matra attaches to consonant → ONE cluster
    assert split_into_graphemes("की") == ["की"]


def test_split_devanagari_inflected() -> None:
    # घरों = घ, र + ो (U+094B Mc) + ं (U+0902 Mn) → two clusters: "घ" and "रों"
    assert split_into_graphemes("घरों") == ["घ", "रों"]


def test_split_devanagari_conjunct_via_virama() -> None:
    # कर्म = क, र + virama (U+094D Mn) + म → virama extends र into conjunct
    # producing two clusters: "क" and "र्म"
    assert split_into_graphemes("कर्म") == ["क", "र्म"]


def test_split_devanagari_three_clusters() -> None:
    # कहना = क (base) + ह (base) + ना (न + ā-matra) → three clusters
    assert split_into_graphemes("कहना") == ["क", "ह", "ना"]


def test_split_preserves_round_trip() -> None:
    for text in ("आदमी", "घरों", "कहना", "लड़की"):
        assert "".join(split_into_graphemes(text)) == text


# ---------------------------------------------------------------------------
# grapheme_length
# ---------------------------------------------------------------------------

def test_grapheme_length_ascii() -> None:
    assert grapheme_length("abc") == 3


def test_grapheme_length_devanagari_no_matra() -> None:
    assert grapheme_length("घर") == 2


def test_grapheme_length_matra_merges_with_base() -> None:
    # "की" has 2 code points but the matra bonds to the consonant → 1 cluster
    assert grapheme_length("की") == 1


def test_grapheme_length_three_clusters() -> None:
    # कहना: क, ह, ना → 3 clusters
    assert grapheme_length("कहना") == 3


def test_grapheme_length_empty() -> None:
    assert grapheme_length("") == 0


# ---------------------------------------------------------------------------
# grapheme_substring
# ---------------------------------------------------------------------------

def test_grapheme_substring_full() -> None:
    assert grapheme_substring("कहना", 0) == "कहना"


def test_grapheme_substring_tail() -> None:
    # clusters: ["क", "ह", "ना"] — from index 1: "हना"
    assert grapheme_substring("कहना", 1) == "हना"


def test_grapheme_substring_slice() -> None:
    # clusters: ["क", "ह", "ना"] — [0:2] = "कह"
    assert grapheme_substring("कहना", 0, 2) == "कह"


def test_grapheme_substring_last_cluster() -> None:
    # clusters: ["क", "ह", "ना"] — from index 2: "ना"
    assert grapheme_substring("कहना", 2) == "ना"


def test_grapheme_substring_beyond_end() -> None:
    assert grapheme_substring("घर", 5) == ""


# ---------------------------------------------------------------------------
# find_longest_common_prefix_graphemes
# ---------------------------------------------------------------------------

def test_lcp_graphemes_consonants_share_prefix() -> None:
    # ["घ", "र"] vs ["घ", "रों"] — "घ"=="घ" (match), "र"!="रों" (stop) → 1
    assert find_longest_common_prefix_graphemes("घर", "घरों") == 1


def test_lcp_graphemes_no_common() -> None:
    assert find_longest_common_prefix_graphemes("क", "ख") == 0


def test_lcp_graphemes_identical() -> None:
    assert find_longest_common_prefix_graphemes("घर", "घर") == 2


def test_lcp_graphemes_empty() -> None:
    assert find_longest_common_prefix_graphemes("", "घर") == 0
    assert find_longest_common_prefix_graphemes("घर", "") == 0


def test_lcp_graphemes_matra_boundary() -> None:
    # "कहनी": ["क", "ह", "नी"] vs "कहना": ["क", "ह", "ना"]
    # LCP = 2 — the matra keeps न+vowel as an atomic unit, so "नी"!="ना"
    assert find_longest_common_prefix_graphemes("कहनी", "कहना") == 2


# ---------------------------------------------------------------------------
# extract_stem_by_grapheme_length / extract_suffix_by_grapheme_length
# ---------------------------------------------------------------------------

def test_extract_stem_two_clusters() -> None:
    # "कहनी" has 3 clusters; first 2 = "कह"
    assert extract_stem_by_grapheme_length("कहनी", 2) == "कह"


def test_extract_suffix_one_cluster() -> None:
    # "कहनी": last 1 grapheme cluster = "नी" (न bonded to ī-matra)
    assert extract_suffix_by_grapheme_length("कहनी", 1) == "नी"


def test_extract_suffix_longer_than_string() -> None:
    assert extract_suffix_by_grapheme_length("क", 5) == "क"


def test_extract_stem_zero() -> None:
    assert extract_stem_by_grapheme_length("घर", 0) == ""
