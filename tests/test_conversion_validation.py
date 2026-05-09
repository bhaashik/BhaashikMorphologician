from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from bhaashik.morph.cli.main import app
from bhaashik.morph.val import run_conversion_validation_suite


FIXTURES_DIR = Path(__file__).parent / "fixtures"
runner = CliRunner()


def test_conversion_validation_suite_writes_archived_artifacts(tmp_path: Path) -> None:
    output_dir = tmp_path / "conversion-validation" / "latest"

    suite = run_conversion_validation_suite(
        custom_source=FIXTURES_DIR / "sample_af_input.txt",
        hindi_dix=Path("input/hindi/apertium-hin.hin.dix"),
        custom_to_hindi_mapping=Path("mappings/CustomToHindiMonodix.toml"),
        hindi_to_ud_mapping=Path("mappings/HindiMonodixToUD.toml"),
        ud_to_hindi_mapping=Path("mappings/UDToHindiMonodix.toml"),
        unimorph_mapping=Path("mappings/UniMorph.template.toml"),
        output_dir=output_dir,
        sample_limit=2,
    )

    assert suite.output_dir == output_dir
    summary_json = output_dir / "summary.json"
    summary_md = output_dir / "summary.md"
    assert summary_json.exists()
    assert summary_md.exists()

    summary = json.loads(summary_json.read_text(encoding="utf-8"))
    assert len(summary["cases"]) == 5
    slugs = {case["slug"] for case in summary["cases"]}
    assert slugs == {
        "custom-to-hindi-to-custom",
        "hindi-to-custom-to-hindi",
        "hindi-to-ud-unimorph-to-hindi",
        "ud-unimorph-to-hindi-to-ud-unimorph",
        "custom-to-ud-unimorph-to-custom",
    }

    lossy_flags = {case["slug"]: case["expected_lossy"] for case in summary["cases"]}
    assert lossy_flags["hindi-to-ud-unimorph-to-hindi"] is True
    assert lossy_flags["ud-unimorph-to-hindi-to-ud-unimorph"] is False
    assert summary_md.read_text(encoding="utf-8").startswith("# Conversion Validation Summary")

    for case in summary["cases"]:
        assert (output_dir / f'{case["slug"]}.json').exists()
        assert (output_dir / f'{case["slug"]}.jsonl').exists()


def test_validate_conversions_cli_writes_requested_output_dir(tmp_path: Path) -> None:
    output_dir = tmp_path / "archive" / "run-001"
    result = runner.invoke(
        app,
        [
            "validate-conversions",
            "--custom-source",
            str(FIXTURES_DIR / "sample_af_input.txt"),
            "--hindi-dix",
            str(Path("input/hindi/apertium-hin.hin.dix")),
            "--output-dir",
            str(output_dir),
            "--sample-limit",
            "1",
        ],
    )

    assert result.exit_code == 0, result.output
    assert (output_dir / "summary.json").exists()
    assert (output_dir / "summary.md").exists()
