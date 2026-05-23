from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import argparse
import json
from pathlib import Path
from typing import Any, Iterable
from datetime import datetime, timezone

from bhaashik.morph.notation import extract_custom_records


CUSTOM_CORE_KEYS = ("pos", "gender", "number", "person", "case", "vib", "tam")
CUSTOM_EXTRA_CANONICAL = {
    ("emph", "hI"): ("emph", "hI"),
    ("emph", "y"): ("emph", "hI"),
    ("emph1", "BI"): ("emph1", "BI"),
    ("emph1", "y"): ("emph1", "BI"),
    ("emph2", "y"): ("emph", "hI"),
    ("emph_inc", "hI"): ("emph", "hI"),
    ("emph_inc", "y"): ("emph", "hI"),
    ("emph_exc", "BI"): ("emph1", "BI"),
    ("emph_exc", "y"): ("emph1", "BI"),
}
REPORT_SLOT_ORDER = ("pos", "gender", "number", "person", "case", "vib", "tam", "extras")


@dataclass(frozen=True, slots=True)
class SlotValueSummary:
    value: str
    count: int
    examples: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class FileMorphologySummary:
    path: str
    record_count: int
    annotated_record_count: int
    bare_record_count: int


@dataclass(frozen=True, slots=True)
class LanguageMorphologySummary:
    language: str
    source_root: str
    file_count: int
    total_record_count: int
    annotated_record_count: int
    bare_record_count: int
    unique_lemma_count: int
    distinct_bundle_count: int
    files: tuple[FileMorphologySummary, ...]
    chunk_label_inventory: tuple[SlotValueSummary, ...]
    surface_pos_inventory: tuple[SlotValueSummary, ...]
    slot_inventories: dict[str, tuple[SlotValueSummary, ...]]
    top_bundles: tuple[SlotValueSummary, ...]
    top_lemmas: tuple[SlotValueSummary, ...]
    notes: tuple[str, ...] = ()

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "source_root": self.source_root,
            "file_count": self.file_count,
            "total_record_count": self.total_record_count,
            "annotated_record_count": self.annotated_record_count,
            "bare_record_count": self.bare_record_count,
            "unique_lemma_count": self.unique_lemma_count,
            "distinct_bundle_count": self.distinct_bundle_count,
            "files": [
                {
                    "path": file_summary.path,
                    "record_count": file_summary.record_count,
                    "annotated_record_count": file_summary.annotated_record_count,
                    "bare_record_count": file_summary.bare_record_count,
                }
                for file_summary in self.files
            ],
            "chunk_label_inventory": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.chunk_label_inventory
            ],
            "surface_pos_inventory": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.surface_pos_inventory
            ],
            "slot_inventories": {
                slot: [
                    {
                        "value": value.value,
                        "count": value.count,
                        "examples": list(value.examples),
                    }
                    for value in values
                ]
                for slot, values in self.slot_inventories.items()
            },
            "top_bundles": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.top_bundles
            ],
            "top_lemmas": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.top_lemmas
            ],
            "notes": list(self.notes),
        }


@dataclass(frozen=True, slots=True)
class _LanguageMorphologyScan:
    summary: LanguageMorphologySummary
    lemma_counter: dict[str, int]
    bundle_counter: dict[str, int]
    bundle_examples: dict[str, tuple[str, ...]]
    chunk_label_counter: dict[str, int]
    chunk_label_examples: dict[str, tuple[str, ...]]
    surface_pos_counter: dict[str, int]
    surface_pos_examples: dict[str, tuple[str, ...]]
    slot_counters: dict[str, dict[str, int]]
    slot_examples: dict[str, dict[str, tuple[str, ...]]]


