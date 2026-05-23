from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import argparse
import json
from pathlib import Path
from typing import Any, Iterable
from datetime import datetime, timezone

from bhaashik.morph.io.paradigms import DotPFormatParadigmReader
from bhaashik.morph.reports.morphology_summary import SlotValueSummary


PARADIGM_FAMILIES = (
    "verb_and_aux",
    "pronoun_and_deixis",
    "adjective",
    "noun",
    "adverb",
    "postposition",
    "conjunction",
    "interjection",
    "other",
)


@dataclass(frozen=True, slots=True)
class ParadigmFileSummary:
    path: str
    category_name: str
    family: str
    block_count: int
    form_line_count: int
    surface_variant_count: int
    lemma_examples: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ParadigmFamilySummary:
    family: str
    file_count: int
    block_count: int
    form_line_count: int
    surface_variant_count: int
    categories: tuple[str, ...] = ()

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "file_count": self.file_count,
            "block_count": self.block_count,
            "form_line_count": self.form_line_count,
            "surface_variant_count": self.surface_variant_count,
            "categories": list(self.categories),
        }


@dataclass(frozen=True, slots=True)
class ParadigmLanguageSummary:
    language: str
    source_root: str
    file_count: int
    category_count: int
    block_count: int
    form_line_count: int
    surface_variant_count: int
    files: tuple[ParadigmFileSummary, ...]
    family_inventories: dict[str, ParadigmFamilySummary]
    top_categories: tuple[SlotValueSummary, ...]
    notes: tuple[str, ...] = ()

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "source_root": self.source_root,
            "file_count": self.file_count,
            "category_count": self.category_count,
            "block_count": self.block_count,
            "form_line_count": self.form_line_count,
            "surface_variant_count": self.surface_variant_count,
            "files": [
                {
                    "path": file_summary.path,
                    "category_name": file_summary.category_name,
                    "family": file_summary.family,
                    "block_count": file_summary.block_count,
                    "form_line_count": file_summary.form_line_count,
                    "surface_variant_count": file_summary.surface_variant_count,
                    "lemma_examples": list(file_summary.lemma_examples),
                }
                for file_summary in self.files
            ],
            "family_inventories": {
                family: family_summary.to_summary_dict()
                for family, family_summary in self.family_inventories.items()
            },
            "top_categories": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.top_categories
            ],
            "notes": list(self.notes),
        }


@dataclass(frozen=True, slots=True)
class SharedCategorySummary:
    category: str
    block_count: int
    languages: tuple[str, ...]
    surface_variant_count: int

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "block_count": self.block_count,
            "languages": list(self.languages),
            "surface_variant_count": self.surface_variant_count,
        }


@dataclass(frozen=True, slots=True)
class ParadigmAggregateSummary:
    language_count: int
    file_count: int
    category_count: int
    block_count: int
    form_line_count: int
    surface_variant_count: int
    family_inventories: dict[str, ParadigmFamilySummary]
    shared_categories: tuple[SharedCategorySummary, ...]
    top_categories: tuple[SlotValueSummary, ...]
    notes: tuple[str, ...] = ()

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "language_count": self.language_count,
            "file_count": self.file_count,
            "category_count": self.category_count,
            "block_count": self.block_count,
            "form_line_count": self.form_line_count,
            "surface_variant_count": self.surface_variant_count,
            "family_inventories": {
                family: family_summary.to_summary_dict()
                for family, family_summary in self.family_inventories.items()
            },
            "shared_categories": [
                shared.to_summary_dict() for shared in self.shared_categories
            ],
            "top_categories": [
                {
                    "value": value.value,
                    "count": value.count,
                    "examples": list(value.examples),
                }
                for value in self.top_categories
            ],
            "notes": list(self.notes),
        }


