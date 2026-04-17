from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Lemma:
    lemma_string: str

    def __str__(self) -> str:
        return self.lemma_string


@dataclass(frozen=True, slots=True)
class WordForm:
    variants: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.variants:
            raise ValueError("WordForm must have at least one variant")
        if any(not variant for variant in self.variants):
            raise ValueError("WordForm variants cannot be empty")

    @property
    def form(self) -> str:
        return self.variants[0]

    @property
    def has_variants(self) -> bool:
        return len(self.variants) > 1

    @property
    def variant_count(self) -> int:
        return len(self.variants)

    @classmethod
    def from_text(cls, form_string: str) -> "WordForm":
        if not form_string:
            raise ValueError("Form string cannot be empty")

        if "/" not in form_string:
            return cls((form_string,))

        parts = tuple(part.strip() for part in form_string.split("/") if part.strip())
        return cls(parts)

    def __str__(self) -> str:
        return self.form


@dataclass(slots=True)
class SpecificParadigm:
    lemma: Lemma
    word_forms: list[WordForm] = field(default_factory=list)

    def add_word_form(self, word_form: WordForm) -> None:
        self.word_forms.append(word_form)

    @property
    def lemma_surface_forms(self) -> list[str]:
        return [word_form.form for word_form in self.word_forms]


@dataclass(slots=True)
class ParadigmCategory:
    category_name: str
    paradigms: list[SpecificParadigm] = field(default_factory=list)

    def add_specific_paradigm(self, paradigm: SpecificParadigm) -> None:
        self.paradigms.append(paradigm)
