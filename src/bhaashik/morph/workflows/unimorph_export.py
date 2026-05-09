from __future__ import annotations

import argparse
from pathlib import Path

from bhaashik.morph.util.mappings import load_mapping
from bhaashik.morph.io import MarkdownDataLoader, UniMorphExporter
from bhaashik.morph.io.unimorph import UniMorphMapper


def export_unimorph(
    feature_source: Path,
    paradigm_dir: Path,
    lexicon_file: Path,
    output: Path,
    feature_mapping: Path | None = None,
) -> Path:
    loader = MarkdownDataLoader()
    fs_map, categories, lexicon = loader.load_all(feature_source, paradigm_dir, lexicon_file)
    mapper = build_unimorph_mapper(feature_mapping)
    UniMorphExporter(feature_mapper=mapper).export(output, categories, fs_map, lexicon)
    return output.resolve()


def build_unimorph_mapper(feature_mapping: Path | None = None) -> UniMorphMapper:
    if feature_mapping is None:
        return _default_unimorph_mapper

    mapping = load_mapping(feature_mapping)
    source_aliases = {str(slot): str(alias) for slot, alias in mapping.get("source_aliases", {}).items()}
    slot_labels = {str(slot): str(label) for slot, label in mapping.get("slot_labels", {}).items()}
    value_labels = {
        str(slot): {str(value): str(mapped) for value, mapped in values.items()}
        for slot, values in mapping.get("values", {}).items()
    }

    def mapper(slot: str, value: str) -> str | None:
        if not value:
            return None
        canonical_slot = source_aliases.get(slot, slot)
        label = slot_labels.get(canonical_slot, canonical_slot)
        mapped_value = value_labels.get(slot, {}).get(value)
        if mapped_value is None:
            mapped_value = value_labels.get(canonical_slot, {}).get(value, value)
        if mapped_value == "":
            return None
        return f"{label}={mapped_value}"

    return mapper


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Export the loaded morphology data as UniMorph TSV.")
    parser.add_argument(
        "--feature-source",
        type=Path,
        default=Path("."),
        help="Feature structure source file or project directory",
    )
    parser.add_argument(
        "--paradigm-dir",
        type=Path,
        default=Path("input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/paradigms"),
        help="Directory containing .p files",
    )
    parser.add_argument(
        "--lexicon-file",
        type=Path,
        default=Path("input/Bhojpuri-Magahi-and-Maithili-Linguistic-Resources/bhojpuri/lexicon.txt"),
        help="Lexicon CSV/TXT file",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/unimorph.tsv"),
        help="Output UniMorph TSV path",
    )
    parser.add_argument(
        "--feature-mapping",
        type=Path,
        default=None,
        help="Optional TOML file with UniMorph slot and value labels",
    )
    args = parser.parse_args(argv)

    output = export_unimorph(
        args.feature_source,
        args.paradigm_dir,
        args.lexicon_file,
        args.output,
        feature_mapping=args.feature_mapping,
    )
    print(output)


def _default_unimorph_mapper(slot: str, value: str) -> str | None:
    if not value:
        return None
    return f"{slot}={value}"
