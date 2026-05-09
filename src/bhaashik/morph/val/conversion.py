from __future__ import annotations

from dataclasses import dataclass
import argparse
import json
from pathlib import Path
from typing import Any

from bhaashik.morph.notation import (
    convert_custom_record_to_hindi_monodix,
    convert_feature_record_to_hindi_monodix,
    convert_hindi_monodix_tags_to_features,
    extract_custom_records,
    extract_hindi_monodix_bundles,
    extract_hindi_monodix_tagset,
    load_notation_mapping,
)
from bhaashik.morph.util.mappings import load_mapping
from bhaashik.morph.workflows.unimorph_export import build_unimorph_mapper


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


@dataclass(frozen=True, slots=True)
class ValidationRow:
    index: int
    source: Any
    intermediate: Any
    roundtrip: Any
    exact: bool
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ConversionValidationCaseReport:
    name: str
    slug: str
    source_count: int
    exact_match_count: int
    mismatch_count: int
    expected_lossy: bool
    output_json: Path
    output_jsonl: Path
    rows: tuple[ValidationRow, ...]
    sample_mismatches: tuple[ValidationRow, ...]
    notes: tuple[str, ...] = ()

    @property
    def exact_match_rate(self) -> float:
        if not self.source_count:
            return 1.0
        return self.exact_match_count / self.source_count

    def to_summary_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "slug": self.slug,
            "source_count": self.source_count,
            "exact_match_count": self.exact_match_count,
            "mismatch_count": self.mismatch_count,
            "exact_match_rate": self.exact_match_rate,
            "expected_lossy": self.expected_lossy,
            "notes": list(self.notes),
            "output_json": str(self.output_json),
            "output_jsonl": str(self.output_jsonl),
            "row_count": len(self.rows),
            "sample_mismatches": [
                {
                    "index": row.index,
                    "source": row.source,
                    "intermediate": row.intermediate,
                    "roundtrip": row.roundtrip,
                    "exact": row.exact,
                    "notes": list(row.notes),
                }
                for row in self.sample_mismatches
            ],
        }


