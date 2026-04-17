"""Readers and writers for morphology data."""

from bhaashik_morph.io.feature_structures import MarkdownFeatureStructureReader
from bhaashik_morph.io.lexicon import CSVLexiconReader
from bhaashik_morph.io.monodix import (
    ApertiumMonodixWriter,
    CategoryTemplatePardefNaming,
    PardefStrategy,
    VibhaktiHandling,
)
from bhaashik_morph.io.paradigms import DotPFormatParadigmReader

__all__ = [
    "ApertiumMonodixWriter",
    "CategoryTemplatePardefNaming",
    "CSVLexiconReader",
    "DotPFormatParadigmReader",
    "MarkdownFeatureStructureReader",
    "PardefStrategy",
    "VibhaktiHandling",
]
