"""Build a configured Graphiti instance for the local stack."""

from __future__ import annotations

import os

from graphiti_core import Graphiti
from graphiti_core.llm_client.config import LLMConfig

from app.clients.hf_embedder import HuggingFaceEmbedder, HuggingFaceEmbedderConfig
from app.clients.litellm_llm_client import LiteLLMGigaChatClient
from graphiti_core.driver.neo4j_qdrant import Neo4jQdrantDriver
from app.clients.noop_reranker import NoOpRerankerClient
from app.config import settings
from app.repositories.sources import get_registry


def build_llm_config() -> LLMConfig:
    return LLMConfig(
        api_key=settings.litellm_api_key,
        model=settings.litellm_model,
        small_model=settings.litellm_small_model,
        base_url=settings.litellm_base_url,
        temperature=settings.litellm_temperature,
        max_tokens=settings.litellm_max_tokens,
    )


def build_embedder() -> HuggingFaceEmbedder:
    return HuggingFaceEmbedder(
        HuggingFaceEmbedderConfig(
            model_name=settings.embedder_model,
            embedding_dim=settings.embedding_dim,
        )
    )


def build_graphiti() -> Graphiti:
    os.environ.setdefault('EMBEDDING_DIM', str(settings.embedding_dim))

    driver = Neo4jQdrantDriver(
        uri=settings.neo4j_uri,
        user=settings.neo4j_user,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
        qdrant_url=settings.qdrant_url,
        qdrant_api_key=settings.qdrant_api_key,
        embedding_dim=settings.embedding_dim,
    )
    llm_client = LiteLLMGigaChatClient(build_llm_config())
    embedder = build_embedder()
    cross_encoder = NoOpRerankerClient()

    return Graphiti(
        graph_driver=driver,
        llm_client=llm_client,
        embedder=embedder,
        cross_encoder=cross_encoder,
        max_coroutines=settings.semaphore_limit,
        trust_registry=get_registry(),
    )