@dataclass(frozen=True, slots=True)
class SharedBundleSummary:
    bundle: str
    count: int
    languages: tuple[str, ...]
    examples: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AggregateMorphologySummary:
    language_count: int
    total_record_count: int
    annotated_record_count: int
    bare_record_count: int
    unique_lemma_count: int
    distinct_bundle_count: int
    pairwise_overlap: dict[str, int]
    chunk_label_inventory: tuple[SlotValueSummary, ...]
    surface_pos_inventory: tuple[SlotValueSummary, ...]
    slot_inventories: dict[str, tuple[SlotValueSummary, ...]]
    shared_bundles: tuple[SharedBundleSummary, ...]
    top_bundles: tuple[SlotValueSummary, ...]
    top_lemmas: tuple[SlotValueSummary, ...]
    notes: tuple[str, ...] = ()

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "language_count": self.language_count,
            "total_record_count": self.total_record_count,
            "annotated_record_count": self.annotated_record_count,
            "bare_record_count": self.bare_record_count,
            "unique_lemma_count": self.unique_lemma_count,
            "distinct_bundle_count": self.distinct_bundle_count,
            "pairwise_overlap": self.pairwise_overlap,
            "chunk_label_inventory": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.chunk_label_inventory
            ],
            "surface_pos_inventory": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.surface_pos_inventory
            ],
            "slot_inventories": {
                slot: [
                    {
                        "value": value.value,
                        "count": value.count,
                        "examples": list(value.examples),
                    }
                    for value in values
                ]
                for slot, values in self.slot_inventories.items()
            },
            "shared_bundles": [
                {
                    "bundle": item.bundle,
                    "count": item.count,
                    "languages": list(item.languages),
                    "examples": list(item.examples),
                }
                for item in self.shared_bundles
            ],
            "top_bundles": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.top_bundles
            ],
            "top_lemmas": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.top_lemmas
            ],
            "notes": list(self.notes),
        }


