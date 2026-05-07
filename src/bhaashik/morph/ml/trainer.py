from __future__ import annotations

from dataclasses import dataclass
import math

from bhaashik.morph.ml.config import TrainingConfig
from bhaashik.morph.ml.modeling import IndicBERTCandidateRanker
from bhaashik.morph.ml.ranking_inputs import RankingBatch, RankingInputCollator, RankingInputDataset


@dataclass(frozen=True, slots=True)
class TrainingMetrics:
    loss: float
    accuracy: float
    example_count: int


@dataclass(slots=True)
class GroupedCandidateTrainer:
    ranker: IndicBERTCandidateRanker
    config: TrainingConfig = TrainingConfig()
    collator: RankingInputCollator = RankingInputCollator()

    def train(self, dataset: RankingInputDataset) -> TrainingMetrics:
        if self.ranker.scoring_backend is not None:
            return self.evaluate(dataset)

        try:
            from torch.optim import AdamW
        except ImportError as exc:
            raise RuntimeError(
                "Training requires the `ml` dependencies. Install the `ml` extra to run GroupedCandidateTrainer.train."
            ) from exc

        self.ranker.load()
        if self.ranker.encoder is None or self.ranker.scoring_head is None or self.ranker.tokenizer is None:
            raise RuntimeError("Ranker did not initialize tokenizer/encoder/scoring head during load()")

        encoder = self.ranker.encoder
        scoring_head = self.ranker.scoring_head
        tokenizer = self.ranker.tokenizer

        parameters = list(encoder.parameters()) + list(scoring_head.parameters())
        optimizer = AdamW(
            parameters,
            lr=self.config.learning_rate,
            weight_decay=self.config.weight_decay,
        )

        latest_metrics = TrainingMetrics(loss=0.0, accuracy=0.0, example_count=0)
        examples = dataset.as_list()
        for _epoch in range(self.config.num_epochs):
            total_loss = 0.0
            total_examples = 0
            total_correct = 0
            for batch_examples in _batch_examples(examples, self.config.batch_size):
                batch = self.collator.collate(batch_examples)
                sentence_batch, candidate_batch = _to_text_pairs(batch)
                encoded = tokenizer(
                    sentence_batch,
                    candidate_batch,
                    padding=True,
                    truncation=True,
                    max_length=self.ranker.config.max_sequence_length,
                    return_tensors="pt",
                )
                encoder.train()
                scoring_head.train()
                outputs = encoder(**encoded)
                if hasattr(outputs, "pooler_output") and outputs.pooler_output is not None:
                    pooled = outputs.pooler_output
                else:
                    pooled = outputs.last_hidden_state[:, 0, :]
                logits = scoring_head(pooled).squeeze(-1)

                grouped_logits = _group_flat_score_tensor(logits, batch.candidate_counts)
                loss = compute_grouped_negative_log_likelihood_torch(
                    grouped_logits,
                    list(batch.gold_indices),
                    list(batch.weights),
                )
                loss_value = float(loss.item())

                optimizer.zero_grad()
                loss.backward()
                optimizer.step()

                predictions = predict_grouped_indices(
                    [group.detach().tolist() for group in grouped_logits]
                )
                total_correct += sum(
                    1 for gold, predicted in zip(batch.gold_indices, predictions) if gold == predicted
                )
                total_examples += len(batch.gold_indices)
                total_loss += loss_value * len(batch.gold_indices)

            latest_metrics = TrainingMetrics(
                loss=(total_loss / total_examples) if total_examples else 0.0,
                accuracy=(total_correct / total_examples) if total_examples else 0.0,
                example_count=total_examples,
            )
        return latest_metrics

    def evaluate(self, dataset: RankingInputDataset) -> TrainingMetrics:
        examples = dataset.as_list()
        if not examples:
            return TrainingMetrics(loss=0.0, accuracy=0.0, example_count=0)

        total_loss = 0.0
        total_correct = 0
        total_examples = 0
        for batch_examples in _batch_examples(examples, self.config.batch_size):
            batch = self.collator.collate(batch_examples)
            flat_scores = self.ranker.score_text_pairs(_to_text_pairs(batch))
            grouped_scores = _group_flat_scores(flat_scores, batch.candidate_counts)
            predictions = predict_grouped_indices(grouped_scores)
            total_correct += sum(
                1 for gold, predicted in zip(batch.gold_indices, predictions) if gold == predicted
            )
            total_loss += compute_grouped_negative_log_likelihood(
                grouped_scores,
                list(batch.gold_indices),
                list(batch.weights),
            ) * len(batch.gold_indices)
            total_examples += len(batch.gold_indices)

        return TrainingMetrics(
            loss=total_loss / total_examples,
            accuracy=total_correct / total_examples,
            example_count=total_examples,
        )


