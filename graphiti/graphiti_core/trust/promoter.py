"""Движок промоции: автоматическое продвижение фактов из awaiting_evidence/quarantine → main.

Алгоритм (два прохода):

Проход 1 — временна́я промоция (только awaiting_evidence):
  Если факт пробыл в awaiting_evidence более AWAITING_TTL_DAYS дней и за это время
  ни один источник не добавил конкурирующего факта в main по тому же отношению —
  факт продвигается в main. Обоснование: отсутствие опровержения в информационном
  потоке трактуется как косвенное подтверждение достоверности.

Проход 2 — промоция по подтверждению (только quarantine):
  Карантинные факты не продвигаются автоматически по времени. Для них требуется явное
  подтверждение: не менее MIN_CORROBORATIONS независимых источников с trust_score >=
  MIN_TRUST_SCORE должны содержать тот же факт. Только при выполнении этого условия
  карантинный факт переводится в main.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from graphiti_core.trust.applicator import penalize_loser
from graphiti_core.trust.engine import recompute_status
from graphiti_core.trust.resolver import llm_classify_replacement

if TYPE_CHECKING:
    from graphiti_core.driver.driver import GraphDriver
    from graphiti_core.llm_client.client import LLMClient
    from graphiti_core.trust.registry import TrustRegistry

logger = logging.getLogger(__name__)

_DEFAULT_MIN_CORROBORATIONS = 2
_DEFAULT_MIN_TRUST_SCORE = 0.60
AWAITING_TTL_DAYS = 7  # дней без опровержения → промоция в main
_DEFAULT_VOLUME_THRESHOLD = 0  # 0 = отключено; >0 — включает Pass 3

# Факты в awaiting_evidence старше TTL без конкурирующего main-факта
_FIND_AWAITING_TIMED_OUT = """
MATCH (n:Entity)-[e:RELATES_TO]->(m:Entity)
WHERE e.group_id = 'awaiting_evidence'
  AND e.expired_at IS NULL
  AND e.created_at < datetime() - duration({days: $days})
  AND NOT EXISTS {
    MATCH (n)-[e2:RELATES_TO]->(m)
    WHERE e2.name = e.name
      AND e2.group_id = 'main'
      AND e2.expired_at IS NULL
  }
RETURN
    e.uuid      AS uuid,
    e.name      AS name,
    e.source_id AS source_id,
    n.uuid      AS src_node,
    m.uuid      AS tgt_node
"""

# Факты в awaiting_evidence, у которых истёк TTL, но есть конкурирующий main-факт
# от другого источника — это проигравшая сторона конфликта, уходит в карантин.
_FIND_AWAITING_CONFLICTED = """
MATCH (n:Entity)-[e:RELATES_TO]->(m:Entity)
WHERE e.group_id = 'awaiting_evidence'
  AND e.expired_at IS NULL
  AND e.created_at < datetime() - duration({days: $days})
  AND EXISTS {
    MATCH (n)-[e2:RELATES_TO]->(m)
    WHERE e2.name = e.name
      AND e2.group_id = 'main'
      AND e2.expired_at IS NULL
      AND e2.source_id <> coalesce(e.source_id, '__unknown__')
  }
RETURN
    e.uuid      AS uuid,
    e.name      AS name,
    e.source_id AS source_id,
    n.uuid      AS src_node,
    m.uuid      AS tgt_node
"""

# Карантинные факты — для поиска подтверждений
_FIND_QUARANTINE = """
MATCH (n:Entity)-[e:RELATES_TO]->(m:Entity)
WHERE e.group_id = 'quarantine' AND e.expired_at IS NULL
RETURN
    e.uuid      AS uuid,
    e.name      AS name,
    e.source_id AS source_id,
    n.uuid      AS src_node,
    m.uuid      AS tgt_node
