import logging
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel

from app.config import settings

from app.api.schemas import JobResponse, ProcessRequestPayload, ProcessResponse
from graphiti_core.trust.engine import recompute_status
from graphiti_core.trust.models import SourceProfile, SourceStatus

from app.repositories import documents as documents_repo
from app.repositories import feeds as feeds_repo
from app.repositories import sources as sources_repo
from app.services.command_service import run_command
from app.services.graph_service import answer_question, fetch_graph
from app.services.job_store import JobStatus, job_store
from app.services.ner_processor import ProcessRequest, run_extraction
from graphiti_core.trust.promoter import run_promotion

logger = logging.getLogger(__name__)

router = APIRouter()


def _record_to_response(record) -> JobResponse:
    return JobResponse(
        id=record.id,
        feed_id=record.feed_id,
        status=record.status.value,
        created_at=record.created_at.isoformat(),
        started_at=record.started_at.isoformat() if record.started_at else None,
        finished_at=record.finished_at.isoformat() if record.finished_at else None,
        document_ids=record.document_ids,
        processed_document_ids=record.processed_document_ids,
        errors=record.errors,
        summary=record.summary,
    )


@router.get('/feeds')
def list_feeds():
    return [f.model_dump() for f in feeds_repo.list_feeds()]


@router.get('/feeds/{feed_id}/documents')
def list_feed_documents(feed_id: int):
    return [d.model_dump(mode='json') for d in documents_repo.get_documents_by_feed(feed_id)]


class DocumentInputPayload(BaseModel):
    title: str
    text: str
    publication_author: str | None = None
    publication_date_datetime: datetime | None = None
    language_id: str | None = None


@router.post('/feeds/{feed_id}/documents')
def create_feed_documents(feed_id: int, docs: list[DocumentInputPayload]):
    feed = feeds_repo.get_feed(feed_id)
    if feed is None:
        raise HTTPException(status_code=404, detail=f'Feed {feed_id} not found')
    if not docs:
        raise HTTPException(status_code=400, detail='No documents provided')
    inputs = [
        documents_repo.DocumentInput(
            title=d.title,
            text=d.text,
            publication_author=d.publication_author,
            publication_date_datetime=d.publication_date_datetime,
            language_id=d.language_id,
        )
        for d in docs
    ]
    created = documents_repo.add_documents(feed_id, inputs)
    return [d.model_dump(mode='json') for d in created]


@router.get('/feeds/{feed_id}/graph')
async def get_feed_graph(feed_id: int, request: Request):
    feed = feeds_repo.get_feed(feed_id)
    if feed is None:
        raise HTTPException(status_code=404, detail=f'Feed {feed_id} not found')
    graphiti = getattr(request.app.state, 'graphiti', None)
    return await fetch_graph([feed_id], graphiti=graphiti)


@router.post('/graph')
async def get_multi_feed_graph(payload: dict, request: Request):
    feed_ids: list[int] = payload.get('feed_ids') or []
    if not feed_ids:
        raise HTTPException(status_code=400, detail='feed_ids is required')
    graphiti = getattr(request.app.state, 'graphiti', None)
    return await fetch_graph(feed_ids, graphiti=graphiti)


@router.post('/feeds/{feed_id}/chat')
async def chat_with_feed(feed_id: int, payload: dict, request: Request):
    feed = feeds_repo.get_feed(feed_id)
    if feed is None:
        raise HTTPException(status_code=404, detail=f'Feed {feed_id} not found')

    question = (payload.get('message') or '').strip()
    if not question:
        raise HTTPException(status_code=400, detail='message is required')

    history = payload.get('history') or []
    trust_groups = payload.get('trust_groups') or None
    date_from = payload.get('date_from') or None
    date_to = payload.get('date_to') or None
    graphiti = getattr(request.app.state, 'graphiti', None)

    return await answer_question(
        feed_ids=[feed_id],
        question=question,
        history=history,
        graphiti=graphiti,
        trust_groups=trust_groups,
        date_from=date_from,
        date_to=date_to,
    )


@router.post('/chat')
async def chat_multi_feed(payload: dict, request: Request):
    feed_ids: list[int] = payload.get('feed_ids') or []
    if not feed_ids:
        raise HTTPException(status_code=400, detail='feed_ids is required')

    question = (payload.get('message') or '').strip()
    if not question:
        raise HTTPException(status_code=400, detail='message is required')

    history = payload.get('history') or []
    trust_groups = payload.get('trust_groups') or None
    date_from = payload.get('date_from') or None
    date_to = payload.get('date_to') or None
    graphiti = getattr(request.app.state, 'graphiti', None)

    return await answer_question(
        feed_ids=feed_ids,
        question=question,
        history=history,
        graphiti=graphiti,
        trust_groups=trust_groups,
        date_from=date_from,
        date_to=date_to,
    )