@dataclass(frozen=True, slots=True)
class ParadigmSummaryReport:
    notation: str
    generated_at: str
    output_dir: Path
    languages: tuple[ParadigmLanguageSummary, ...]
    aggregate: ParadigmAggregateSummary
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
        lines: list[str] = ["# Paradigm Summary", ""]
        lines.append(f"Notation: `{self.notation}`")
        lines.append(f"Generated at: `{self.generated_at}`")
        lines.append(f"Output directory: `{self.output_dir}`")
        lines.append("")
        lines.append("## Overview")
        lines.append("")
        lines.append("| Language | Files | Categories | Blocks | Form lines | Surface variants |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        for language in self.languages:
            lines.append(
                f"| {language.language} | {language.file_count} | {language.category_count} | "
                f"{language.block_count} | {language.form_line_count} | {language.surface_variant_count} |"
            )
        lines.append("")
        lines.append("## Cross-Language Comparison")
        lines.append("")
        lines.append(f"Language count: {self.aggregate.language_count}")
        lines.append(f"Files: {self.aggregate.file_count}")
        lines.append(f"Categories: {self.aggregate.category_count}")
        lines.append(f"Paradigm blocks: {self.aggregate.block_count}")
        lines.append(f"Form lines: {self.aggregate.form_line_count}")
        lines.append(f"Surface variants: {self.aggregate.surface_variant_count}")
        lines.append("")
        lines.append("### Family Breakdown")
        lines.append("")
        lines.append("| Family | Files | Blocks | Form lines | Surface variants | Categories |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for family in PARADIGM_FAMILIES:
            family_summary = self.aggregate.family_inventories.get(family)
            if family_summary is None:
                continue
            categories = ", ".join(family_summary.categories) if family_summary.categories else "-"
            lines.append(
                f"| {family} | {family_summary.file_count} | {family_summary.block_count} | "
                f"{family_summary.form_line_count} | {family_summary.surface_variant_count} | {categories} |"
            )
        lines.append("")
        if self.aggregate.shared_categories:
            lines.append("### Shared Categories")
            lines.append("")
            lines.append("| Category | Blocks | Languages | Surface variants |")
            lines.append("|---|---:|---|---:|")
            for shared in self.aggregate.shared_categories:
                lines.append(
                    f"| `{shared.category}` | {shared.block_count} | "
                    f"{', '.join(shared.languages)} | {shared.surface_variant_count} |"
                )
            lines.append("")
        lines.append("### Top Categories")
        lines.append("")
        lines.extend(self._value_table(self.aggregate.top_categories))
        lines.append("")
        if self.include_language_sections:
            for language in self.languages:
                lines.extend(self._language_markdown(language))
        return "\n".join(lines) + "\n"

    def _language_markdown(self, language: ParadigmLanguageSummary) -> list[str]:
        lines: list[str] = [f"## {language.language}", ""]
        lines.append(f"Source root: `{language.source_root}`")
        lines.append(f"Files: {language.file_count}")
        lines.append(f"Categories: {language.category_count}")
        lines.append(f"Paradigm blocks: {language.block_count}")
        lines.append(f"Form lines: {language.form_line_count}")
        lines.append(f"Surface variants: {language.surface_variant_count}")
        lines.append("")
        lines.append("### Family Breakdown")
        lines.append("")
        lines.append("| Family | Blocks | Form lines | Surface variants | Categories |")
        lines.append("|---|---:|---:|---:|---|")
        for family in PARADIGM_FAMILIES:
            family_summary = language.family_inventories.get(family)
            if family_summary is None:
                continue
            categories = ", ".join(family_summary.categories) if family_summary.categories else "-"
            lines.append(
                f"| {family} | {family_summary.block_count} | {family_summary.form_line_count} | "
                f"{family_summary.surface_variant_count} | {categories} |"
            )
        lines.append("")
        lines.append("### Top Categories")
        lines.append("")
        lines.extend(self._value_table(language.top_categories))
        lines.append("")
        lines.append("### Files")
        lines.append("")
        lines.append("| File | Category | Family | Blocks | Form lines | Surface variants | Lemma examples |")
        lines.append("|---|---|---|---:|---:|---:|---|")
        for file_summary in language.files:
            examples = ", ".join(file_summary.lemma_examples) if file_summary.lemma_examples else "-"
            lines.append(
                f"| `{file_summary.path}` | {file_summary.category_name} | {file_summary.family} | "
                f"{file_summary.block_count} | {file_summary.form_line_count} | "
                f"{file_summary.surface_variant_count} | {examples} |"
            )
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


def summarize_paradigm_morphology(
    *,
    input_root: Path,
    languages: Iterable[str],
    output_dir: Path,
    top_n: int = 15,
    example_limit: int = 3,
    aggregate_only: bool = False,
) -> ParadigmSummaryReport:
    language_summaries = tuple(
        _summarize_language(
            language=language,
            source_root=input_root / language,
            top_n=top_n,
            example_limit=example_limit,
        )
        for language in languages
    )
    aggregate = _summarize_aggregate(language_summaries, top_n=top_n)
    report = ParadigmSummaryReport(
        notation="custom-paradigms",
        generated_at=datetime.now(timezone.utc).isoformat(),
        output_dir=output_dir,
        languages=language_summaries,
        aggregate=aggregate,
        include_language_sections=not aggregate_only,
    )
    report.write()
    return report


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Summarize .p paradigm files for language trees.")
    parser.add_argument(
        "--input-root",
        type=Path,
        default=Path("input/paradigms"),
        help="Root directory containing language subdirectories with .p files",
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
        default=Path("reports/morphology-summary/paradigms/latest"),
        help="Directory where the summary should be written",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=15,
        help="Number of top values to keep for categories and family examples",
    )
    parser.add_argument(
        "--example-limit",
        type=int,
        default=3,
        help="Maximum number of lemma examples to keep per file",
    )
    parser.add_argument(
        "--aggregate-only",
        action="store_true",
        help="Write only the corpus-wide comparison summary and omit per-language sections",
    )
    args = parser.parse_args(argv)

    report = summarize_paradigm_morphology(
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
) -> ParadigmLanguageSummary:
    if not source_root.exists():
        raise FileNotFoundError(f"Language root does not exist: {source_root}")

    file_summaries: list[ParadigmFileSummary] = []
    category_counter: Counter[str] = Counter()
    category_examples: dict[str, list[str]] = defaultdict(list)
    family_files: dict[str, list[ParadigmFileSummary]] = defaultdict(list)
    family_category_counter: dict[str, Counter[str]] = {family: Counter() for family in PARADIGM_FAMILIES}
    family_block_counter: dict[str, int] = {family: 0 for family in PARADIGM_FAMILIES}
    family_form_counter: dict[str, int] = {family: 0 for family in PARADIGM_FAMILIES}
    family_surface_counter: dict[str, int] = {family: 0 for family in PARADIGM_FAMILIES}

    total_block_count = 0
    total_form_line_count = 0
    total_surface_variant_count = 0

    reader = DotPFormatParadigmReader()

    for path in sorted(source_root.rglob("*.p")):
        if not path.is_file():
            continue

        lines = [line.strip() for line in path.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip()]
        if len(lines) < 2:
            continue

        category_name = lines[0]
        num_forms = _detect_num_forms(lines)
        category = reader.read_paradigm_category(path, num_forms)
        block_count = len(category.paradigms)
        form_line_count = sum(len(paradigm.word_forms) for paradigm in category.paradigms)
        surface_variant_count = sum(
            word_form.variant_count
            for paradigm in category.paradigms
            for word_form in paradigm.word_forms
        )
        lemma_examples = tuple(
            paradigm.lemma.lemma_string
            for paradigm in category.paradigms[:example_limit]
            if paradigm.lemma.lemma_string
        )
        family = _classify_category(category_name)

        summary = ParadigmFileSummary(
            path=str(path.relative_to(source_root)),
            category_name=category_name,
            family=family,
            block_count=block_count,
            form_line_count=form_line_count,
            surface_variant_count=surface_variant_count,
            lemma_examples=lemma_examples,
        )
        file_summaries.append(summary)
        category_counter[category_name] += block_count
        _remember_example(category_examples, category_name, category_name, example_limit)
        family_files[family].append(summary)
        family_category_counter[family][category_name] += block_count
        family_block_counter[family] += block_count
        family_form_counter[family] += form_line_count
        family_surface_counter[family] += surface_variant_count

        total_block_count += block_count
        total_form_line_count += form_line_count
        total_surface_variant_count += surface_variant_count

    family_inventories = {
        family: ParadigmFamilySummary(
            family=family,
            file_count=len(items),
            block_count=family_block_counter[family],
            form_line_count=family_form_counter[family],
            surface_variant_count=family_surface_counter[family],
            categories=tuple(
                category
                for category, _ in sorted(
                    family_category_counter[family].items(),
                    key=lambda item: (-item[1], item[0]),
                )[:top_n]
            ),
        )
        for family, items in family_files.items()
        if items
    }
    top_categories = tuple(
        SlotValueSummary(
            value=category,
            count=count,
            examples=tuple(category_examples.get(category, [])),
        )
        for category, count in sorted(category_counter.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    )

    notes: list[str] = []
    if total_block_count == 0:
        notes.append("No .p paradigm blocks were found.")
    else:
        notes.append("Counts are derived from the .p paradigm templates under the language directory.")
        notes.append("Verb and auxiliary paradigms are grouped under verb_and_aux; pronouns and deictics are grouped together.")

    return ParadigmLanguageSummary(
        language=language,
        source_root=str(source_root),
        file_count=len(file_summaries),
        category_count=len(file_summaries),
        block_count=total_block_count,
        form_line_count=total_form_line_count,
        surface_variant_count=total_surface_variant_count,
        files=tuple(file_summaries),
        family_inventories=family_inventories,
        top_categories=top_categories,
        notes=tuple(notes),
    )


def _summarize_aggregate(
    languages: tuple[ParadigmLanguageSummary, ...],
    *,
    top_n: int,
) -> ParadigmAggregateSummary:
    file_count = sum(language.file_count for language in languages)
    category_count = sum(language.category_count for language in languages)
    block_count = sum(language.block_count for language in languages)
    form_line_count = sum(language.form_line_count for language in languages)
    surface_variant_count = sum(language.surface_variant_count for language in languages)

    category_languages: dict[str, set[str]] = defaultdict(set)
    category_block_counts: Counter[str] = Counter()
    category_surface_counts: Counter[str] = Counter()
    family_block_counter: dict[str, int] = {family: 0 for family in PARADIGM_FAMILIES}
    family_form_counter: dict[str, int] = {family: 0 for family in PARADIGM_FAMILIES}
    family_surface_counter: dict[str, int] = {family: 0 for family in PARADIGM_FAMILIES}
    family_category_counter: dict[str, Counter[str]] = {family: Counter() for family in PARADIGM_FAMILIES}

    for language in languages:
        for file_summary in language.files:
            category_languages[file_summary.category_name].add(language.language)
            category_block_counts[file_summary.category_name] += file_summary.block_count
            category_surface_counts[file_summary.category_name] += file_summary.surface_variant_count
            family_block_counter[file_summary.family] += file_summary.block_count
            family_form_counter[file_summary.family] += file_summary.form_line_count
            family_surface_counter[file_summary.family] += file_summary.surface_variant_count
            family_category_counter[file_summary.family][file_summary.category_name] += file_summary.block_count

    shared_categories = tuple(
        SharedCategorySummary(
            category=category,
            block_count=block_count,
            languages=tuple(sorted(category_languages[category])),
            surface_variant_count=category_surface_counts[category],
        )
        for category, block_count in sorted(
            category_block_counts.items(),
            key=lambda item: (-len(category_languages[item[0]]), -item[1], item[0]),
        )
        if len(category_languages[category]) >= 2
    )[:top_n]

    family_inventories = {
        family: ParadigmFamilySummary(
            family=family,
            file_count=sum(1 for language in languages for file_summary in language.files if file_summary.family == family),
            block_count=family_block_counter[family],
            form_line_count=family_form_counter[family],
            surface_variant_count=family_surface_counter[family],
            categories=tuple(
                category
                for category, _ in sorted(
                    family_category_counter[family].items(),
                    key=lambda item: (-item[1], item[0]),
                )[:top_n]
            ),
        )
        for family in PARADIGM_FAMILIES
        if family_block_counter[family] > 0
    }

    top_categories = tuple(
        SlotValueSummary(
            value=category,
            count=count,
            examples=(category,),
        )
        for category, count in sorted(category_block_counts.items(), key=lambda item: (-item[1], item[0]))[:top_n]
    )

    notes = []
    if languages:
        notes.append("Counts are aggregated from the .p paradigm templates in each language directory.")
        notes.append("The verb_and_aux family groups verbs, auxiliaries, and related verbal periphrases.")
        notes.append("Pronoun and deixis templates are reported together because they function as closed-class morphology.")

    return ParadigmAggregateSummary(
        language_count=len(languages),
        file_count=file_count,
        category_count=category_count,
        block_count=block_count,
        form_line_count=form_line_count,
        surface_variant_count=surface_variant_count,
        family_inventories=family_inventories,
        shared_categories=shared_categories,
        top_categories=top_categories,
        notes=tuple(notes),
    )


def _detect_num_forms(lines: list[str]) -> int:
    payload = lines[1:]
    candidates = [n for n in range(1, 25) if len(payload) % (n + 1) == 0]
    if not candidates:
        return 1

    def score(candidate: int) -> tuple[int, int]:
        score_value = 0
        for index in range(0, len(payload), candidate + 1):
            block = payload[index : index + candidate + 1]
            lemma = block[0]
            forms = block[1:]
            score_value += 3 if "/" not in lemma else -4
            score_value += sum(2 if "/" in form else -1 for form in forms)
        return score_value, -candidate

    return max(candidates, key=score)


def _classify_category(category_name: str) -> str:
    if category_name.startswith(("Pro_", "Dexis_")):
        return "pronoun_and_deixis"
    if category_name in {"Parsarg", "Post_ptn"}:
        return "postposition"
    if category_name == "Advrb" or category_name.startswith("Adv_"):
        return "adverb"
    if category_name == "Conjctn":
        return "conjunction"
    if category_name == "Intrjctn":
        return "interjection"
    if category_name.startswith("Adj_"):
        return "adjective"
    if category_name.startswith("Noun_"):
        return "noun"
    if category_name == "Root":
        return "verb_and_aux"
    if any(
        category_name.startswith(prefix)
        for prefix in (
            "PstPerf",
            "Pres_Prog",
            "Pres_Prtcpl",
            "Future",
            "Gerund",
            "Infinitive",
            "Optative",
            "RaRTI",
            "rahala",
            "Asp_",
        )
    ) or "Aux" in category_name or category_name.startswith("hE"):
        return "verb_and_aux"
    return "other"


def _remember_example(
    examples: dict[str, list[str]],
    key: str,
    value: str,
    example_limit: int,
) -> None:
    bucket = examples.setdefault(key, [])
    if value in bucket or len(bucket) >= example_limit:
        return
    bucket.append(value)
