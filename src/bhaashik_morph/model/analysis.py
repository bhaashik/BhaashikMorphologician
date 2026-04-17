from __future__ import annotations

from dataclasses import dataclass, field

from bhaashik_morph.model.features import FeatureStructure
from bhaashik_morph.model.paradigm import Lemma


@dataclass(frozen=True, slots=True)
class MorphologicalUnit:
    words: tuple[str, ...]
    surface_form: str

    def __init__(self, surface_form: str | None = None, words: list[str] | tuple[str, ...] | None = None):
        if words is not None:
            normalized_words = tuple(words)
            normalized_surface = " ".join(normalized_words)
        else:
            normalized_surface = surface_form or ""
            normalized_words = tuple(part for part in normalized_surface.strip().split() if part)

        object.__setattr__(self, "words", normalized_words)
        object.__setattr__(self, "surface_form", normalized_surface)

    @property
    def is_multi_word(self) -> bool:
        return len(self.words) > 1

    @property
    def word_count(self) -> int:
        return len(self.words)

    def get_word(self, index: int) -> str:
        return self.words[index]

    def get_words(self) -> list[str]:
        return list(self.words)

    def __str__(self) -> str:
        if self.is_multi_word:
            return f"{self.surface_form} [multi-word]"
        return self.surface_form


@dataclass(slots=True)
class MorphologicalAnalysis:
    unit: MorphologicalUnit
    lemma: Lemma
    feature_structure: FeatureStructure
    paradigm_category: str
    probability: float = 1.0
    frequency: int = 0
    additional_attributes: dict[str, str] = field(default_factory=dict)

    def add_attribute(self, key: str, value: str) -> None:
        self.additional_attributes[key] = value

    def get_attribute(self, key: str) -> str | None:
        return self.additional_attributes.get(key)
