from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class StemAffixResult:
    lemma: str | None
    inflected_form: str | None
    stem: str
    lemma_prefix: str
    lemma_suffix: str
    inflected_prefix: str
    inflected_suffix: str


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

        prefix_len = self._find_longest_common_prefix(lemma, inflected_form)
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

    @staticmethod
    def _find_longest_common_prefix(first: str, second: str) -> int:
        min_len = min(len(first), len(second))
        index = 0
        while index < min_len and first[index] == second[index]:
            index += 1
        return index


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
