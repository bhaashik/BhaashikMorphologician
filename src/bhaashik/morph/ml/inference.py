from __future__ import annotations

from dataclasses import dataclass

from bhaashik.morph.ml.candidates import CandidateGroup, MorphCandidate
from bhaashik.morph.ml.config import InferenceConfig
from bhaashik.morph.ml.modeling import IndicBERTCandidateRanker
from bhaashik.morph.ml.serializer import CandidateSerializer


@dataclass(slots=True)
class MorphDisambiguationPipeline:
    ranker: IndicBERTCandidateRanker
    config: InferenceConfig = InferenceConfig()
    serializer: CandidateSerializer = CandidateSerializer()

    def disambiguate(self, group: CandidateGroup) -> MorphCandidate:
        if not group.candidates:
            raise ValueError("CandidateGroup must contain at least one candidate")
        text_pairs = []
        for candidate in group.candidates:
            serialized = self.serializer.serialize_example(group, candidate)
            text_pairs.append((serialized.sentence_text, serialized.candidate_text))
        scores = self.ranker.score_text_pairs(text_pairs)
        if len(scores) != len(group.candidates):
            raise ValueError("Ranker returned a score count that does not match the candidate count")
        best_index = max(range(len(scores)), key=lambda index: scores[index])
        return group.candidates[best_index]
