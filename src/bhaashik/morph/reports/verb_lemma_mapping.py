from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path
import re
from pkgutil import extend_path
import sys
import unicodedata
from typing import Any


LOWRES_LANGS = ("bho", "mai", "mag")
BRIDGE_LANGS = ("hin",) + LOWRES_LANGS
PAIR_SEGMENT_RE = re.compile(r"^(hin|bho|mai|mag)-(hin|bho|mai|mag)(?:\..*)?$")
DEFAULT_DATA_ROOT = Path(
    "/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/"
    "BhaashikLowsResLangTrans/output/final-cleaned/word-aligned"
)
DEFAULT_OUTPUT_DIR = Path("reports/verb-lemma-mapping/latest")
DEFAULT_MAX_WORKERS = 8
DEFAULT_CHUNK_SIZE = 48
MAX_EXAMPLES_PER_ROW = 3


def _has_word_chars(text: str) -> bool:
    return any(unicodedata.category(ch)[0] in {"L", "M", "N"} for ch in text)


def _normalize_segment(segment: str) -> str:
    return segment[:-4] if segment.endswith(".sym") else segment


def _parse_pair_segment(segment: str) -> tuple[str, str] | None:
    match = PAIR_SEGMENT_RE.fullmatch(_normalize_segment(segment))
    if not match:
        return None
    source_lang = match.group(1)
    target_lang = match.group(2)
    if source_lang == target_lang:
        return None
    return source_lang, target_lang


def _canonical_relpath(path: Path, root: Path) -> tuple[str, ...]:
    return tuple(_normalize_segment(part) for part in path.relative_to(root).parts)


def _short_example(
    *,
    file_path: Path,
    sentence_pair_position: int,
    source_token: str,
    target_token: str,
) -> str:
    return f"{file_path.name}#sp{sentence_pair_position}: {source_token} -> {target_token}"


def ensure_aligner_src(aligner_src: Path) -> None:
    if not aligner_src.exists():
        return
    aligner_path = str(aligner_src)
    if aligner_path not in sys.path:
        sys.path.insert(0, aligner_path)
    package = sys.modules.get("bhaashik")
    if package is not None and hasattr(package, "__path__"):
        package.__path__ = extend_path(package.__path__, package.__name__)


def _chunked(items: list[Any], chunk_size: int) -> list[list[Any]]:
    return [items[index : index + chunk_size] for index in range(0, len(items), chunk_size)]


def _empty_pair_stats() -> dict[str, int]:
    return {
        "file_count": 0,
        "sentence_pair_count": 0,
        "aligned_link_count": 0,
        "source_token_types": 0,
        "target_token_types": 0,
        "mapping_count": 0,
    }


def _merge_language_counts(
    target: dict[str, Counter[str]],
    source: dict[str, Counter[str]],
) -> None:
    for language, counts in source.items():
        target[language].update(counts)


def _merge_pair_stats(
    target: dict[tuple[str, str], dict[str, int]],
    source: dict[tuple[str, str], dict[str, int]],
) -> None:
    for key, stats in source.items():
        bucket = target.setdefault(key, _empty_pair_stats())
        for stat_name, value in stats.items():
            bucket[stat_name] += value


@dataclass(frozen=True, slots=True)
class AlignmentFileSpec:
    root: Path
    path: Path
    source_lang: str
    target_lang: str
    lowres_lang: str
    canonical_relpath: tuple[str, ...]

    @property
    def direction(self) -> str:
        return f"{self.source_lang}->{self.target_lang}"


