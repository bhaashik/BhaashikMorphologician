from __future__ import annotations

from dataclasses import dataclass

from bhaashik.morph.ml.dataset import LocalMorphDataset, local_group_to_dataset_example
from bhaashik.morph.ml.local_groups import LocalWordGroup


@dataclass(frozen=True, slots=True)
class LocalMorphAuditRecord:
    example_id: str
    surface_form: str
    start_index: int
    end_index: int
    token_count: int
    token_indices: tuple[int, ...]
    token_candidate_counts: tuple[int, ...]
    hint_sources: tuple[str, ...]
    hint_features: tuple[str, ...]
    status: str
    notes: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def to_text_line(self) -> str:
        notes = f" notes={';'.join(self.notes)}" if self.notes else ""
        hints = f" hints={','.join(self.hint_sources)}" if self.hint_sources else ""
        return (
            f"{self.example_id}\t{self.surface_form}\t{self.status}"
            f"\tspan={self.start_index}:{self.end_index}"
            f"\ttoken_candidates={','.join(str(count) for count in self.token_candidate_counts)}"
            f"{hints}{notes}"
        )


@dataclass(frozen=True, slots=True)
class LocalMorphAuditReport:
    total_groups: int
    kept_examples: int
    dropped_groups: int
    ok_groups: int
    missing_candidate_groups: int
    empty_token_groups: int
    multi_word_groups: int
    hinted_groups: int
    records: tuple[LocalMorphAuditRecord, ...]

    def to_text(self) -> str:
        lines = [
            f"total_groups: {self.total_groups}",
            f"kept_examples: {self.kept_examples}",
            f"dropped_groups: {self.dropped_groups}",
            f"ok_groups: {self.ok_groups}",
            f"missing_candidate_groups: {self.missing_candidate_groups}",
            f"empty_token_groups: {self.empty_token_groups}",
            f"multi_word_groups: {self.multi_word_groups}",
            f"hinted_groups: {self.hinted_groups}",
            "",
            "records:",
        ]
        lines.extend(record.to_text_line() for record in self.records)
        return "\n".join(lines)


@dataclass(frozen=True, slots=True)
class LocalMorphDatasetBuildResult:
    dataset: LocalMorphDataset
    audit_report: LocalMorphAuditReport


@dataclass(frozen=True, slots=True)
class LocalMorphDatasetBuilder:
    drop_missing_candidates: bool = True

    def build(
        self,
        local_groups: tuple[LocalWordGroup, ...] | list[LocalWordGroup],
        *,
        example_prefix: str = "local-",
    ) -> LocalMorphDatasetBuildResult:
        dataset = LocalMorphDataset()
        records: list[LocalMorphAuditRecord] = []
        ok_groups = 0
        missing_candidate_groups = 0
        empty_token_groups = 0
        multi_word_groups = 0
        hinted_groups = 0

        for index, local_group in enumerate(local_groups):
            example_id = f"{example_prefix}{index}"
            example = local_group_to_dataset_example(local_group, example_id=example_id)
            token_candidate_counts = example.token_candidate_counts
            notes: list[str] = []

            if example.is_multi_word:
                multi_word_groups += 1
            if example.hint_sources:
                hinted_groups += 1

            if not example.token_groups:
                status = "empty-token-group"
                empty_token_groups += 1
                notes.append("no token-level candidate groups were available for this local unit")
            elif any(count == 0 for count in token_candidate_counts):
                status = "missing-candidates"
                missing_candidate_groups += 1
                missing_tokens = ",".join(
                    str(token_index)
                    for token_index, count in zip(example.token_indices, token_candidate_counts)
                    if count == 0
                )
                notes.append(f"missing candidates for token indices: {missing_tokens}")
            else:
                status = "ok"
                ok_groups += 1

            if status == "ok" or not self.drop_missing_candidates:
                dataset.append(example)

            records.append(
                LocalMorphAuditRecord(
                    example_id=example_id,
                    surface_form=example.surface_form,
                    start_index=example.start_index,
                    end_index=example.end_index,
                    token_count=example.end_index - example.start_index,
                    token_indices=example.token_indices,
                    token_candidate_counts=token_candidate_counts,
                    hint_sources=example.hint_sources,
                    hint_features=example.hint_features,
                    status=status,
                    notes=tuple(notes),
                )
            )

        report = LocalMorphAuditReport(
            total_groups=len(records),
            kept_examples=len(dataset),
            dropped_groups=len(records) - len(dataset),
            ok_groups=ok_groups,
            missing_candidate_groups=missing_candidate_groups,
            empty_token_groups=empty_token_groups,
            multi_word_groups=multi_word_groups,
            hinted_groups=hinted_groups,
            records=tuple(records),
        )
        return LocalMorphDatasetBuildResult(dataset=dataset, audit_report=report)
