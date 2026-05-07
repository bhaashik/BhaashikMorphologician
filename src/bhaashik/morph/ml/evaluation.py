from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EvaluationSummary:
    example_count: int
    top1_accuracy: float


def compute_top1_accuracy(gold_indices: list[int], predicted_indices: list[int]) -> float:
    if not gold_indices:
        return 0.0
    if len(gold_indices) != len(predicted_indices):
        raise ValueError("gold_indices and predicted_indices must have the same length")
    correct = sum(1 for gold, predicted in zip(gold_indices, predicted_indices) if gold == predicted)
    return correct / len(gold_indices)

