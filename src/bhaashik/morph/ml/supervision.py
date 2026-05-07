from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import json
from pathlib import Path

from bhaashik.morph.ml.dataset import LocalMorphDataset, LocalMorphDatasetExample
from bhaashik.morph.ml.languages import LanguageConfig
from bhaashik.morph.notation import convert_hindi_monodix_tags_to_features, load_notation_mapping


@dataclass(frozen=True, slots=True)
class LocalMorphGoldRecord:
    sentence_tokens: tuple[str, ...]
    start_index: int
    end_index: int
    features: dict[str, str]
    schema: str = "ud"
    source_name: str = ""
    weight: float = 1.0
    lemma: str = ""
    surface_form: str = ""

    @property
    def normalized_surface_form(self) -> str:
        return self.surface_form or " ".join(self.sentence_tokens[self.start_index : self.end_index])


@dataclass(frozen=True, slots=True)
class LocalMorphAlignmentRecord:
    example_id: str
    surface_form: str
    start_index: int
    end_index: int
    status: str
    gold_features: dict[str, str]
    matched_candidate_indices: tuple[int, ...]
    matched_candidate_paths: tuple[tuple[int, ...], ...] = ()
    source_name: str = ""
    schema: str = "ud"
    notes: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.status == "exact-match"


@dataclass(frozen=True, slots=True)
class LocalMorphAlignedExample:
    example: LocalMorphDatasetExample
    gold_record: LocalMorphGoldRecord
    alignment: LocalMorphAlignmentRecord


@dataclass(frozen=True, slots=True)
class LocalMorphAlignmentReport:
    total_examples: int
    gold_matched_examples: int
    exact_matches: int
    ambiguous_matches: int
    no_candidate_match: int
    combination_search_skipped: int
    mapping_unavailable: int
    missing_gold: int
    records: tuple[LocalMorphAlignmentRecord, ...]

    def to_text(self) -> str:
        lines = [
            f"total_examples: {self.total_examples}",
            f"gold_matched_examples: {self.gold_matched_examples}",
            f"exact_matches: {self.exact_matches}",
            f"ambiguous_matches: {self.ambiguous_matches}",
            f"no_candidate_match: {self.no_candidate_match}",
            f"combination_search_skipped: {self.combination_search_skipped}",
            f"mapping_unavailable: {self.mapping_unavailable}",
            f"missing_gold: {self.missing_gold}",
            "",
            "records:",
        ]
        for record in self.records:
            notes = f" notes={';'.join(record.notes)}" if record.notes else ""
            paths = (
                f"\tpaths={'|'.join(','.join(str(index) for index in path) for path in record.matched_candidate_paths)}"
                if record.matched_candidate_paths
                else ""
            )
            lines.append(
                f"{record.example_id}\t{record.surface_form}\t{record.status}"
                f"\tspan={record.start_index}:{record.end_index}"
                f"\tmatches={','.join(str(index) for index in record.matched_candidate_indices)}"
                f"{paths}"
                f"{notes}"
            )
        return "\n".join(lines)


@dataclass(frozen=True, slots=True)
class LocalMorphAlignmentResult:
    aligned_examples: tuple[LocalMorphAlignedExample, ...]
    report: LocalMorphAlignmentReport

    def write_aligned_jsonl(self, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            "\n".join(
                json.dumps(_aligned_example_to_json_dict(example), ensure_ascii=False)
                for example in self.aligned_examples
            )
            + ("\n" if self.aligned_examples else ""),
            encoding="utf-8",
        )