@dataclass(frozen=True, slots=True)
class MappingRow:
    mapping_type: str
    lowres_lang: str
    source_lang: str
    target_lang: str
    source_item: str
    target_item: str
    support: int
    source_total: int
    target_total: int
    confidence_source: float
    confidence_target: float
    examples: tuple[str, ...] = ()

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "mapping_type": self.mapping_type,
            "lowres_lang": self.lowres_lang,
            "source_lang": self.source_lang,
            "target_lang": self.target_lang,
            "source_item": self.source_item,
            "target_item": self.target_item,
            "support": self.support,
            "source_total": self.source_total,
            "target_total": self.target_total,
            "confidence_source": self.confidence_source,
            "confidence_target": self.confidence_target,
            "examples": list(self.examples),
        }


@dataclass(frozen=True, slots=True)
class PairSummary:
    lowres_lang: str
    source_lang: str
    target_lang: str
    file_count: int
    sentence_pair_count: int
    aligned_link_count: int
    mapping_count: int
    source_token_types: int
    target_token_types: int
    notes: tuple[str, ...] = ()

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "lowres_lang": self.lowres_lang,
            "source_lang": self.source_lang,
            "target_lang": self.target_lang,
            "file_count": self.file_count,
            "sentence_pair_count": self.sentence_pair_count,
            "aligned_link_count": self.aligned_link_count,
            "mapping_count": self.mapping_count,
            "source_token_types": self.source_token_types,
            "target_token_types": self.target_token_types,
            "notes": list(self.notes),
        }


