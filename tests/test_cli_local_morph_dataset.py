from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from bhaashik.morph.cli.main import app


FIXTURES_DIR = Path(__file__).parent / "fixtures"
runner = CliRunner()


def test_build_local_morph_dataset_from_jsonl(tmp_path: Path) -> None:
    input_path = tmp_path / "sentences.jsonl"
    input_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "example_id": "ex1",
                        "sentence_tokens": ["these", "houses", "exist"],
                    }
                ),
                json.dumps(
                    {
                        "example_id": "ex2",
                        "sentence_tokens": ["he", "looks", "up"],
                        "local_group_hints": [
                            {
                                "start_index": 1,
                                "end_index": 3,
                                "features": ["V", "PROG"],
                                "source": "unimorph",
                            }
                        ],
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    output_path = tmp_path / "local-morph.jsonl"
    audit_path = tmp_path / "local-morph-audit.txt"

    result = runner.invoke(
        app,
        [
            "build-local-morph-dataset",
            str(input_path),
            str(output_path),
            "--audit-output",
            str(audit_path),
            "--language",
            "hin",
            "--monodix",
            str(FIXTURES_DIR / "sample_runtime.dix"),
        ],
    )

    assert result.exit_code == 0, result.output
    rows = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["surface_form"] == "houses"
    assert rows[0]["example_id"] == "local-1"

    audit_text = audit_path.read_text(encoding="utf-8")
    assert "total_groups: 5" in audit_text
    assert "missing-candidates" in audit_text
    assert "ok" in audit_text


def test_build_local_morph_dataset_keep_missing_candidates(tmp_path: Path) -> None:
    input_path = tmp_path / "sentences.jsonl"
    input_path.write_text(
        json.dumps(
            {
                "sentence_tokens": ["these", "houses", "exist"],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    output_path = tmp_path / "local-morph.jsonl"
    audit_path = tmp_path / "local-morph-audit.txt"

    result = runner.invoke(
        app,
        [
            "build-local-morph-dataset",
            str(input_path),
            str(output_path),
            "--audit-output",
            str(audit_path),
            "--language",
            "hin",
            "--monodix",
            str(FIXTURES_DIR / "sample_runtime.dix"),
            "--keep-missing-candidates",
        ],
    )

    assert result.exit_code == 0, result.output
    rows = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 3
    assert {row["surface_form"] for row in rows} == {"these", "houses", "exist"}
    assert "dropped_groups: 0" in audit_path.read_text(encoding="utf-8")


def test_build_local_morph_dataset_writes_alignment_and_aligned_outputs(tmp_path: Path) -> None:
    input_path = tmp_path / "sentences.jsonl"
    input_path.write_text(
        json.dumps(
            {
                "example_id": "gold1",
                "sentence_tokens": ["houses"],
                "gold_local_groups": [
                    {
                        "start_index": 0,
                        "end_index": 1,
                        "features": {"UPOS": "NOUN", "Number": "Plur"},
                        "schema": "ud",
                    }
                ],
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    output_path = tmp_path / "local-morph.jsonl"
    audit_path = tmp_path / "local-morph-audit.txt"
    alignment_path = tmp_path / "alignment.txt"
    aligned_path = tmp_path / "aligned.jsonl"

    result = runner.invoke(
        app,
        [
            "build-local-morph-dataset",
            str(input_path),
            str(output_path),
            "--audit-output",
            str(audit_path),
            "--alignment-output",
            str(alignment_path),
            "--aligned-output",
            str(aligned_path),
            "--language",
            "hin",
            "--monodix",
            str(FIXTURES_DIR / "sample_runtime.dix"),
            "--keep-missing-candidates",
        ],
    )

    assert result.exit_code == 0, result.output
    aligned_rows = [json.loads(line) for line in aligned_path.read_text(encoding="utf-8").splitlines()]
    assert len(aligned_rows) == 1
    assert aligned_rows[0]["alignment"]["status"] == "exact-match"
    assert aligned_rows[0]["gold"]["features"]["Number"] == "Plur"

    alignment_text = alignment_path.read_text(encoding="utf-8")
    assert "exact_matches: 1" in alignment_text
    assert "gold_matched_examples: 1" in alignment_text
