"""Readers and writers for morphology data."""

from bhaashik.morph.io.feature_structures import MarkdownFeatureStructureReader
from bhaashik.morph.io.lexicon import CSVLexiconReader
from bhaashik.morph.io.loader import MarkdownDataLoader
from bhaashik.morph.io.monodix import (
    ApertiumMonodixWriter,
    CategoryTemplatePardefNaming,
    PardefStrategy,
    VibhaktiHandling,
)
from bhaashik.morph.io.paradigms import DotPFormatParadigmReader
from bhaashik.morph.io.unimorph import UniMorphExporter

__all__ = [
    "ApertiumMonodixWriter",
    "CategoryTemplatePardefNaming",
    "CSVLexiconReader",
    "DotPFormatParadigmReader",
    "MarkdownDataLoader",
    "MarkdownFeatureStructureReader",
    "PardefStrategy",
    "UniMorphExporter",
    "VibhaktiHandling",
]
