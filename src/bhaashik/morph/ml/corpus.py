from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from bhaashik.morph.fst import MonodixRuntime
from bhaashik.morph.ml.dataset_builder import LocalMorphDatasetBuildResult, LocalMorphDatasetBuilder
from bhaashik.morph.ml.languages import LanguageConfig
from bhaashik.morph.ml.local_groups import LocalWordGroupHint
from bhaashik.morph.ml.runtime_bridge import MonodixCandidateBuilder
from bhaashik.morph.ml.supervision import LocalMorphGoldRecord


@dataclass(frozen=True, slots=True)
class SentenceRecord:
    sentence_tokens: tuple[str, ...]
    local_group_hints: tuple[LocalWordGroupHint, ...] = ()
    gold_local_groups: tuple[LocalMorphGoldRecord, ...] = ()
    example_id: str = ""
    source_name: str = ""
    weight: float = 1.0


class JsonlSentenceReader:
    def read(self, input_path: Path) -> list[SentenceRecord]:
        records: list[SentenceRecord] = []
        for line_number, raw_line in enumerate(
            input_path.read_text(encoding="utf-8").splitlines(),
            start=1,
        ):
            line = raw_line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Line {line_number}: invalid JSON") from exc
            if not isinstance(payload, dict):
                raise ValueError(f"Line {line_number}: each JSONL row must be an object")
            sentence_tokens = payload.get("sentence_tokens")
            if not isinstance(sentence_tokens, list) or not all(
                isinstance(token, str) and token for token in sentence_tokens
            ):
                raise ValueError(f"Line {line_number}: sentence_tokens must be a non-empty list of strings")
            try:
                weight = float(payload.get("weight", 1.0))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Line {line_number}: weight must be numeric") from exc
            records.append(
                SentenceRecord(
                    sentence_tokens=tuple(sentence_tokens),
                    local_group_hints=_parse_local_group_hints(
                        tuple(sentence_tokens),
                        payload.get("local_group_hints", []),
                        line_number=line_number,
                    ),
                    gold_local_groups=_parse_gold_local_groups(
                        tuple(sentence_tokens),
                        payload.get("gold_local_groups", []),
                        line_number=line_number,
                    ),
                    example_id=str(payload.get("example_id", "")).strip(),
                    source_name=str(payload.get("source_name", "")).strip(),
                    weight=weight,
                )
            )
        return records


@dataclass(frozen=True, slots=True)
class LocalMorphCorpusBuilder:
    runtime: MonodixRuntime
    language: LanguageConfig
    drop_missing_candidates: bool = True

    def build_from_records(
        self,
        records: list[SentenceRecord] | tuple[SentenceRecord, ...],
    ) -> LocalMorphDatasetBuildResult:
        candidate_builder = MonodixCandidateBuilder(runtime=self.runtime, language=self.language)
        local_groups = []
        for index, record in enumerate(records):
            example_prefix = record.example_id or f"sentence-{index}-"
            if record.example_id:
                example_prefix = f"{record.example_id}-"
            local_groups.extend(
                candidate_builder.build_local_analysis_groups(
                    record.sentence_tokens,
                    hints=record.local_group_hints,
                    source_name=record.source_name,
                    example_prefix=example_prefix,
                    weight=record.weight,
                )
            )
        return LocalMorphDatasetBuilder(
            drop_missing_candidates=self.drop_missing_candidates
        ).build(tuple(local_groups))

    def build_from_jsonl(self, input_path: Path) -> LocalMorphDatasetBuildResult:
        return self.build_from_records(JsonlSentenceReader().read(input_path))


def collect_gold_records(
    records: list[SentenceRecord] | tuple[SentenceRecord, ...],
) -> tuple[LocalMorphGoldRecord, ...]:
    return tuple(gold_record for record in records for gold_record in record.gold_local_groups)


def _parse_local_group_hints(
    sentence_tokens: tuple[str, ...],
    raw_hints: object,
    *,
    line_number: int,
) -> tuple[LocalWordGroupHint, ...]:
    if raw_hints is None:
        return ()
    if not isinstance(raw_hints, list):
        raise ValueError(f"Line {line_number}: local_group_hints must be a list when provided")
    hints: list[LocalWordGroupHint] = []
    for hint_index, raw_hint in enumerate(raw_hints):
        if not isinstance(raw_hint, dict):
            raise ValueError(f"Line {line_number}: local_group_hints[{hint_index}] must be an object")
        try:
            start_index = int(raw_hint["start_index"])
            end_index = int(raw_hint["end_index"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"Line {line_number}: local_group_hints[{hint_index}] must define integer start_index and end_index"
            ) from exc
        _validate_span(
            len(sentence_tokens),
            start_index,
            end_index,
            field_name=f"local_group_hints[{hint_index}]",
            line_number=line_number,
        )
        raw_features = raw_hint.get("features", [])
        if isinstance(raw_features, list):
            features = tuple(
                feature_text
                for feature in raw_features
                if (feature_text := str(feature).strip())
            )
        else:
            raise ValueError(f"Line {line_number}: local_group_hints[{hint_index}].features must be a list")
        source = str(raw_hint.get("source", "unimorph")).strip() or "unimorph"
        hints.append(
            LocalWordGroupHint(
                start_index=start_index,
                end_index=end_index,
                features=features,
                source=source,
            )
        )
    return tuple(hints)


def _parse_gold_local_groups(
    sentence_tokens: tuple[str, ...],
    raw_groups: object,
    *,
    line_number: int,
) -> tuple[LocalMorphGoldRecord, ...]:
    if raw_groups is None:
        return ()
    if not isinstance(raw_groups, list):
        raise ValueError(f"Line {line_number}: gold_local_groups must be a list when provided")
    gold_records: list[LocalMorphGoldRecord] = []
    for group_index, raw_group in enumerate(raw_groups):
        if not isinstance(raw_group, dict):
            raise ValueError(f"Line {line_number}: gold_local_groups[{group_index}] must be an object")
        try:
            start_index = int(raw_group["start_index"])
            end_index = int(raw_group["end_index"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"Line {line_number}: gold_local_groups[{group_index}] must define integer start_index and end_index"
            ) from exc
        _validate_span(
            len(sentence_tokens),
            start_index,
            end_index,
            field_name=f"gold_local_groups[{group_index}]",
            line_number=line_number,
        )
        raw_features = raw_group.get("features", {})
        if not isinstance(raw_features, dict):
            raise ValueError(f"Line {line_number}: gold_local_groups[{group_index}].features must be an object")
        gold_records.append(
            LocalMorphGoldRecord(
                sentence_tokens=sentence_tokens,
                start_index=start_index,
                end_index=end_index,
                features={str(key): str(value) for key, value in raw_features.items() if str(value)},
                schema=str(raw_group.get("schema", "ud")).strip() or "ud",
                source_name=str(raw_group.get("source_name", "")).strip(),
                weight=float(raw_group.get("weight", 1.0)),
                lemma=str(raw_group.get("lemma", "")).strip(),
                surface_form=str(raw_group.get("surface_form", "")).strip(),
            )
        )
    return tuple(gold_records)


def _validate_span(
    token_count: int,
    start_index: int,
    end_index: int,
    *,
    field_name: str,
    line_number: int,
) -> None:
    if start_index < 0 or end_index > token_count or start_index >= end_index:
        raise ValueError(
            f"Line {line_number}: {field_name} span is out of range for sentence_tokens"
        )
