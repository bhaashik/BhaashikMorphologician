from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class TargetMarkerConfig:
    start_token: str = "<t>"
    end_token: str = "</t>"


@dataclass(frozen=True, slots=True)
class ModelConfig:
    model_name: str = "ai4bharat/IndicBERTv2-MLM-only"
    max_sequence_length: int = 256
    use_fast_tokenizer: bool = True
    add_target_markers: bool = True


@dataclass(frozen=True, slots=True)
class DataConfig:
    language: str
    script: str
    monodix_path: Path | None = None
    unimorph_path: Path | None = None
    train_path: Path | None = None
    validation_path: Path | None = None
    test_path: Path | None = None
    candidate_limit: int = 32


@dataclass(frozen=True, slots=True)
class TrainingConfig:
    batch_size: int = 8
    learning_rate: float = 5.0e-5
    num_epochs: int = 3
    weight_decay: float = 0.01


@dataclass(frozen=True, slots=True)
class InferenceConfig:
    checkpoint_path: Path | None = None
    batch_size: int = 8
    return_all_scores: bool = False


@dataclass(frozen=True, slots=True)
class MorphProjectConfig:
    data: DataConfig
    model: ModelConfig = ModelConfig()
    training: TrainingConfig = TrainingConfig()
    inference: InferenceConfig = InferenceConfig()
    markers: TargetMarkerConfig = TargetMarkerConfig()
