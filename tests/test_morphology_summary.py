from __future__ import annotations

import json
from pathlib import Path

from bhaashik.morph.reports import summarize_custom_morphology
from bhaashik.morph.reports.morphology_summary import main as morphology_summary_main


def test_custom_morphology_summary_reports_tracked_language_counts(tmp_path: Path) -> None:
    output_dir = tmp_path / "reports" / "morphology-summary" / "custom" / "latest"

    report = summarize_custom_morphology(
        input_root=Path("input"),
        languages=["bhojpuri", "maithili", "magahi"],
        output_dir=output_dir,
        top_n=10,
    )

    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    assert report.notation == "custom-af"
    assert summary["overall"]["language_count"] == 3
    assert summary["overall"]["total_record_count"] == 32813
    assert summary["overall"]["annotated_record_count"] == 2699
    assert summary["overall"]["bare_record_count"] == 30114
    assert summary["overall"]["unique_lemma_count"] == 259
    assert summary["overall"]["distinct_bundle_count"] == 122
    assert summary["overall"]["pairwise_overlap"] == {
        "bhojpuri ∩ maithili": 11,
        "bhojpuri ∩ magahi": 10,
        "maithili ∩ magahi": 9,
    }
    surface_pos_values = {item["value"] for item in summary["overall"]["surface_pos_inventory"]}
    assert {"VM", "VAUX", "PSP", "CC", "PRP"}.issubset(surface_pos_values)
    chunk_label_values = {item["value"] for item in summary["overall"]["chunk_label_inventory"]}
    assert {"NP", "VGF", "CCP"}.issubset(chunk_label_values)
    assert summary["overall"]["slot_inventories"]["pos"][0]["value"] == "n"
    assert summary["overall"]["slot_inventories"]["pos"][0]["count"] == 1770
    assert summary["overall"]["top_lemmas"][0]["value"] == "motAwAjZA"
    assert summary["overall"]["top_lemmas"][0]["count"] == 54
    assert summary["overall"]["shared_bundles"][0]["languages"] == [
        "bhojpuri",
        "magahi",
        "maithili",
    ]
    assert summary["overall"]["shared_bundles"][0]["count"] == 765

    assert summary["languages"][0]["language"] == "bhojpuri"
    assert summary["languages"][0]["annotated_record_count"] == 1049
    assert summary["languages"][1]["language"] == "maithili"
    assert summary["languages"][1]["annotated_record_count"] == 829
    assert summary["languages"][2]["language"] == "magahi"
    assert summary["languages"][2]["annotated_record_count"] == 821

    assert summary["languages"][0]["unique_lemma_count"] == 259
    assert summary["languages"][0]["top_lemmas"][0]["value"] == "motAwAjZA"
    assert summary["languages"][0]["top_lemmas"][0]["count"] == 18

    assert (output_dir / "summary.md").exists()
    assert (output_dir / "bhojpuri.json").exists()
    assert (output_dir / "maithili.json").exists()
    assert (output_dir / "magahi.json").exists()


def test_custom_morphology_summary_main_writes_requested_directory(tmp_path: Path) -> None:
    output_dir = tmp_path / "custom-summary"

    morphology_summary_main(
        [
            "--input-root",
            "input",
            "--output-dir",
            str(output_dir),
            "--top-n",
            "3",
        ]
    )

    assert (output_dir / "summary.json").exists()
    assert (output_dir / "summary.md").exists()


def test_custom_morphology_summary_main_can_write_aggregate_only(tmp_path: Path) -> None:
    output_dir = tmp_path / "custom-summary-aggregate"

    morphology_summary_main(
        [
            "--input-root",
            "input",
            "--output-dir",
            str(output_dir),
            "--aggregate-only",
        ]
    )

    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    assert "languages" not in summary
    assert summary["overall"]["language_count"] == 3
    assert summary["overall"]["total_record_count"] == 32813
    assert not (output_dir / "bhojpuri.json").exists()
    assert not (output_dir / "maithili.json").exists()
    assert not (output_dir / "magahi.json").exists()
