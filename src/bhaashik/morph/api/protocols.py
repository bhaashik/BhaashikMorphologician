from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

from bhaashik.morph.model.features import FeatureStructure, ParadigmFeatureMap
from bhaashik.morph.model.lexicon import LexiconEntry
from bhaashik.morph.model.paradigm import Lemma, ParadigmCategory


@dataclass(frozen=True, slots=True)
class MorphologicalAnalysisResult:
    lemma: Lemma
    feature_structure: FeatureStructure
    paradigm_category: str
    confidence: float = field(default=1.0)

    def __str__(self) -> str:
        return (
            f"{self.lemma.lemma_string}"
            f"<{self.feature_structure.category}>"
            f" [{self.paradigm_category}]"
            f" ({self.confidence:.2f})"
        )


@runtime_checkable
class DataLoader(Protocol):
    """Loads morphological data (paradigms, feature structures, lexicon) from a source."""

    def load_paradigms(
        self, directory: Path, fs_map: ParadigmFeatureMap
    ) -> list[ParadigmCategory]: ...

    def load_feature_structures(self, source: Path) -> ParadigmFeatureMap: ...

    def load_lexicon(self, lexicon_file: Path) -> list[LexiconEntry]: ...

    @property
    def format_name(self) -> str: ...


@runtime_checkable
class EncodingConverter(Protocol):
    """Converts text between Indic script encodings (WX, Devanagari Unicode, etc.)."""

    def convert(self, text: str, source_encoding: str, target_encoding: str) -> str: ...

    def supports_encoding(self, encoding: str) -> bool: ...

    @property
    def supported_encodings(self) -> tuple[str, ...]: ...


@runtime_checkable
class MorphologicalAnalyzer(Protocol):
    """Maps surface forms to lemma + feature structure analyses."""

    def analyze(self, word_form: str) -> list[MorphologicalAnalysisResult]: ...


@runtime_checkable
class MorphologicalGenerator(Protocol):
    """Generates surface forms from lemma + feature specifications."""

    def generate(self, lemma: Lemma, features: FeatureStructure) -> list[str]: ...

    def generate_all_forms(
        self, lemma: Lemma, paradigm_category: str
    ) -> dict[FeatureStructure, list[str]]: ...


@runtime_checkable
class Disambiguator(Protocol):
    """Selects the most likely analysis for each token in a sequence.

    Takes a list of per-token candidate analyses and the surrounding surface
    forms as context, and returns one chosen analysis per token.  Designed
    as a plug-in point for rule-based, HMM, or neural disambiguation models.
    """

    def disambiguate(
        self,
        candidates: list[list[MorphologicalAnalysisResult]],
        context: list[str],
    ) -> list[MorphologicalAnalysisResult]: ...


@runtime_checkable
class MorphologyExporter(Protocol):
    """Serialises morphological data to a target format (e.g. Apertium .dix)."""

    def export(
        self,
        output_file: Path,
        categories: list[ParadigmCategory],
        fs_map: ParadigmFeatureMap,
        lexicon: list[LexiconEntry],
    ) -> None: ...

    @property
    def format_name(self) -> str: ...

    @property
    def file_extension(self) -> str: ...
