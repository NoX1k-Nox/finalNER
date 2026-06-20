"""No-op cross-encoder used so Graphiti can initialise without OpenAI logprobs.

Graphiti's default `OpenAIRerankerClient` requires `logit_bias` + `logprobs`,
which GigaChat does not support. This stub preserves the input order and
assigns a flat score; reranking only matters during search, not ingestion.
"""

from graphiti_core.cross_encoder.client import CrossEncoderClient


class NoOpRerankerClient(CrossEncoderClient):
    async def rank(self, query: str, passages: list[str]) -> list[tuple[str, float]]:
        return [(passage, 1.0) for passage in passages]
