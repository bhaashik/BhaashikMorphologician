from __future__ import annotations

from pathlib import Path

from bhaashik.morph.reports.paradigm_summary import (
    main as paradigm_summary_main,
    summarize_paradigm_morphology,
)


def test_paradigm_summary_reports_language_and_family_counts(tmp_path: Path) -> None:
    output_dir = tmp_path / "reports" / "morphology-summary" / "paradigms" / "latest"

    report = summarize_paradigm_morphology(
        input_root=Path("input/paradigms"),
        languages=["bhojpuri", "maithili", "magahi"],
        output_dir=output_dir,
        top_n=10,
    )

    summary = report.to_summary_dict()
    assert summary["overall"]["language_count"] == 3
    assert summary["overall"]["file_count"] == 135
    assert summary["overall"]["category_count"] == 135
    assert summary["overall"]["block_count"] == 232
    assert summary["overall"]["form_line_count"] == 321
    assert summary["overall"]["surface_variant_count"] == 897
    assert summary["overall"]["family_inventories"]["verb_and_aux"]["block_count"] == 86
    assert summary["overall"]["family_inventories"]["pronoun_and_deixis"]["block_count"] == 87
    assert summary["overall"]["top_categories"][0]["value"] == "Root"
    assert summary["overall"]["top_categories"][0]["count"] == 12
    assert summary["languages"][0]["block_count"] == 70
    assert summary["languages"][1]["block_count"] == 81
    assert summary["languages"][2]["block_count"] == 81

    assert (output_dir / "summary.json").exists()
    assert (output_dir / "summary.md").exists()
    assert (output_dir / "bhojpuri.json").exists()
    assert (output_dir / "maithili.json").exists()
    assert (output_dir / "magahi.json").exists()


def test_paradigm_summary_main_can_write_aggregate_only(tmp_path: Path) -> None:
    output_dir = tmp_path / "paradigm-summary-aggregate"

    paradigm_summary_main(
        [
            "--input-root",
            "input/paradigms",
            "--output-dir",
            str(output_dir),
            "--aggregate-only",
        ]
    )

    assert (output_dir / "summary.json").exists()
    assert (output_dir / "summary.md").exists()
    assert not (output_dir / "bhojpuri.json").exists()
    assert not (output_dir / "maithili.json").exists()
    assert not (output_dir / "magahi.json").exists()