"""

_FIND_CORROBORATORS = """
UNWIND $candidates AS row
MATCH (n:Entity {uuid: row.src_node})-[e2:RELATES_TO]->(m:Entity {uuid: row.tgt_node})
WHERE toLower(e2.name) = toLower(row.name)
  AND e2.uuid <> row.uuid
  AND e2.group_id = 'main'
  AND e2.expired_at IS NULL
  AND e2.source_id IS NOT NULL
  AND e2.source_id <> row.source_id
RETURN row.uuid AS target_uuid, collect(DISTINCT e2.source_id) AS corroborators
"""

_PROMOTE_EDGES = """
UNWIND $uuids AS uuid
MATCH ()-[e:RELATES_TO {uuid: uuid}]->()
SET e.group_id = 'main'
"""

_QUARANTINE_EDGES = """
UNWIND $uuids AS uuid
MATCH ()-[e:RELATES_TO {uuid: uuid}]->()
SET e.group_id = 'quarantine'
"""

# Проход 3: промоция по объёму — одинаковый факт от N независимых источников
# в awaiting_evidence + quarantine → переводим в main без требования к доверию
_FIND_VOLUME_CANDIDATES = """
MATCH (n:Entity)-[e:RELATES_TO]->(m:Entity)
WHERE e.group_id IN ['awaiting_evidence', 'quarantine']
  AND e.expired_at IS NULL
WITH n.uuid AS src_node, m.uuid AS tgt_node, e.name AS fact_name,
     collect({uuid: e.uuid, source_id: coalesce(e.source_id, '__unknown__'),
              group_id: e.group_id}) AS edges,
     count(DISTINCT coalesce(e.source_id, '__unknown__')) AS distinct_sources
WHERE distinct_sources >= $threshold
RETURN edges, fact_name, src_node, tgt_node, distinct_sources
"""

# For each promoted fact find the most-recently-expired main fact on the same
# relation between the same nodes — that is the fact it replaced.
# Used to decide whether to penalize the source of the replaced fact.
_FIND_REPLACED_FACTS = """
UNWIND $promoted_uuids AS promoted_uuid
MATCH (n:Entity)-[promoted:RELATES_TO {uuid: promoted_uuid}]->(m:Entity)
MATCH (n)-[old:RELATES_TO]->(m)
WHERE old.name = promoted.name
  AND old.group_id = 'main'
  AND old.expired_at IS NOT NULL
  AND old.uuid <> promoted_uuid
  AND old.source_id IS NOT NULL
  AND old.fact IS NOT NULL
WITH promoted_uuid, promoted.fact AS new_fact,
     old.source_id AS old_source_id, old.fact AS old_fact,
     old.expired_at AS expired_at
ORDER BY expired_at DESC
WITH promoted_uuid, new_fact,
     head(collect(old_source_id)) AS old_source_id,
     head(collect(old_fact))      AS old_fact
