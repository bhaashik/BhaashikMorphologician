from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Callable

from bhaashik.morph.ml.config import ModelConfig


@dataclass(slots=True)
class IndicBERTCandidateRanker:
    config: ModelConfig = ModelConfig()
    scoring_backend: Callable[[list[tuple[str, str]]], list[float]] | None = None
    tokenizer: object | None = None
    encoder: object | None = None
    scoring_head: object | None = None
    device: str = "cpu"

    def load(self) -> None:
        if self.scoring_backend is not None:
            return
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "Model loading requires the `ml` dependencies. Install the `ml` extra to use IndicBERTCandidateRanker."
            ) from exc

        tokenizer = AutoTokenizer.from_pretrained(
            self.config.model_name,
            use_fast=self.config.use_fast_tokenizer,
        )
        if self.config.add_target_markers:
            tokenizer.add_special_tokens(
                {"additional_special_tokens": ["<t>", "</t>"]}
            )

        encoder = AutoModel.from_pretrained(self.config.model_name)
        if self.config.add_target_markers:
            encoder.resize_token_embeddings(len(tokenizer))

        hidden_size = getattr(getattr(encoder, "config", None), "hidden_size", None)
        if hidden_size is None:
            raise RuntimeError("Loaded encoder does not expose a hidden_size in its config")

        scoring_head = torch.nn.Linear(hidden_size, 1)
        self.tokenizer = tokenizer
        self.encoder = encoder
        self.scoring_head = scoring_head
        self.device = "cpu"

    def score_text_pairs(self, text_pairs: list[tuple[str, str]]) -> list[float]:
        if self.scoring_backend is not None:
            scores = self.scoring_backend(text_pairs)
            if len(scores) != len(text_pairs):
                raise ValueError("scoring_backend returned a score count that does not match text_pairs")
            return [float(score) for score in scores]

        if self.tokenizer is None or self.encoder is None or self.scoring_head is None:
            self.load()

        assert self.tokenizer is not None
        assert self.encoder is not None
        assert self.scoring_head is not None

        try:
            import torch
        except ImportError as exc:
            raise RuntimeError(
                "Scoring text pairs requires the `ml` dependencies. Install the `ml` extra first."
            ) from exc

        sentence_texts = [sentence for sentence, _ in text_pairs]
        candidate_texts = [candidate for _, candidate in text_pairs]
        encoded = self.tokenizer(
            sentence_texts,
            candidate_texts,
            padding=True,
            truncation=True,
            max_length=self.config.max_sequence_length,
            return_tensors="pt",
        )
        self.encoder.eval()
        self.scoring_head.eval()
        with torch.no_grad():
            outputs = self.encoder(**encoded)
            if hasattr(outputs, "pooler_output") and outputs.pooler_output is not None:
                pooled = outputs.pooler_output
            else:
                pooled = outputs.last_hidden_state[:, 0, :]
            logits = self.scoring_head(pooled).squeeze(-1)
        return [float(value) for value in logits.tolist()]

    def save_checkpoint(self, checkpoint_path: Path) -> None:
        if self.tokenizer is None or self.encoder is None or self.scoring_head is None:
            raise RuntimeError("Ranker must be loaded before saving a checkpoint")
        try:
            import torch
        except ImportError as exc:
            raise RuntimeError("Saving checkpoints requires the `ml` dependencies.") from exc

        checkpoint_path.mkdir(parents=True, exist_ok=True)
        metadata = {
            "config": {
                "model_name": self.config.model_name,
                "max_sequence_length": self.config.max_sequence_length,
                "use_fast_tokenizer": self.config.use_fast_tokenizer,
                "add_target_markers": self.config.add_target_markers,
            },
            "device": self.device,
        }
        (checkpoint_path / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

        tokenizer_dir = checkpoint_path / "tokenizer"
        encoder_dir = checkpoint_path / "encoder"
        if hasattr(self.tokenizer, "save_pretrained"):
            self.tokenizer.save_pretrained(str(tokenizer_dir))
        else:
            raise RuntimeError("Tokenizer does not support save_pretrained()")

        if hasattr(self.encoder, "save_pretrained"):
            self.encoder.save_pretrained(str(encoder_dir))
        else:
            raise RuntimeError("Encoder does not support save_pretrained()")

        torch.save(self.scoring_head.state_dict(), checkpoint_path / "scoring_head.pt")

    @classmethod
    def load_checkpoint(cls, checkpoint_path: Path) -> IndicBERTCandidateRanker:
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "Loading checkpoints requires the `ml` dependencies. Install the `ml` extra to use load_checkpoint()."
            ) from exc

        metadata_path = checkpoint_path / "metadata.json"
        if not metadata_path.exists():
            raise FileNotFoundError(metadata_path)
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        config_data = metadata.get("config", {})
        config = ModelConfig(
            model_name=str(config_data.get("model_name", ModelConfig.model_name)),
            max_sequence_length=int(config_data.get("max_sequence_length", ModelConfig.max_sequence_length)),
            use_fast_tokenizer=bool(config_data.get("use_fast_tokenizer", ModelConfig.use_fast_tokenizer)),
            add_target_markers=bool(config_data.get("add_target_markers", ModelConfig.add_target_markers)),
        )

        tokenizer_dir = checkpoint_path / "tokenizer"
        encoder_dir = checkpoint_path / "encoder"
        tokenizer = AutoTokenizer.from_pretrained(str(tokenizer_dir if tokenizer_dir.exists() else checkpoint_path))
        if config.add_target_markers:
            tokenizer.add_special_tokens({"additional_special_tokens": ["<t>", "</t>"]})

        encoder_source = encoder_dir if encoder_dir.exists() else checkpoint_path
        encoder = AutoModel.from_pretrained(str(encoder_source))
        if config.add_target_markers:
            encoder.resize_token_embeddings(len(tokenizer))

        hidden_size = getattr(getattr(encoder, "config", None), "hidden_size", None)
        if hidden_size is None:
            raise RuntimeError("Loaded checkpoint encoder does not expose a hidden_size in its config")

        scoring_head = torch.nn.Linear(hidden_size, 1)
        scoring_head_path = checkpoint_path / "scoring_head.pt"
        if scoring_head_path.exists():
            scoring_head.load_state_dict(torch.load(scoring_head_path, map_location="cpu"))

        return cls(
            config=config,
            tokenizer=tokenizer,
            encoder=encoder,
            scoring_head=scoring_head,
            device=str(metadata.get("device", "cpu")),
        )
