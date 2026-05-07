from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from bhaashik.morph.ml.candidates import CandidateGroup, MorphCandidate
from bhaashik.morph.ml.local_groups import LocalWordGroup


@dataclass(frozen=True, slots=True)
class MorphDatasetExample:
    example_id: str
    sentence_tokens: tuple[str, ...]
    target_index: int
    candidates: tuple[MorphCandidate, ...]
    gold_index: int | None = None
    source_name: str = ""
    weight: float = 1.0

    def to_candidate_group(self) -> CandidateGroup:
        return CandidateGroup(
            sentence_tokens=self.sentence_tokens,
            target_index=self.target_index,
            candidates=self.candidates,
            gold_index=self.gold_index,
            source_name=self.source_name,
            example_id=self.example_id,
            weight=self.weight,
        )


class MorphDisambiguationDataset:
    def __init__(self, examples: list[MorphDatasetExample] | None = None) -> None:
        self._examples = list(examples or [])

    def __len__(self) -> int:
        return len(self._examples)

    def __getitem__(self, index: int) -> MorphDatasetExample:
        return self._examples[index]

    def append(self, example: MorphDatasetExample) -> None:
        self._examples.append(example)

    def as_list(self) -> list[MorphDatasetExample]:
        return list(self._examples)


@dataclass(frozen=True, slots=True)
class LocalMorphDatasetExample:
    example_id: str
    sentence_tokens: tuple[str, ...]
    start_index: int
    end_index: int
    token_groups: tuple[CandidateGroup, ...]
    source_name: str = ""
    weight: float = 1.0
    hint_sources: tuple[str, ...] = ()
    hint_features: tuple[str, ...] = ()

    @property
    def surface_form(self) -> str:
        return " ".join(self.sentence_tokens[self.start_index : self.end_index])

    @property
    def is_multi_word(self) -> bool:
        return self.end_index - self.start_index > 1

    @property
    def token_candidate_counts(self) -> tuple[int, ...]:
        return tuple(len(group.candidates) for group in self.token_groups)

    @property
    def token_indices(self) -> tuple[int, ...]:
        return tuple(group.target_index for group in self.token_groups)

    def to_json_dict(self) -> dict:
        return {
            "example_id": self.example_id,
            "sentence_tokens": list(self.sentence_tokens),
            "start_index": self.start_index,
            "end_index": self.end_index,
            "surface_form": self.surface_form,
            "is_multi_word": self.is_multi_word,
            "token_indices": list(self.token_indices),
            "token_candidate_counts": list(self.token_candidate_counts),
            "source_name": self.source_name,
            "weight": self.weight,
            "hint_sources": list(self.hint_sources),
            "hint_features": list(self.hint_features),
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
                for group in self.token_groups
            ],
        }


class LocalMorphDataset:
    def __init__(self, examples: list[LocalMorphDatasetExample] | None = None) -> None:
        self._examples = list(examples or [])

    def __len__(self) -> int:
        return len(self._examples)

    def __getitem__(self, index: int) -> LocalMorphDatasetExample:
        return self._examples[index]

    def append(self, example: LocalMorphDatasetExample) -> None:
        self._examples.append(example)

    def as_list(self) -> list[LocalMorphDatasetExample]:
        return list(self._examples)

    def write_jsonl(self, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            "\n".join(json.dumps(example.to_json_dict(), ensure_ascii=False) for example in self._examples)
            + ("\n" if self._examples else ""),
            encoding="utf-8",
        )


def local_group_to_dataset_example(
    local_group: LocalWordGroup,
    *,
    example_id: str,
) -> LocalMorphDatasetExample:
    hint_sources = tuple(hint.source for hint in local_group.hints)
    hint_features = tuple(
        feature
        for hint in local_group.hints
        for feature in hint.features
    )
    return LocalMorphDatasetExample(
        example_id=example_id,
        sentence_tokens=local_group.sentence_tokens,
        start_index=local_group.start_index,
        end_index=local_group.end_index,
        token_groups=local_group.token_groups,
        source_name=local_group.source_names[0] if local_group.source_names else "",
        weight=local_group.token_groups[0].weight if local_group.token_groups else 1.0,
        hint_sources=hint_sources,
        hint_features=hint_features,
    )
