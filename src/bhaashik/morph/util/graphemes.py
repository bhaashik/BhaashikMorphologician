from __future__ import annotations

import unicodedata

# Unicode character categories that extend a base grapheme cluster:
# Mc = Mark, Spacing Combining (Devanagari vowel signs: ा ि ी ु ू etc.)
# Mn = Mark, Nonspacing (anusvara ं, chandrabindu ँ, visarga ः, etc.)
# Me = Mark, Enclosing
# Cf = Format (zero-width joiner U+200D, zero-width non-joiner U+200C, etc.)
_EXTEND_CATEGORIES = frozenset({"Mc", "Mn", "Me", "Cf"})

# Devanagari virama (halant) U+094D — when it follows a consonant, the NEXT
# consonant also belongs to the same grapheme cluster (conjunct formation).
_VIRAMA = "\u094d"
_ZWJ = "\u200d"


def split_into_graphemes(text: str) -> list[str]:
    """Split *text* into user-perceived grapheme clusters.

    Uses Unicode character category rules that correctly handle Devanagari
    combining vowel signs (matras), virama-based conjuncts, and ZWJ sequences.
    For full UAX #29 compliance install the ``regex`` package and use
    ``regex.findall(r'\\X', text)`` instead.
    """
    if not text:
        return []

    clusters: list[str] = []
    current = text[0]

    for char in text[1:]:
        cat = unicodedata.category(char)
        prev = current[-1]
        # Extend the current cluster when:
        # - char is a combining/extending mark, OR
        # - prev was a virama (the following consonant is part of the conjunct), OR
        # - char is ZWJ / prev was ZWJ (emoji ZWJ sequences and Indic conjunct control)
        if cat in _EXTEND_CATEGORIES or prev == _VIRAMA or char == _ZWJ or prev == _ZWJ:
            current += char
        else:
            clusters.append(current)
            current = char

    clusters.append(current)
    return clusters


def grapheme_length(text: str) -> int:
    """Return the number of grapheme clusters in *text*."""
    return len(split_into_graphemes(text))


def grapheme_substring(text: str, start: int, end: int | None = None) -> str:
    """Return the substring of *text* from grapheme position *start* to *end* (exclusive).

    Analogous to ``text[start:end]`` but counts grapheme clusters, not code points.
    If *end* is ``None`` the slice extends to the end of the string.
    """
    clusters = split_into_graphemes(text)
    if end is None:
        sliced = clusters[start:]
    else:
        sliced = clusters[start:end]
    return "".join(sliced)


def find_longest_common_prefix_graphemes(s1: str, s2: str) -> int:
    """Return the number of leading grapheme clusters common to *s1* and *s2*."""
    if not s1 or not s2:
        return 0
    g1 = split_into_graphemes(s1)
    g2 = split_into_graphemes(s2)
    count = 0
    for c1, c2 in zip(g1, g2):
        if c1 != c2:
            break
        count += 1
    return count


def extract_stem_by_grapheme_length(text: str, stem_length: int) -> str:
    """Return the first *stem_length* grapheme clusters of *text*."""
    return grapheme_substring(text, 0, stem_length)


def extract_suffix_by_grapheme_length(text: str, suffix_length: int) -> str:
    """Return the last *suffix_length* grapheme clusters of *text*."""
    total = grapheme_length(text)
    if suffix_length >= total:
        return text
    return grapheme_substring(text, total - suffix_length)
