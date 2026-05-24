from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from bhaashik.morph.cli.main import app


runner = CliRunner()


def _write_a3_final(path: Path) -> None:
    path.write_text(
        "\n".join(
            [
                "# Sentence pair (1) source length 2 target length 2 alignment score : 1",
                "खा जा",
                "eat ({ 0 }) go ({ 1 })",
                "",
            ]
        ),
        encoding="utf-8",
    )


def test_extract_verb_lemma_mapping_cli_writes_per_pair_reports(tmp_path: Path) -> None:
    data_root = tmp_path / "corpus"
    file_path = (
        data_root
        / "6-scheduled-all-pairs"
        / "bho-hin"
        / "bho-hin"
        / "sample.bho-hin.tok.A3.final"
    )
    file_path.parent.mkdir(parents=True, exist_ok=True)
    _write_a3_final(file_path)

    output_dir = tmp_path / "combined"
    aligned_mappings_dir = tmp_path / "aligned-mappings"
    result = runner.invoke(
        app,
        [
            "extract-verb-lemma-mapping",
            "--data-root",
            str(data_root),
            "--output-dir",
            str(output_dir),
            "--aligned-mappings-dir",
            str(aligned_mappings_dir),
            "--roots",
            "6-scheduled-all-pairs",
            "--lowres-langs",
            "bho",
            "--max-workers",
            "1",
            "--chunk-size",
            "1",
        ],
    )

    assert result.exit_code == 0, result.output
    assert (output_dir / "summary.json").exists()
    assert (aligned_mappings_dir / "bho-hin" / "summary.json").exists()
    split_summary = json.loads((aligned_mappings_dir / "bho-hin" / "summary.json").read_text(encoding="utf-8"))
    assert split_summary["pair_summaries"][0]["lowres_lang"] == "bho"


def test_extract_verb_lemma_mapping_cli_uses_config_file(tmp_path: Path) -> None:
    data_root = tmp_path / "corpus"
    file_path = (
        data_root
        / "6-scheduled-all-pairs"
        / "bho-hin"
        / "bho-hin"
        / "sample.bho-hin.tok.A3.final"
    )
    file_path.parent.mkdir(parents=True, exist_ok=True)
    _write_a3_final(file_path)

    config_file = tmp_path / "aligned.toml"
    config_file.write_text(
        "\n".join(
            [
                f'data_root = "{data_root}"',
                f'output_dir = "{tmp_path / "combined"}"',
                f'aligned_mappings_dir = "{tmp_path / "aligned-mappings"}"',
                f'aligner_src = "{Path("/data/projects/Bhaashik/Bhaashik-Projects-Shortlist/BhaashikPyAlign/src")}"',
                'roots = ["6-scheduled-all-pairs"]',
                'lowres_langs = ["bho"]',
                "max_workers = 1",
                "chunk_size = 1",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "extract-verb-lemma-mapping",
            "--config",
            str(config_file),
        ],
    )

    assert result.exit_code == 0, result.output
    assert (tmp_path / "combined" / "summary.json").exists()
    assert (tmp_path / "aligned-mappings" / "bho-hin" / "summary.json").exists()


def test_aligned_mapping_cli_help_shows_detailed_options() -> None:
    verb_help = runner.invoke(app, ["extract-verb-lemma-mapping", "--help"])
    assert verb_help.exit_code == 0, verb_help.output
    assert "--aligned-mappings-dir" in verb_help.output
    assert "--lowres-langs" in verb_help.output

    suffix_help = runner.invoke(app, ["extract-function-suffix-mapping", "--help"])
    assert suffix_help.exit_code == 0, suffix_help.output
    assert "--max-epochs" in suffix_help.output
    assert "--min-function-freq" in suffix_help.output