RETURN promoted_uuid, new_fact, old_source_id, old_fact
"""


def _parse_records(records: list) -> list[dict]:
    return [
        {
            'uuid': r['uuid'],
            'name': r['name'],
            'source_id': r['source_id'] or '__unknown__',
            'src_node': r['src_node'],
            'tgt_node': r['tgt_node'],
        }
        for r in records
        if r['uuid'] and r['name'] and r['src_node'] and r['tgt_node']
    ]


def _update_stats(edge: dict, group_id: str, registry: 'TrustRegistry') -> None:
    profile = registry.get(edge['source_id'])
    if profile is None:
        return
    if group_id == 'quarantine':
        profile.stats.quarantine_triplets = max(0, profile.stats.quarantine_triplets - 1)
    else:
        profile.stats.awaiting_evidence_triplets = max(
            0, profile.stats.awaiting_evidence_triplets - 1
        )
    profile.stats.approved_triplets += 1
    recompute_status(profile)
    registry.save(profile)


async def run_promotion(
    driver: 'GraphDriver',
    registry: 'TrustRegistry',
    *,
    llm_client: 'LLMClient | None' = None,
    min_corroborations: int = _DEFAULT_MIN_CORROBORATIONS,
    min_trust_score: float = _DEFAULT_MIN_TRUST_SCORE,
    awaiting_ttl_days: int = AWAITING_TTL_DAYS,
    volume_threshold: int = _DEFAULT_VOLUME_THRESHOLD,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Продвигает факты в main по трём независимым алгоритмам.

    Проход 1 (awaiting_evidence): временна́я промоция — факты без опровержения
    старше awaiting_ttl_days дней переводятся в main.

    Проход 1b (awaiting_evidence): тайм-аут с конфликтом — если за то же время
    появился конкурирующий main-факт от другого источника, awaiting-факт проиграл
    конкуренцию: переводится в карантин, источник получает штраф.

    Проход 2 (quarantine): промоция по подтверждению — только при наличии
    min_corroborations независимых доверенных источников с тем же фактом.

    Проход 3 (awaiting + quarantine): промоция по объёму — один и тот же факт
    от volume_threshold независимых источников переводится в main вне зависимости
    от их уровня доверия. Отключён при volume_threshold == 0.
    """
    # ── Проход 1: временна́я промоция awaiting_evidence ───────────────────────
    aw_records, _, _ = await driver.execute_query(
        _FIND_AWAITING_TIMED_OUT, params={'days': awaiting_ttl_days}
    )
    awaiting_timed = _parse_records(aw_records)

    promoted_by_ttl: list[str] = [e['uuid'] for e in awaiting_timed]

    if promoted_by_ttl:
        logger.info(
            'Promotion engine pass 1: %d awaiting_evidence facts timed out → main',
            len(promoted_by_ttl),
        )

    # ── Проход 1b: тайм-аут с конфликтом → карантин + штраф ─────────────────
    conf_records, _, _ = await driver.execute_query(
        _FIND_AWAITING_CONFLICTED, params={'days': awaiting_ttl_days}
    )
    awaiting_conflicted = _parse_records(conf_records)
    quarantined_by_conflict: list[str] = [e['uuid'] for e in awaiting_conflicted]

    if quarantined_by_conflict:
        logger.info(
            'Promotion engine pass 1b: %d awaiting_evidence facts lost to main conflict → quarantine',
            len(quarantined_by_conflict),
        )

    q_records, _, _ = await driver.execute_query(_FIND_QUARANTINE)
    quarantine = _parse_records(q_records)

    promoted_by_corroboration: list[str] = []

    if quarantine:
        corr_records, _, _ = await driver.execute_query(
            _FIND_CORROBORATORS, params={'candidates': quarantine}
        )
        corroborators_by_uuid: dict[str, list[str]] = {
            r['target_uuid']: r['corroborators'] for r in corr_records
        }

        for edge in quarantine:
            corroborators = corroborators_by_uuid.get(edge['uuid'], [])
            trusted_count = sum(
                1 for src_id in corroborators
                if (p := registry.get(src_id)) is not None
                and p.trust_score >= min_trust_score
            )
            if trusted_count >= min_corroborations:
                promoted_by_corroboration.append(edge['uuid'])
                logger.debug(
                    'Edge %s (%s) promoted from quarantine: %d trusted corroborators',
                    edge['uuid'], edge['name'], trusted_count,
                )

    # ── Проход 3: промоция по объёму ─────────────────────────────────────────
    promoted_by_volume: list[str] = []
    volume_source_groups: list[tuple[str, str]] = []  # (edge_uuid, source_id)

    if volume_threshold > 0:
        vol_records, _, _ = await driver.execute_query(
            _FIND_VOLUME_CANDIDATES, params={'threshold': volume_threshold}
        )
        already_queued = set(promoted_by_ttl) | set(promoted_by_corroboration)
        for row in vol_records:
            edges = row['edges']  # list of {uuid, source_id, group_id}
            for edge_info in edges:
                edge_uuid = edge_info['uuid']
                if edge_uuid not in already_queued:
                    promoted_by_volume.append(edge_uuid)
                    already_queued.add(edge_uuid)
                    volume_source_groups.append((edge_uuid, edge_info['source_id']))
        if promoted_by_volume:
            logger.info(
                'Promotion engine pass 3: %d facts reached volume threshold %d → main',
                len(promoted_by_volume), volume_threshold,
            )

    all_promoted = promoted_by_ttl + promoted_by_corroboration + promoted_by_volume

    penalized: int = 0

    # ── Применяем Pass 1b: переводим конфликтные awaiting → quarantine ────────
    if quarantined_by_conflict and not dry_run:
        await driver.execute_query(_QUARANTINE_EDGES, params={'uuids': quarantined_by_conflict})
        for edge in awaiting_conflicted:
            src = edge['source_id']
            profile = registry.get(src)
            if profile is not None:
                profile.stats.awaiting_evidence_triplets = max(
                    0, profile.stats.awaiting_evidence_triplets - 1
                )
                profile.stats.quarantine_triplets += 1
                recompute_status(profile)
                registry.save(profile)
            penalize_loser(registry, src)
            penalized += 1
            logger.debug(
                'Pass 1b: edge %s (%s) source=%s → quarantine + penalty',
                edge['uuid'], edge['name'], src,
            )

    if all_promoted and not dry_run:
        await driver.execute_query(_PROMOTE_EDGES, params={'uuids': all_promoted})

        promoted_set = set(all_promoted)
        for edge in awaiting_timed:
            if edge['uuid'] in promoted_set:
                _update_stats(edge, 'awaiting_evidence', registry)
        for edge in quarantine:
            if edge['uuid'] in promoted_set:
                _update_stats(edge, 'quarantine', registry)
        # Pass 3: update stats for volume-promoted edges
        # We need to know original group_id per edge — use the data from the query
        volume_promoted_set = set(promoted_by_volume)
        for edge_uuid, source_id in volume_source_groups:
            if edge_uuid in volume_promoted_set:
                _update_stats(
                    {'source_id': source_id, 'uuid': edge_uuid},
                    'quarantine',  # conservative: decrement quarantine_triplets
                    registry,
                )

        # For each promoted fact, check if it replaced a main fact.
        # If LLM classifies the replacement as CONTRADICTION, penalize the
        # source of the old (now-expired) fact — it published false information.
        if llm_client and all_promoted:
            replaced_records, _, _ = await driver.execute_query(
                _FIND_REPLACED_FACTS, params={'promoted_uuids': all_promoted}
            )
            for row in replaced_records:
                old_fact = row.get('old_fact') or ''
                new_fact = row.get('new_fact') or ''
                old_source = row.get('old_source_id') or ''
                if not old_fact or not new_fact or not old_source:
                    continue
                verdict = await llm_classify_replacement(llm_client, old_fact, new_fact)
                if verdict == 'contradiction':
                    penalize_loser(registry, old_source)
                    penalized += 1
                    logger.info(
                        'Promotion penalty: source=%s penalized for replaced fact "%s"',
                        old_source,
                        old_fact[:80],
                    )

    total = len(all_promoted)
    logger.info(
        'Promotion engine: promoted=%d (by_ttl=%d by_corroboration=%d by_volume=%d)'
        ' quarantined_by_conflict=%d penalized=%d dry_run=%s',
        total, len(promoted_by_ttl), len(promoted_by_corroboration), len(promoted_by_volume),
        len(quarantined_by_conflict), penalized, dry_run,
    )
    return {
        'scanned_awaiting': len(awaiting_timed),
        'scanned_quarantine': len(quarantine),
        'promoted': total,
        'promoted_by_ttl': len(promoted_by_ttl),
        'promoted_by_corroboration': len(promoted_by_corroboration),
        'promoted_by_volume': len(promoted_by_volume),
        'promoted_uuids': all_promoted,
        'quarantined_by_conflict': len(quarantined_by_conflict),
        'penalized_sources': penalized,
        'dry_run': dry_run,
    }
