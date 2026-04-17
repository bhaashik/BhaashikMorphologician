"""Core morphology data models."""

from bhaashik_morph.model.analysis import MorphologicalAnalysis, MorphologicalUnit
from bhaashik_morph.model.dictionary import MonolingualDictionary
from bhaashik_morph.model.features import (
    FeatureStructure,
    FeatureStructureEntry,
    ParadigmFeatureMap,
    ParadigmFeatureSet,
)
from bhaashik_morph.model.lexicon import LexiconEntry, PardefInfo
from bhaashik_morph.model.paradigm import Lemma, ParadigmCategory, SpecificParadigm, WordForm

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