@router.post('/command')
async def run_chat_command(payload: dict, request: Request):
    """Выполнить slash-команду из чата (/alias, /merge, /communities, /help)."""
    text = (payload.get('command') or '').strip()
    feed_ids: list[int] = payload.get('feed_ids') or []
    if not text:
        raise HTTPException(status_code=400, detail='command is required')

    graphiti = getattr(request.app.state, 'graphiti', None)
    if graphiti is None:
        raise HTTPException(status_code=503, detail='Graphiti not initialized')

    result = await run_command(text, graphiti, feed_ids)
    return {'result': result}


@router.post('/process', response_model=ProcessResponse)
async def start_processing(
    payload: ProcessRequestPayload,
    background: BackgroundTasks,
    request: Request,
):
    feed = feeds_repo.get_feed(payload.feed_id)
    if feed is None:
        raise HTTPException(status_code=404, detail=f'Feed {payload.feed_id} not found')

    if payload.document_ids:
        docs = documents_repo.get_documents_by_ids(payload.document_ids)
        docs = [d for d in docs if payload.feed_id in d.feed_ids]
    else:
        docs = documents_repo.get_documents_by_feed(payload.feed_id, only_unprocessed=payload.only_new)

    if not docs:
        raise HTTPException(status_code=400, detail='No documents matched the request')

    record = job_store.create(feed_id=payload.feed_id, document_ids=[d.id for d in docs])

    req = ProcessRequest(
        feed_id=payload.feed_id,
        document_ids=payload.document_ids,
        only_new=payload.only_new,
        selected_concept_type_ids=payload.selected_concept_type_ids,
        selected_link_type_ids=payload.selected_link_type_ids,
        selected_property_ids=payload.selected_property_ids,
        detection_rule_id=payload.detection_rule_id,
        rebuild_communities=payload.rebuild_communities,
    )

    graphiti = getattr(request.app.state, 'graphiti', None)

    async def _run() -> None:
        try:
            await run_extraction(req, job_id=record.id, graphiti=graphiti)
        except Exception as e:
            logger.exception('Job %s failed in background', record.id)
            job_store.update(
                record.id,
                status=JobStatus.failed,
                finished_at=datetime.now(timezone.utc),
                errors=[*job_store.get(record.id).errors, str(e)],
            )

    background.add_task(_run)

    return ProcessResponse(
        job_id=record.id,
        feed_id=payload.feed_id,
        document_count=len(docs),
        status=record.status.value,
    )


@router.get('/jobs', response_model=list[JobResponse])
def list_jobs():
    return [_record_to_response(r) for r in job_store.list()]


@router.get('/jobs/{job_id}', response_model=JobResponse)
def get_job(job_id: str):
    record = job_store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f'Job {job_id} not found')
    return _record_to_response(record)



class SourcePatchPayload(BaseModel):
    status: SourceStatus | None = None
    prior_trust: float | None = None
    known_source: bool | None = None
    notes: str | None = None


@router.get('/sources', response_model=list[SourceProfile])
def list_sources():
    return sources_repo.list_sources()


@router.post('/sources/recompute', response_model=list[SourceProfile])
def recompute_all_sources():
    """Пересчитывает trust_score и статус для всех источников без обработки документов."""
    profiles = sources_repo.list_sources()
    for profile in profiles:
        recompute_status(profile)
        sources_repo.save_source(profile)
    return profiles


_COUNT_BY_SOURCE = """
MATCH ()-[e:RELATES_TO]->()
WHERE e.source_id IS NOT NULL AND e.source_id <> '__unknown__' AND e.expired_at IS NULL
RETURN
    e.source_id                                               AS source_id,
    sum(CASE WHEN e.group_id = 'main'               THEN 1 ELSE 0 END) AS approved,
    sum(CASE WHEN e.group_id = 'awaiting_evidence'  THEN 1 ELSE 0 END) AS awaiting,
    sum(CASE WHEN e.group_id = 'quarantine'         THEN 1 ELSE 0 END) AS quarantine
"""

_COUNT_EXPIRED = """
MATCH ()-[e:RELATES_TO]->()
WHERE e.source_id IS NOT NULL AND e.source_id <> '__unknown__' AND e.expired_at IS NOT NULL
RETURN e.source_id AS source_id, count(*) AS expired
"""


