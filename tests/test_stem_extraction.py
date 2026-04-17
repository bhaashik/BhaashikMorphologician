from bhaashik_morph.algorithms.stem_extraction import (
    LongestCommonPrefixStrategy,
    LongestCommonSubsequenceStrategy,
)


def test_lcp_with_suffix() -> None:
    strategy = LongestCommonPrefixStrategy()
    result = strategy.extract("घर", "घरों")

    assert result.stem == "घर"
    assert result.lemma_suffix == ""
    assert result.inflected_suffix == "ों"


def test_lcp_with_no_change() -> None:
    strategy = LongestCommonPrefixStrategy()
    result = strategy.extract("घर", "घर")

    assert result.stem == "घर"
    assert result.lemma_suffix == ""
    assert result.inflected_suffix == ""


def test_lcp_with_prefix_case() -> None:
    strategy = LongestCommonPrefixStrategy()
    result = strategy.extract("कर", "करना")

    assert result.stem == "कर"
    assert result.inflected_suffix == "ना"


def test_lcs_basic() -> None:
    strategy = LongestCommonSubsequenceStrategy()
    result = strategy.extract("घर", "घरों")

    assert result is not None
    assert result.lemma == "घर"
    assert result.inflected_form == "घरों"


def test_lcp_empty_strings() -> None:
    strategy = LongestCommonPrefixStrategy()
    result = strategy.extract("", "test")

    assert result.stem == ""


def test_lcp_null_input() -> None:
    strategy = LongestCommonPrefixStrategy()
    result = strategy.extract(None, "test")

    assert result is not None
    assert result.stem == ""


def test_strategy_names() -> None:
    lcp_strategy = LongestCommonPrefixStrategy()
    lcs_strategy = LongestCommonSubsequenceStrategy()

    assert "Prefix" in lcp_strategy.get_strategy_name()
    assert "Subsequence" in lcs_strategy.get_strategy_name()
