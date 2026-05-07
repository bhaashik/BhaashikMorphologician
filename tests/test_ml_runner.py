from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from typer.testing import CliRunner

from bhaashik.morph.cli.main import app
from bhaashik.morph.ml import (
    IndicBERTCandidateRanker,
    DataConfig,
    InferenceConfig,
    ModelConfig,
    MorphProjectConfig,
    RankingInputDataset,
    RankingInputExample,
    RankingInputReader,
    TrainingConfig,
)
from bhaashik.morph.ml.trainer import GroupedCandidateTrainer, TrainingMetrics
from bhaashik.morph.ui.app import WorkflowController, WorkflowTaskManager
from bhaashik.morph.workflows import ml_ranker_workflow as workflow


runner = CliRunner()


def test_morph_project_config_from_toml_resolves_relative_paths(tmp_path: Path) -> None:
    config_path = tmp_path / "morph-train.toml"
    config_path.write_text(
        "\n".join(
            [
                'language = "hin"',
                'script = "Deva"',
                'monodix_path = "input/hindi/apertium-hin.hin.dix"',
                'unimorph_path = "input/hindi/unimorph.tsv"',
                'train_path = "reports/morph-train.jsonl"',
                'validation_path = "reports/morph-valid.jsonl"',
                'test_path = "reports/morph-test.jsonl"',
                'checkpoint_path = "build/morph-ranker/checkpoint"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    config = MorphProjectConfig.from_toml(config_path)

    assert config.data.language == "hin"
    assert config.data.monodix_path == tmp_path / "input/hindi/apertium-hin.hin.dix"
    assert config.data.train_path == tmp_path / "reports/morph-train.jsonl"
    assert config.inference.checkpoint_path == tmp_path / "build/morph-ranker/checkpoint"


def test_ranking_input_reader_roundtrips_jsonl(tmp_path: Path) -> None:
    dataset = RankingInputDataset(
        [
            RankingInputExample(
                example_id="ex-1",
                input_type="single-token",
                sentence_text="<t> houses </t>",
                candidate_texts=("a", "b"),
                model_input_texts=("s a", "s b"),
                gold_index=1,
                gold_features={"UPOS": "NOUN"},
            )
        ]
    )
    input_path = tmp_path / "ranking.jsonl"
    dataset.write_jsonl(input_path)

    loaded = RankingInputReader().read(input_path)

    assert len(loaded) == 1
    assert loaded[0].gold_index == 1
    assert loaded[0].gold_features["UPOS"] == "NOUN"


def test_build_ranking_input_cli(tmp_path: Path) -> None:
    training_path = tmp_path / "training.jsonl"
    training_path.write_text(
        json.dumps(
            {
                "type": "single-token",
                "example_id": "single-1",
                "sentence_tokens": ["houses"],
                "target_index": 0,
                "gold_index": 0,
                "gold_features": {"UPOS": "NOUN"},
                "weight": 1.0,
                "candidates": [
                    {
                        "language": "eng",
                        "script": "Latn",
                        "surface": "houses",
                        "lemma": "house",
                        "tags": ["n", "pl"],
                        "paradigm": "noun",
                        "section": "main",
                        "source": "monodix-analysis",
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    output_path = tmp_path / "ranking.jsonl"

    result = runner.invoke(app, ["build-ranking-input", str(training_path), str(output_path)])

    assert result.exit_code == 0, result.output
    rows = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["example_id"] == "single-1"
    assert rows[0]["candidate_texts"]


def test_build_training_instances_cli(tmp_path: Path) -> None:
    aligned_path = tmp_path / "aligned.jsonl"
    aligned_path.write_text(
        json.dumps(
            {
                "example_id": "ex-1",
                "sentence_tokens": ["houses"],
                "start_index": 0,
                "end_index": 1,
                "surface_form": "houses",
                "is_multi_word": False,
                "token_indices": [0],
                "token_candidate_counts": [2],
                "hint_sources": [],
                "hint_features": [],
                "gold": {
                    "schema": "ud",
                    "source_name": "",
                    "features": {"UPOS": "NOUN"},
                    "lemma": "",
                    "surface_form": "houses",
                    "weight": 1.0,
                },
                "alignment": {
                    "status": "exact-match",
                    "matched_candidate_indices": [1],
                    "matched_candidate_paths": [[1]],
                    "notes": [],
                },
                "token_groups": [
                    {
                        "target_index": 0,
                        "candidate_count": 2,
                        "candidates": [
                            {
                                "language": "eng",
                                "script": "Latn",
                                "surface": "houses",
                                "lemma": "house",
                                "tags": ["n", "sg"],
                                "paradigm": "noun",
                                "section": "main",
                                "source": "monodix-analysis",
                            },
                            {
                                "language": "eng",
                                "script": "Latn",
                                "surface": "houses",
                                "lemma": "house",
                                "tags": ["n", "pl"],
                                "paradigm": "noun",
                                "section": "main",
                                "source": "monodix-analysis",
                            },
                        ],
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    output_path = tmp_path / "training.jsonl"

    result = runner.invoke(app, ["build-training-instances", str(aligned_path), str(output_path)])

    assert result.exit_code == 0, result.output
    rows = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["type"] == "single-token"
    assert rows[0]["example_id"] == "ex-1"


def test_build_ranking_input_from_aligned_cli(tmp_path: Path) -> None:
    aligned_path = tmp_path / "aligned.jsonl"
    aligned_path.write_text(
        json.dumps(
            {
                "example_id": "ex-1",
                "sentence_tokens": ["houses"],
                "start_index": 0,
                "end_index": 1,
                "surface_form": "houses",
                "is_multi_word": False,
                "token_indices": [0],
                "token_candidate_counts": [2],
                "hint_sources": [],
                "hint_features": [],
                "gold": {
                    "schema": "ud",
                    "source_name": "",
                    "features": {"UPOS": "NOUN"},
                    "lemma": "",
                    "surface_form": "houses",
                    "weight": 1.0,
                },
                "alignment": {
                    "status": "exact-match",
                    "matched_candidate_indices": [1],
                    "matched_candidate_paths": [[1]],
                    "notes": [],
                },
                "token_groups": [
                    {
                        "target_index": 0,
                        "candidate_count": 2,
                        "candidates": [
                            {
                                "language": "eng",
                                "script": "Latn",
                                "surface": "houses",
                                "lemma": "house",
                                "tags": ["n", "sg"],
                                "paradigm": "noun",
                                "section": "main",
                                "source": "monodix-analysis",
                            },
                            {
                                "language": "eng",
                                "script": "Latn",
                                "surface": "houses",
                                "lemma": "house",
                                "tags": ["n", "pl"],
                                "paradigm": "noun",
                                "section": "main",
                                "source": "monodix-analysis",
                            },
                        ],
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    output_path = tmp_path / "ranking.jsonl"

    result = runner.invoke(
        app,
        ["build-ranking-input-from-aligned", str(aligned_path), str(output_path)],
    )

    assert result.exit_code == 0, result.output
    rows = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["example_id"] == "ex-1"
    assert rows[0]["input_type"] == "single-token"


def test_summarize_training_instances_cli(tmp_path: Path) -> None:
    aligned_path = tmp_path / "aligned.jsonl"
    aligned_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "example_id": "single-1",
                        "sentence_tokens": ["houses"],
                        "start_index": 0,
                        "end_index": 1,
                        "surface_form": "houses",
                        "is_multi_word": False,
                        "token_indices": [0],
                        "token_candidate_counts": [2],
                        "hint_sources": [],
                        "hint_features": [],
                        "gold": {
                            "schema": "ud",
                            "source_name": "",
                            "features": {"UPOS": "NOUN"},
                            "lemma": "",
                            "surface_form": "houses",
                            "weight": 1.0,
                        },
                        "alignment": {
                            "status": "exact-match",
                            "matched_candidate_indices": [1],
                            "matched_candidate_paths": [[1]],
                            "notes": [],
                        },
                        "token_groups": [
                            {
                                "target_index": 0,
                                "candidate_count": 2,
                                "candidates": [
                                    {
                                        "language": "eng",
                                        "script": "Latn",
                                        "surface": "houses",
                                        "lemma": "house",
                                        "tags": ["n", "sg"],
                                        "paradigm": "noun",
                                        "section": "main",
                                        "source": "monodix-analysis",
                                    },
                                    {
                                        "language": "eng",
                                        "script": "Latn",
                                        "surface": "houses",
                                        "lemma": "house",
                                        "tags": ["n", "pl"],
                                        "paradigm": "noun",
                                        "section": "main",
                                        "source": "monodix-analysis",
                                    },
                                ],
                            }
                        ],
                    }
                ),
                json.dumps(
                    {
                        "example_id": "multi-1",
                        "sentence_tokens": ["देख", "रहा", "है"],
                        "start_index": 0,
                        "end_index": 3,
                        "surface_form": "देख रहा है",
                        "is_multi_word": True,
                        "token_indices": [0, 1, 2],
                        "token_candidate_counts": [1, 1, 1],
                        "hint_sources": [],
                        "hint_features": [],
                        "gold": {
                            "schema": "ud",
                            "source_name": "",
                            "features": {"UPOS": "VERB"},
                            "lemma": "",
                            "surface_form": "देख रहा है",
                            "weight": 1.0,
                        },
                        "alignment": {
                            "status": "exact-match",
                            "matched_candidate_indices": [0, 0, 0],
                            "matched_candidate_paths": [[0, 0, 0]],
                            "notes": [],
                        },
                        "token_groups": [
                            {
                                "target_index": 0,
                                "candidate_count": 1,
                                "candidates": [
                                    {
                                        "language": "hin",
                                        "script": "Deva",
                                        "surface": "देख",
                                        "lemma": "देख",
                                        "tags": ["vblex", "prs"],
                                        "paradigm": "verb",
                                        "section": "main",
                                        "source": "monodix-analysis",
                                    }
                                ],
                            },
                            {
                                "target_index": 1,
                                "candidate_count": 1,
                                "candidates": [
                                    {
                                        "language": "hin",
                                        "script": "Deva",
                                        "surface": "रहा",
                                        "lemma": "रह",
                                        "tags": ["vaux", "pres"],
                                        "paradigm": "aux",
                                        "section": "main",
                                        "source": "monodix-analysis",
                                    }
                                ],
                            },
                            {
                                "target_index": 2,
                                "candidate_count": 1,
                                "candidates": [
                                    {
                                        "language": "hin",
                                        "script": "Deva",
                                        "surface": "है",
                                        "lemma": "है",
                                        "tags": ["vbser"],
                                        "paradigm": "aux",
                                        "section": "main",
                                        "source": "monodix-analysis",
                                    }
                                ],
                            },
                        ],
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    report_output = tmp_path / "summary.json"

    result = runner.invoke(
        app,
        [
            "summarize-training-instances",
            str(aligned_path),
            "--report-output",
            str(report_output),
        ],
    )

    assert result.exit_code == 0, result.output
    report = json.loads(report_output.read_text(encoding="utf-8"))
    assert report["total_instances"] == 2
    assert report["single_token_instances"] == 1
    assert report["multi_word_instances"] == 1
    assert report["candidate_count"]["max"] == 2
    assert report["multi_word_candidate_path_count"]["mean"] == 1.0


def test_train_and_predict_ranker_cli_with_fakes(tmp_path: Path, monkeypatch) -> None:
    ranking_path = tmp_path / "ranking.jsonl"
    ranking_path.write_text(
        json.dumps(
            {
                "example_id": "ex-1",
                "input_type": "single-token",
                "sentence_text": "<t> houses </t>",
                "candidate_texts": ["cand-a", "cand-b"],
                "model_input_texts": ["text-a", "text-b"],
                "gold_index": 1,
                "weight": 1.0,
                "gold_features": {"UPOS": "NOUN"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    config_path = tmp_path / "morph-infer.toml"
    config_path.write_text(
        "\n".join(
            [
                'language = "hin"',
                'script = "Deva"',
                f'checkpoint_path = "{tmp_path / "checkpoint"}"',
                "batch_size = 1",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        GroupedCandidateTrainer,
        "train",
        lambda self, dataset: TrainingMetrics(loss=0.0, accuracy=1.0, example_count=len(dataset)),
    )
    monkeypatch.setattr(
        IndicBERTCandidateRanker,
        "save_checkpoint",
        lambda self, checkpoint_path: (
            checkpoint_path.mkdir(parents=True, exist_ok=True),
            (checkpoint_path / "metadata.json").write_text("{}", encoding="utf-8"),
        ),
    )
    monkeypatch.setattr(
        IndicBERTCandidateRanker,
        "load_checkpoint",
        classmethod(
            lambda cls, checkpoint_path: IndicBERTCandidateRanker(
                config=ModelConfig(model_name="fake-model"),
                scoring_backend=lambda pairs: [0.1 + index for index, _ in enumerate(pairs)],
            )
        ),
    )

    train_result = runner.invoke(
        app,
        [
            "train-morph-ranker",
            str(ranking_path),
            "--config",
            str(config_path),
            "--checkpoint-output",
            str(tmp_path / "checkpoint"),
        ],
    )
    assert train_result.exit_code == 0, train_result.output
    assert (tmp_path / "checkpoint" / "metadata.json").exists()

    predict_output = tmp_path / "predictions.jsonl"
    predict_result = runner.invoke(
        app,
        [
            "predict-morph-ranker",
            str(ranking_path),
            str(predict_output),
            "--config",
            str(config_path),
        ],
    )

    assert predict_result.exit_code == 0, predict_result.output
    rows = [json.loads(line) for line in predict_output.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["example_id"] == "ex-1"
    assert "predicted_index" in rows[0]


def test_evaluate_ranker_cli_with_fakes(tmp_path: Path, monkeypatch) -> None:
    ranking_path = tmp_path / "ranking.jsonl"
    ranking_path.write_text(
        json.dumps(
            {
                "example_id": "ex-1",
                "input_type": "single-token",
                "sentence_text": "<t> houses </t>",
                "candidate_texts": ["cand-a", "cand-b"],
                "model_input_texts": ["text-a", "text-b"],
                "gold_index": 1,
                "weight": 1.0,
                "gold_features": {"UPOS": "NOUN"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    config_path = tmp_path / "morph-infer.toml"
    config_path.write_text(
        "\n".join(
            [
                'language = "hin"',
                'script = "Deva"',
                f'checkpoint_path = "{tmp_path / "checkpoint"}"',
                "batch_size = 1",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        GroupedCandidateTrainer,
        "evaluate",
        lambda self, dataset: TrainingMetrics(loss=0.25, accuracy=1.0, example_count=len(dataset)),
    )
    monkeypatch.setattr(
        IndicBERTCandidateRanker,
        "load_checkpoint",
        classmethod(
            lambda cls, checkpoint_path: IndicBERTCandidateRanker(
                config=ModelConfig(model_name="fake-model"),
                scoring_backend=lambda pairs: [0.1 + index for index, _ in enumerate(pairs)],
            )
        ),
    )

    report_output = tmp_path / "report.json"
    result = runner.invoke(
        app,
        [
            "evaluate-morph-ranker",
            str(ranking_path),
            "--config",
            str(config_path),
            "--report-output",
            str(report_output),
        ],
    )

    assert result.exit_code == 0, result.output
    report = json.loads(report_output.read_text(encoding="utf-8"))
    assert report["accuracy"] == 1.0
    assert report["example_count"] == 1


def test_report_ranker_cli_with_fakes(tmp_path: Path, monkeypatch) -> None:
    ranking_path = tmp_path / "ranking.jsonl"
    ranking_path.write_text(
        json.dumps(
            {
                "example_id": "ex-1",
                "input_type": "single-token",
                "sentence_text": "<t> houses </t>",
                "candidate_texts": ["cand-a", "cand-b"],
                "model_input_texts": ["text-a", "text-b"],
                "gold_index": 1,
                "weight": 1.0,
                "gold_features": {"UPOS": "NOUN"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    config_path = tmp_path / "morph-infer.toml"
    config_path.write_text(
        "\n".join(
            [
                'language = "hin"',
                'script = "Deva"',
                f'checkpoint_path = "{tmp_path / "checkpoint"}"',
                "batch_size = 1",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        IndicBERTCandidateRanker,
        "load_checkpoint",
        classmethod(
            lambda cls, checkpoint_path: IndicBERTCandidateRanker(
                config=ModelConfig(model_name="fake-model"),
                scoring_backend=lambda pairs: [0.1, 0.9],
            )
        ),
    )

    report_output = tmp_path / "report.jsonl"
    result = runner.invoke(
        app,
        [
            "report-morph-ranker",
            str(ranking_path),
            str(report_output),
            "--config",
            str(config_path),
        ],
    )

    assert result.exit_code == 0, result.output
    rows = [json.loads(line) for line in report_output.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["example_id"] == "ex-1"
    assert rows[0]["gold_index"] == 1
    assert rows[0]["predicted_index"] == 1
    assert rows[0]["is_correct"] is True
    assert rows[0]["score_margin"] == 0.0


def test_batch_report_ranker_cli_with_fakes(tmp_path: Path, monkeypatch) -> None:
    ranking_path = tmp_path / "ranking.jsonl"
    ranking_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "example_id": "ex-1",
                        "input_type": "single-token",
                        "sentence_text": "<t> houses </t>",
                        "candidate_texts": ["cand-a", "cand-b"],
                        "model_input_texts": ["text-a", "text-b"],
                        "gold_index": 1,
                        "weight": 1.0,
                        "gold_features": {"UPOS": "NOUN"},
                    }
                ),
                json.dumps(
                    {
                        "example_id": "ex-2",
                        "input_type": "single-token",
                        "sentence_text": "<t> dogs </t>",
                        "candidate_texts": ["cand-c", "cand-d"],
                        "model_input_texts": ["text-c", "text-d"],
                        "gold_index": 0,
                        "weight": 1.0,
                        "gold_features": {"UPOS": "NOUN"},
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    config_path = tmp_path / "morph-infer.toml"
    config_path.write_text(
        "\n".join(
            [
                'language = "hin"',
                'script = "Deva"',
                f'checkpoint_path = "{tmp_path / "checkpoint"}"',
                "batch_size = 2",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        IndicBERTCandidateRanker,
        "load_checkpoint",
        classmethod(
            lambda cls, checkpoint_path: IndicBERTCandidateRanker(
                config=ModelConfig(model_name="fake-model"),
                scoring_backend=lambda pairs: [0.1, 0.9, 0.8, 0.2],
            )
        ),
    )

    report_output = tmp_path / "batch-report.json"
    result = runner.invoke(
        app,
        [
            "batch-report-morph-ranker",
            str(ranking_path),
            "--config",
            str(config_path),
            "--report-output",
            str(report_output),
        ],
    )

    assert result.exit_code == 0, result.output
    report = json.loads(report_output.read_text(encoding="utf-8"))
    assert report["example_count"] == 2
    assert report["correct_count"] == 2
    assert report["accuracy"] == 1.0
    assert report["mean_margin"] == 0.0
    assert report["mean_candidate_count"] == 2.0


def test_export_ranker_csv_cli_with_fakes(tmp_path: Path, monkeypatch) -> None:
    ranking_path = tmp_path / "ranking.jsonl"
    ranking_path.write_text(
        json.dumps(
            {
                "example_id": "ex-1",
                "input_type": "single-token",
                "sentence_text": "<t> houses </t>",
                "candidate_texts": ["cand-a", "cand-b"],
                "model_input_texts": ["text-a", "text-b"],
                "gold_index": 1,
                "weight": 1.0,
                "gold_features": {"UPOS": "NOUN"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    config_path = tmp_path / "morph-infer.toml"
    config_path.write_text(
        "\n".join(
            [
                'language = "hin"',
                'script = "Deva"',
                f'checkpoint_path = "{tmp_path / "checkpoint"}"',
                "batch_size = 1",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        IndicBERTCandidateRanker,
        "load_checkpoint",
        classmethod(
            lambda cls, checkpoint_path: IndicBERTCandidateRanker(
                config=ModelConfig(model_name="fake-model"),
                scoring_backend=lambda pairs: [0.1, 0.9],
            )
        ),
    )

    csv_output = tmp_path / "report.csv"
    result = runner.invoke(
        app,
        [
            "export-morph-ranker-csv",
            str(ranking_path),
            str(csv_output),
            "--config",
            str(config_path),
        ],
    )

    assert result.exit_code == 0, result.output
    csv_text = csv_output.read_text(encoding="utf-8").splitlines()
    assert csv_text[0].startswith("example_id,input_type,gold_index,predicted_index")
    assert "ex-1" in csv_text[1]
    assert "cand-b" in csv_text[1]


def test_ml_ranker_workflow_end_to_end_with_fakes(tmp_path: Path, monkeypatch) -> None:
    aligned_path = tmp_path / "aligned.jsonl"
    aligned_path.write_text(
        json.dumps(
            {
                "example_id": "ex-1",
                "sentence_tokens": ["houses"],
                "start_index": 0,
                "end_index": 1,
                "surface_form": "houses",
                "is_multi_word": False,
                "token_indices": [0],
                "token_candidate_counts": [2],
                "hint_sources": [],
                "hint_features": [],
                "gold": {
                    "schema": "ud",
                    "source_name": "",
                    "features": {"UPOS": "NOUN"},
                    "lemma": "",
                    "surface_form": "houses",
                    "weight": 1.0,
                },
                "alignment": {
                    "status": "exact-match",
                    "matched_candidate_indices": [1],
                    "matched_candidate_paths": [[1]],
                    "notes": [],
                },
                "token_groups": [
                    {
                        "target_index": 0,
                        "candidate_count": 2,
                        "candidates": [
                            {
                                "language": "eng",
                                "script": "Latn",
                                "surface": "houses",
                                "lemma": "house",
                                "tags": ["n", "sg"],
                                "paradigm": "noun",
                                "section": "main",
                                "source": "monodix-analysis",
                            },
                            {
                                "language": "eng",
                                "script": "Latn",
                                "surface": "houses",
                                "lemma": "house",
                                "tags": ["n", "pl"],
                                "paradigm": "noun",
                                "section": "main",
                                "source": "monodix-analysis",
                            },
                        ],
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    project_config = MorphProjectConfig(
        data=DataConfig(language="hin", script="Deva"),
        model=ModelConfig(model_name="fake-model"),
        training=TrainingConfig(batch_size=1),
        inference=InferenceConfig(batch_size=1),
    )
    monkeypatch.setattr(workflow.MorphProjectConfig, "from_toml", lambda path: project_config)

    class FakeRanker:
        def __init__(self, config: ModelConfig) -> None:
            self.config = config

        def score_text_pairs(self, text_pairs):
            return [0.1 + index for index, _ in enumerate(text_pairs)]

        def save_checkpoint(self, checkpoint_path: Path) -> None:
            checkpoint_path.mkdir(parents=True, exist_ok=True)
            (checkpoint_path / "metadata.json").write_text("{}", encoding="utf-8")

        @classmethod
        def load_checkpoint(cls, checkpoint_path: Path) -> "FakeRanker":
            return cls(ModelConfig(model_name="fake-model"))

    class FakeTrainer:
        def __init__(self, ranker, config) -> None:
            self.ranker = ranker
            self.config = config

        def train(self, dataset):
            return TrainingMetrics(loss=0.0, accuracy=1.0, example_count=len(dataset))

        def evaluate(self, dataset):
            return TrainingMetrics(loss=0.25, accuracy=1.0, example_count=len(dataset))

    monkeypatch.setattr(workflow, "IndicBERTCandidateRanker", FakeRanker)
    monkeypatch.setattr(workflow, "GroupedCandidateTrainer", FakeTrainer)

    output_dir = tmp_path / "workflow"
    result = workflow.run_workflow(
        workflow.MorphRankerWorkflowPaths(
            aligned_input=aligned_path,
            output_dir=output_dir,
            train_config=tmp_path / "train.toml",
            infer_config=tmp_path / "infer.toml",
        )
    )

    assert (output_dir / "training-instances.jsonl").exists()
    assert (output_dir / "ranking-input.jsonl").exists()
    assert (output_dir / "ranker-report.jsonl").exists()
    assert result["instance_count"] == 1
    report_rows = [json.loads(line) for line in (output_dir / "ranker-report.jsonl").read_text(encoding="utf-8").splitlines()]
    assert report_rows[0]["example_id"] == "ex-1"
    assert report_rows[0]["predicted_index"] == 1
    assert report_rows[0]["is_correct"] is True


def test_workflow_controller_bridges_to_scripted_workflow(tmp_path: Path, monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_run_workflow(paths):
        captured["paths"] = paths
        return {"checkpoint_dir": str(tmp_path / "checkpoint"), "report_output": str(tmp_path / "report.jsonl"), "predictions_output": str(tmp_path / "predictions.jsonl")}

    monkeypatch.setattr("bhaashik.morph.ui.app.run_workflow", fake_run_workflow)

    controller = WorkflowController()
    result = controller.run_ml_ranker_workflow(
        aligned_input=tmp_path / "aligned.jsonl",
        output_dir=tmp_path / "workflow",
        train_config=tmp_path / "train.toml",
        infer_config=tmp_path / "infer.toml",
        checkpoint_dir=tmp_path / "checkpoint",
        include_scores=True,
    )

    paths = captured["paths"]
    assert paths.aligned_input == tmp_path / "aligned.jsonl"
    assert paths.include_scores is True
    assert result["checkpoint_dir"] == str(tmp_path / "checkpoint")


def test_workflow_task_manager_runs_workflow_in_background(tmp_path: Path, monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_run_workflow(paths):
        captured["paths"] = paths
        return {"checkpoint_dir": str(tmp_path / "checkpoint"), "report_output": str(tmp_path / "report.jsonl"), "predictions_output": str(tmp_path / "predictions.jsonl")}

    monkeypatch.setattr("bhaashik.morph.ui.app.run_workflow", fake_run_workflow)

    manager = WorkflowTaskManager()
    future = manager.submit_ml_ranker_workflow(
        aligned_input=tmp_path / "aligned.jsonl",
        output_dir=tmp_path / "workflow",
        train_config=tmp_path / "train.toml",
        infer_config=tmp_path / "infer.toml",
        checkpoint_dir=tmp_path / "checkpoint",
        include_scores=False,
    )

    result = future.result(timeout=5)
    manager.shutdown()

    paths = captured["paths"]
    assert paths.aligned_input == tmp_path / "aligned.jsonl"
    assert paths.output_dir == tmp_path / "workflow"
    assert result["checkpoint_dir"] == str(tmp_path / "checkpoint")


def test_indicbert_candidate_ranker_checkpoint_roundtrip_with_fakes(tmp_path: Path, monkeypatch) -> None:
    class FakeTokenizer:
        def __init__(self) -> None:
            self.special_tokens: list[str] = []

        def add_special_tokens(self, payload: dict[str, list[str]]) -> None:
            self.special_tokens.extend(payload.get("additional_special_tokens", []))

        def save_pretrained(self, path: str) -> None:
            target = Path(path)
            target.mkdir(parents=True, exist_ok=True)
            (target / "tokenizer.json").write_text(json.dumps({"special_tokens": self.special_tokens}), encoding="utf-8")

        @classmethod
        def from_pretrained(cls, path: str, use_fast: bool = True) -> "FakeTokenizer":
            data = json.loads((Path(path) / "tokenizer.json").read_text(encoding="utf-8"))
            tokenizer = cls()
            tokenizer.special_tokens = list(data.get("special_tokens", []))
            return tokenizer

        def __len__(self) -> int:
            return 32 + len(self.special_tokens)

    class FakeEncoder:
        def __init__(self) -> None:
            self.config = SimpleNamespace(hidden_size=4)
            self.resized_to = None

        def save_pretrained(self, path: str) -> None:
            target = Path(path)
            target.mkdir(parents=True, exist_ok=True)
            (target / "encoder.json").write_text(json.dumps({"hidden_size": 4}), encoding="utf-8")

        @classmethod
        def from_pretrained(cls, path: str) -> "FakeEncoder":
            json.loads((Path(path) / "encoder.json").read_text(encoding="utf-8"))
            return cls()

        def resize_token_embeddings(self, size: int) -> None:
            self.resized_to = size

    class FakeLinear:
        def __init__(self, hidden_size: int, output_size: int) -> None:
            self.state = {"hidden_size": hidden_size, "output_size": output_size}

        def state_dict(self) -> dict[str, int]:
            return dict(self.state)

        def load_state_dict(self, state: dict[str, int]) -> None:
            self.state = dict(state)

    fake_torch = SimpleNamespace(
        save=lambda obj, path: Path(path).write_text(json.dumps(obj), encoding="utf-8"),
        load=lambda path, map_location=None: json.loads(Path(path).read_text(encoding="utf-8")),
        nn=SimpleNamespace(Linear=FakeLinear),
    )
    fake_transformers = SimpleNamespace(
        AutoTokenizer=SimpleNamespace(from_pretrained=FakeTokenizer.from_pretrained),
        AutoModel=SimpleNamespace(from_pretrained=FakeEncoder.from_pretrained),
    )
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)

    ranker = IndicBERTCandidateRanker(
        config=ModelConfig(model_name="fake-model", add_target_markers=True),
        tokenizer=FakeTokenizer(),
        encoder=FakeEncoder(),
        scoring_head=FakeLinear(4, 1),
    )

    checkpoint_path = tmp_path / "checkpoint"
    ranker.save_checkpoint(checkpoint_path)
    loaded = IndicBERTCandidateRanker.load_checkpoint(checkpoint_path)

    assert loaded.config.model_name == "fake-model"
    assert loaded.tokenizer is not None
    assert loaded.encoder is not None
    assert loaded.scoring_head is not None