@dataclass(slots=True)
class LocalMorphGoldAligner:
    language: LanguageConfig
    max_multiword_combinations: int = 256
    _mapping: dict | None = None

    def __post_init__(self) -> None:
        if self.language.monodix_to_ud_mapping is not None:
            self._mapping = load_notation_mapping(self.language.monodix_to_ud_mapping)

    def align_dataset(
        self,
        dataset: LocalMorphDataset,
        gold_records: tuple[LocalMorphGoldRecord, ...] | list[LocalMorphGoldRecord],
    ) -> LocalMorphAlignmentResult:
        gold_index = {
            (record.sentence_tokens, record.start_index, record.end_index): record
            for record in gold_records
        }
        aligned_examples: list[LocalMorphAlignedExample] = []
        records: list[LocalMorphAlignmentRecord] = []

        exact_matches = 0
        ambiguous_matches = 0
        no_candidate_match = 0
        combination_search_skipped = 0
        mapping_unavailable = 0
        missing_gold = 0
        gold_matched_examples = 0

        for example in dataset.as_list():
            gold_record = gold_index.get(
                (example.sentence_tokens, example.start_index, example.end_index)
            )
            if gold_record is None:
                missing_gold += 1
                records.append(
                    LocalMorphAlignmentRecord(
                        example_id=example.example_id,
                        surface_form=example.surface_form,
                        start_index=example.start_index,
                        end_index=example.end_index,
                        status="missing-gold",
                        gold_features={},
                        matched_candidate_indices=(),
                        matched_candidate_paths=(),
                        notes=("no gold record matched this local group",),
                    )
                )
                continue

            gold_matched_examples += 1
            alignment = self.align_example(example, gold_record)
            records.append(alignment)

            if alignment.status == "exact-match":
                exact_matches += 1
                aligned_examples.append(
                    LocalMorphAlignedExample(
                        example=example,
                        gold_record=gold_record,
                        alignment=alignment,
                    )
                )
            elif alignment.status == "ambiguous-gold-match":
                ambiguous_matches += 1
            elif alignment.status == "no-candidate-match":
                no_candidate_match += 1
            elif alignment.status == "combination-search-skipped":
                combination_search_skipped += 1
            elif alignment.status == "mapping-unavailable":
                mapping_unavailable += 1

        report = LocalMorphAlignmentReport(
            total_examples=len(dataset),
            gold_matched_examples=gold_matched_examples,
            exact_matches=exact_matches,
            ambiguous_matches=ambiguous_matches,
            no_candidate_match=no_candidate_match,
            combination_search_skipped=combination_search_skipped,
            mapping_unavailable=mapping_unavailable,
            missing_gold=missing_gold,
            records=tuple(records),
        )
        return LocalMorphAlignmentResult(
            aligned_examples=tuple(aligned_examples),
            report=report,
        )

    def align_example(
        self,
        example: LocalMorphDatasetExample,
        gold_record: LocalMorphGoldRecord,
    ) -> LocalMorphAlignmentRecord:
        notes: list[str] = []
        if self._mapping is None:
            return LocalMorphAlignmentRecord(
                example_id=example.example_id,
                surface_form=example.surface_form,
                start_index=example.start_index,
                end_index=example.end_index,
                status="mapping-unavailable",
                gold_features=dict(gold_record.features),
                matched_candidate_indices=(),
                matched_candidate_paths=(),
                source_name=gold_record.source_name,
                schema=gold_record.schema,
                notes=("no monodix-to-UD mapping is configured for this language",),
            )

        if example.is_multi_word:
            return self._align_multi_word_example(example, gold_record)

        if len(example.token_groups) != 1:
            notes.append("expected a single token_group for single-word alignment")

        token_group = example.token_groups[0] if example.token_groups else None
        if token_group is None:
            return LocalMorphAlignmentRecord(
                example_id=example.example_id,
                surface_form=example.surface_form,
                start_index=example.start_index,
                end_index=example.end_index,
                status="no-candidate-match",
                gold_features=dict(gold_record.features),
                matched_candidate_indices=(),
                matched_candidate_paths=(),
                source_name=gold_record.source_name,
                schema=gold_record.schema,
                notes=tuple(notes + ["no token group was available"]),
            )

        compatible_indices: list[int] = []
        for index, candidate in enumerate(token_group.candidates):
            mapped = convert_hindi_monodix_tags_to_features(list(candidate.tags), self._mapping)
            if _features_match(gold_record.features, mapped.features):
                compatible_indices.append(index)

        if len(compatible_indices) == 1:
            status = "exact-match"
        elif len(compatible_indices) > 1:
            status = "ambiguous-gold-match"
            notes.append("multiple candidates match the gold feature bundle")
        else:
            status = "no-candidate-match"
            notes.append("no candidate feature bundle matched the gold features")

        return LocalMorphAlignmentRecord(
            example_id=example.example_id,
            surface_form=example.surface_form,
            start_index=example.start_index,
            end_index=example.end_index,
            status=status,
            gold_features=dict(gold_record.features),
            matched_candidate_indices=tuple(compatible_indices),
            matched_candidate_paths=tuple((index,) for index in compatible_indices),
            source_name=gold_record.source_name,
            schema=gold_record.schema,
            notes=tuple(notes),
        )

    def _align_multi_word_example(
        self,
        example: LocalMorphDatasetExample,
        gold_record: LocalMorphGoldRecord,
    ) -> LocalMorphAlignmentRecord:
        candidate_count_product = 1
        candidate_index_ranges: list[range] = []
        for token_group in example.token_groups:
            count = len(token_group.candidates)
            if count == 0:
                return LocalMorphAlignmentRecord(
                    example_id=example.example_id,
                    surface_form=example.surface_form,
                    start_index=example.start_index,
                    end_index=example.end_index,
                    status="no-candidate-match",
                    gold_features=dict(gold_record.features),
                    matched_candidate_indices=(),
                    matched_candidate_paths=(),
                    source_name=gold_record.source_name,
                    schema=gold_record.schema,
                    notes=("one or more token groups had no candidates",),
                )
            candidate_count_product *= count
            candidate_index_ranges.append(range(count))

        if candidate_count_product > self.max_multiword_combinations:
            return LocalMorphAlignmentRecord(
                example_id=example.example_id,
                surface_form=example.surface_form,
                start_index=example.start_index,
                end_index=example.end_index,
                status="combination-search-skipped",
                gold_features=dict(gold_record.features),
                matched_candidate_indices=(),
                matched_candidate_paths=(),
                source_name=gold_record.source_name,
                schema=gold_record.schema,
                notes=(
                    f"candidate combination count {candidate_count_product} exceeds limit {self.max_multiword_combinations}",
                ),
            )

        matching_paths: list[tuple[int, ...]] = []
        for candidate_path in product(*candidate_index_ranges):
            aggregated_features = _aggregate_candidate_path_features(
                example,
                tuple(candidate_path),
                self._mapping,
            )
            if _aggregated_features_match(gold_record.features, aggregated_features):
                matching_paths.append(tuple(candidate_path))

        notes: list[str] = []
        if len(matching_paths) == 1:
            status = "exact-match"
        elif len(matching_paths) > 1:
            status = "ambiguous-gold-match"
            notes.append("multiple candidate paths match the gold feature bundle")
        else:
            status = "no-candidate-match"
            notes.append("no candidate path matched the gold features")

        first_path = matching_paths[0] if matching_paths else ()
        return LocalMorphAlignmentRecord(
            example_id=example.example_id,
            surface_form=example.surface_form,
            start_index=example.start_index,
            end_index=example.end_index,
            status=status,
            gold_features=dict(gold_record.features),
            matched_candidate_indices=first_path,
            matched_candidate_paths=tuple(matching_paths),
            source_name=gold_record.source_name,
            schema=gold_record.schema,
            notes=tuple(notes),
        )