def compute_grouped_negative_log_likelihood(
    grouped_scores: list[list[float]],
    gold_indices: list[int],
    weights: list[float] | None = None,
) -> float:
    if len(grouped_scores) != len(gold_indices):
        raise ValueError("grouped_scores and gold_indices must have the same length")
    if weights is not None and len(weights) != len(grouped_scores):
        raise ValueError("weights length must match grouped_scores length")

    total_loss = 0.0
    total_weight = 0.0
    for index, scores in enumerate(grouped_scores):
        if not scores:
            raise ValueError("grouped_scores must not contain empty candidate groups")
        gold_index = gold_indices[index]
        if gold_index < 0 or gold_index >= len(scores):
            raise IndexError("gold index is out of range for a candidate group")
        max_score = max(scores)
        exp_scores = [math.exp(score - max_score) for score in scores]
        normalizer = sum(exp_scores)
        probability = exp_scores[gold_index] / normalizer
        weight = weights[index] if weights is not None else 1.0
        total_loss += (-math.log(probability)) * weight
        total_weight += weight
    return total_loss / total_weight if total_weight else 0.0


def predict_grouped_indices(grouped_scores: list[list[float]]) -> list[int]:
    predictions: list[int] = []
    for scores in grouped_scores:
        if not scores:
            raise ValueError("grouped_scores must not contain empty candidate groups")
        best_index = max(range(len(scores)), key=lambda index: scores[index])
        predictions.append(best_index)
    return predictions


def compute_grouped_negative_log_likelihood_torch(
    grouped_scores: list[object],
    gold_indices: list[int],
    weights: list[float] | None = None,
):
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError("Torch is required for compute_grouped_negative_log_likelihood_torch") from exc

    if len(grouped_scores) != len(gold_indices):
        raise ValueError("grouped_scores and gold_indices must have the same length")
    if weights is not None and len(weights) != len(grouped_scores):
        raise ValueError("weights length must match grouped_scores length")

    weighted_losses = []
    total_weight = 0.0
    for index, scores in enumerate(grouped_scores):
        if scores.numel() == 0:
            raise ValueError("grouped_scores must not contain empty candidate groups")
        gold_index = gold_indices[index]
        if gold_index < 0 or gold_index >= scores.numel():
            raise IndexError("gold index is out of range for a candidate group")
        log_probs = torch.log_softmax(scores, dim=0)
        weight = weights[index] if weights is not None else 1.0
        weighted_losses.append((-log_probs[gold_index]) * weight)
        total_weight += weight
    if not weighted_losses:
        return torch.tensor(0.0)
    return torch.stack(weighted_losses).sum() / total_weight


def _batch_examples(examples: list, batch_size: int) -> list[list]:
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    return [examples[index : index + batch_size] for index in range(0, len(examples), batch_size)]


def _to_text_pairs(batch: RankingBatch) -> list[tuple[str, str]]:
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


def _group_flat_score_tensor(flat_scores, candidate_counts: tuple[int, ...]) -> list[object]:
    expected = sum(candidate_counts)
    if flat_scores.shape[0] != expected:
        raise ValueError("flat_scores length does not match the total number of candidates")
    grouped_scores: list[object] = []
    offset = 0
    for count in candidate_counts:
        grouped_scores.append(flat_scores[offset : offset + count])
        offset += count
    return grouped_scores