@dataclass(frozen=True, slots=True)
class VerbLemmaReport:
    generated_at: str
    data_root: str
    aligner_src: str
    output_dir: Path
    roots: tuple[str, ...]
    pair_summaries: tuple[PairSummary, ...]
    source_to_target_rows: tuple[MappingRow, ...]
    target_to_source_rows: tuple[MappingRow, ...]
    language_stats: dict[str, dict[str, int]]
    notes: tuple[str, ...] = ()

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "data_root": self.data_root,
            "aligner_src": self.aligner_src,
            "output_dir": str(self.output_dir),
            "roots": list(self.roots),
            "pair_summaries": [summary.to_summary_dict() for summary in self.pair_summaries],
            "source_to_target_rows": [row.to_summary_dict() for row in self.source_to_target_rows],
            "target_to_source_rows": [row.to_summary_dict() for row in self.target_to_source_rows],
            "language_stats": self.language_stats,
            "notes": list(self.notes),
        }

    def write(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "summary.json").write_text(
            json.dumps(self.to_summary_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (self.output_dir / "summary.md").write_text(self._to_markdown(), encoding="utf-8")
        self._write_tsv(self.output_dir / "source-to-target.tsv", self.source_to_target_rows)
        self._write_tsv(self.output_dir / "target-to-source.tsv", self.target_to_source_rows)
        self._write_tsv(self.output_dir / "pair-summaries.tsv", self._pair_rows())

    def _subset_for_lowres(self, lowres_lang: str, output_dir: Path) -> VerbLemmaReport | None:
        pair_summaries = tuple(summary for summary in self.pair_summaries if summary.lowres_lang == lowres_lang)
        if not pair_summaries:
            return None

        source_to_target_rows = tuple(
            row for row in self.source_to_target_rows if row.lowres_lang == lowres_lang
        )
        target_to_source_rows = tuple(
            row for row in self.target_to_source_rows if row.lowres_lang == lowres_lang
        )
        language_stats = {
            lang: dict(self.language_stats[lang])
            for lang in (lowres_lang, "hin")
            if lang in self.language_stats
        }
        notes = self.notes + (
            f"This report is a filtered {lowres_lang}-hin view of the full aligned-mapping extraction.",
        )
        return VerbLemmaReport(
            generated_at=self.generated_at,
            data_root=self.data_root,
            aligner_src=self.aligner_src,
            output_dir=output_dir,
            roots=self.roots,
            pair_summaries=pair_summaries,
            source_to_target_rows=source_to_target_rows,
            target_to_source_rows=target_to_source_rows,
            language_stats=language_stats,
            notes=notes,
        )

    def write_split_reports(self, base_dir: Path) -> tuple[Path, ...]:
        base_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for lowres_lang in LOWRES_LANGS:
            subset = self._subset_for_lowres(lowres_lang, base_dir / f"{lowres_lang}-hin")
            if subset is None:
                continue
            subset.write()
            written.append(subset.output_dir)
        return tuple(written)

    def _write_tsv(self, path: Path, rows: tuple[MappingRow, ...]) -> None:
        header = (
            "mapping_type\tlowres_lang\tsource_lang\ttarget_lang\tsource_item\t"
            "target_item\tsupport\tsource_total\ttarget_total\t"
            "confidence_source\tconfidence_target\texamples"
        )
        lines = [header]
        for row in rows:
            lines.append(
                "\t".join(
                    [
                        row.mapping_type,
                        row.lowres_lang,
                        row.source_lang,
                        row.target_lang,
                        row.source_item,
                        row.target_item,
                        str(row.support),
                        str(row.source_total),
                        str(row.target_total),
                        f"{row.confidence_source:.6f}",
                        f"{row.confidence_target:.6f}",
                        " || ".join(row.examples),
                    ]
                )
            )
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _pair_rows(self) -> tuple[MappingRow, ...]:
        rows: list[MappingRow] = []
        for summary in self.pair_summaries:
            rows.append(
                MappingRow(
                    mapping_type="pair-summary",
                    lowres_lang=summary.lowres_lang,
                    source_lang=summary.source_lang,
                    target_lang=summary.target_lang,
                    source_item="",
                    target_item="",
                    support=summary.aligned_link_count,
                    source_total=summary.sentence_pair_count,
                    target_total=summary.file_count,
                    confidence_source=0.0 if summary.sentence_pair_count == 0 else 1.0,
                    confidence_target=0.0 if summary.file_count == 0 else 1.0,
                    examples=summary.notes,
                )
            )
        return tuple(rows)

    def _to_markdown(self) -> str:
        lines = ["# Verb Lemma Mapping", ""]
        lines.append(f"Generated at: `{self.generated_at}`")
        lines.append(f"Data root: `{self.data_root}`")
        lines.append(f"Aligner src: `{self.aligner_src}`")
        lines.append(f"Output directory: `{self.output_dir}`")
        lines.append("")
        lines.append("## Language Stats")
        lines.append("")
        lines.append("| Language | Tokens | Types |")
        lines.append("|---|---:|---:|")
        for lang in sorted(self.language_stats):
            stats = self.language_stats[lang]
            lines.append(
                f"| {lang} | {stats.get('token_count', 0)} | {stats.get('type_count', 0)} |"
            )
        lines.append("")
        lines.append("## Pair Coverage")
        lines.append("")
        lines.append("| Low-res | Direction | Files | Sentence pairs | Aligned links | Mappings |")
        lines.append("|---|---|---:|---:|---:|---:|")
        for summary in self.pair_summaries:
            lines.append(
                f"| {summary.lowres_lang} | `{summary.source_lang}->{summary.target_lang}` | "
                f"{summary.file_count} | {summary.sentence_pair_count} | {summary.aligned_link_count} | "
                f"{summary.mapping_count} |"
            )
        lines.append("")
        for lowres in LOWRES_LANGS:
            lines.extend(self._language_section(lowres))
        if self.notes:
            lines.append("## Notes")
            lines.append("")
            for note in self.notes:
                lines.append(f"- {note}")
        return "\n".join(lines) + "\n"

    def _language_section(self, lowres_lang: str) -> list[str]:
        rows = [row for row in self.source_to_target_rows if row.lowres_lang == lowres_lang]
        rows_reverse = [row for row in self.target_to_source_rows if row.lowres_lang == lowres_lang]
        if not rows and not rows_reverse:
            return []

        lines = [f"## {lowres_lang.upper()} ↔ Hindi", ""]
        lines.append("### Source → Target")
        lines.append("")
        lines.extend(self._mapping_table(rows))
        lines.append("")
        lines.append("### Target → Source")
        lines.append("")
        lines.extend(self._mapping_table(rows_reverse))
        lines.append("")
        return lines

    def _mapping_table(self, rows: list[MappingRow]) -> list[str]:
        lines = [
            "| Source | Target | Support | P(target|source) | P(source|target) | Examples |",
            "|---|---|---:|---:|---:|---|",
        ]
        for row in rows[:25]:
            lines.append(
                f"| `{row.source_item}` | `{row.target_item}` | {row.support} | "
                f"{row.confidence_source:.3f} | {row.confidence_target:.3f} | "
                f"{' || '.join(row.examples)} |"
            )
        if not rows:
            lines.append("| - | - | 0 | 0.000 | 0.000 | - |")
        return lines


def discover_alignment_files(
    data_root: Path,
    roots: tuple[str, ...],
    lowres_langs: tuple[str, ...] | None = None,
) -> list[AlignmentFileSpec]:
    selected: dict[tuple[str, ...], tuple[int, AlignmentFileSpec]] = {}
    lowres_lang_filter = set(lowres_langs) if lowres_langs is not None else None
    for root_name in roots:
        root = data_root / root_name
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.A3.final")):
            if path.name.startswith("_"):
                continue
            pair = _find_pair_segment(path)
            if pair is None:
                continue
            source_lang, target_lang = pair
            if source_lang not in BRIDGE_LANGS or target_lang not in BRIDGE_LANGS:
                continue
            if source_lang == target_lang:
                continue
            lowres_lang = target_lang if source_lang == "hin" else source_lang
            if lowres_lang not in LOWRES_LANGS:
                continue
            if lowres_lang_filter is not None and lowres_lang not in lowres_lang_filter:
                continue
            canonical_relpath = _canonical_relpath(path, root)
            sym_score = 1 if any(part.endswith(".sym") for part in path.parts) or ".sym" in path.name else 0
            spec = AlignmentFileSpec(
                root=root,
                path=path,
                source_lang=source_lang,
                target_lang=target_lang,
                lowres_lang=lowres_lang,
                canonical_relpath=canonical_relpath,
            )
            key = (root_name,) + canonical_relpath
            current = selected.get(key)
            if current is None or sym_score > current[0]:
                selected[key] = (sym_score, spec)
    return sorted((item[1] for item in selected.values()), key=lambda spec: str(spec.path))


def _find_pair_segment(path: Path) -> tuple[str, str] | None:
    for part in reversed(path.parts):
        pair = _parse_pair_segment(part)
        if pair is not None:
            return pair
    return None


def _process_count_chunk(
    specs_chunk: list[AlignmentFileSpec],
    *,
    aligner_src: Path,
) -> tuple[dict[str, Counter[str]], dict[tuple[str, str], dict[str, int]]]:
    ensure_aligner_src(aligner_src)
    from bhaashik.align.formats.giza import GIZAPPA3FinalFile

    language_counts: dict[str, Counter[str]] = {lang: Counter() for lang in BRIDGE_LANGS}
    pair_stats: dict[tuple[str, str], dict[str, int]] = {}
    for spec in specs_chunk:
        giza = GIZAPPA3FinalFile(str(spec.path), "utf-8")
        if giza.read_file() != 0:
            raise RuntimeError(f"Could not read A3.final file: {spec.path}")
        file_pairs = giza.get_all_sentence_pairs()
        key = (spec.lowres_lang, f"{spec.source_lang}->{spec.target_lang}")
        stats = pair_stats.setdefault(key, _empty_pair_stats())
        stats["file_count"] += 1
        stats["sentence_pair_count"] += len(file_pairs)
        for pair in file_pairs.values():
            for source_index in range(pair.src_sentence_length):
                token = pair.get_source_unit(source_index)
                if token and _has_word_chars(token):
                    language_counts[spec.source_lang][token] += 1
            for target_index in range(1, pair.tgt_sentence_length + 1):
                token = pair.get_target_unit(target_index)
                if token and _has_word_chars(token):
                    language_counts[spec.target_lang][token] += 1
            stats["aligned_link_count"] += len(pair.get_aligned_indices_for_sentence_pair())
    for (lowres_lang, direction), stats in pair_stats.items():
        source_lang, target_lang = direction.split("->", 1)
        stats["source_token_types"] = len(language_counts[source_lang])
        stats["target_token_types"] = len(language_counts[target_lang])
    return language_counts, pair_stats


def _process_count_chunk_task(
    payload: tuple[list[AlignmentFileSpec], Path],
) -> tuple[dict[str, Counter[str]], dict[tuple[str, str], dict[str, int]]]:
    specs_chunk, aligner_src = payload
    return _process_count_chunk(specs_chunk, aligner_src=aligner_src)


def _process_mapping_chunk(
    specs_chunk: list[AlignmentFileSpec],
) -> tuple[
    Counter[tuple[str, str, str, str, str, str]],
    Counter[tuple[str, str, str, str]],
    Counter[tuple[str, str, str, str]],
    dict[tuple[str, str, str, str, str, str], list[str]],
    dict[tuple[str, str], dict[str, int]],
]:
    from bhaashik.align.formats.giza import GIZAPPA3FinalFile

    pair_counts: Counter[tuple[str, str, str, str, str, str]] = Counter()
    source_totals: Counter[tuple[str, str, str, str]] = Counter()
    target_totals: Counter[tuple[str, str, str, str]] = Counter()
    examples: dict[tuple[str, str, str, str, str, str], list[str]] = defaultdict(list)
    pair_summaries: dict[tuple[str, str], dict[str, int]] = {}

    for spec in specs_chunk:
        giza = GIZAPPA3FinalFile(str(spec.path), "utf-8")
        if giza.read_file() != 0:
            raise RuntimeError(f"Could not read A3.final file: {spec.path}")
        file_pairs = giza.get_all_sentence_pairs()
        pair_key = (spec.lowres_lang, f"{spec.source_lang}->{spec.target_lang}")
        pair_summary = pair_summaries.setdefault(pair_key, _empty_pair_stats())
        pair_summary["file_count"] += 1
        pair_summary["sentence_pair_count"] += len(file_pairs)

        for sentence_pair in file_pairs.values():
            aligned_links = sorted(
                sentence_pair.get_aligned_indices_for_sentence_pair(),
                key=lambda link: (link.first, link.second),
            )
            pair_summary["aligned_link_count"] += len(aligned_links)
            for link in aligned_links:
                source_index = link.first
                target_index = link.second
                source_token = sentence_pair.get_source_unit(source_index)
                target_token = sentence_pair.get_target_unit(target_index)
                if not source_token or not target_token:
                    continue
                if not _has_word_chars(source_token) or not _has_word_chars(target_token):
                    continue

                key = (
                    "lemma_mapping",
                    spec.lowres_lang,
                    spec.source_lang,
                    spec.target_lang,
                    source_token,
                    target_token,
                )
                pair_counts[key] += 1
                source_totals[("lemma_mapping", spec.lowres_lang, spec.source_lang, source_token)] += 1
                target_totals[("lemma_mapping", spec.lowres_lang, spec.target_lang, target_token)] += 1
                if len(examples[key]) < MAX_EXAMPLES_PER_ROW:
                    examples[key].append(
                        _short_example(
                            file_path=spec.path,
                            sentence_pair_position=sentence_pair.sentence_pair_position,
                            source_token=source_token,
                            target_token=target_token,
                        )
                    )
                pair_summary["mapping_count"] += 1

    return pair_counts, source_totals, target_totals, dict(examples), pair_summaries


def _process_mapping_chunk_task(
    specs_chunk: list[AlignmentFileSpec],
) -> tuple[
    Counter[tuple[str, str, str, str, str, str]],
    Counter[tuple[str, str, str, str]],
    Counter[tuple[str, str, str, str]],
    dict[tuple[str, str, str, str, str, str], list[str]],
    dict[tuple[str, str], dict[str, int]],
]:
    return _process_mapping_chunk(specs_chunk)


def _rows_from_accumulator(
    pair_counts: Counter[tuple[str, str, str, str, str, str]],
    source_totals: Counter[tuple[str, str, str, str]],
    target_totals: Counter[tuple[str, str, str, str]],
    examples: dict[tuple[str, str, str, str, str, str], list[str]],
    mapping_type: str,
) -> tuple[MappingRow, ...]:
    rows: list[MappingRow] = []
    for key, support in pair_counts.items():
        current_mapping_type, lowres_lang, source_lang, target_lang, source_item, target_item = key
        if current_mapping_type != mapping_type:
            continue
        source_total = source_totals[(mapping_type, lowres_lang, source_lang, source_item)]
        target_total = target_totals[(mapping_type, lowres_lang, target_lang, target_item)]
        confidence_source = 0.0 if source_total == 0 else support / source_total
        confidence_target = 0.0 if target_total == 0 else support / target_total
        rows.append(
            MappingRow(
                mapping_type=mapping_type,
                lowres_lang=lowres_lang,
                source_lang=source_lang,
                target_lang=target_lang,
                source_item=source_item,
                target_item=target_item,
                support=support,
                source_total=source_total,
                target_total=target_total,
                confidence_source=confidence_source,
                confidence_target=confidence_target,
                examples=tuple(examples[key]),
            )
        )
    rows.sort(
        key=lambda row: (
            row.lowres_lang,
            -row.support,
            -row.confidence_source,
            row.source_item,
            row.target_item,
        )
    )
    return tuple(rows)


def summarize_verb_lemma_mapping(
    *,
    data_root: Path = DEFAULT_DATA_ROOT,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    aligner_src: Path = Path(
        "/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/BhaashikPyAlign/src"
    ),
    roots: tuple[str, ...] = ("6-scheduled-all-pairs", "8-lowres-langs-to-hin", "hin-to-8-lowres-langs"),
    lowres_langs: tuple[str, ...] | None = None,
    max_workers: int = DEFAULT_MAX_WORKERS,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> VerbLemmaReport:
    specs = discover_alignment_files(data_root, roots, lowres_langs=lowres_langs)
    if not specs:
        raise RuntimeError(f"No matching .A3.final files found under {data_root}")

    language_counts, _ = build_language_counters(
        specs,
        aligner_src=aligner_src,
        max_workers=max_workers,
        chunk_size=chunk_size,
    )
    pair_counts, source_totals, target_totals, examples, pair_summaries = extract_mappings(
        specs,
        aligner_src=aligner_src,
        max_workers=max_workers,
        chunk_size=chunk_size,
    )

    source_to_target_rows = _rows_from_accumulator(
        pair_counts,
        source_totals,
        target_totals,
        examples,
        "lemma_mapping",
    )
    target_pair_counts = Counter(
        (
            "lemma_mapping",
            lowres_lang,
            target_lang,
            source_lang,
            target_item,
            source_item,
        )
        for (
            _mapping_type,
            lowres_lang,
            source_lang,
            target_lang,
            source_item,
            target_item,
        ), support in pair_counts.items()
        for _ in range(support)
    )
    target_source_totals = Counter(
        (
            "lemma_mapping",
            lowres_lang,
            target_lang,
            target_item,
        )
        for (
            _mapping_type,
            lowres_lang,
            source_lang,
            target_lang,
            source_item,
            target_item,
        ), support in pair_counts.items()
        for _ in range(support)
    )
    target_target_totals = Counter(
        (
            "lemma_mapping",
            lowres_lang,
            source_lang,
            source_item,
        )
        for (
            _mapping_type,
            lowres_lang,
            source_lang,
            target_lang,
            source_item,
            target_item,
        ), support in pair_counts.items()
        for _ in range(support)
    )
    # Reuse the same examples when reversed; they remain illustrative.
    target_to_source_rows = _rows_from_accumulator(
        target_pair_counts,
        target_source_totals,
        target_target_totals,
        {
            (
                "lemma_mapping",
                lowres_lang,
                target_lang,
                source_lang,
                target_item,
                source_item,
            ): list(reversed(example_list))
            for (
                _mapping_type,
                lowres_lang,
                source_lang,
                target_lang,
                source_item,
                target_item,
            ), example_list in examples.items()
        },
        "lemma_mapping",
    )

    pair_summaries_tuple = tuple(
        PairSummary(
            lowres_lang=lowres_lang,
            source_lang=direction.split("->", 1)[0],
            target_lang=direction.split("->", 1)[1],
            file_count=stats["file_count"],
            sentence_pair_count=stats["sentence_pair_count"],
            aligned_link_count=stats["aligned_link_count"],
            mapping_count=stats["mapping_count"],
            source_token_types=stats["source_token_types"],
            target_token_types=stats["target_token_types"],
        )
        for (lowres_lang, direction), stats in sorted(pair_summaries.items())
    )

    language_stats = {
        lang: {
            "token_count": sum(language_counts[lang].values()),
            "type_count": len(language_counts[lang]),
        }
        for lang in BRIDGE_LANGS
    }
    return VerbLemmaReport(
        generated_at=datetime.now(timezone.utc).isoformat(),
        data_root=str(data_root),
        aligner_src=str(aligner_src),
        output_dir=output_dir,
        roots=roots,
        pair_summaries=pair_summaries_tuple,
        source_to_target_rows=source_to_target_rows,
        target_to_source_rows=target_to_source_rows,
        language_stats=language_stats,
        notes=(
            "The selected alignment files are treated as verb-lemma evidence alignments.",
            "Confidence values are computed in both directions from the same pair counts.",
            "The selected alignment files were deduplicated within each root by preferring '.sym' variants when available.",
        ),
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Extract bidirectional verb-lemma correspondences from A3.final evidence alignments "
            "for Bhojpuri, Maithili, and Magahi."
        )
    )
    parser.add_argument(
        "--data-root",
        type=Path,
        default=DEFAULT_DATA_ROOT,
        help="Root directory containing the word-aligned evidence corpus.",
    )
    parser.add_argument(
        "--aligner-src",
        type=Path,
        default=Path(
            "/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/BhaashikPyAlign/src"
        ),
        help="Path to BhaashikPyAlign/src so the A3.final reader API can be imported.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory where summary.json, summary.md, and TSV tables will be written.",
    )
    parser.add_argument(
        "--aligned-mappings-dir",
        type=Path,
        default=Path("reports/aligned-mappings"),
        help="Base directory where per-language-pair reports will be written.",
    )
    parser.add_argument(
        "--roots",
        nargs="+",
        default=list(("6-scheduled-all-pairs", "8-lowres-langs-to-hin", "hin-to-8-lowres-langs")),
        help="Aligned-data roots to scan under the data root.",
    )
    parser.add_argument(
        "--lowres-langs",
        nargs="+",
        choices=list(LOWRES_LANGS),
        default=list(LOWRES_LANGS),
        help="Lowres languages to include in the extraction.",
    )
    parser.add_argument(
        "--max-workers",
        type=int,
        default=DEFAULT_MAX_WORKERS,
        help="Maximum worker processes used while parsing alignment files.",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=DEFAULT_CHUNK_SIZE,
        help="Number of alignment files assigned to each worker chunk.",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    report = summarize_verb_lemma_mapping(
        data_root=args.data_root,
        output_dir=args.output_dir,
        aligner_src=args.aligner_src,
        roots=tuple(args.roots),
        lowres_langs=tuple(args.lowres_langs) if args.lowres_langs else None,
        max_workers=args.max_workers,
        chunk_size=args.chunk_size,
    )
    report.write()
    report.write_split_reports(args.aligned_mappings_dir)
    print(json.dumps(report.to_summary_dict(), indent=2, ensure_ascii=False))


def build_language_counters(
    specs: list[AlignmentFileSpec],
    *,
    aligner_src: Path,
    max_workers: int = DEFAULT_MAX_WORKERS,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> tuple[dict[str, Counter[str]], dict[tuple[str, str], dict[str, int]]]:
    language_counts: dict[str, Counter[str]] = {lang: Counter() for lang in BRIDGE_LANGS}
    pair_stats: dict[tuple[str, str], dict[str, int]] = {}
    seen_files: set[Path] = set()
    unique_specs = [spec for spec in specs if not (spec.path in seen_files or seen_files.add(spec.path))]
    chunks = _chunked(unique_specs, chunk_size)
    if max_workers <= 1 or len(chunks) == 1:
        results = [_process_count_chunk(chunk, aligner_src=aligner_src) for chunk in chunks]
    else:
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            results = list(executor.map(_process_count_chunk_task, ((chunk, aligner_src) for chunk in chunks)))
    for chunk_language_counts, chunk_pair_stats in results:
        _merge_language_counts(language_counts, chunk_language_counts)
        _merge_pair_stats(pair_stats, chunk_pair_stats)
    for (lowres_lang, direction), stats in pair_stats.items():
        source_lang, target_lang = direction.split("->", 1)
        stats["source_token_types"] = len(language_counts[source_lang])
        stats["target_token_types"] = len(language_counts[target_lang])
    return language_counts, pair_stats


def extract_mappings(
    specs: list[AlignmentFileSpec],
    *,
    aligner_src: Path,
    max_workers: int = DEFAULT_MAX_WORKERS,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> tuple[
    Counter[tuple[str, str, str, str, str, str]],
    Counter[tuple[str, str, str, str]],
    Counter[tuple[str, str, str, str]],
    dict[tuple[str, str, str, str, str, str], list[str]],
    dict[tuple[str, str], dict[str, int]],
]:
    ensure_aligner_src(aligner_src)
    accum_pair_counts: Counter[tuple[str, str, str, str, str, str]] = Counter()
    accum_source_totals: Counter[tuple[str, str, str, str]] = Counter()
    accum_target_totals: Counter[tuple[str, str, str, str]] = Counter()
    accum_examples: dict[tuple[str, str, str, str, str, str], list[str]] = defaultdict(list)
    accum_pair_summaries: dict[tuple[str, str], dict[str, int]] = {}

    chunks = _chunked(specs, chunk_size)
    if max_workers <= 1 or len(chunks) == 1:
        results = [_process_mapping_chunk(chunk) for chunk in chunks]
    else:
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            results = list(executor.map(_process_mapping_chunk_task, chunks))

    for pair_counts, source_totals, target_totals, examples, pair_summaries in results:
        accum_pair_counts.update(pair_counts)
        accum_source_totals.update(source_totals)
        accum_target_totals.update(target_totals)
        for key, values in examples.items():
            if len(accum_examples[key]) < MAX_EXAMPLES_PER_ROW:
                remaining = MAX_EXAMPLES_PER_ROW - len(accum_examples[key])
                accum_examples[key].extend(values[:remaining])
        for key, stats in pair_summaries.items():
            bucket = accum_pair_summaries.setdefault(key, _empty_pair_stats())
            for stat_name, value in stats.items():
                bucket[stat_name] += value

    return accum_pair_counts, accum_source_totals, accum_target_totals, accum_examples, accum_pair_summaries


if __name__ == "__main__":  # pragma: no cover - script entry point
    main()