def _features_match(gold_features: dict[str, str], candidate_features: dict[str, str]) -> bool:
    for key, value in gold_features.items():
        if candidate_features.get(key) != value:
            return False
    return True


def _aggregate_candidate_path_features(
    example: LocalMorphDatasetExample,
    candidate_path: tuple[int, ...],
    mapping: dict,
) -> dict[str, set[str]]:
    aggregated: dict[str, set[str]] = {}
    for token_group, candidate_index in zip(example.token_groups, candidate_path):
        candidate = token_group.candidates[candidate_index]
        mapped = convert_hindi_monodix_tags_to_features(list(candidate.tags), mapping)
        for key, value in mapped.features.items():
            if value == "":
                continue
            aggregated.setdefault(key, set()).add(value)
    return aggregated


def _aggregated_features_match(
    gold_features: dict[str, str],
    aggregated_features: dict[str, set[str]],
) -> bool:
    for key, value in gold_features.items():
        if value not in aggregated_features.get(key, set()):
            return False
    return True


def _aligned_example_to_json_dict(example: LocalMorphAlignedExample) -> dict:
    return {
        "example_id": example.example.example_id,
        "sentence_tokens": list(example.example.sentence_tokens),
        "start_index": example.example.start_index,
        "end_index": example.example.end_index,
        "surface_form": example.example.surface_form,
        "is_multi_word": example.example.is_multi_word,
        "token_indices": list(example.example.token_indices),
        "token_candidate_counts": list(example.example.token_candidate_counts),
        "hint_sources": list(example.example.hint_sources),
        "hint_features": list(example.example.hint_features),
        "gold": {
            "schema": example.gold_record.schema,
            "source_name": example.gold_record.source_name,
            "features": dict(example.gold_record.features),
            "lemma": example.gold_record.lemma,
            "surface_form": example.gold_record.normalized_surface_form,
            "weight": example.gold_record.weight,
        },
        "alignment": {
            "status": example.alignment.status,
            "matched_candidate_indices": list(example.alignment.matched_candidate_indices),
            "matched_candidate_paths": [
                list(path) for path in example.alignment.matched_candidate_paths
            ],
            "notes": list(example.alignment.notes),
        },
        "token_groups": [
            {
                "target_index": group.target_index,
                "candidate_count": len(group.candidates),
                "candidates": [
                    {
                        "language": candidate.language,
                        "script": candidate.script,
                        "surface": candidate.surface,
                        "lemma": candidate.lemma,
                        "tags": list(candidate.tags),
                        "paradigm": candidate.paradigm,
                        "section": candidate.section,
                        "source": candidate.source,
                    }
                    for candidate in group.candidates
                ],
            }
            for group in example.example.token_groups
        ],
    }
