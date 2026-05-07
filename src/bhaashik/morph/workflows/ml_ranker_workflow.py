from __future__ import annotations

from dataclasses import dataclass
import argparse
import json
from pathlib import Path

from bhaashik.morph.ml import (
    GroupedCandidateTrainer,
    IndicBERTCandidateRanker,
    MorphProjectConfig,
    RankingInputBuilder,
    RankingInputCollator,
    TrainingInstanceBuilder,
)
from bhaashik.morph.ml.trainer import predict_grouped_indices


@dataclass(frozen=True, slots=True)
class MorphRankerWorkflowPaths:
    aligned_input: Path
    output_dir: Path
    train_config: Path = Path("configs/morph-train.template.toml")
    infer_config: Path = Path("configs/morph-infer.template.toml")
    checkpoint_dir: Path | None = None
    training_instances_output: Path | None = None
    ranking_input_output: Path | None = None
    summary_output: Path | None = None
    train_metrics_output: Path | None = None
    eval_metrics_output: Path | None = None
    report_output: Path | None = None
    predictions_output: Path | None = None
    include_scores: bool = False


def run_workflow(paths: MorphRankerWorkflowPaths) -> dict[str, object]:
    train_project = MorphProjectConfig.from_toml(paths.train_config)
    infer_project = MorphProjectConfig.from_toml(paths.infer_config)

    instances = TrainingInstanceBuilder().build_from_jsonl(paths.aligned_input)
    training_instances_output = _resolve_output_path(paths.training_instances_output, paths.output_dir, "training-instances.jsonl")
    instances.write_jsonl(training_instances_output)

    summary = _summarize_training_instances(instances)
    summary_output = _resolve_output_path(paths.summary_output, paths.output_dir, "training-summary.json")
    summary_output.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    ranking_dataset = RankingInputBuilder().build_from_training_instances(instances)
    ranking_input_output = _resolve_output_path(paths.ranking_input_output, paths.output_dir, "ranking-input.jsonl")
    ranking_dataset.write_jsonl(ranking_input_output)

    checkpoint_dir = paths.checkpoint_dir or paths.output_dir / "checkpoint"
    ranker = IndicBERTCandidateRanker(train_project.model)
    trainer = GroupedCandidateTrainer(ranker=ranker, config=train_project.training)
    train_metrics = trainer.train(ranking_dataset)
    ranker.save_checkpoint(checkpoint_dir)

    train_metrics_output = _resolve_output_path(paths.train_metrics_output, paths.output_dir, "train-metrics.json")
    train_metrics_output.write_text(
        json.dumps(_metrics_to_dict(train_metrics, checkpoint_dir), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    loaded_ranker = IndicBERTCandidateRanker.load_checkpoint(checkpoint_dir)
    eval_trainer = GroupedCandidateTrainer(ranker=loaded_ranker, config=infer_project.training)
    eval_metrics = eval_trainer.evaluate(ranking_dataset)
    eval_metrics_output = _resolve_output_path(paths.eval_metrics_output, paths.output_dir, "eval-metrics.json")
    eval_metrics_output.write_text(
        json.dumps(_metrics_to_dict(eval_metrics, checkpoint_dir), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    report_rows = _rank_ranking_dataset(
        loaded_ranker,
        ranking_dataset,
        batch_size=infer_project.inference.batch_size,
        include_scores=paths.include_scores,
    )
    report_output = _resolve_output_path(paths.report_output, paths.output_dir, "ranker-report.jsonl")
    report_output.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in report_rows) + ("\n" if report_rows else ""),
        encoding="utf-8",
    )

    predictions_output = _resolve_output_path(paths.predictions_output, paths.output_dir, "predictions.jsonl")
    prediction_rows = [
        {
            "example_id": row["example_id"],
            "input_type": row["input_type"],
            "predicted_index": row["predicted_index"],
            "predicted_candidate_text": row["predicted_candidate_text"],
        }
        for row in report_rows
    ]
    predictions_output.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in prediction_rows) + ("\n" if prediction_rows else ""),
        encoding="utf-8",
    )

    return {
        "training_instances_output": str(training_instances_output),
        "summary_output": str(summary_output),
        "ranking_input_output": str(ranking_input_output),
        "checkpoint_dir": str(checkpoint_dir),
        "train_metrics_output": str(train_metrics_output),
        "eval_metrics_output": str(eval_metrics_output),
        "report_output": str(report_output),
        "predictions_output": str(predictions_output),
        "instance_count": instances.total_instances,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the morphological ranker workflow end to end.")
    parser.add_argument("--aligned-input", type=Path, required=True, help="Aligned local-morph JSONL file")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("reports/morph-ranker-workflow"),
        help="Directory where workflow artifacts should be written",
    )
    parser.add_argument(
        "--train-config",
        type=Path,
        default=Path("configs/morph-train.template.toml"),
        help="Training TOML config",
    )
    parser.add_argument(
        "--infer-config",
        type=Path,
        default=Path("configs/morph-infer.template.toml"),
        help="Inference TOML config",
    )
    parser.add_argument(
        "--checkpoint-dir",
        type=Path,
        default=None,
        help="Optional checkpoint output directory",
    )
    parser.add_argument(
        "--include-scores",
        action="store_true",
        help="Include full candidate score lists in the report",
    )
    args = parser.parse_args(argv)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    result = run_workflow(
        MorphRankerWorkflowPaths(
            aligned_input=args.aligned_input,
            output_dir=args.output_dir,
            train_config=args.train_config,
            infer_config=args.infer_config,
            checkpoint_dir=args.checkpoint_dir,
            include_scores=args.include_scores,
        )
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))


