from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any

from graphiti_core.trust.engine import decide_trust_group, recompute_status
from graphiti_core.trust.models import TrustGroup

if TYPE_CHECKING:
    from graphiti_core.driver.driver import GraphDriver
    from graphiti_core.edges import EntityEdge
    from graphiti_core.trust.registry import TrustRegistry

logger = logging.getLogger(__name__)

_PATCH_GROUP_ID = """
UNWIND $rows AS row
MATCH ()-[e:RELATES_TO {uuid: row.uuid}]->()
SET e.group_id = row.group_id, e.source_id = row.source_id, e.name = row.name
"""

_UNKNOWN_SOURCE_ID = '__unknown__'


def normalize_edge_name(name: str) -> str:
    if not name:
        return name

    if name == name.upper():
        return name.lower()

    s = re.sub(r'([a-z0-9])([A-Z])', r'\1_\2', name)
    s = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1_\2', s)
    return s.lower()


async def apply_trust_routing(
    driver: 'GraphDriver',
    registry: 'TrustRegistry',
    source_id: str | None,
    edges: list['EntityEdge'],
    has_conflict: bool = False,
    is_succession: bool = False,
) -> dict[str, TrustGroup]:
    if not edges:
        return {}

    effective_source_id = source_id or _UNKNOWN_SOURCE_ID
    profile = registry.get_or_create(effective_source_id)
    recompute_status(profile)

    routing: dict[str, TrustGroup] = {}
    outcome_counters: dict[str, int] = {}

    for edge in edges:
        group = decide_trust_group(profile, has_conflict=has_conflict, is_succession=is_succession, edge_name=edge.name)
        routing[edge.uuid] = group
        outcome_counters[group] = outcome_counters.get(group, 0) + 1
        edge.group_id = group
        edge.name = normalize_edge_name(edge.name)

    name_by_uuid = {e.uuid: e.name for e in edges}

    rows: list[dict[str, Any]] = [
        {'uuid': uid, 'group_id': gid, 'source_id': effective_source_id,
         'name': name_by_uuid[uid]}
        for uid, gid in routing.items()
    ]
    try:
        await driver.execute_query(_PATCH_GROUP_ID, params={'rows': rows})
    except Exception:
        logger.exception(
            'Failed to patch group_id for source=%s, edges=%s',
            effective_source_id,
            list(routing.keys()),
        )

    # Sync group_id changes to Qdrant payload (Neo4jQdrantDriver only).
    # Qdrant stores group_id as payload; without this update, vector/sparse searches
    # filtered by trust group return 0 results for non-main groups.
    qdrant_store = getattr(driver, '_qdrant', None)
    if qdrant_store is not None and routing:
        try:
            await qdrant_store.update_edge_group_ids(dict(routing))
        except Exception:
            logger.exception(
                'Failed to sync group_id to Qdrant for source=%s', effective_source_id
            )

    _outcome_field: dict[str, str] = {
        'main': 'approved_triplets',
        'awaiting_evidence': 'awaiting_evidence_triplets',
        'quarantine': 'quarantine_triplets',
    }
    for group, count in outcome_counters.items():
        field = _outcome_field.get(group)
        if field and hasattr(profile.stats, field):
            setattr(profile.stats, field, getattr(profile.stats, field) + count)

    recompute_status(profile)
    registry.save(profile)

    logger.info(
        'Trust routing source=%s trust=%.2f: %s',
        effective_source_id,
        profile.trust_score,
        ', '.join(f'{g}={c}' for g, c in outcome_counters.items()),
    )
    return routing


_PATCH_QUARANTINE = """
UNWIND $uuids AS uuid
MATCH ()-[e:RELATES_TO {uuid: uuid}]->()
SET e.group_id = 'quarantine'
"""


def penalize_loser(
    registry: 'TrustRegistry',
    source_id: str,
    count: int = 1,
) -> None:
    """Increment rejected_triplets for a source caught publishing wrong facts."""
    if not source_id:
        return
    profile = registry.get_or_create(source_id)
    profile.stats.rejected_triplets += count
    recompute_status(profile)
    registry.save(profile)
    logger.info(
        'Penalty: source=%s rejected=%d new_trust=%.2f',
        source_id,
        count,
        profile.trust_score,
    )


async def quarantine_and_penalize(
    driver: 'GraphDriver',
    registry: 'TrustRegistry',
    source_id: str,
    edges: list['EntityEdge'],
) -> None:
    """Move edges to quarantine group in the graph and penalize their source.

    Used when LLM arbitration determines that a trusted source published a
    factually wrong claim (not a temporal succession).
    """
    if not edges or not source_id:
        return

    uuids = [e.uuid for e in edges]
    try:
        await driver.execute_query(_PATCH_QUARANTINE, params={'uuids': uuids})
    except Exception:
        logger.exception(
            'Failed to patch group_id=quarantine for source=%s edges=%s',
            source_id,
            uuids,
        )

    penalize_loser(registry, source_id, len(edges))


_FIND_MAIN_MATCHING = """
UNWIND $candidates AS c
MATCH (n:Entity {uuid: c.src})-[e:RELATES_TO]->(m:Entity {uuid: c.tgt})
WHERE toLower(e.name) = toLower(c.name)
  AND e.group_id = 'main'
  AND e.expired_at IS NULL
RETURN c.edge_uuid AS edge_uuid
"""


async def find_main_corroborated_edges(
    driver: 'GraphDriver',
    edges: list['EntityEdge'],
) -> set[str]:
    """Return UUIDs of edges that already have a matching 'main' edge between the same nodes.

    Used to skip quarantining facts from untrusted sources when the same fact
    already exists as a confirmed main edge — those should be corroborations, not quarantine entries.
    """
    if not edges:
        return set()

    candidates = [
        {'edge_uuid': e.uuid, 'src': e.source_node_uuid, 'tgt': e.target_node_uuid, 'name': e.name}
        for e in edges
    ]
    try:
        records, _, _ = await driver.execute_query(_FIND_MAIN_MATCHING, params={'candidates': candidates})
        return {r['edge_uuid'] for r in records}
    except Exception:
        logger.exception('find_main_corroborated_edges query failed; treating all edges as new')
        return set()


def record_corroboration(
    registry: 'TrustRegistry',
    source_id: str | None,
    duplicate_count: int,
) -> None:
    """Boost approved_triplets for a source that corroborates existing facts.

    When an untrusted source publishes a fact already present in the graph, it
    is a positive signal: the source is not inventing facts.  Incrementing
    approved_triplets lets the trust engine raise the score automatically over
    time without requiring manual intervention.
    """
    if not source_id or duplicate_count <= 0:
        return

    effective_source_id = source_id or _UNKNOWN_SOURCE_ID
    profile = registry.get_or_create(effective_source_id)
    profile.stats.approved_triplets += duplicate_count
    recompute_status(profile)
    registry.save(profile)

    logger.info(
        'Corroboration: source=%s confirmed %d existing fact(s), trust=%.2f',
        effective_source_id,
        duplicate_count,
        profile.trust_score,
    )
