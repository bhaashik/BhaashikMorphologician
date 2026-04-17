from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field

from bhaashik.morph.model.paradigm import Lemma


@dataclass(frozen=True, slots=True)
class FeatureStructure:
    lemma: Lemma
    category: str
    gender: str
    number: str
    person: str
    grammatical_case: str
    vibhakti: str
    tam: str
    additional_features: dict[str, str] = field(default_factory=dict)

    def __hash__(self) -> int:
        return hash(
            (
                self.lemma,
                self.category,
                self.gender,
                self.number,
                self.person,
                self.grammatical_case,
                self.vibhakti,
                self.tam,
                tuple(sorted(self.additional_features.items())),
            )
        )

    @property
    def all_features(self) -> dict[str, str]:
        features = {
            "lemma": self.lemma.lemma_string,
            "category": self.category,
            "gender": self.gender,
            "number": self.number,
            "person": self.person,
            "grammaticalCase": self.grammatical_case,
            "vibhakti": self.vibhakti,
            "tam": self.tam,
        }
        features.update(self.additional_features)
        return features

    def get_feature_value(self, feature_name: str) -> str | None:
        return self.all_features.get(feature_name)


@dataclass(frozen=True, slots=True)
class FeatureStructureEntry:
    feature_structure: FeatureStructure
    lemma: Lemma
    surface_form: str

    @property
    def lemma_form(self) -> str:
        return self.lemma.lemma_string


@dataclass(slots=True)
class ParadigmFeatureSet:
    entries: list[FeatureStructureEntry] = field(default_factory=list)
    _seen: set[FeatureStructureEntry] = field(default_factory=set, init=False, repr=False)

    def add_entry(self, entry: FeatureStructureEntry) -> None:
        if entry in self._seen:
            return
        self._seen.add(entry)
        self.entries.append(entry)

    @property
    def feature_structure_set_size(self) -> int:
        return len(self.entries)


@dataclass(slots=True)
class ParadigmFeatureMap:
    paradigm_category_fs_entries_map: OrderedDict[str, ParadigmFeatureSet] = field(
        default_factory=OrderedDict
    )

    def get_paradigm_category_fs_set(self, paradigm_category_name: str) -> ParadigmFeatureSet | None:
        return self.paradigm_category_fs_entries_map.get(paradigm_category_name)

    def add_paradigm_category(
        self, paradigm_category: str, paradigm_feature_set: ParadigmFeatureSet
    ) -> None:
        self.paradigm_category_fs_entries_map[paradigm_category] = paradigm_feature_set

    def get_word_form_count(self, paradigm_category: str) -> int:
        feature_set = self.get_paradigm_category_fs_set(paradigm_category)
        if feature_set is None:
            return 0
        return feature_set.feature_structure_set_size

    @property
    def paradigm_category_num_forms(self) -> OrderedDict[str, int]:
        counts: OrderedDict[str, int] = OrderedDict()
        for category_name, feature_set in self.paradigm_category_fs_entries_map.items():
            counts[category_name] = feature_set.feature_structure_set_size
        return counts

    @property
    def num_paradigm_categories(self) -> int:
        return len(self.paradigm_category_fs_entries_map)

    @property
    def paradigm_category_names(self) -> list[str]:
        return list(self.paradigm_category_fs_entries_map.keys())

    def get_par_cat_feature_structures(self, paradigm_category: str) -> ParadigmFeatureSet | None:
        return self.paradigm_category_fs_entries_map.get(paradigm_category)
