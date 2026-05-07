from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from bhaashik.morph.ml.serializer import CandidateSerializer
from bhaashik.morph.ml.training_instances import (
    MultiWordTrainingInstance,
    SingleTokenTrainingInstance,
    TrainingInstanceBuildResult,
    TrainingInstanceReader,
)


@dataclass(frozen=True, slots=True)
class RankingInputExample:
    example_id: str
    input_type: str
    sentence_text: str
    candidate_texts: tuple[str, ...]
    model_input_texts: tuple[str, ...]
    gold_index: int
    weight: float = 1.0
    gold_features: dict[str, str] | None = None

    @property
    def candidate_count(self) -> int:
        return len(self.candidate_texts)

    def to_json_dict(self) -> dict:
        return {
            "example_id": self.example_id,
            "input_type": self.input_type,
            "sentence_text": self.sentence_text,
            "candidate_texts": list(self.candidate_texts),
            "model_input_texts": list(self.model_input_texts),
            "gold_index": self.gold_index,
            "weight": self.weight,
            "gold_features": dict(self.gold_features or {}),
        }


class RankingInputDataset:
    def __init__(self, examples: list[RankingInputExample] | None = None) -> None:
        self._examples = list(examples or [])

    def __len__(self) -> int:
        return len(self._examples)

    def __getitem__(self, index: int) -> RankingInputExample:
        return self._examples[index]

    def append(self, example: RankingInputExample) -> None:
        self._examples.append(example)

    def as_list(self) -> list[RankingInputExample]:
        return list(self._examples)

    def write_jsonl(self, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            "\n".join(json.dumps(example.to_json_dict(), ensure_ascii=False) for example in self._examples)
            + ("\n" if self._examples else ""),
            encoding="utf-8",
        )


@dataclass(frozen=True, slots=True)
class RankingBatch:
    example_ids: tuple[str, ...]
    input_types: tuple[str, ...]
    sentence_texts: tuple[str, ...]
    candidate_texts: tuple[str, ...]
    model_input_texts: tuple[str, ...]
    candidate_counts: tuple[int, ...]
    gold_indices: tuple[int, ...]
    weights: tuple[float, ...]
    gold_features: tuple[dict[str, str], ...]

    @property
    def flat_candidate_count(self) -> int:
        return len(self.candidate_texts)

    def score_slices(self) -> tuple[tuple[int, int], ...]:
        offset = 0
        slices: list[tuple[int, int]] = []
        for count in self.candidate_counts:
            slices.append((offset, offset + count))
            offset += count
        return tuple(slices)


@dataclass(frozen=True, slots=True)
class RankingInputCollator:
    def collate(
        self,
        examples: list[RankingInputExample] | tuple[RankingInputExample, ...],
    ) -> RankingBatch:
        example_ids: list[str] = []
        input_types: list[str] = []
        sentence_texts: list[str] = []
        candidate_texts: list[str] = []
        model_input_texts: list[str] = []
        candidate_counts: list[int] = []
        gold_indices: list[int] = []
        weights: list[float] = []
        gold_features: list[dict[str, str]] = []

        for example in examples:
            example_ids.append(example.example_id)
            input_types.append(example.input_type)
            sentence_texts.append(example.sentence_text)
            candidate_texts.extend(example.candidate_texts)
            model_input_texts.extend(example.model_input_texts)
            candidate_counts.append(example.candidate_count)
            gold_indices.append(example.gold_index)
            weights.append(example.weight)
            gold_features.append(dict(example.gold_features or {}))

        return RankingBatch(
            example_ids=tuple(example_ids),
            input_types=tuple(input_types),
            sentence_texts=tuple(sentence_texts),
            candidate_texts=tuple(candidate_texts),
            model_input_texts=tuple(model_input_texts),
            candidate_counts=tuple(candidate_counts),
            gold_indices=tuple(gold_indices),
            weights=tuple(weights),
            gold_features=tuple(gold_features),
        )


@dataclass(frozen=True, slots=True)
class RankingInputBuilder:
    serializer: CandidateSerializer = CandidateSerializer()

    def build_from_training_instances(
        self,
        instances: TrainingInstanceBuildResult,
    ) -> RankingInputDataset:
        dataset = RankingInputDataset()
        for instance in instances.single_token_instances:
            dataset.append(self._build_single_token_example(instance))
        for instance in instances.multi_word_instances:
            dataset.append(self._build_multi_word_example(instance))
        return dataset

    def build_from_jsonl(self, input_path: Path) -> RankingInputDataset:
        return self.build_from_training_instances(TrainingInstanceReader().read(input_path))

    def _build_single_token_example(
        self,
        instance: SingleTokenTrainingInstance,
    ) -> RankingInputExample:
        group = instance.to_candidate_group()
        sentence_text = self.serializer.mark_target(group.sentence_tokens, group.target_index)
        candidate_texts = tuple(
            self.serializer.serialize_candidate(candidate)
            for candidate in instance.candidates
        )
        model_input_texts = tuple(
            f"{sentence_text} {self.serializer.separator_token} {candidate_text}"
            for candidate_text in candidate_texts
        )
        return RankingInputExample(
            example_id=instance.example_id,
            input_type="single-token",
            sentence_text=sentence_text,
            candidate_texts=candidate_texts,
            model_input_texts=model_input_texts,
            gold_index=instance.gold_index,
            weight=instance.weight,
            gold_features=dict(instance.gold_features),
        )

    def _build_multi_word_example(
        self,
        instance: MultiWordTrainingInstance,
    ) -> RankingInputExample:
        sentence_text = self.serializer.mark_target_span(
            instance.sentence_tokens,
            instance.start_index,
            instance.end_index,
        )
        candidate_texts = tuple(
            self.serializer.serialize_candidate_path(instance.token_groups, candidate_path)
            for candidate_path in instance.candidate_paths
        )
        model_input_texts = tuple(
            f"{sentence_text} {self.serializer.separator_token} {candidate_text}"
            for candidate_text in candidate_texts
        )
        return RankingInputExample(
            example_id=instance.example_id,
            input_type="multi-word",
            sentence_text=sentence_text,
            candidate_texts=candidate_texts,
            model_input_texts=model_input_texts,
            gold_index=instance.gold_path_index,
            weight=instance.weight,
            gold_features=dict(instance.gold_features),
        )
