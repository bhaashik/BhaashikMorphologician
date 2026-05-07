from __future__ import annotations

from dataclasses import dataclass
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
