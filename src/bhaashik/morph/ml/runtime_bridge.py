from __future__ import annotations

from dataclasses import dataclass

from bhaashik.morph.fst import MonodixRuntime
from bhaashik.morph.ml.candidates import CandidateGroup, MorphCandidate
from bhaashik.morph.ml.languages import LanguageConfig
from bhaashik.morph.ml.local_groups import LocalWordGroup, LocalWordGroupBuilder, LocalWordGroupHint


@dataclass(frozen=True, slots=True)
class MonodixCandidateBuilder:
    runtime: MonodixRuntime
    language: LanguageConfig

    def build_sentence_analysis_groups(
        self,
        sentence_tokens: tuple[str, ...] | list[str],
        *,
        source_name: str = "",
        example_prefix: str = "",
        weight: float = 1.0,
    ) -> tuple[CandidateGroup, ...]:
        normalized_tokens = tuple(sentence_tokens)
        return tuple(
            self.build_analysis_group(
                normalized_tokens,
                index,
                source_name=source_name,
                example_id=f"{example_prefix}{index}" if example_prefix else "",
                weight=weight,
            )
            for index in range(len(normalized_tokens))
        )

    def build_analysis_group(
        self,
        sentence_tokens: tuple[str, ...] | list[str],
        target_index: int,
        *,
        source_name: str = "",
        example_id: str = "",
        weight: float = 1.0,
    ) -> CandidateGroup:
        normalized_tokens = tuple(sentence_tokens)
        if target_index < 0 or target_index >= len(normalized_tokens):
            raise IndexError("target_index is out of range for sentence_tokens")

        surface = normalized_tokens[target_index]
        candidates = tuple(
            MorphCandidate.from_monodix_analysis(
                result,
                language=self.language.code,
                script=self.language.script,
            )
            for result in self.runtime.analyze(surface)
        )
        return CandidateGroup(
            sentence_tokens=normalized_tokens,
            target_index=target_index,
            candidates=candidates,
            source_name=source_name,
            example_id=example_id,
            weight=weight,
        )

    def build_local_analysis_groups(
        self,
        sentence_tokens: tuple[str, ...] | list[str],
        *,
        hints: tuple[LocalWordGroupHint, ...] | list[LocalWordGroupHint] = (),
        source_name: str = "",
        example_prefix: str = "",
        weight: float = 1.0,
    ) -> tuple[LocalWordGroup, ...]:
        normalized_tokens = tuple(sentence_tokens)
        token_groups = self.build_sentence_analysis_groups(
            normalized_tokens,
            source_name=source_name,
            example_prefix=example_prefix,
            weight=weight,
        )
        return LocalWordGroupBuilder().build(
            normalized_tokens,
            token_groups,
            hints=hints,
        )
