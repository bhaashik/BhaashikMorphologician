from __future__ import annotations

import argparse
from pathlib import Path

from bhaashik.morph.io import MarkdownDataLoader, UniMorphExporter


def export_unimorph(
    feature_source: Path,
    paradigm_dir: Path,
    lexicon_file: Path,
    output: Path,
) -> Path:
    loader = MarkdownDataLoader()
    fs_map, categories, lexicon = loader.load_all(feature_source, paradigm_dir, lexicon_file)
    UniMorphExporter().export(output, categories, fs_map, lexicon)
    return output.resolve()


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
    args = parser.parse_args(argv)

    output = export_unimorph(args.feature_source, args.paradigm_dir, args.lexicon_file, args.output)
    print(output)