@dataclass(frozen=True, slots=True)
class MorphologySummaryReport:
    notation: str
    generated_at: str
    output_dir: Path
    languages: tuple[LanguageMorphologySummary, ...]
    aggregate: AggregateMorphologySummary
    include_language_sections: bool = True

    def to_summary_dict(self) -> dict[str, Any]:
        summary = {
            "notation": self.notation,
            "generated_at": self.generated_at,
            "output_dir": str(self.output_dir),
            "overall": self.aggregate.to_summary_dict(),
        }
        if self.include_language_sections:
            summary["languages"] = [language.to_summary_dict() for language in self.languages]
        return summary

    def write(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        summary_json = self.output_dir / "summary.json"
        summary_md = self.output_dir / "summary.md"
        summary_json.write_text(
            json.dumps(self.to_summary_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        summary_md.write_text(self._to_markdown(), encoding="utf-8")
        if self.include_language_sections:
            for language in self.languages:
                language_path = self.output_dir / f"{language.language}.json"
                language_path.write_text(
                    json.dumps(language.to_summary_dict(), indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )

    def _to_markdown(self) -> str:
        lines: list[str] = ["# Morphology Summary", ""]
        lines.append(f"Notation: `{self.notation}`")
        lines.append(f"Generated at: `{self.generated_at}`")
        lines.append(f"Output directory: `{self.output_dir}`")
        lines.append("")
        lines.append("## Overview")
        lines.append("")
        lines.append("| Language | Files | AF records | Annotated | Bare | Lemmas | Bundles |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for language in self.languages:
            lines.append(
                f"| {language.language} | {language.file_count} | {language.total_record_count} | "
                f"{language.annotated_record_count} | {language.bare_record_count} | "
                f"{language.unique_lemma_count} | {language.distinct_bundle_count} |"
            )
        lines.append("")
        lines.append("## Cross-Language Comparison")
        lines.append("")
        lines.append(f"Total AF records: {self.aggregate.total_record_count}")
        lines.append(f"Annotated records: {self.aggregate.annotated_record_count}")
        lines.append(f"Bare records: {self.aggregate.bare_record_count}")
        lines.append(f"Unique lemmas across corpus: {self.aggregate.unique_lemma_count}")
        lines.append(f"Distinct bundles across corpus: {self.aggregate.distinct_bundle_count}")
        lines.append("")
        if self.aggregate.pairwise_overlap:
            lines.append("### Pairwise Bundle Overlap")
            lines.append("")
            lines.append("| Pair | Shared bundles |")
            lines.append("|---|---:|")
            for pair, count in sorted(self.aggregate.pairwise_overlap.items()):
                lines.append(f"| {pair} | {count} |")
            lines.append("")
        lines.append("### Shared Bundles")
        lines.append("")
        lines.extend(self._shared_bundle_table(self.aggregate.shared_bundles))
        lines.append("")
        lines.append("### Corpus-Wide Chunk Labels")
        lines.append("")
        lines.extend(self._value_table(self.aggregate.chunk_label_inventory))
        lines.append("")
        lines.append("### Corpus-Wide Surface POS")
        lines.append("")
        lines.extend(self._value_table(self.aggregate.surface_pos_inventory))
        lines.append("")
        lines.append("### Corpus-Wide Inventories")
        lines.append("")
        lines.extend(self._value_table(self.aggregate.slot_inventories.get("pos", ())))
        lines.append("")
        for slot in ("gender", "number", "person", "case", "vib", "tam", "extras"):
            values = self.aggregate.slot_inventories.get(slot, ())
            if not values:
                continue
            lines.append(f"#### {slot.title()} Inventory")
            lines.append("")
            lines.extend(self._value_table(values))
            lines.append("")
        lines.append("### Corpus-Wide Top Bundles")
        lines.append("")
        lines.extend(self._value_table(self.aggregate.top_bundles))
        lines.append("")
        lines.append("### Corpus-Wide Top Lemmas")
        lines.append("")
        lines.extend(self._value_table(self.aggregate.top_lemmas))
        lines.append("")
        if self.include_language_sections:
            for language in self.languages:
                lines.extend(self._language_markdown(language))
        return "\n".join(lines) + "\n"

    def _language_markdown(self, language: LanguageMorphologySummary) -> list[str]:
        lines: list[str] = [f"## {language.language}", ""]
        lines.append(f"Source root: `{language.source_root}`")
        lines.append(f"AF records: {language.total_record_count}")
        lines.append(f"Annotated records: {language.annotated_record_count}")
        lines.append(f"Bare records: {language.bare_record_count}")
        lines.append(f"Unique lemmas: {language.unique_lemma_count}")
        lines.append(f"Distinct bundles: {language.distinct_bundle_count}")
        lines.append("")
        lines.append("### Files")
        lines.append("")
        lines.append("| File | AF records | Annotated | Bare |")
        lines.append("|---|---:|---:|---:|")
        for file_summary in language.files:
            lines.append(
                f"| `{file_summary.path}` | {file_summary.record_count} | "
                f"{file_summary.annotated_record_count} | {file_summary.bare_record_count} |"
            )
        lines.append("")
        lines.append("### Chunk Labels")
        lines.append("")
        lines.extend(self._value_table(language.chunk_label_inventory))
        lines.append("")
        lines.append("### Surface POS")
        lines.append("")
        lines.extend(self._value_table(language.surface_pos_inventory))
        lines.append("")
        lines.append("### POS Inventory")
        lines.append("")
        lines.extend(self._value_table(language.slot_inventories.get("pos", ())))
        lines.append("")
        for slot in ("gender", "number", "person", "case", "vib", "tam", "extras"):
            values = language.slot_inventories.get(slot, ())
            if not values:
                continue
            lines.append(f"### {slot.title()} Inventory")
            lines.append("")
            lines.extend(self._value_table(values))
            lines.append("")
        lines.append("### Top Bundles")
        lines.append("")
        lines.extend(self._value_table(language.top_bundles))
        lines.append("")
        lines.append("### Top Lemmas")
        lines.append("")
        lines.extend(self._value_table(language.top_lemmas))
        lines.append("")
        if language.notes:
            lines.append("### Notes")
            lines.append("")
            for note in language.notes:
                lines.append(f"- {note}")
            lines.append("")
        return lines

    @staticmethod
    def _value_table(values: Iterable[SlotValueSummary]) -> list[str]:
        rows = list(values)
        lines = ["| Value | Count | Examples |", "|---|---:|---|"]
        if not rows:
            lines.append("| _none_ | 0 | _none_ |")
            return lines
        for value in rows:
            examples = ", ".join(value.examples) if value.examples else "-"
            lines.append(f"| `{value.value}` | {value.count} | {examples} |")
        return lines

    @staticmethod
    def _shared_bundle_table(values: Iterable[SharedBundleSummary]) -> list[str]:
        rows = list(values)
        lines = ["| Bundle | Count | Languages | Examples |", "|---|---:|---|---|"]
        if not rows:
            lines.append("| _none_ | 0 | _none_ | _none_ |")
            return lines
        for value in rows:
            languages = ", ".join(value.languages)
            examples = ", ".join(value.examples) if value.examples else "-"
            lines.append(f"| `{value.bundle}` | {value.count} | {languages} | {examples} |")
        return lines


def summarize_custom_morphology(
    *,
    input_root: Path,
    languages: Iterable[str],
    output_dir: Path,
    top_n: int = 15,
    example_limit: int = 3,
    aggregate_only: bool = False,
) -> MorphologySummaryReport:
    language_scans = tuple(
        _summarize_language(
            language=language,
            source_root=input_root / language,
            top_n=top_n,
            example_limit=example_limit,
        )
        for language in languages
    )
    language_summaries = tuple(scan.summary for scan in language_scans)
    aggregate = _summarize_aggregate(language_scans, top_n=top_n, example_limit=example_limit)
    report = MorphologySummaryReport(
        notation="custom-af",
        generated_at=datetime.now(timezone.utc).isoformat(),
        output_dir=output_dir,
        languages=language_summaries,
        aggregate=aggregate,
        include_language_sections=not aggregate_only,
    )
    report.write()
    return report


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Summarize custom morphology notation for language trees.")
    parser.add_argument(
        "--input-root",
        type=Path,
        default=Path("input"),
        help="Root directory containing language subdirectories",
    )
    parser.add_argument(
        "--languages",
        nargs="+",
        default=["bhojpuri", "maithili", "magahi"],
        help="Language subdirectories to scan",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("reports/morphology-summary/custom/latest"),
        help="Directory where the summary should be written",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=15,
        help="Number of top values to keep for bundles and inventories",
    )
    parser.add_argument(
        "--example-limit",
        type=int,
        default=3,
        help="Maximum number of example lemmas to keep per value",
    )
    parser.add_argument(
        "--aggregate-only",
        action="store_true",
        help="Write only the corpus-wide comparison summary and omit per-language sections",
    )
    args = parser.parse_args(argv)

    report = summarize_custom_morphology(
        input_root=args.input_root,
        languages=args.languages,
        output_dir=args.output_dir,
        top_n=args.top_n,
        example_limit=args.example_limit,
        aggregate_only=args.aggregate_only,
    )
    print(json.dumps(report.to_summary_dict(), indent=2, ensure_ascii=False))


def _summarize_language(
    *,
    language: str,
    source_root: Path,
    top_n: int,
    example_limit: int,
) -> _LanguageMorphologyScan:
    if not source_root.exists():
        raise FileNotFoundError(f"Language root does not exist: {source_root}")

    file_summaries: list[FileMorphologySummary] = []
    lemma_counter: Counter[str] = Counter()
    bundle_counter: Counter[str] = Counter()
    bundle_examples: dict[str, list[str]] = defaultdict(list)
    chunk_label_counter: Counter[str] = Counter()
    chunk_label_examples: dict[str, list[str]] = defaultdict(list)
    surface_pos_counter: Counter[str] = Counter()
    surface_pos_examples: dict[str, list[str]] = defaultdict(list)
    slot_counters: dict[str, Counter[str]] = {slot: Counter() for slot in REPORT_SLOT_ORDER}
    slot_examples: dict[str, dict[str, list[str]]] = {
        slot: defaultdict(list) for slot in REPORT_SLOT_ORDER
    }

    total_record_count = 0
    annotated_record_count = 0
    bare_record_count = 0

    for path in sorted(source_root.rglob("*")):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "af='" not in text:
            continue

        records = extract_custom_records(text)
        if not records:
            continue

        for line in text.splitlines():
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            line_id = parts[0].strip()
            tag = parts[2].strip()
            if not tag:
                continue
            if line_id and "." in line_id:
                surface_pos_counter[tag] += 1
                _remember_example(surface_pos_examples, tag, parts[1].strip(), example_limit)
            elif line_id and parts[1].strip() == "((":
                chunk_label_counter[tag] += 1
                _remember_example(chunk_label_examples, tag, tag, example_limit)

        file_record_count = 0
        file_annotated_count = 0
        file_bare_count = 0

        for record in records:
            file_record_count += 1
            total_record_count += 1
            lemma = record.get("lemma", "").strip()
            canonical = _canonical_custom_record(record)
            annotated = _is_annotated_record(canonical)
            if annotated:
                file_annotated_count += 1
                annotated_record_count += 1
            else:
                file_bare_count += 1
                bare_record_count += 1

            if annotated and lemma:
                lemma_counter[lemma] += 1

            bundle = _bundle_signature(canonical)
            if annotated and bundle:
                bundle_counter[bundle] += 1
                _remember_example(bundle_examples, bundle, lemma, example_limit)

                for slot in REPORT_SLOT_ORDER:
                    if slot == "extras":
                        value = canonical.get("extras")
                    else:
                        value = canonical.get(slot)
                    if not value:
                        continue
                    slot_counters[slot][value] += 1
                    _remember_example(slot_examples[slot], value, lemma, example_limit)

        file_summaries.append(
            FileMorphologySummary(
                path=str(path.relative_to(source_root)),
                record_count=file_record_count,
                annotated_record_count=file_annotated_count,
                bare_record_count=file_bare_count,
            )
        )

    slot_inventories = {
        slot: _counter_to_value_summaries(counter, slot_examples[slot], top_n)
        for slot, counter in slot_counters.items()
        if counter
    }
    chunk_label_inventory = _counter_to_value_summaries(chunk_label_counter, chunk_label_examples, top_n)
    surface_pos_inventory = _counter_to_value_summaries(surface_pos_counter, surface_pos_examples, top_n)
    top_bundles = _counter_to_value_summaries(bundle_counter, bundle_examples, top_n)
    top_lemmas = tuple(
        SlotValueSummary(value=value, count=count, examples=(value,))
        for value, count in sorted(lemma_counter.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    )

    notes: list[str] = []
    if bare_record_count:
        notes.append(
            f"{bare_record_count} AF matches had no morphological slots beyond the lemma field."
        )
    if annotated_record_count == 0:
        notes.append("No morphologically informative AF records were found.")

    summary = LanguageMorphologySummary(
        language=language,
        source_root=str(source_root),
        file_count=len(file_summaries),
        total_record_count=total_record_count,
        annotated_record_count=annotated_record_count,
        bare_record_count=bare_record_count,
        unique_lemma_count=len(lemma_counter),
        distinct_bundle_count=len(bundle_counter),
        files=tuple(file_summaries),
        chunk_label_inventory=chunk_label_inventory,
        surface_pos_inventory=surface_pos_inventory,
        slot_inventories=slot_inventories,
        top_bundles=top_bundles,
        top_lemmas=top_lemmas,
        notes=tuple(notes),
    )
    return _LanguageMorphologyScan(
        summary=summary,
        lemma_counter=dict(lemma_counter),
        bundle_counter=dict(bundle_counter),
        bundle_examples={key: tuple(values) for key, values in bundle_examples.items()},
        chunk_label_counter=dict(chunk_label_counter),
        chunk_label_examples={key: tuple(values) for key, values in chunk_label_examples.items()},
        surface_pos_counter=dict(surface_pos_counter),
        surface_pos_examples={key: tuple(values) for key, values in surface_pos_examples.items()},
        slot_counters={slot: dict(counter) for slot, counter in slot_counters.items()},
        slot_examples={
            slot: {value: tuple(values) for value, values in value_examples.items()}
            for slot, value_examples in slot_examples.items()
        },
    )


def _summarize_aggregate(
    languages: tuple[_LanguageMorphologyScan, ...],
    *,
    top_n: int,
    example_limit: int,
) -> AggregateMorphologySummary:
    total_record_count = sum(language.summary.total_record_count for language in languages)
    annotated_record_count = sum(language.summary.annotated_record_count for language in languages)
    bare_record_count = sum(language.summary.bare_record_count for language in languages)

    lemma_counter: Counter[str] = Counter()
    bundle_counter: Counter[str] = Counter()
    bundle_languages: dict[str, set[str]] = defaultdict(set)
    bundle_examples: dict[str, list[str]] = defaultdict(list)
    chunk_label_counter: Counter[str] = Counter()
    chunk_label_examples: dict[str, list[str]] = defaultdict(list)
    surface_pos_counter: Counter[str] = Counter()
    surface_pos_examples: dict[str, list[str]] = defaultdict(list)
    slot_counters: dict[str, Counter[str]] = {slot: Counter() for slot in REPORT_SLOT_ORDER}
    slot_examples: dict[str, dict[str, list[str]]] = {
        slot: defaultdict(list) for slot in REPORT_SLOT_ORDER
    }
    pairwise_overlap: dict[str, int] = {}

    for language in languages:
        for lemma, count in language.lemma_counter.items():
            lemma_counter[lemma] += count
        for bundle, count in language.bundle_counter.items():
            bundle_counter[bundle] += count
            bundle_languages[bundle].add(language.summary.language)
            for example in language.bundle_examples.get(bundle, ()):
                _remember_example(bundle_examples, bundle, example, example_limit)
        for label, count in language.chunk_label_counter.items():
            chunk_label_counter[label] += count
            for example in language.chunk_label_examples.get(label, ()):
                _remember_example(chunk_label_examples, label, example, example_limit)
        for tag, count in language.surface_pos_counter.items():
            surface_pos_counter[tag] += count
            for example in language.surface_pos_examples.get(tag, ()):
                _remember_example(surface_pos_examples, tag, example, example_limit)
        for slot in REPORT_SLOT_ORDER:
            for value, count in language.slot_counters.get(slot, {}).items():
                slot_counters[slot][value] += count
            for value, examples in language.slot_examples.get(slot, {}).items():
                for example in examples:
                    _remember_example(slot_examples[slot], value, example, example_limit)

    for left_index, left in enumerate(languages):
        left_bundles = set(left.bundle_counter)
        for right in languages[left_index + 1 :]:
            right_bundles = set(right.bundle_counter)
            pairwise_overlap[f"{left.summary.language} ∩ {right.summary.language}"] = len(left_bundles & right_bundles)

    shared_bundles = tuple(
        SharedBundleSummary(
            bundle=bundle,
            count=count,
            languages=tuple(sorted(bundle_languages[bundle])),
            examples=tuple(bundle_examples.get(bundle, [])),
        )
        for bundle, count in sorted(
            bundle_counter.items(),
            key=lambda item: (-len(bundle_languages[item[0]]), -item[1], item[0]),
        )
        if len(bundle_languages[bundle]) >= 2
    )[:top_n]

    top_bundles = tuple(
        SlotValueSummary(
            value=value,
            count=count,
            examples=tuple(bundle_examples.get(value, [])),
        )
        for value, count in sorted(bundle_counter.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    )
    top_lemmas = tuple(
        SlotValueSummary(
            value=value,
            count=count,
            examples=(value,),
        )
        for value, count in sorted(lemma_counter.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    )
    slot_inventories = {
        slot: _counter_to_value_summaries(counter, slot_examples[slot], top_n)
        for slot, counter in slot_counters.items()
        if counter
    }
    chunk_label_inventory = _counter_to_value_summaries(chunk_label_counter, chunk_label_examples, top_n)
    surface_pos_inventory = _counter_to_value_summaries(surface_pos_counter, surface_pos_examples, top_n)

    notes = []
    if len(languages) >= 2:
        notes.append("Aggregate counts are corpus-wide and intentionally combine all languages.")
        notes.append("Shared bundles emphasize overlap in the custom AF notation across languages.")
        notes.append("Pairwise overlap is computed from all annotated AF bundle types, not the top-N display list.")

    return AggregateMorphologySummary(
        language_count=len(languages),
        total_record_count=total_record_count,
        annotated_record_count=annotated_record_count,
        bare_record_count=bare_record_count,
        unique_lemma_count=len(lemma_counter),
        distinct_bundle_count=len(bundle_counter),
        pairwise_overlap=pairwise_overlap,
        chunk_label_inventory=chunk_label_inventory,
        surface_pos_inventory=surface_pos_inventory,
        slot_inventories=slot_inventories,
        shared_bundles=shared_bundles,
        top_bundles=top_bundles,
        top_lemmas=top_lemmas,
        notes=tuple(notes),
    )


def _counter_to_value_summaries(
    counter: Counter[str],
    examples: dict[str, list[str]],
    top_n: int,
) -> tuple[SlotValueSummary, ...]:
    items = sorted(counter.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    return tuple(
        SlotValueSummary(
            value=value,
            count=count,
            examples=tuple(examples.get(value, [])),
        )
        for value, count in items
    )


def _remember_example(
    examples: dict[str, list[str]],
    key: str,
    lemma: str,
    example_limit: int,
) -> None:
    if not lemma:
        return
    bucket = examples.setdefault(key, [])
    if lemma in bucket or len(bucket) >= example_limit:
        return
    bucket.append(lemma)


def _bundle_signature(record: dict[str, str]) -> str:
    pieces: list[str] = []
    for key in CUSTOM_CORE_KEYS:
        value = record.get(key)
        if value:
            pieces.append(f"{key}={value}")
    extras = record.get("extras")
    if extras:
        pieces.append(f"extras={extras}")
    return " | ".join(pieces)


def _is_annotated_record(record: dict[str, str]) -> bool:
    return any(record.get(key) for key in CUSTOM_CORE_KEYS) or bool(record.get("extras"))


def _canonical_custom_record(record: dict[str, str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for key in CUSTOM_CORE_KEYS:
        value = record.get(key)
        if value:
            result[key] = value
    extras: list[tuple[str, str]] = []
    for key, value in record.items():
        if key in {"lemma", *CUSTOM_CORE_KEYS} or not value:
            continue
        extras.append(_canonical_extra_pair(key, value))
    if extras:
        result["extras"] = "|".join(f"{key}={value}" for key, value in sorted(extras))
    return result


def _canonical_extra_pair(key: str, value: str) -> tuple[str, str]:
    canonical = CUSTOM_EXTRA_CANONICAL.get((key, value))
    if canonical is not None:
        return canonical
    if key == "emph" and value == "y":
        return ("emph", "hI")
    if key == "emph1" and value == "y":
        return ("emph1", "BI")
    return key, value
