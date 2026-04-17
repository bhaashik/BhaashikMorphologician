"""Core morphology data models."""

from bhaashik.morph.model.analysis import MorphologicalAnalysis, MorphologicalUnit
from bhaashik.morph.model.dictionary import MonolingualDictionary
from bhaashik.morph.model.features import (
    FeatureStructure,
    FeatureStructureEntry,
    ParadigmFeatureMap,
    ParadigmFeatureSet,
)
from bhaashik.morph.model.lexicon import LexiconEntry, PardefInfo
from bhaashik.morph.model.paradigm import Lemma, ParadigmCategory, SpecificParadigm, WordForm

__all__ = [
    "FeatureStructure",
    "FeatureStructureEntry",
    "Lemma",
    "LexiconEntry",
    "MonolingualDictionary",
    "MorphologicalAnalysis",
    "MorphologicalUnit",
    "ParadigmCategory",
    "ParadigmFeatureMap",
    "ParadigmFeatureSet",
    "PardefInfo",
    "SpecificParadigm",
    "WordForm",
]
