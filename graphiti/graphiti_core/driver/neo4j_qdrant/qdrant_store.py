from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    Fusion,
    FusionQuery,
    MatchAny,
    PointIdsList,
    PointStruct,
    Prefetch,
    SparseVector,
    SparseVectorParams,
    VectorParams,
)

from graphiti_core.edges import EntityEdge
from graphiti_core.nodes import EntityNode

logger = logging.getLogger(__name__)

DENSE_VECTOR = 'dense'
SPARSE_VECTOR = 'sparse'

# Qdrant/bm25: pure token-frequency sparse model, language-agnostic — best for multilingual.
_DEFAULT_SPARSE_MODEL = 'Qdrant/bm25'


class _SparseEncoder:
    """Thread-safe lazy wrapper around fastembed SparseTextEmbedding."""

    _model: Any = None
    _lock: threading.Lock = threading.Lock()
    _loaded_name: str | None = None

    @classmethod
    def _ensure(cls, model_name: str) -> Any:
        if cls._model is not None and cls._loaded_name == model_name:
            return cls._model
        with cls._lock:
            if cls._model is not None and cls._loaded_name == model_name:
                return cls._model
            from fastembed.sparse import SparseTextEmbedding
            logger.info('Loading sparse encoder: %s', model_name)
            cls._model = SparseTextEmbedding(model_name=model_name)
            cls._loaded_name = model_name
        return cls._model

    @classmethod
    def encode_sync(cls, texts: list[str], model_name: str) -> list[SparseVector]:
        model = cls._ensure(model_name)
        results = []
        for emb in model.embed(texts):
            results.append(SparseVector(
                indices=emb.indices.tolist(),
                values=emb.values.tolist(),
            ))
        return results


