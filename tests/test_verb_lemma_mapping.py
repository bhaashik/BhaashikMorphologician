from __future__ import annotations

import json
from pathlib import Path

from bhaashik.morph.reports.verb_lemma_mapping import summarize_verb_lemma_mapping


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


def test_verb_lemma_mapping_bidirectional_confidence(tmp_path: Path) -> None:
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

    report = summarize_verb_lemma_mapping(
        data_root=data_root,
        output_dir=tmp_path / "out",
        roots=("6-scheduled-all-pairs",),
        max_workers=1,
        chunk_size=1,
    )

    assert report.pair_summaries[0].file_count == 1
    assert report.pair_summaries[0].sentence_pair_count == 1
    assert report.pair_summaries[0].aligned_link_count == 2
    assert report.pair_summaries[0].mapping_count == 2

    forward = report.source_to_target_rows[0]
    assert forward.source_item == "खा"
    assert forward.target_item == "eat"
    assert forward.support == 1
    assert forward.confidence_source == 1.0
    assert forward.confidence_target == 1.0

    reverse = report.target_to_source_rows[0]
    assert reverse.source_item == "eat"
    assert reverse.target_item == "खा"
    assert reverse.support == 1
    assert reverse.confidence_source == 1.0
    assert reverse.confidence_target == 1.0

    pair_dirs = report.write_split_reports(tmp_path / "aligned-mappings")
    assert pair_dirs == (tmp_path / "aligned-mappings" / "bho-hin",)
    summary_path = tmp_path / "aligned-mappings" / "bho-hin" / "summary.json"
    assert summary_path.exists()
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["pair_summaries"][0]["lowres_lang"] == "bho"
    assert summary["output_dir"] == str(tmp_path / "aligned-mappings" / "bho-hin")
