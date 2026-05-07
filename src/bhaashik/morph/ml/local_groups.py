from __future__ import annotations

from dataclasses import dataclass

from bhaashik.morph.ml.candidates import CandidateGroup
from bhaashik.morph.model import MorphologicalUnit


@dataclass(frozen=True, slots=True)
class LocalWordGroupHint:
    start_index: int
    end_index: int
    features: tuple[str, ...] = ()
    source: str = "unimorph"

    @property
    def span_length(self) -> int:
        return self.end_index - self.start_index


@dataclass(frozen=True, slots=True)
class LocalWordGroup:
    unit: MorphologicalUnit
    start_index: int
    end_index: int
    token_groups: tuple[CandidateGroup, ...]
    hints: tuple[LocalWordGroupHint, ...] = ()

    @property
    def sentence_tokens(self) -> tuple[str, ...]:
        return self.token_groups[0].sentence_tokens if self.token_groups else self.unit.words

    @property
    def is_multi_word(self) -> bool:
        return self.unit.is_multi_word

    @property
    def source_names(self) -> tuple[str, ...]:
        return tuple(group.source_name for group in self.token_groups if group.source_name)


@dataclass(frozen=True, slots=True)
class LocalWordGroupBuilder:
    def build(
        self,
        sentence_tokens: tuple[str, ...] | list[str],
        token_groups: tuple[CandidateGroup, ...] | list[CandidateGroup],
        *,
        hints: tuple[LocalWordGroupHint, ...] | list[LocalWordGroupHint] = (),
    ) -> tuple[LocalWordGroup, ...]:
        normalized_tokens = tuple(sentence_tokens)
        normalized_groups = tuple(token_groups)
        normalized_hints = tuple(sorted(hints, key=lambda hint: (hint.start_index, hint.end_index)))

        groups_by_index = {group.target_index: group for group in normalized_groups}
        for index, group in groups_by_index.items():
            if group.sentence_tokens != normalized_tokens:
                raise ValueError("All candidate groups must reference the same sentence_tokens")
            if index < 0 or index >= len(normalized_tokens):
                raise IndexError("CandidateGroup target_index is out of range for sentence_tokens")

        _validate_hints(normalized_tokens, normalized_hints)

        local_groups: list[LocalWordGroup] = []
        hint_index = 0
        token_index = 0
        while token_index < len(normalized_tokens):
            if hint_index < len(normalized_hints) and normalized_hints[hint_index].start_index == token_index:
                hint = normalized_hints[hint_index]
                local_groups.append(
                    _build_local_group(
                        normalized_tokens,
                        groups_by_index,
                        hint.start_index,
                        hint.end_index,
                        (hint,),
                    )
                )
                token_index = hint.end_index
                hint_index += 1
                continue

            local_groups.append(
                _build_local_group(
                    normalized_tokens,
                    groups_by_index,
                    token_index,
                    token_index + 1,
                    (),
                )
            )
            token_index += 1

        return tuple(local_groups)


def _build_local_group(
    sentence_tokens: tuple[str, ...],
    groups_by_index: dict[int, CandidateGroup],
    start_index: int,
    end_index: int,
    hints: tuple[LocalWordGroupHint, ...],
) -> LocalWordGroup:
    return LocalWordGroup(
        unit=MorphologicalUnit(words=sentence_tokens[start_index:end_index]),
        start_index=start_index,
        end_index=end_index,
        token_groups=tuple(
            groups_by_index[index]
            for index in range(start_index, end_index)
            if index in groups_by_index
        ),
        hints=hints,
    )


def _validate_hints(
    sentence_tokens: tuple[str, ...],
    hints: tuple[LocalWordGroupHint, ...],
) -> None:
    previous_end = 0
    for hint in hints:
        if hint.start_index < 0 or hint.end_index > len(sentence_tokens):
            raise IndexError("Local word group hint is out of range for sentence_tokens")
        if hint.end_index <= hint.start_index:
            raise ValueError("Local word group hint must cover at least one token")
        if hint.start_index < previous_end:
            raise ValueError("Overlapping local word group hints are not supported")
        previous_end = hint.end_index