class QdrantVectorStore:
    NODES = 'graphiti_entity_nodes'
    EDGES = 'graphiti_entity_edges'

    def __init__(
        self,
        url: str,
        api_key: str | None,
        embedding_dim: int,
        sparse_model: str = _DEFAULT_SPARSE_MODEL,
    ) -> None:
        self._client = AsyncQdrantClient(url=url, api_key=api_key)
        self._dim = embedding_dim
        self._sparse_model = sparse_model

    # ── sparse encoding ──────────────────────────────────────────────────────

    async def _encode_sparse(self, texts: list[str]) -> list[SparseVector]:
        return await asyncio.to_thread(_SparseEncoder.encode_sync, texts, self._sparse_model)

    # ── collection lifecycle ─────────────────────────────────────────────────

    async def init_collections(self) -> None:
        for name in (self.NODES, self.EDGES):
            needs_create = True
            if await self._client.collection_exists(name):
                info = await self._client.get_collection(name)
                has_sparse = bool(info.config.params.sparse_vectors)
                vectors_cfg = info.config.params.vectors
                current_dim = (
                    vectors_cfg.get(DENSE_VECTOR).size
                    if isinstance(vectors_cfg, dict) and DENSE_VECTOR in vectors_cfg
                    else getattr(vectors_cfg, 'size', None)
                )
                dim_ok = current_dim == self._dim
                if has_sparse and dim_ok:
                    needs_create = False
                else:
                    reason = 'no sparse vectors' if not has_sparse else f'dim mismatch ({current_dim}→{self._dim})'
                    logger.info('Qdrant collection %s recreating: %s', name, reason)
                    await self._client.delete_collection(name)

            if needs_create:
                await self._client.create_collection(
                    collection_name=name,
                    vectors_config={
                        DENSE_VECTOR: VectorParams(size=self._dim, distance=Distance.COSINE),
                    },
                    sparse_vectors_config={
                        SPARSE_VECTOR: SparseVectorParams(),
                    },
                )
                logger.info('Created Qdrant collection with sparse+dense: %s', name)

    async def close(self) -> None:
        await self._client.close()

    # ── upsert ───────────────────────────────────────────────────────────────

    @staticmethod
    def _node_sparse_text(node: EntityNode) -> str:
        parts = [node.name]
        if node.summary:
            parts.append(node.summary)
        if node.aliases:
            parts.extend(node.aliases)
        return '. '.join(parts)

    @staticmethod
    def _edge_sparse_text(edge: EntityEdge) -> str:
        return edge.fact or ''

    async def upsert_node(self, node: EntityNode) -> None:
        if not node.name_embedding:
            return
        sparse_vecs = await self._encode_sparse([self._node_sparse_text(node)])
        await self._client.upsert(
            collection_name=self.NODES,
            points=[PointStruct(
                id=node.uuid,
                vector={DENSE_VECTOR: node.name_embedding, SPARSE_VECTOR: sparse_vecs[0]},
                payload={'group_id': node.group_id, 'name': node.name},
            )],
        )

    async def upsert_nodes_bulk(self, nodes: list[EntityNode]) -> None:
        nodes = [n for n in nodes if n.name_embedding]
        if not nodes:
            return
        sparse_vecs = await self._encode_sparse([self._node_sparse_text(n) for n in nodes])
        points = [
            PointStruct(
                id=n.uuid,
                vector={DENSE_VECTOR: n.name_embedding, SPARSE_VECTOR: sv},
                payload={'group_id': n.group_id, 'name': n.name},
            )
            for n, sv in zip(nodes, sparse_vecs, strict=True)
        ]
        await self._client.upsert(collection_name=self.NODES, points=points)

    async def upsert_edge(self, edge: EntityEdge) -> None:
        if not edge.fact_embedding:
            return
        sparse_vecs = await self._encode_sparse([self._edge_sparse_text(edge)])
        await self._client.upsert(
            collection_name=self.EDGES,
            points=[PointStruct(
                id=edge.uuid,
                vector={DENSE_VECTOR: edge.fact_embedding, SPARSE_VECTOR: sparse_vecs[0]},
                payload={
                    'group_id': edge.group_id,
                    'source_uuid': edge.source_node_uuid,
                    'target_uuid': edge.target_node_uuid,
                },
            )],
        )

    async def upsert_edges_bulk(self, edges: list[EntityEdge]) -> None:
        edges = [e for e in edges if e.fact_embedding]
        if not edges:
            return
        sparse_vecs = await self._encode_sparse([self._edge_sparse_text(e) for e in edges])
        points = [
            PointStruct(
                id=e.uuid,
                vector={DENSE_VECTOR: e.fact_embedding, SPARSE_VECTOR: sv},
                payload={
                    'group_id': e.group_id,
                    'source_uuid': e.source_node_uuid,
                    'target_uuid': e.target_node_uuid,
                },
            )
            for e, sv in zip(edges, sparse_vecs, strict=True)
        ]
        await self._client.upsert(collection_name=self.EDGES, points=points)

    async def update_edge_group_ids(self, uuid_to_group_id: dict[str, str]) -> None:
        """Sync trust-routing group_id changes to Qdrant payload.

        apply_trust_routing patches group_id in Neo4j after edges are already stored in Qdrant
        with the original feed_id.  Without this call, Qdrant payload group_id stays stale
        and group_id-filtered searches return 0 results for non-main groups.
        """
        if not uuid_to_group_id:
            return
        # Batch by target group to minimise round-trips.
        by_group: dict[str, list[str]] = {}
        for uuid, grp in uuid_to_group_id.items():
            by_group.setdefault(grp, []).append(uuid)
        for grp, uuids in by_group.items():
            try:
                await self._client.set_payload(
                    collection_name=self.EDGES,
                    payload={'group_id': grp},
                    points=uuids,
                )
            except Exception:
                pass  # edge may not be in Qdrant (no embedding) — skip silently

    # ── search ────────────────────────────────────────────────────────────────

    def _group_filter(self, group_ids: list[str] | None) -> Filter | None:
        if not group_ids:
            return None
        return Filter(must=[FieldCondition(key='group_id', match=MatchAny(any=group_ids))])

    async def search_nodes(
        self,
        vector: list[float],
        group_ids: list[str] | None,
        limit: int,
        min_score: float,
    ) -> list[tuple[str, float]]:
        response = await self._client.query_points(
            collection_name=self.NODES,
            query=vector,
            using=DENSE_VECTOR,
            limit=limit,
            score_threshold=min_score,
            query_filter=self._group_filter(group_ids),
        )
        return [(str(r.id), r.score) for r in response.points]

    async def search_nodes_sparse(
        self,
        text: str,
        group_ids: list[str] | None,
        limit: int,
    ) -> list[tuple[str, float]]:
        sparse_vecs = await self._encode_sparse([text])
        response = await self._client.query_points(
            collection_name=self.NODES,
            query=sparse_vecs[0],
            using=SPARSE_VECTOR,
            limit=limit,
            query_filter=self._group_filter(group_ids),
        )
        return [(str(r.id), r.score) for r in response.points]

    async def search_nodes_hybrid(
        self,
        text: str,
        dense_vector: list[float],
        group_ids: list[str] | None,
        limit: int,
    ) -> list[tuple[str, float]]:
        sparse_vecs = await self._encode_sparse([text])
        q_filter = self._group_filter(group_ids)
        response = await self._client.query_points(
            collection_name=self.NODES,
            prefetch=[
                Prefetch(query=dense_vector, using=DENSE_VECTOR, limit=2 * limit, filter=q_filter),
                Prefetch(query=sparse_vecs[0], using=SPARSE_VECTOR, limit=2 * limit, filter=q_filter),
            ],
            query=FusionQuery(fusion=Fusion.RRF),
            limit=limit,
        )
        return [(str(r.id), r.score) for r in response.points]

    async def search_edges(
        self,
        vector: list[float],
        group_ids: list[str] | None,
        source_uuid: str | None,
        target_uuid: str | None,
        limit: int,
        min_score: float,
    ) -> list[tuple[str, float]]:
        must: list[Any] = []
        if group_ids:
            must.append(FieldCondition(key='group_id', match=MatchAny(any=group_ids)))
        if source_uuid:
            must.append(FieldCondition(key='source_uuid', match=MatchAny(any=[source_uuid])))
        if target_uuid:
            must.append(FieldCondition(key='target_uuid', match=MatchAny(any=[target_uuid])))
        response = await self._client.query_points(
            collection_name=self.EDGES,
            query=vector,
            using=DENSE_VECTOR,
            limit=limit,
            score_threshold=min_score,
            query_filter=Filter(must=must) if must else None,
        )
        return [(str(r.id), r.score) for r in response.points]

    async def search_edges_sparse(
        self,
        text: str,
        group_ids: list[str] | None,
        source_uuid: str | None,
        target_uuid: str | None,
        limit: int,
    ) -> list[tuple[str, float]]:
        sparse_vecs = await self._encode_sparse([text])
        must: list[Any] = []
        if group_ids:
            must.append(FieldCondition(key='group_id', match=MatchAny(any=group_ids)))
        if source_uuid:
            must.append(FieldCondition(key='source_uuid', match=MatchAny(any=[source_uuid])))
        if target_uuid:
            must.append(FieldCondition(key='target_uuid', match=MatchAny(any=[target_uuid])))
        response = await self._client.query_points(
            collection_name=self.EDGES,
            query=sparse_vecs[0],
            using=SPARSE_VECTOR,
            limit=limit,
            query_filter=Filter(must=must) if must else None,
        )
        return [(str(r.id), r.score) for r in response.points]

    # ── embeddings retrieval ──────────────────────────────────────────────────

    async def get_node_embeddings(self, uuids: list[str]) -> dict[str, list[float]]:
        points = await self._client.retrieve(
            collection_name=self.NODES, ids=uuids, with_vectors=[DENSE_VECTOR]
        )
        result = {}
        for p in points:
            if isinstance(p.vector, dict) and DENSE_VECTOR in p.vector:
                result[str(p.id)] = p.vector[DENSE_VECTOR]
        return result

    async def get_edge_embeddings(self, uuids: list[str]) -> dict[str, list[float]]:
        points = await self._client.retrieve(
            collection_name=self.EDGES, ids=uuids, with_vectors=[DENSE_VECTOR]
        )
        result = {}
        for p in points:
            if isinstance(p.vector, dict) and DENSE_VECTOR in p.vector:
                result[str(p.id)] = p.vector[DENSE_VECTOR]
        return result

    # ── delete ────────────────────────────────────────────────────────────────

    async def delete_nodes(self, uuids: list[str]) -> None:
        if uuids:
            await self._client.delete(
                collection_name=self.NODES,
                points_selector=PointIdsList(points=uuids),
            )

    async def delete_edges(self, uuids: list[str]) -> None:
        if uuids:
            await self._client.delete(
                collection_name=self.EDGES,
                points_selector=PointIdsList(points=uuids),
            )

    async def delete_nodes_by_group(self, group_id: str) -> None:
        await self._client.delete(
            collection_name=self.NODES,
            points_selector=FilterSelector(
                filter=Filter(must=[FieldCondition(key='group_id', match=MatchAny(any=[group_id]))])
            ),
        )

    async def delete_edges_by_group(self, group_id: str) -> None:
        await self._client.delete(
            collection_name=self.EDGES,
            points_selector=FilterSelector(
                filter=Filter(must=[FieldCondition(key='group_id', match=MatchAny(any=[group_id]))])
            ),
        )