def _resolve_output_path(value: Path | None, output_dir: Path, filename: str) -> Path:
    if value is not None:
        value.parent.mkdir(parents=True, exist_ok=True)
        return value
    output_path = output_dir / filename
    output_path.parent.mkdir(parents=True, exist_ok=True)
    return output_path


def _metrics_to_dict(metrics, checkpoint_dir: Path) -> dict[str, object]:
    return {
        "loss": metrics.loss,
        "accuracy": metrics.accuracy,
        "example_count": metrics.example_count,
        "checkpoint_dir": str(checkpoint_dir),
    }


def _summarize_training_instances(instances) -> dict[str, object]:
    single_token_instances = list(instances.single_token_instances)
    multi_word_instances = list(instances.multi_word_instances)
    candidate_counts = [len(instance.candidates) for instance in single_token_instances]
    candidate_counts.extend(len(instance.candidate_paths) for instance in multi_word_instances)
    multi_word_candidate_path_counts = [len(instance.candidate_paths) for instance in multi_word_instances]

    def _stats(values: list[int]) -> dict[str, float | int]:
        if not values:
            return {"min": 0, "max": 0, "mean": 0.0}
        return {
            "min": min(values),
            "max": max(values),
            "mean": sum(values) / len(values),
        }

    return {
        "total_instances": instances.total_instances,
        "single_token_instances": len(single_token_instances),
        "multi_word_instances": len(multi_word_instances),
        "candidate_count": _stats(candidate_counts),
        "multi_word_candidate_path_count": _stats(multi_word_candidate_path_counts),
    }


def _rank_ranking_dataset(
    ranker: IndicBERTCandidateRanker,
    dataset,
    *,
    batch_size: int,
    include_scores: bool,
) -> list[dict[str, object]]:
    examples = dataset.as_list()
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    report_rows: list[dict[str, object]] = []
    for batch_examples in _batch_examples(examples, batch_size):
        batch = RankingInputCollator().collate(batch_examples)
        flat_scores = ranker.score_text_pairs(_to_text_pairs(batch))
        grouped_scores = _group_flat_scores(flat_scores, batch.candidate_counts)
        best_indices = predict_grouped_indices(grouped_scores)
        score_slices = batch.score_slices()
        for index, example_id in enumerate(batch.example_ids):
            scores = grouped_scores[index]
            best_index = best_indices[index]
            start, end = score_slices[index]
            gold_index = batch.gold_indices[index]
            gold_score = scores[gold_index]
            predicted_score = scores[best_index]
            row: dict[str, object] = {
                "example_id": example_id,
                "input_type": batch.input_types[index],
                "gold_index": gold_index,
                "predicted_index": best_index,
                "gold_candidate_text": batch.candidate_texts[start + gold_index],
                "predicted_candidate_text": batch.candidate_texts[start + best_index],
                "is_correct": best_index == gold_index,
                "score_margin": predicted_score - gold_score,
                "score_count": len(scores),
            }
            if include_scores:
                row["scores"] = scores
                row["candidate_texts"] = list(batch.candidate_texts[start:end])
            report_rows.append(row)
    return report_rows


def _batch_examples(examples: list, batch_size: int) -> list[list]:
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    return [examples[index : index + batch_size] for index in range(0, len(examples), batch_size)]


def _to_text_pairs(batch) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    sentence_index = 0
    candidate_offset = 0
    for count in batch.candidate_counts:
        sentence_text = batch.sentence_texts[sentence_index]
        for _ in range(count):
            pairs.append((sentence_text, batch.candidate_texts[candidate_offset]))
            candidate_offset += 1
        sentence_index += 1
    return pairs


def _group_flat_scores(flat_scores: list[float], candidate_counts: tuple[int, ...]) -> list[list[float]]:
    expected = sum(candidate_counts)
    if len(flat_scores) != expected:
        raise ValueError("flat_scores length does not match the total number of candidates")
    grouped_scores: list[list[float]] = []
    offset = 0
    for count in candidate_counts:
        grouped_scores.append(list(flat_scores[offset : offset + count]))
        offset += count
    return grouped_scores
