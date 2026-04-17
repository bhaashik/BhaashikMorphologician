from __future__ import annotations

from dataclasses import dataclass, field

from bhaashik.morph.model.paradigm import ParadigmCategory


@dataclass(slots=True)
class LexiconEntry:
    lemma: str
    specific_paradigm: str
    paradigm_category: str
    stem: str | None = None
    lemma_suffix: str | None = None

    def set_stem_and_compute_suffix(self, stem: str | None) -> None:
        self.stem = stem
        if stem is None:
            self.lemma_suffix = None
            return

        if self.lemma.startswith(stem):
            self.lemma_suffix = self.lemma[len(stem) :]
        else:
            self.lemma_suffix = self.lemma

    @property
    def pardef_name(self) -> str | None:
        if self.stem is None or self.lemma_suffix is None or self.paradigm_category is None:
            return None
        return f"{self.stem}/{self.lemma_suffix}__{self.paradigm_category}"


@dataclass(slots=True)
class PardefInfo:
    stem: str = ""
    lemma_suffix: str = ""
    category_name: str = ""
    paradigm: ParadigmCategory | None = None
    entries: list[LexiconEntry] = field(default_factory=list)

    @property
    def pardef_name(self) -> str:
        return f"{self.stem}/{self.lemma_suffix}__{self.category_name}"

    def add_entry(self, entry: LexiconEntry) -> None:
        self.entries.append(entry)

    @property
    def entry_count(self) -> int:
        return len(self.entries)