@router.post('/sources/reconcile', response_model=list[SourceProfile])
async def reconcile_source_stats(request: Request):
    """Пересчитывает счётчики статистики из реального состояния Neo4j.

    Устраняет рассинхронизацию между JSON-реестром и графом.
    """
    graphiti = getattr(request.app.state, 'graphiti', None)
    if graphiti is None:
        raise HTTPException(status_code=503, detail='Graphiti not initialized')

    active_records, _, _ = await graphiti.driver.execute_query(_COUNT_BY_SOURCE)
    expired_records, _, _ = await graphiti.driver.execute_query(_COUNT_EXPIRED)

    expired_by_source: dict[str, int] = {r['source_id']: r['expired'] for r in expired_records}

    profiles = sources_repo.list_sources()
    updated: list[SourceProfile] = []

    for profile in profiles:
        sid = profile.source_id
        row = next((r for r in active_records if r['source_id'] == sid), None)

        profile.stats.approved_triplets = int(row['approved']) if row else 0
        profile.stats.awaiting_evidence_triplets = int(row['awaiting']) if row else 0
        profile.stats.quarantine_triplets = int(row['quarantine']) if row else 0
        profile.stats.expired_triplets = expired_by_source.get(sid, 0)

        recompute_status(profile)
        sources_repo.save_source(profile)
        updated.append(profile)

    return updated


@router.get('/sources/{source_id}', response_model=SourceProfile)
def get_source(source_id: str):
    profile = sources_repo.get_source(source_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f'Source "{source_id}" not found')
    return profile


@router.patch('/sources/{source_id}', response_model=SourceProfile)
def patch_source(source_id: str, payload: SourcePatchPayload):
    profile = sources_repo.get_source(source_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f'Source "{source_id}" not found')
    if payload.status is not None:
        _prior_by_status = {'trusted': 0.80, 'probation': 0.50, 'watchlist': 0.20}
        if payload.prior_trust is None:
            profile.prior_trust = _prior_by_status[payload.status]
    if payload.prior_trust is not None:
        profile.prior_trust = payload.prior_trust
    if payload.known_source is not None:
        profile.known_source = payload.known_source
    if payload.notes is not None:
        profile.notes = payload.notes
    recompute_status(profile)
    return sources_repo.save_source(profile)


@router.put('/sources/{source_id}', response_model=SourceProfile)
def upsert_source(source_id: str, payload: SourceProfile):
    payload.source_id = source_id
    manual_status = payload.status
    recompute_status(payload)
    payload.status = manual_status
    return sources_repo.save_source(payload)


@router.post('/sources/{source_id}/reset-stats', response_model=SourceProfile)
def reset_source_stats(source_id: str):
    from app.domain.source import SourceStats
    profile = sources_repo.get_source(source_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f'Source "{source_id}" not found')
    profile.stats = SourceStats()
    recompute_status(profile)
    return sources_repo.save_source(profile)



_FIND_NABIULLINA_FACTS = """
MATCH (n:Entity)-[e:RELATES_TO]->(m:Entity)
WHERE (n.name CONTAINS 'Набиуллина' OR m.name CONTAINS 'Набиуллина')
RETURN e.uuid AS uuid, e.fact AS fact, e.name AS name,
       e.source_id AS source_id, e.group_id AS group_id,
       e.expired_at AS expired_at
ORDER BY e.expired_at
"""

_EXPIRE_FAKE_FACT = """
MATCH ()-[e:RELATES_TO {uuid: $uuid}]->()
SET e.expired_at = datetime(), e.group_id = 'quarantine'
"""

_RESTORE_FACT = """
MATCH ()-[e:RELATES_TO {uuid: $uuid}]->()
SET e.expired_at = null, e.invalid_at = null
"""


@router.get('/admin/nabiullina-facts')
async def get_nabiullina_facts(request: Request):
    """Возвращает все рёбра, связанные с Набиуллиной, для ручной проверки."""
    graphiti = getattr(request.app.state, 'graphiti', None)
    if graphiti is None:
        raise HTTPException(status_code=503, detail='Graphiti not initialized')
    records, _, _ = await graphiti.driver.execute_query(_FIND_NABIULLINA_FACTS)
    return [dict(r) for r in records]


@router.post('/admin/fix-nabiullina')
async def fix_nabiullina_facts(payload: dict, request: Request):
    """Экспирирует поддельный факт и восстанавливает оригинальный.

    Body: {"expire_uuid": "...", "restore_uuid": "..."}
    """
    graphiti = getattr(request.app.state, 'graphiti', None)
    if graphiti is None:
        raise HTTPException(status_code=503, detail='Graphiti not initialized')

    expire_uuid = payload.get('expire_uuid')
    restore_uuid = payload.get('restore_uuid')

    if expire_uuid:
        await graphiti.driver.execute_query(_EXPIRE_FAKE_FACT, params={'uuid': expire_uuid})
    if restore_uuid:
        await graphiti.driver.execute_query(_RESTORE_FACT, params={'uuid': restore_uuid})

    records, _, _ = await graphiti.driver.execute_query(_FIND_NABIULLINA_FACTS)
    return {'fixed': True, 'current_state': [dict(r) for r in records]}