@dataclass(frozen=True, slots=True)
class ConversionValidationSuiteReport:
    output_dir: Path
    cases: tuple[ConversionValidationCaseReport, ...]

    def to_summary_dict(self) -> dict[str, object]:
        return {
            "output_dir": str(self.output_dir),
            "cases": [case.to_summary_dict() for case in self.cases],
        }

    def write(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        summary_json = self.output_dir / "summary.json"
        summary_md = self.output_dir / "summary.md"
        summary_json.write_text(
            json.dumps(self.to_summary_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        summary_md.write_text(self._to_markdown(), encoding="utf-8")
        for case in self.cases:
            _write_case_outputs(case)

    def _to_markdown(self) -> str:
        lines = ["# Conversion Validation Summary", ""]
        lines.append(f"Output directory: `{self.output_dir}`")
        lines.append("")
        lines.append("| Case | Exact | Total | Rate | Lossy |")
        lines.append("|---|---:|---:|---:|---|")
        for case in self.cases:
            lines.append(
                f"| {case.name} | {case.exact_match_count} | {case.source_count} | "
                f"{case.exact_match_rate:.2%} | {'yes' if case.expected_lossy else 'no'} |"
            )
        lines.append("")
        lines.append("Results are written to the `conversion-validation/` tree so future validation runs")
        lines.append("can be compared or archived alongside the repo.")
        return "\n".join(lines) + "\n"


def run_conversion_validation_suite(
    *,
    custom_source: Path,
    hindi_dix: Path,
    custom_to_hindi_mapping: Path,
    hindi_to_ud_mapping: Path,
    ud_to_hindi_mapping: Path,
    unimorph_mapping: Path,
    output_dir: Path = Path("conversion-validation/latest"),
    sample_limit: int = 10,
) -> ConversionValidationSuiteReport:
    tagset = extract_hindi_monodix_tagset(hindi_dix)
    custom_mapping = load_notation_mapping(custom_to_hindi_mapping)
    hindi_to_ud = load_notation_mapping(hindi_to_ud_mapping)
    ud_to_hindi = load_notation_mapping(ud_to_hindi_mapping)
    unimorph_spec = load_mapping(unimorph_mapping)

    custom_records = extract_custom_records(custom_source.read_text(encoding="utf-8"))
    hindi_bundles = extract_hindi_monodix_bundles(hindi_dix)
    reverse_custom_mapping = _build_reverse_custom_mapping(custom_mapping)
    unimorph_mapper = build_unimorph_mapper(unimorph_mapping)

    cases = (
        _validate_custom_to_hindi_to_custom(
            custom_records,
            custom_mapping,
            reverse_custom_mapping,
            tagset,
            sample_limit=sample_limit,
            output_dir=output_dir,
        ),
        _validate_hindi_to_custom_to_hindi(
            hindi_bundles,
            custom_mapping,
            reverse_custom_mapping,
            tagset,
            sample_limit=sample_limit,
            output_dir=output_dir,
        ),
        _validate_hindi_to_ud_unimorph_to_hindi(
            hindi_bundles,
            hindi_to_ud,
            ud_to_hindi,
            unimorph_mapper,
            tagset,
            sample_limit=sample_limit,
            output_dir=output_dir,
        ),
        _validate_ud_unimorph_to_hindi_to_ud_unimorph(
            hindi_bundles,
            hindi_to_ud,
            ud_to_hindi,
            unimorph_spec,
            tagset,
            sample_limit=sample_limit,
            output_dir=output_dir,
        ),
        _validate_custom_to_ud_unimorph_to_custom(
            custom_records,
            custom_mapping,
            reverse_custom_mapping,
            hindi_to_ud,
            ud_to_hindi,
            unimorph_mapper,
            tagset,
            sample_limit=sample_limit,
            output_dir=output_dir,
        ),
    )

    suite = ConversionValidationSuiteReport(output_dir=output_dir, cases=cases)
    suite.write()
    return suite


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run conversion round-trip validations.")
    parser.add_argument(
        "--custom-source",
        type=Path,
        default=Path("tests/fixtures/sample_af_input.txt"),
        help="Custom AF-style source file",
    )
    parser.add_argument(
        "--hindi-dix",
        type=Path,
        default=Path("input/hindi/apertium-hin.hin.dix"),
        help="Verified Hindi monodix .dix file",
    )
    parser.add_argument(
        "--custom-to-hindi",
        type=Path,
        default=Path("mappings/CustomToHindiMonodix.toml"),
        help="Custom monodix to Hindi monodix mapping",
    )
    parser.add_argument(
        "--hindi-to-ud",
        type=Path,
        default=Path("mappings/HindiMonodixToUD.toml"),
        help="Hindi monodix to UD mapping",
    )
    parser.add_argument(
        "--ud-to-hindi",
        type=Path,
        default=Path("mappings/UDToHindiMonodix.toml"),
        help="UD to Hindi monodix mapping",
    )
    parser.add_argument(
        "--unimorph-mapping",
        type=Path,
        default=Path("mappings/HindiUniMorph.toml"),
        help="Hindi-specific UniMorph label preset",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("conversion-validation/latest"),
        help="Directory where validation reports should be written",
    )
    parser.add_argument(
        "--sample-limit",
        type=int,
        default=10,
        help="Maximum number of mismatch samples to store per case",
    )
    args = parser.parse_args(argv)

    suite = run_conversion_validation_suite(
        custom_source=args.custom_source,
        hindi_dix=args.hindi_dix,
        custom_to_hindi_mapping=args.custom_to_hindi,
        hindi_to_ud_mapping=args.hindi_to_ud,
        ud_to_hindi_mapping=args.ud_to_hindi,
        unimorph_mapping=args.unimorph_mapping,
        output_dir=args.output_dir,
        sample_limit=args.sample_limit,
    )
    print(json.dumps(suite.to_summary_dict(), indent=2, ensure_ascii=False))


def _validate_custom_to_hindi_to_custom(
    custom_records: list[dict[str, str]],
    custom_mapping: dict,
    reverse_custom_mapping: dict,
    tagset,
    *,
    sample_limit: int,
    output_dir: Path,
) -> ConversionValidationCaseReport:
    rows: list[ValidationRow] = []
    samples: list[ValidationRow] = []
    exact = 0
    for index, record in enumerate(custom_records):
        source = _canonical_custom_record(record)
        hindi_result = convert_custom_record_to_hindi_monodix(record, custom_mapping, tagset=tagset)
        roundtrip = _canonical_custom_record(
            convert_hindi_monodix_tags_to_features(hindi_result.tags, reverse_custom_mapping).features
        )
        is_exact = source == roundtrip
        exact += int(is_exact)
        notes = _notes_from_conversion(hindi_result.unknown, hindi_result.invalid_tags)
        row = ValidationRow(index=index, source=source, intermediate=list(hindi_result.tags), roundtrip=roundtrip, exact=is_exact, notes=notes)
        rows.append(row)
        if not is_exact and len(samples) < sample_limit:
            samples.append(row)
    return _build_case_report(
        name="Custom monodix -> Hindi monodix -> custom monodix",
        slug="custom-to-hindi-to-custom",
        source_count=len(custom_records),
        exact_count=exact,
        rows=rows,
        sample_rows=samples,
        expected_lossy=False,
        output_dir=output_dir,
    )


def _validate_hindi_to_custom_to_hindi(
    hindi_bundles: list[list[str]],
    custom_mapping: dict,
    reverse_custom_mapping: dict,
    tagset,
    *,
    sample_limit: int,
    output_dir: Path,
) -> ConversionValidationCaseReport:
    rows: list[ValidationRow] = []
    samples: list[ValidationRow] = []
    exact = 0
    for index, tags in enumerate(hindi_bundles):
        source = list(tags)
        custom_record = _canonical_custom_record(
            convert_hindi_monodix_tags_to_features(tags, reverse_custom_mapping).features
        )
        forward = convert_custom_record_to_hindi_monodix(custom_record, custom_mapping, tagset=tagset)
        roundtrip = list(forward.tags)
        is_exact = source == roundtrip
        exact += int(is_exact)
        notes = _notes_from_conversion(forward.unknown, forward.invalid_tags)
        row = ValidationRow(index=index, source=source, intermediate=custom_record, roundtrip=roundtrip, exact=is_exact, notes=notes)
        rows.append(row)
        if not is_exact and len(samples) < sample_limit:
            samples.append(row)
    return _build_case_report(
        name="Hindi monodix -> custom monodix -> Hindi monodix",
        slug="hindi-to-custom-to-hindi",
        source_count=len(hindi_bundles),
        exact_count=exact,
        rows=rows,
        sample_rows=samples,
        expected_lossy=False,
        output_dir=output_dir,
    )


def _validate_hindi_to_ud_unimorph_to_hindi(
    hindi_bundles: list[list[str]],
    hindi_to_ud: dict,
    ud_to_hindi: dict,
    unimorph_mapper,
    tagset,
    *,
    sample_limit: int,
    output_dir: Path,
) -> ConversionValidationCaseReport:
    rows: list[ValidationRow] = []
    samples: list[ValidationRow] = []
    exact = 0
    for index, tags in enumerate(hindi_bundles):
        source = list(tags)
        ud_features = convert_hindi_monodix_tags_to_features(tags, hindi_to_ud).features
        unimorph_features = _serialize_unimorph_features(ud_features, unimorph_mapper)
        roundtrip_ud = _parse_unimorph_bundle(unimorph_features)
        hindi_roundtrip = convert_feature_record_to_hindi_monodix(roundtrip_ud, ud_to_hindi, tagset=tagset)
        roundtrip = list(hindi_roundtrip.tags)
        is_exact = source == roundtrip
        exact += int(is_exact)
        notes = _notes_from_conversion((), hindi_roundtrip.invalid_tags)
        row = ValidationRow(index=index, source=source, intermediate=roundtrip_ud, roundtrip=roundtrip, exact=is_exact, notes=notes)
        rows.append(row)
        if not is_exact and len(samples) < sample_limit:
            samples.append(row)
    return _build_case_report(
        name="Hindi monodix -> UD/UniMorph -> Hindi monodix",
        slug="hindi-to-ud-unimorph-to-hindi",
        source_count=len(hindi_bundles),
        exact_count=exact,
        rows=rows,
        sample_rows=samples,
        expected_lossy=True,
        output_dir=output_dir,
    )


def _validate_ud_unimorph_to_hindi_to_ud_unimorph(
    hindi_bundles: list[list[str]],
    hindi_to_ud: dict,
    ud_to_hindi: dict,
    unimorph_spec: dict,
    tagset,
    *,
    sample_limit: int,
    output_dir: Path,
) -> ConversionValidationCaseReport:
    rows: list[ValidationRow] = []
    samples: list[ValidationRow] = []
    exact = 0
    for index, tags in enumerate(hindi_bundles):
        source = _normalize_unimorph_features(
            convert_hindi_monodix_tags_to_features(tags, hindi_to_ud).features,
            unimorph_spec,
        )
        hindi_roundtrip = convert_feature_record_to_hindi_monodix(
            convert_hindi_monodix_tags_to_features(tags, hindi_to_ud).features,
            ud_to_hindi,
            tagset=tagset,
        )
        recovered_ud = convert_hindi_monodix_tags_to_features(hindi_roundtrip.tags, hindi_to_ud).features
        roundtrip = _normalize_unimorph_features(recovered_ud, unimorph_spec)
        is_exact = source == roundtrip
        exact += int(is_exact)
        row = ValidationRow(index=index, source=source, intermediate=list(hindi_roundtrip.tags), roundtrip=roundtrip, exact=is_exact)
        rows.append(row)
        if not is_exact and len(samples) < sample_limit:
            samples.append(row)
    return _build_case_report(
        name="UD/UniMorph -> Hindi monodix -> UD/UniMorph",
        slug="ud-unimorph-to-hindi-to-ud-unimorph",
        source_count=len(hindi_bundles),
        exact_count=exact,
        rows=rows,
        sample_rows=samples,
        expected_lossy=False,
        output_dir=output_dir,
    )


def _validate_custom_to_ud_unimorph_to_custom(
    custom_records: list[dict[str, str]],
    custom_mapping: dict,
    reverse_custom_mapping: dict,
    hindi_to_ud: dict,
    ud_to_hindi: dict,
    unimorph_mapper,
    tagset,
    *,
    sample_limit: int,
    output_dir: Path,
) -> ConversionValidationCaseReport:
    rows: list[ValidationRow] = []
    samples: list[ValidationRow] = []
    exact = 0
    for index, record in enumerate(custom_records):
        source = _canonical_custom_record(record)
        hindi_result = convert_custom_record_to_hindi_monodix(record, custom_mapping, tagset=tagset)
        ud_features = convert_hindi_monodix_tags_to_features(hindi_result.tags, hindi_to_ud).features
        unimorph_features = _serialize_unimorph_features(ud_features, unimorph_mapper)
        recovered_ud = _parse_unimorph_bundle(unimorph_features)
        hindi_roundtrip = convert_feature_record_to_hindi_monodix(recovered_ud, ud_to_hindi, tagset=tagset)
        roundtrip = _canonical_custom_record(
            convert_hindi_monodix_tags_to_features(hindi_roundtrip.tags, reverse_custom_mapping).features
        )
        is_exact = source == roundtrip
        exact += int(is_exact)
        notes = _notes_from_conversion(hindi_result.unknown, hindi_result.invalid_tags)
        row = ValidationRow(index=index, source=source, intermediate=unimorph_features, roundtrip=roundtrip, exact=is_exact, notes=notes)
        rows.append(row)
        if not is_exact and len(samples) < sample_limit:
            samples.append(row)
    return _build_case_report(
        name="Custom monodix -> UD/UniMorph -> custom monodix",
        slug="custom-to-ud-unimorph-to-custom",
        source_count=len(custom_records),
        exact_count=exact,
        rows=rows,
        sample_rows=samples,
        expected_lossy=True,
        output_dir=output_dir,
    )


def _build_case_report(
    *,
    name: str,
    slug: str,
    source_count: int,
    exact_count: int,
    rows: list[ValidationRow],
    sample_rows: list[ValidationRow],
    expected_lossy: bool,
    output_dir: Path,
) -> ConversionValidationCaseReport:
    output_json = output_dir / f"{slug}.json"
    output_jsonl = output_dir / f"{slug}.jsonl"
    return ConversionValidationCaseReport(
        name=name,
        slug=slug,
        source_count=source_count,
        exact_match_count=exact_count,
        mismatch_count=source_count - exact_count,
        expected_lossy=expected_lossy,
        output_json=output_json,
        output_jsonl=output_jsonl,
        rows=tuple(rows),
        sample_mismatches=tuple(sample_rows),
        notes=("lossy" if expected_lossy else "exact-roundtrip expected",),
    )


def _write_case_outputs(case: ConversionValidationCaseReport) -> None:
    case.output_json.parent.mkdir(parents=True, exist_ok=True)
    case.output_json.write_text(
        json.dumps(case.to_summary_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    case.output_jsonl.write_text(
        "\n".join(
            json.dumps(
                {
                    "index": row.index,
                    "source": row.source,
                    "intermediate": row.intermediate,
                    "roundtrip": row.roundtrip,
                    "exact": row.exact,
                    "notes": list(row.notes),
                },
                ensure_ascii=False,
            )
            for row in case.rows
        )
        + ("\n" if case.rows else ""),
        encoding="utf-8",
    )


def _build_reverse_custom_mapping(mapping: dict) -> dict:
    reverse: dict[str, dict[str, dict[str, str]]] = {"tag_map": {}}
    slot_order = mapping.get("slot_order", ["pos", "gender", "number", "person", "case", "vib", "tam", "extras"])
    for slot in slot_order:
        if slot == "extras":
            for raw_value, tags in mapping.get("extras", {}).get("values", {}).items():
                raw_slot, value = raw_value.split("=", 1)
                for tag in tags:
                    reverse["tag_map"].setdefault(tag, {})
                    reverse["tag_map"][tag][raw_slot] = _canonical_extra_value(raw_slot, value)
            continue
        slot_values = mapping.get(slot, {}).get("values", {})
        for value, tags in slot_values.items():
            if not isinstance(tags, list):
                tags = [tags]
            for tag in tags:
                reverse["tag_map"].setdefault(tag, {})
                reverse["tag_map"][tag][slot] = value
    return reverse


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


def _canonical_extra_value(key: str, value: str) -> str:
    return _canonical_extra_pair(key, value)[1]


def _serialize_unimorph_features(features: dict[str, str], mapper) -> str:
    parts: list[str] = []
    for key, value in features.items():
        if not value or key == "XPOS":
            continue
        mapped = mapper(key, value)
        if mapped:
            parts.append(mapped)
    return ";".join(parts) if parts else "_"


def _parse_unimorph_bundle(bundle: str) -> dict[str, str]:
    if bundle == "_":
        return {}
    result: dict[str, str] = {}
    for part in bundle.split(";"):
        item = part.strip()
        if not item or "=" not in item:
            continue
        key, value = item.split("=", 1)
        result[key.strip()] = value.strip()
    return result


def _normalize_unimorph_features(features: dict[str, str], unimorph_spec: dict) -> dict[str, str]:
    source_aliases = {str(key): str(value) for key, value in unimorph_spec.get("source_aliases", {}).items()}
    reverse_aliases: dict[str, str] = {}
    for raw_slot, canonical_slot in source_aliases.items():
        reverse_aliases.setdefault(canonical_slot, raw_slot)
    values = unimorph_spec.get("values", {})
    normalized: dict[str, str] = {}
    for key, value in features.items():
        if not value or key == "XPOS":
            continue
        canonical = source_aliases.get(key, key)
        if canonical not in source_aliases.values() and canonical not in values:
            continue
        mapped_value = values.get(canonical, {}).get(value)
        if mapped_value is None:
            mapped_value = values.get(reverse_aliases.get(canonical, ""), {}).get(value, value)
        if mapped_value:
            normalized[canonical] = mapped_value
    return normalized


def _notes_from_conversion(unknown: Any, invalid_tags: Any) -> tuple[str, ...]:
    notes: list[str] = []
    if unknown:
        if isinstance(unknown, list):
            notes.append("unknown=" + ",".join(f"{slot}:{value}" for slot, value in unknown))
        else:
            notes.append(f"unknown={unknown}")
    if invalid_tags:
        notes.append("invalid=" + ",".join(str(tag) for tag in invalid_tags))
    return tuple(notes)
