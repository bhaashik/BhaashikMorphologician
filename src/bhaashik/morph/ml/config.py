from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import tomllib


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

    @classmethod
    def from_toml(cls, path: Path) -> MorphProjectConfig:
        return cls.from_mapping(tomllib.loads(path.read_text(encoding="utf-8")), base_dir=path.parent)

    @classmethod
    def from_mapping(
        cls,
        mapping: dict[str, Any],
        *,
        base_dir: Path | None = None,
    ) -> MorphProjectConfig:
        base_dir = base_dir or Path(".")
        data = DataConfig(
            language=str(mapping["language"]),
            script=str(mapping["script"]),
            monodix_path=_resolve_path(mapping.get("monodix_path"), base_dir),
            unimorph_path=_resolve_path(mapping.get("unimorph_path"), base_dir),
            train_path=_resolve_path(mapping.get("train_path"), base_dir),
            validation_path=_resolve_path(mapping.get("validation_path"), base_dir),
            test_path=_resolve_path(mapping.get("test_path"), base_dir),
            candidate_limit=int(mapping.get("candidate_limit", 32)),
        )
        model = ModelConfig(
            model_name=str(mapping.get("model_name", "ai4bharat/IndicBERTv2-MLM-only")),
            max_sequence_length=int(mapping.get("max_sequence_length", 256)),
            use_fast_tokenizer=bool(mapping.get("use_fast_tokenizer", True)),
            add_target_markers=bool(mapping.get("add_target_markers", True)),
        )
        training = TrainingConfig(
            batch_size=int(mapping.get("batch_size", 8)),
            learning_rate=float(mapping.get("learning_rate", 5.0e-5)),
            num_epochs=int(mapping.get("num_epochs", 3)),
            weight_decay=float(mapping.get("weight_decay", 0.01)),
        )
        inference = InferenceConfig(
            checkpoint_path=_resolve_path(mapping.get("checkpoint_path"), base_dir),
            batch_size=int(mapping.get("inference_batch_size", mapping.get("batch_size", 8))),
            return_all_scores=bool(mapping.get("return_all_scores", False)),
        )
        markers = TargetMarkerConfig(
            start_token=str(mapping.get("target_start_token", "<t>")),
            end_token=str(mapping.get("target_end_token", "</t>")),
        )
        return cls(data=data, model=model, training=training, inference=inference, markers=markers)


def _resolve_path(value: Any, base_dir: Path) -> Path | None:
    if value in (None, ""):
        return None
    path = Path(str(value))
    if path.is_absolute():
        return path
    return base_dir / path
