from __future__ import annotations

from dataclasses import dataclass, field

from bhaashik.morph.fst import MonodixAnalysisResult, MonodixGenerationResult


@dataclass(frozen=True, slots=True)
class MorphCandidate:
    language: str
    script: str
    surface: str
    lemma: str
    tags: tuple[str, ...]
    paradigm: str
    section: str
    source: str
    metadata: dict[str, str] = field(default_factory=dict)

    @property
    def language_tag(self) -> str:
        return f"{self.language}_{self.script}"

    @property
    def tag_bundle(self) -> str:
        return "|".join(self.tags)

    @classmethod
    def from_monodix_analysis(
        cls,
        result: MonodixAnalysisResult,
        *,
        language: str,
        script: str,
    ) -> MorphCandidate:
        return cls(
            language=language,
            script=script,
            surface=result.surface,
            lemma=result.lemma,
            tags=result.tags,
            paradigm=result.pardef_name,
            section=result.section,
            source="monodix-analysis",
        )

    @classmethod
    def from_monodix_generation(
        cls,
        result: MonodixGenerationResult,
        *,
        language: str,
        script: str,
    ) -> MorphCandidate:
        return cls(
            language=language,
            script=script,
            surface=result.surface,
            lemma=result.lemma,
            tags=result.tags,
            paradigm=result.pardef_name,
            section=result.section,
            source="monodix-generation",
        )


@dataclass(frozen=True, slots=True)
class CandidateGroup:
    sentence_tokens: tuple[str, ...]
    target_index: int
    candidates: tuple[MorphCandidate, ...]
    gold_index: int | None = None
    source_name: str = ""
    example_id: str = ""
    weight: float = 1.0

