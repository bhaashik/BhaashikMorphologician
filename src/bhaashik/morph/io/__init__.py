"""Readers and writers for morphology data."""

from bhaashik.morph.io.feature_structures import MarkdownFeatureStructureReader
from bhaashik.morph.io.lexicon import CSVLexiconReader
from bhaashik.morph.io.monodix import (
    ApertiumMonodixWriter,
    CategoryTemplatePardefNaming,
    PardefStrategy,
    VibhaktiHandling,
)
from bhaashik.morph.io.paradigms import DotPFormatParadigmReader

__all__ = [
    "ApertiumMonodixWriter",
    "CategoryTemplatePardefNaming",
    "CSVLexiconReader",
    "DotPFormatParadigmReader",
    "MarkdownFeatureStructureReader",
    "PardefStrategy",
    "VibhaktiHandling",
]
