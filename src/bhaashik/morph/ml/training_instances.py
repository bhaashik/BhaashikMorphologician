from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import json
from pathlib import Path

from bhaashik.morph.ml.candidates import CandidateGroup, MorphCandidate


@dataclass(frozen=True, slots=True)
class AlignedLocalMorphExample:
    example_id: str
    sentence_tokens: tuple[str, ...]
    start_index: int
    end_index: int
    token_groups: tuple[CandidateGroup, ...]
    gold_features: dict[str, str]
    matched_candidate_indices: tuple[int, ...]
    matched_candidate_paths: tuple[tuple[int, ...], ...]
    weight: float = 1.0
    hint_sources: tuple[str, ...] = ()
    hint_features: tuple[str, ...] = ()

    @property
    def is_multi_word(self) -> bool:
        return self.end_index - self.start_index > 1

    @property
    def surface_form(self) -> str:
        return " ".join(self.sentence_tokens[self.start_index : self.end_index])


class AlignedLocalMorphReader:
    def read(self, input_path: Path) -> list[AlignedLocalMorphExample]:
        examples: list[AlignedLocalMorphExample] = []
        for line_number, raw_line in enumerate(input_path.read_text(encoding="utf-8").splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            payload = json.loads(line)
            try:
                example_id = str(payload["example_id"])
                sentence_tokens = tuple(str(token) for token in payload["sentence_tokens"])
                start_index = int(payload["start_index"])
                end_index = int(payload["end_index"])
                token_groups = tuple(
                    _parse_candidate_group(item, sentence_tokens=sentence_tokens)
                    for item in payload["token_groups"]
                )
                gold = payload["gold"]
                alignment = payload["alignment"]
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Line {line_number}: invalid aligned example payload") from exc
            examples.append(
                AlignedLocalMorphExample(
                    example_id=example_id,
                    sentence_tokens=sentence_tokens,
                    start_index=start_index,
                    end_index=end_index,
                    token_groups=token_groups,
                    gold_features={str(key): str(value) for key, value in gold.get("features", {}).items()},
                    matched_candidate_indices=tuple(int(index) for index in alignment.get("matched_candidate_indices", [])),
                    matched_candidate_paths=tuple(
                        tuple(int(index) for index in path)
                        for path in alignment.get("matched_candidate_paths", [])
                    ),
                    weight=float(gold.get("weight", 1.0)),
                    hint_sources=tuple(str(item) for item in payload.get("hint_sources", [])),
                    hint_features=tuple(str(item) for item in payload.get("hint_features", [])),
                )
            )
        return examples


@dataclass(frozen=True, slots=True)
class SingleTokenTrainingInstance:
    example_id: str
    sentence_tokens: tuple[str, ...]
    target_index: int
    candidates: tuple[MorphCandidate, ...]
    gold_index: int
    gold_features: dict[str, str]
    weight: float = 1.0

    def to_candidate_group(self) -> CandidateGroup:
        return CandidateGroup(
            sentence_tokens=self.sentence_tokens,
            target_index=self.target_index,
            candidates=self.candidates,
            gold_index=self.gold_index,
            example_id=self.example_id,
            weight=self.weight,
        )

    def to_json_dict(self) -> dict:
        return {
            "type": "single-token",
            "example_id": self.example_id,
            "sentence_tokens": list(self.sentence_tokens),
            "target_index": self.target_index,
            "gold_index": self.gold_index,
            "gold_features": dict(self.gold_features),
            "weight": self.weight,
            "candidates": [_candidate_to_dict(candidate) for candidate in self.candidates],
        }


@dataclass(frozen=True, slots=True)
class MultiWordTrainingInstance:
    example_id: str
    sentence_tokens: tuple[str, ...]
    start_index: int
    end_index: int
    token_groups: tuple[CandidateGroup, ...]
    candidate_paths: tuple[tuple[int, ...], ...]
    gold_path_index: int
    gold_candidate_path: tuple[int, ...]
    gold_features: dict[str, str]
    weight: float = 1.0

    @property
    def surface_form(self) -> str:
        return " ".join(self.sentence_tokens[self.start_index : self.end_index])

    def to_json_dict(self) -> dict:
        return {
            "type": "multi-word",
            "example_id": self.example_id,
            "sentence_tokens": list(self.sentence_tokens),
            "start_index": self.start_index,
            "end_index": self.end_index,
            "surface_form": self.surface_form,
            "gold_path_index": self.gold_path_index,
            "gold_candidate_path": list(self.gold_candidate_path),
            "gold_features": dict(self.gold_features),
            "weight": self.weight,
            "candidate_paths": [list(path) for path in self.candidate_paths],
            "token_groups": [
                {
                    "target_index": group.target_index,
                    "candidates": [_candidate_to_dict(candidate) for candidate in group.candidates],
                }
                for group in self.token_groups
            ],
        }


@dataclass(frozen=True, slots=True)
class TrainingInstanceBuildResult:
    single_token_instances: tuple[SingleTokenTrainingInstance, ...]
    multi_word_instances: tuple[MultiWordTrainingInstance, ...]

    @property
    def total_instances(self) -> int:
        return len(self.single_token_instances) + len(self.multi_word_instances)

    def write_jsonl(self, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rows = [
            json.dumps(instance.to_json_dict(), ensure_ascii=False)
            for instance in self.single_token_instances
        ]
        rows.extend(
            json.dumps(instance.to_json_dict(), ensure_ascii=False)
            for instance in self.multi_word_instances
        )
        output_path.write_text("\n".join(rows) + ("\n" if rows else ""), encoding="utf-8")


class TrainingInstanceReader:
    def read(self, input_path: Path) -> TrainingInstanceBuildResult:
        single_token_instances: list[SingleTokenTrainingInstance] = []
        multi_word_instances: list[MultiWordTrainingInstance] = []
        for line_number, raw_line in enumerate(input_path.read_text(encoding="utf-8").splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            payload = json.loads(line)
            instance_type = str(payload.get("type", "")).strip()
            if instance_type == "single-token":
                single_token_instances.append(_parse_single_token_instance(payload, line_number=line_number))
            elif instance_type == "multi-word":
                multi_word_instances.append(_parse_multi_word_instance(payload, line_number=line_number))
            else:
                raise ValueError(f"Line {line_number}: unknown training instance type: {instance_type!r}")
        return TrainingInstanceBuildResult(
            single_token_instances=tuple(single_token_instances),
            multi_word_instances=tuple(multi_word_instances),
        )


@dataclass(frozen=True, slots=True)
class TrainingInstanceBuilder:
    max_multiword_combinations: int = 256

    def build_from_examples(
        self,
        examples: list[AlignedLocalMorphExample] | tuple[AlignedLocalMorphExample, ...],
    ) -> TrainingInstanceBuildResult:
        single_token_instances: list[SingleTokenTrainingInstance] = []
        multi_word_instances: list[MultiWordTrainingInstance] = []

        for example in examples:
            if example.is_multi_word:
                multi_word_instances.append(self._build_multi_word_instance(example))
            else:
                single_token_instances.append(self._build_single_token_instance(example))

        return TrainingInstanceBuildResult(
            single_token_instances=tuple(single_token_instances),
            multi_word_instances=tuple(multi_word_instances),
        )

    def build_from_jsonl(self, input_path: Path) -> TrainingInstanceBuildResult:
        return self.build_from_examples(AlignedLocalMorphReader().read(input_path))

    def _build_single_token_instance(self, example: AlignedLocalMorphExample) -> SingleTokenTrainingInstance:
        if len(example.token_groups) != 1:
            raise ValueError(f"{example.example_id}: single-token example must contain exactly one token group")
        token_group = example.token_groups[0]
        if len(example.matched_candidate_indices) != 1:
            raise ValueError(f"{example.example_id}: exact single-token alignment must contain one matched candidate index")
        gold_index = example.matched_candidate_indices[0]
        if gold_index < 0 or gold_index >= len(token_group.candidates):
            raise ValueError(f"{example.example_id}: gold candidate index is out of range")
        return SingleTokenTrainingInstance(
            example_id=example.example_id,
            sentence_tokens=example.sentence_tokens,
            target_index=token_group.target_index,
            candidates=token_group.candidates,
            gold_index=gold_index,
            gold_features=dict(example.gold_features),
            weight=example.weight,
        )

    def _build_multi_word_instance(self, example: AlignedLocalMorphExample) -> MultiWordTrainingInstance:
        candidate_paths = _enumerate_candidate_paths(example.token_groups, self.max_multiword_combinations)
        if not example.matched_candidate_paths:
            raise ValueError(f"{example.example_id}: multi-word example is missing matched_candidate_paths")
        gold_candidate_path = example.matched_candidate_paths[0]
        try:
            gold_path_index = candidate_paths.index(gold_candidate_path)
        except ValueError as exc:
            raise ValueError(
                f"{example.example_id}: gold candidate path {gold_candidate_path} is not present in enumerated candidate paths"
            ) from exc
        return MultiWordTrainingInstance(
            example_id=example.example_id,
            sentence_tokens=example.sentence_tokens,
            start_index=example.start_index,
            end_index=example.end_index,
            token_groups=example.token_groups,
            candidate_paths=tuple(candidate_paths),
            gold_path_index=gold_path_index,
            gold_candidate_path=gold_candidate_path,
            gold_features=dict(example.gold_features),
            weight=example.weight,
        )


def _parse_candidate_group(payload: dict, *, sentence_tokens: tuple[str, ...]) -> CandidateGroup:
    return CandidateGroup(
        sentence_tokens=sentence_tokens,
        target_index=int(payload["target_index"]),
        candidates=tuple(_parse_candidate(item) for item in payload.get("candidates", [])),
    )


def _parse_candidate(payload: dict) -> MorphCandidate:
    return MorphCandidate(
        language=str(payload["language"]),
        script=str(payload["script"]),
        surface=str(payload["surface"]),
        lemma=str(payload["lemma"]),
        tags=tuple(str(tag) for tag in payload.get("tags", [])),
        paradigm=str(payload.get("paradigm", "")),
        section=str(payload.get("section", "")),
        source=str(payload.get("source", "")),
    )


def _candidate_to_dict(candidate: MorphCandidate) -> dict:
    return {
        "language": candidate.language,
        "script": candidate.script,
        "surface": candidate.surface,
        "lemma": candidate.lemma,
        "tags": list(candidate.tags),
        "paradigm": candidate.paradigm,
        "section": candidate.section,
        "source": candidate.source,
    }


def _enumerate_candidate_paths(
    token_groups: tuple[CandidateGroup, ...],
    max_multiword_combinations: int,
) -> list[tuple[int, ...]]:
    candidate_index_ranges: list[range] = []
    candidate_count_product = 1
    for token_group in token_groups:
        count = len(token_group.candidates)
        if count == 0:
            raise ValueError("cannot enumerate candidate paths for a token group with no candidates")
        candidate_count_product *= count
        if candidate_count_product > max_multiword_combinations:
            raise ValueError(
                f"candidate combination count {candidate_count_product} exceeds limit {max_multiword_combinations}"
            )
        candidate_index_ranges.append(range(count))
    return [tuple(path) for path in product(*candidate_index_ranges)]


def _parse_single_token_instance(payload: dict, *, line_number: int) -> SingleTokenTrainingInstance:
    try:
        sentence_tokens = tuple(str(token) for token in payload["sentence_tokens"])
        candidates = tuple(_parse_candidate(item) for item in payload["candidates"])
        return SingleTokenTrainingInstance(
            example_id=str(payload["example_id"]),
            sentence_tokens=sentence_tokens,
            target_index=int(payload["target_index"]),
            candidates=candidates,
            gold_index=int(payload["gold_index"]),
            gold_features={str(key): str(value) for key, value in payload.get("gold_features", {}).items()},
            weight=float(payload.get("weight", 1.0)),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Line {line_number}: invalid single-token training instance") from exc


def _parse_multi_word_instance(payload: dict, *, line_number: int) -> MultiWordTrainingInstance:
    try:
        sentence_tokens = tuple(str(token) for token in payload["sentence_tokens"])
        token_groups = tuple(
            _parse_candidate_group(item, sentence_tokens=sentence_tokens)
            for item in payload["token_groups"]
        )
        return MultiWordTrainingInstance(
            example_id=str(payload["example_id"]),
            sentence_tokens=sentence_tokens,
            start_index=int(payload["start_index"]),
            end_index=int(payload["end_index"]),
            token_groups=token_groups,
            candidate_paths=tuple(
                tuple(int(index) for index in path)
                for path in payload.get("candidate_paths", [])
            ),
            gold_path_index=int(payload["gold_path_index"]),
            gold_candidate_path=tuple(int(index) for index in payload["gold_candidate_path"]),
            gold_features={str(key): str(value) for key, value in payload.get("gold_features", {}).items()},
            weight=float(payload.get("weight", 1.0)),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Line {line_number}: invalid multi-word training instance") from exc
