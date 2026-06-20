"""Local HuggingFace EmbedderClient for Graphiti.

Wraps a `sentence-transformers` model (default
`distiluse-base-multilingual-cased-v1`, 512 dims) and exposes Graphiti's async
`create` / `create_batch` interface. The model is loaded lazily once at first
use and reused thereafter.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Iterable
from typing import Any

from graphiti_core.embedder.client import EmbedderClient, EmbedderConfig

logger = logging.getLogger(__name__)


class HuggingFaceEmbedderConfig(EmbedderConfig):
    model_name: str = 'sentence-transformers/distiluse-base-multilingual-cased-v1'
    embedding_dim: int = 512
    device: str | None = None
    normalize: bool = True
    batch_size: int = 32


class HuggingFaceEmbedder(EmbedderClient):
    _model: Any = None
    _model_lock: threading.Lock = threading.Lock()
    _loaded_name: str | None = None

    def __init__(self, config: HuggingFaceEmbedderConfig | None = None) -> None:
        self.config = config or HuggingFaceEmbedderConfig()

    @classmethod
    def warmup(cls, config: HuggingFaceEmbedderConfig) -> None:
        cls._ensure_model(config)

    @classmethod
    def _ensure_model(cls, config: HuggingFaceEmbedderConfig) -> Any:
        if cls._model is not None and cls._loaded_name == config.model_name:
            return cls._model
        with cls._model_lock:
            if cls._model is not None and cls._loaded_name == config.model_name:
                return cls._model
            from sentence_transformers import SentenceTransformer

            logger.info('Loading sentence-transformer model: %s', config.model_name)
            cls._model = SentenceTransformer(config.model_name, device=config.device)
            cls._loaded_name = config.model_name
            logger.info('Model loaded. dim=%s', cls._model.get_sentence_embedding_dimension())
        return cls._model

    def _encode_sync(self, texts: list[str]) -> list[list[float]]:
        model = self._ensure_model(self.config)
        vectors = model.encode(
            texts,
            normalize_embeddings=self.config.normalize,
            batch_size=self.config.batch_size,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vectors.tolist()

    async def create(
        self,
        input_data: str | list[str] | Iterable[int] | Iterable[Iterable[int]],
    ) -> list[float]:
        if isinstance(input_data, str):
            texts = [input_data]
        elif isinstance(input_data, list) and all(isinstance(x, str) for x in input_data):
            texts = input_data
        else:
            raise TypeError('HuggingFaceEmbedder only supports str or list[str] inputs')
        vectors = await asyncio.to_thread(self._encode_sync, texts)
        return vectors[0] if isinstance(input_data, str) else vectors[0]

    async def create_batch(self, input_data_list: list[str]) -> list[list[float]]:
        return await asyncio.to_thread(self._encode_sync, input_data_list)
