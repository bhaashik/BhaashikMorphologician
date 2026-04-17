from __future__ import annotations

from pathlib import Path

from bhaashik.morph.api import (
    DataLoader,
    EncodingConverter,
    MorphologicalAnalysisResult,
    MorphologicalAnalyzer,
    MorphologicalGenerator,
    MorphologyExporter,
)
from bhaashik.morph.model.features import FeatureStructure, ParadigmFeatureMap
from bhaashik.morph.model.lexicon import LexiconEntry
from bhaashik.morph.model.paradigm import Lemma, ParadigmCategory


# ---------------------------------------------------------------------------
# MorphologicalAnalysisResult
# ---------------------------------------------------------------------------

def _make_fs() -> FeatureStructure:
    return FeatureStructure(
        lemma=Lemma("घर"),
        category="n",
        gender="m",
        number="sg",
        person="",
        grammatical_case="",
        vibhakti="",
        tam="",
    )


def test_analysis_result_str() -> None:
    result = MorphologicalAnalysisResult(
        lemma=Lemma("घर"),
        feature_structure=_make_fs(),
        paradigm_category="Noun_m",
        confidence=0.95,
    )
    text = str(result)
    assert "घर" in text
    assert "Noun_m" in text
    assert "0.95" in text


def test_analysis_result_default_confidence() -> None:
    result = MorphologicalAnalysisResult(
        lemma=Lemma("घर"),
        feature_structure=_make_fs(),
        paradigm_category="Noun_m",
    )
    assert result.confidence == 1.0


# ---------------------------------------------------------------------------
# Protocol structural checks — verify concrete classes satisfy the protocols
# ---------------------------------------------------------------------------

class _ConcreteLoader:
    def load_paradigms(self, directory: Path, fs_map: ParadigmFeatureMap) -> list[ParadigmCategory]:
        return []

    def load_feature_structures(self, source: Path) -> ParadigmFeatureMap:
        return ParadigmFeatureMap()

    def load_lexicon(self, lexicon_file: Path) -> list[LexiconEntry]:
        return []

    @property
    def format_name(self) -> str:
        return "test"


class _ConcreteConverter:
    def convert(self, text: str, source_encoding: str, target_encoding: str) -> str:
        return text

    def supports_encoding(self, encoding: str) -> bool:
        return encoding in self.supported_encodings

    @property
    def supported_encodings(self) -> tuple[str, ...]:
        return ("WX", "UTF8")


class _ConcreteAnalyzer:
    def analyze(self, word_form: str) -> list[MorphologicalAnalysisResult]:
        return []


class _ConcreteGenerator:
    def generate(self, lemma: Lemma, features: FeatureStructure) -> list[str]:
        return []

    def generate_all_forms(
        self, lemma: Lemma, paradigm_category: str
    ) -> dict[FeatureStructure, list[str]]:
        return {}


class _ConcreteExporter:
    def export(
        self,
        output_file: Path,
        categories: list[ParadigmCategory],
        fs_map: ParadigmFeatureMap,
        lexicon: list[LexiconEntry],
    ) -> None:
        pass

    @property
    def format_name(self) -> str:
        return "test"

    @property
    def file_extension(self) -> str:
        return ".test"


def test_data_loader_protocol() -> None:
    assert isinstance(_ConcreteLoader(), DataLoader)


def test_encoding_converter_protocol() -> None:
    assert isinstance(_ConcreteConverter(), EncodingConverter)


def test_morphological_analyzer_protocol() -> None:
    assert isinstance(_ConcreteAnalyzer(), MorphologicalAnalyzer)


def test_morphological_generator_protocol() -> None:
    assert isinstance(_ConcreteGenerator(), MorphologicalGenerator)


def test_morphology_exporter_protocol() -> None:
    assert isinstance(_ConcreteExporter(), MorphologyExporter)
