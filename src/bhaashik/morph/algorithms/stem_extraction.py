from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from bhaashik.morph.util.graphemes import find_longest_common_prefix_graphemes, split_into_graphemes


@dataclass(frozen=True, slots=True)
class StemAffixResult:
    lemma: str | None
    inflected_form: str | None
    stem: str
    lemma_prefix: str
    lemma_suffix: str
    inflected_prefix: str
    inflected_suffix: str


@dataclass(frozen=True, slots=True)
class MorphTransform:
    """Compact representation of the lemma→surface transformation.

    Stores the shared stem plus the diverging suffixes on each side, and
    can render them directly as an Apertium pardef ``<p>`` element.
    """

    lemma: str
    surface_form: str
    common_stem: str
    lemma_suffix: str
    surface_suffix: str

    def to_dix_entry(self) -> str:
        """Render as an Apertium `<p><l>…</l><r>…</r></p>` fragment.

        The ``<l>`` (analysis/lemma) side carries the lemma suffix after the
        stem; the ``<r>`` (generation/surface) side carries the surface suffix.
        If both sides are empty the form is identical to the stem and an
        ``<i>`` element is emitted instead.
        """
        if not self.lemma_suffix and not self.surface_suffix:
            return f"<i>{self.common_stem}</i>"
        return f"<p><l>{self.lemma_suffix}</l><r>{self.surface_suffix}</r></p>"

    @classmethod
    def from_pair(cls, lemma: str, surface_form: str) -> MorphTransform:
        """Derive a :class:`MorphTransform` from a lemma / surface-form pair."""
        if not lemma or not surface_form:
            return cls(lemma, surface_form, "", lemma or "", surface_form or "")
        prefix_len = _lcp_length(lemma, surface_form)
        stem = lemma[:prefix_len]
        return cls(
            lemma=lemma,
            surface_form=surface_form,
            common_stem=stem,
            lemma_suffix=lemma[prefix_len:],
            surface_suffix=surface_form[prefix_len:],
        )


class StemExtractionStrategy(Protocol):
    def extract(self, lemma: str | None, inflected_form: str | None) -> StemAffixResult:
        ...

    def get_strategy_name(self) -> str:
        ...


class LongestCommonPrefixStrategy:
    def extract(self, lemma: str | None, inflected_form: str | None) -> StemAffixResult:
        if lemma is None or inflected_form is None:
            return StemAffixResult(lemma, inflected_form, "", "", "", "", "")

        if not lemma or not inflected_form:
            return StemAffixResult(lemma, inflected_form, "", "", lemma, "", inflected_form)

        prefix_len = _lcp_length(lemma, inflected_form)
        stem = lemma[:prefix_len]
        lemma_suffix = lemma[prefix_len:]
        inflected_suffix = inflected_form[prefix_len:]

        return StemAffixResult(
            lemma=lemma,
            inflected_form=inflected_form,
            stem=stem,
            lemma_prefix="",
            lemma_suffix=lemma_suffix,
            inflected_prefix="",
            inflected_suffix=inflected_suffix,
        )

    def get_strategy_name(self) -> str:
        return "Longest Common Prefix (LCP)"


class LongestCommonSubsequenceStrategy:
    def extract(self, lemma: str | None, inflected_form: str | None) -> StemAffixResult:
        if lemma is None or inflected_form is None:
            return StemAffixResult(lemma, inflected_form, "", "", "", "", "")

        if not lemma or not inflected_form:
            return StemAffixResult(lemma, inflected_form, "", "", lemma, "", inflected_form)

        lcs = self._find_lcs(lemma, inflected_form)
        lemma_start = lemma.find(lcs) if lcs else -1
        inflected_start = inflected_form.find(lcs) if lcs else -1

        lemma_prefix = lemma[:lemma_start] if lemma_start >= 0 else ""
        lemma_suffix = lemma[lemma_start + len(lcs) :] if lemma_start >= 0 else ""
        inflected_prefix = inflected_form[:inflected_start] if inflected_start >= 0 else ""
        inflected_suffix = (
            inflected_form[inflected_start + len(lcs) :] if inflected_start >= 0 else ""
        )

        return StemAffixResult(
            lemma=lemma,
            inflected_form=inflected_form,
            stem=lcs,
            lemma_prefix=lemma_prefix,
            lemma_suffix=lemma_suffix,
            inflected_prefix=inflected_prefix,
            inflected_suffix=inflected_suffix,
        )

    def get_strategy_name(self) -> str:
        return "Longest Common Subsequence (LCS)"

    @staticmethod
    def _find_lcs(first: str, second: str) -> str:
        rows = len(first)
        cols = len(second)
        dp = [[0] * (cols + 1) for _ in range(rows + 1)]

        for row in range(1, rows + 1):
            for col in range(1, cols + 1):
                if first[row - 1] == second[col - 1]:
                    dp[row][col] = dp[row - 1][col - 1] + 1
                else:
                    dp[row][col] = max(dp[row - 1][col], dp[row][col - 1])

        lcs_chars: list[str] = []
        row = rows
        col = cols
        while row > 0 and col > 0:
            if first[row - 1] == second[col - 1]:
                lcs_chars.insert(0, first[row - 1])
                row -= 1
                col -= 1
            elif dp[row - 1][col] > dp[row][col - 1]:
                row -= 1
            else:
                col -= 1

        return "".join(lcs_chars)


class GraphemeAwareLCPStrategy:
    """Like :class:`LongestCommonPrefixStrategy` but splits at grapheme-cluster
    boundaries rather than Unicode code-point boundaries.

    This prevents the stem/suffix split from landing in the middle of a
    Devanagari conjunct or vowel+virama sequence.
    """

    def extract(self, lemma: str | None, inflected_form: str | None) -> StemAffixResult:
        if lemma is None or inflected_form is None:
            return StemAffixResult(lemma, inflected_form, "", "", "", "", "")

        if not lemma or not inflected_form:
            return StemAffixResult(lemma, inflected_form, "", "", lemma, "", inflected_form)

        g_lemma = split_into_graphemes(lemma)
        g_inflected = split_into_graphemes(inflected_form)

        common = find_longest_common_prefix_graphemes(lemma, inflected_form)
        stem = "".join(g_lemma[:common])
        lemma_suffix = "".join(g_lemma[common:])
        inflected_suffix = "".join(g_inflected[common:])

        return StemAffixResult(
            lemma=lemma,
            inflected_form=inflected_form,
            stem=stem,
            lemma_prefix="",
            lemma_suffix=lemma_suffix,
            inflected_prefix="",
            inflected_suffix=inflected_suffix,
        )

    def get_strategy_name(self) -> str:
        return "Grapheme-Aware Longest Common Prefix (GLCP)"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _lcp_length(first: str, second: str) -> int:
    min_len = min(len(first), len(second))
    index = 0
    while index < min_len and first[index] == second[index]:
        index += 1
    return index