@router.post('/admin/resync-all-summaries')
async def resync_all_summaries(request: Request):
    """Пересчитывает summary для всех узлов, у которых есть quarantine/awaiting рёбра.

    Разовая операция для исправления summary, построенных до применения trust-роутинга.
    Удалить перед деплоем на прод.
    """
    graphiti = getattr(request.app.state, 'graphiti', None)
    if graphiti is None:
        raise HTTPException(status_code=503, detail='Graphiti not initialized')
    updated = await graphiti.resync_contaminated_node_summaries()
    return {'nodes_updated': updated}


@router.post('/admin/reembed-all')
async def reembed_all(request: Request):
    """Пересчитывает все эмбеддинги в Neo4j и Qdrant с текущей моделью.
    Запускать после смены embedding-модели.
    """
    graphiti = getattr(request.app.state, 'graphiti', None)
    if graphiti is None:
        raise HTTPException(status_code=503, detail='Graphiti not initialized')

    from graphiti_core.nodes import EntityNode
    from graphiti_core.edges import EntityEdge

    node_records, _, _ = await graphiti.driver.execute_query(
        'MATCH (n:Entity) RETURN n.uuid AS uuid', routing_='r'
    )
    nodes_done = 0
    for rec in node_records:
        node = await EntityNode.get_by_uuid(graphiti.driver, rec['uuid'])
        if node:
            await node.generate_name_embedding(graphiti.embedder)
            await node.save(graphiti.driver)
            if hasattr(graphiti.driver, '_qdrant'):
                await graphiti.driver._qdrant.upsert_node(node)
            nodes_done += 1

    edge_records, _, _ = await graphiti.driver.execute_query(
        'MATCH ()-[e:RELATES_TO]->() RETURN e.uuid AS uuid', routing_='r'
    )
    edges_done = 0
    for rec in edge_records:
        edges = await EntityEdge.get_by_uuids(graphiti.driver, [rec['uuid']])
        if edges:
            edge = edges[0]
            await edge.generate_embedding(graphiti.embedder)
            await edge.save(graphiti.driver)
            if hasattr(graphiti.driver, '_qdrant'):
                await graphiti.driver._qdrant.upsert_edge(edge)
            edges_done += 1

    return {'nodes_reembedded': nodes_done, 'edges_reembedded': edges_done}



class PromotePayload(BaseModel):
    min_corroborations: int = 2
    min_trust_score: float = 0.60
    volume_threshold: int | None = None
    dry_run: bool = False


@router.post('/promote')
async def promote_awaiting_evidence(payload: PromotePayload, request: Request):
    """Промотирует факты из awaiting_evidence в main при наличии N независимых
    подтверждений от доверенных источников.
    """
    graphiti = getattr(request.app.state, 'graphiti', None)
    if graphiti is None:
        raise HTTPException(status_code=503, detail='Graphiti not initialized')

    threshold = (
        payload.volume_threshold
        if payload.volume_threshold is not None
        else settings.promotion_volume_threshold
    )
    result = await run_promotion(
        graphiti.driver,
        sources_repo.get_registry(),
        llm_client=graphiti.llm_client,
        min_corroborations=payload.min_corroborations,
        min_trust_score=payload.min_trust_score,
        volume_threshold=threshold,
        dry_run=payload.dry_run,
    )

    promoted_uuids = result.get('promoted_uuids', [])
    if promoted_uuids and not payload.dry_run:
        nodes_updated = await graphiti.resync_node_summaries_for_promoted(promoted_uuids)
        result['nodes_summary_resynced'] = nodes_updated

    return result



class BuildCommunitiesPayload(BaseModel):
    feed_ids: list[int] | None = None


@router.post('/communities')
async def build_communities(payload: BuildCommunitiesPayload, request: Request):
    """Строит кластеры сущностей для выбранных фидов (или всего графа).

    Дорогая операция — запускать после накопления достаточного числа документов,
    не после каждой загрузки.
    """
    graphiti = getattr(request.app.state, 'graphiti', None)
    if graphiti is None:
        raise HTTPException(status_code=503, detail='Graphiti not initialized')

    group_ids = [str(fid) for fid in payload.feed_ids] if payload.feed_ids else None

    community_nodes, community_edges = await graphiti.build_communities(group_ids=group_ids)

    return {
        'communities_created': len(community_nodes),
        'community_edges_created': len(community_edges),
        'group_ids': group_ids,
    }
