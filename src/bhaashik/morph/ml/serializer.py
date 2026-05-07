from __future__ import annotations

from dataclasses import dataclass

from bhaashik.morph.ml.candidates import CandidateGroup, MorphCandidate
from bhaashik.morph.ml.config import TargetMarkerConfig


@dataclass(frozen=True, slots=True)
class SerializedCandidateExample:
    sentence_text: str
    candidate_text: str
    model_input_text: str


@dataclass(frozen=True, slots=True)
class CandidateSerializer:
    markers: TargetMarkerConfig = TargetMarkerConfig()
    separator_token: str = "[SEP]"

    def mark_target(self, sentence_tokens: tuple[str, ...], target_index: int) -> str:
        if target_index < 0 or target_index >= len(sentence_tokens):
            raise IndexError("target_index is out of range for sentence_tokens")
        marked_tokens: list[str] = []
        for index, token in enumerate(sentence_tokens):
            if index == target_index:
                marked_tokens.extend([self.markers.start_token, token, self.markers.end_token])
            else:
                marked_tokens.append(token)
        return " ".join(marked_tokens)

    def mark_target_span(
        self,
        sentence_tokens: tuple[str, ...],
        start_index: int,
        end_index: int,
    ) -> str:
        if start_index < 0 or end_index > len(sentence_tokens) or start_index >= end_index:
            raise IndexError("target span is out of range for sentence_tokens")
        marked_tokens = list(sentence_tokens[:start_index])
        marked_tokens.append(self.markers.start_token)
        marked_tokens.extend(sentence_tokens[start_index:end_index])
        marked_tokens.append(self.markers.end_token)
        marked_tokens.extend(sentence_tokens[end_index:])
        return " ".join(marked_tokens)

    def serialize_candidate(self, candidate: MorphCandidate) -> str:
        parts = [
            f"lang={candidate.language_tag}",
            f"lemma={candidate.lemma}",
            f"surface={candidate.surface}",
            f"tags={candidate.tag_bundle or '_'}",
            f"pardef={candidate.paradigm or '_'}",
            f"section={candidate.section or '_'}",
        ]
        return " | ".join(parts)

    def serialize_candidate_path(
        self,
        token_groups: tuple[CandidateGroup, ...],
        candidate_path: tuple[int, ...],
    ) -> str:
        if len(token_groups) != len(candidate_path):
            raise ValueError("candidate_path length must match token_groups length")
        selected_candidates: list[MorphCandidate] = []
        step_parts: list[str] = []
        for group, candidate_index in zip(token_groups, candidate_path):
            if candidate_index < 0 or candidate_index >= len(group.candidates):
                raise IndexError("candidate_path index is out of range for a token group")
            candidate = group.candidates[candidate_index]
            selected_candidates.append(candidate)
            step_parts.append(f"t{group.target_index}: {self.serialize_candidate(candidate)}")

        language_tag = selected_candidates[0].language_tag if selected_candidates else "unknown"
        surface_form = " ".join(candidate.surface for candidate in selected_candidates)
        return " | ".join(
            [
                f"lang={language_tag}",
                f"unit_surface={surface_form}",
                f"path={','.join(str(index) for index in candidate_path)}",
                f"steps={' || '.join(step_parts)}",
            ]
        )

    def serialize_example(self, group: CandidateGroup, candidate: MorphCandidate) -> SerializedCandidateExample:
        sentence_text = self.mark_target(group.sentence_tokens, group.target_index)
        candidate_text = self.serialize_candidate(candidate)
        return SerializedCandidateExample(
            sentence_text=sentence_text,
            candidate_text=candidate_text,
            model_input_text=f"{sentence_text} {self.separator_token} {candidate_text}",
        )
