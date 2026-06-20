from __future__ import annotations

from typing import Any

from pydantic import PrivateAttr

from graphiti_core.driver.neo4j.operations.entity_edge_ops import Neo4jEntityEdgeOperations
from graphiti_core.driver.neo4j.operations.entity_node_ops import Neo4jEntityNodeOperations
from graphiti_core.driver.neo4j.operations.search_ops import Neo4jSearchOperations
from graphiti_core.driver.neo4j_driver import Neo4jDriver
from graphiti_core.driver.neo4j_qdrant.qdrant_store import QdrantVectorStore
from graphiti_core.driver.search_interface.search_interface import SearchInterface
from graphiti_core.edges import EntityEdge
from graphiti_core.nodes import EntityNode


class _QdrantSearchInterface(SearchInterface):
    _ops: Any = PrivateAttr(default=None)

    def __init__(self, ops: Neo4jSearchOperations, **data: Any) -> None:
        super().__init__(**data)
        self._ops = ops

    async def node_similarity_search(self, driver, search_vector, search_filter, group_ids=None, limit=10, min_score=0.6, query_text=None):
        return await self._ops.node_similarity_search(driver, search_vector, search_filter, group_ids, limit, min_score, query_text)

    async def node_fulltext_search(self, driver, query, search_filter, group_ids=None, limit=10):
        return await self._ops.node_sparse_search(driver, query, search_filter, group_ids, limit)

    async def node_bfs_search(self, driver, bfs_origin_node_uuids, search_filter, bfs_max_depth, group_ids=None, limit=10):
        return await self._ops.node_bfs_search(driver, bfs_origin_node_uuids, search_filter, bfs_max_depth, group_ids, limit)

    async def edge_similarity_search(self, driver, search_vector, source_node_uuid, target_node_uuid, search_filter, group_ids=None, limit=10, min_score=0.6):
        return await self._ops.edge_similarity_search(driver, search_vector, source_node_uuid, target_node_uuid, search_filter, group_ids, limit, min_score)

    async def edge_fulltext_search(self, driver, query, search_filter, group_ids=None, limit=10):
        return await self._ops.edge_sparse_search(driver, query, search_filter, group_ids, limit)

    async def edge_bfs_search(self, driver, bfs_origin_node_uuids, bfs_max_depth, search_filter, group_ids=None, limit=10):
        return await self._ops.edge_bfs_search(driver, bfs_origin_node_uuids, bfs_max_depth, search_filter, group_ids, limit)

    async def episode_fulltext_search(self, driver, query, search_filter, group_ids=None, limit=10):
        return await self._ops.episode_fulltext_search(driver, query, search_filter, group_ids, limit)

    async def community_fulltext_search(self, driver, query, group_ids=None, limit=10):
        return await self._ops.community_fulltext_search(driver, query, group_ids, limit)

    async def community_similarity_search(self, driver, search_vector, group_ids=None, limit=10, min_score=0.6):
        return await self._ops.community_similarity_search(driver, search_vector, group_ids, limit, min_score)

    async def node_distance_reranker(self, driver, node_uuids, center_node_uuid, min_score=0):
        raise NotImplementedError

    async def episode_mentions_reranker(self, driver, node_uuids, min_score=0):
        raise NotImplementedError

    async def get_embeddings_for_communities(self, driver, communities):
        raise NotImplementedError

    def build_node_search_filters(self, search_filters):
        return self._ops.build_node_search_filters(search_filters)

    def build_edge_search_filters(self, search_filters):
        return self._ops.build_edge_search_filters(search_filters)


class Neo4jQdrantDriver(Neo4jDriver):

    skip_neo4j_vectors: bool = True

    def __init__(
        self,
        uri: str,
        user: str | None,
        password: str | None,
        database: str = 'neo4j',
        qdrant_url: str = 'http://localhost:6333',
        qdrant_api_key: str | None = None,
        embedding_dim: int = 512,
    ) -> None:
        super().__init__(uri=uri, user=user, password=password, database=database)
        self._qdrant = QdrantVectorStore(
            url=qdrant_url,
            api_key=qdrant_api_key,
            embedding_dim=embedding_dim,
        )
        self._entity_node_ops = Neo4jEntityNodeOperations(qdrant=self._qdrant)
        self._entity_edge_ops = Neo4jEntityEdgeOperations(qdrant=self._qdrant)
        self._search_ops = Neo4jSearchOperations(qdrant=self._qdrant)
        self.search_interface = _QdrantSearchInterface(self._search_ops)

    async def build_indices_and_constraints(self, delete_existing: bool = False) -> None:
        await super().build_indices_and_constraints(delete_existing)
        await self._qdrant.init_collections()

    async def after_bulk_save(
        self,
        nodes: list[EntityNode],
        edges: list[EntityEdge],
    ) -> None:
        await self._qdrant.upsert_nodes_bulk(nodes)
        await self._qdrant.upsert_edges_bulk(edges)

    async def close(self) -> None:
        await self._qdrant.close()
        await super().close()
