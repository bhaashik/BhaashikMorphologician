from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from bhaashik.morph.model.analysis import MorphologicalAnalysis


@dataclass(slots=True)
class MonolingualDictionary:
    language: str
    surface_to_analyses: dict[str, list[MorphologicalAnalysis]] = field(
        default_factory=lambda: defaultdict(list)
    )
    lemma_to_surfaces: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))

    def add_analysis(self, analysis: MorphologicalAnalysis) -> None:
        surface = analysis.unit.surface_form
        lemma = analysis.lemma.lemma_string
        self.surface_to_analyses[surface].append(analysis)
        self.lemma_to_surfaces[lemma].append(surface)

    def get_analyses(self, surface_form: str) -> list[MorphologicalAnalysis]:
        return list(self.surface_to_analyses.get(surface_form, []))

    def get_surface_forms(self, lemma: str) -> list[str]:
        return list(self.lemma_to_surfaces.get(lemma, []))

    def contains(self, surface_form: str) -> bool:
        return surface_form in self.surface_to_analyses

    def is_ambiguous(self, surface_form: str) -> bool:
        return len(self.surface_to_analyses.get(surface_form, [])) > 1

    @property
    def surface_form_count(self) -> int:
        return len(self.surface_to_analyses)

    @property
    def lemma_count(self) -> int:
        return len(self.lemma_to_surfaces)

    def get_all_surface_forms(self) -> set[str]:
        return set(self.surface_to_analyses.keys())

    def get_all_lemmas(self) -> set[str]:
        return set(self.lemma_to_surfaces.keys())
