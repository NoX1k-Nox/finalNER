"""Main NER orchestrator. Walks documents, calls Graphiti.add_episode, persists.

Ties together: feed/document/ontology repositories, dynamic Pydantic schemas,
the Graphiti instance, and the result writer + job store.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from graphiti_core import Graphiti
from graphiti_core.nodes import EpisodeType
from graphiti_core.trust.promoter import run_promotion

from app.config import settings
from app.domain.document import Document
from app.repositories import documents as documents_repo
from app.repositories import feeds as feeds_repo
from app.repositories import sources as sources_repo
from app.repositories.ontology import build_resolved_ontology
from app.services.dynamic_models import DynamicSchemas, build_dynamic_schemas
from app.services.graphiti_factory import build_graphiti
from app.services.job_store import JobStatus, JobStore, job_store
from app.services.result_writer import write_results
from app.utils.text import first_n_paragraphs

logger = logging.getLogger(__name__)


class ProcessRequest:
    def __init__(
        self,
        feed_id: int,
        document_ids: list[int] | None,
        only_new: bool,
        selected_concept_type_ids: list[int] | None = None,
        selected_link_type_ids: list[int] | None = None,
        selected_property_ids: list[int] | None = None,
        detection_rule_id: int | None = None,
        rebuild_communities: bool = False,
    ) -> None:
        self.feed_id = feed_id
        self.document_ids = document_ids
        self.only_new = only_new
        self.selected_concept_type_ids = selected_concept_type_ids
        self.selected_link_type_ids = selected_link_type_ids
        self.selected_property_ids = selected_property_ids
        self.detection_rule_id = detection_rule_id
        self.rebuild_communities = rebuild_communities


def _resolve_documents(req: ProcessRequest) -> list[Document]:
    if req.document_ids:
        docs = documents_repo.get_documents_by_ids(req.document_ids)
        return [d for d in docs if req.feed_id in d.feed_ids]
    return documents_repo.get_documents_by_feed(req.feed_id, only_unprocessed=req.only_new)


async def run_extraction(
    req: ProcessRequest,
    *,
    job_id: str | None = None,
    store: JobStore | None = None,
    graphiti: Graphiti | None = None,
) -> dict[str, Any]:
    """Execute extraction for a feed. If `graphiti` is provided, use it (don't close)."""

    store = store or job_store
    feed = feeds_repo.get_feed(req.feed_id)
    if feed is None:
        raise ValueError(f'Feed {req.feed_id} not found')

    selected_concept_ids = req.selected_concept_type_ids or feed.selected_concept_type_ids
    selected_link_ids = req.selected_link_type_ids or feed.selected_link_type_ids
    selected_property_ids = req.selected_property_ids or feed.selected_property_ids
    detection_rule_id = req.detection_rule_id or feed.default_detection_rule_id

    ontology = build_resolved_ontology(
        selected_concept_type_ids=selected_concept_ids,
        selected_link_type_ids=selected_link_ids,
        selected_property_ids=selected_property_ids,
        detection_rule_id=detection_rule_id,
    )
    schemas = build_dynamic_schemas(ontology)

    documents = _resolve_documents(req)
    if not documents:
        logger.warning('Feed %s: no documents matched the request', req.feed_id)

    if job_id is None:
        record = store.create(feed_id=req.feed_id, document_ids=[d.id for d in documents])
        job_id = record.id
    else:
        store.update(job_id, document_ids=[d.id for d in documents])

    store.update(
        job_id,
        status=JobStatus.running,
        started_at=datetime.now(timezone.utc),
    )

    own_graphiti = False
    if graphiti is None:
        graphiti = build_graphiti()
        own_graphiti = True

    summary: dict[str, Any] = {
        'feed_id': req.feed_id,
        'concept_types': len(schemas.entity_types),
        'edge_types': len(schemas.edge_types),
        'documents_total': len(documents),
        'documents_processed': 0,
        'concepts': 0,
        'links': 0,
        'properties': 0,
        'per_document': [],
    }

    n_paragraphs = ontology.detection_rule.number_paragraphs if ontology.detection_rule else None
    custom_prompt = ontology.detection_rule.promt if ontology.detection_rule else None

    try:
        await graphiti.build_indices_and_constraints()

        for doc in documents:
            try:
                episode_body = first_n_paragraphs(doc.text, n_paragraphs)
                episode_name = doc.title or f'doc-{doc.id}'

                logger.info(
                    'Processing doc %s ("%s") feed=%s source=%s',
                    doc.id,
                    (doc.title or '')[:60],
                    req.feed_id,
                    doc.publication_author or '__unknown__',
                )
                results = await graphiti.add_episode(
                    name=episode_name,
                    episode_body=episode_body,
                    source_description=f'news document {doc.uuid}',
                    reference_time=doc.publication_date_datetime,
                    source=EpisodeType.text,
                    group_id=str(req.feed_id),
                    entity_types=schemas.entity_types or None,
                    edge_types=schemas.edge_types or None,
                    edge_type_map=schemas.edge_type_map or None,
                    custom_extraction_instructions=custom_prompt,
                    source_id=doc.publication_author,
                    source_language=doc.language_id,
                )

                doc_summary = write_results(
                    feed_id=req.feed_id,
                    job_id=job_id,
                    document_id=doc.id,
                    document_uuid=doc.uuid,
                    schemas=schemas,
                    results=results,
                )

                summary['documents_processed'] += 1
                summary['concepts'] += doc_summary['concepts']
                summary['links'] += doc_summary['links']
                summary['properties'] += doc_summary['properties']
                summary['per_document'].append({'document_id': doc.id, **doc_summary})
                store.append_processed(job_id, doc.id)

                logger.info(
                    'Doc %s done: concepts=%d links=%d properties=%d '
                    '(total so far: concepts=%d links=%d properties=%d, %d/%d docs)',
                    doc.id,
                    doc_summary['concepts'],
                    doc_summary['links'],
                    doc_summary['properties'],
                    summary['concepts'],
                    summary['links'],
                    summary['properties'],
                    summary['documents_processed'],
                    summary['documents_total'],
                )

            except Exception as e:
                logger.exception('Failed to process document %s', doc.id)
                store.append_error(job_id, f'doc {doc.id}: {e}')

        promotion_result = await run_promotion(
            graphiti.driver,
            sources_repo.get_registry(),
            llm_client=graphiti.llm_client,
            volume_threshold=settings.promotion_volume_threshold,
        )
        logger.info(
            'Auto-promotion after extraction: scanned_awaiting=%d scanned_quarantine=%d promoted=%d',
            promotion_result['scanned_awaiting'],
            promotion_result['scanned_quarantine'],
            promotion_result['promoted'],
        )
        summary['promotion'] = promotion_result

        if req.rebuild_communities:
            logger.info('Rebuilding communities for feed %s', req.feed_id)
            community_nodes, community_edges = await graphiti.build_communities(
                group_ids=[str(req.feed_id)]
            )
            summary['communities'] = {
                'nodes': len(community_nodes),
                'edges': len(community_edges),
            }
            logger.info(
                'Communities built: nodes=%d edges=%d',
                len(community_nodes),
                len(community_edges),
            )

        finished = datetime.now(timezone.utc)
        started = store.get(job_id).started_at or finished
        elapsed = (finished - started).total_seconds()
        docs_ok = summary.get('documents_processed', 0)
        per_doc = elapsed / docs_ok if docs_ok else 0
        logger.info(
            'Job %s finished: %d docs in %.0fs (%.1fs/doc), '
            'entities=%d edges=%d promoted=%d',
            job_id, docs_ok, elapsed, per_doc,
            summary.get('concepts', 0),
            summary.get('links', 0),
            summary.get('promotion', {}).get('promoted', 0),
        )
        store.update(
            job_id,
            status=JobStatus.succeeded,
            finished_at=finished,
            summary=summary,
        )
    except Exception as e:
        logger.exception('Extraction job %s failed', job_id)
        store.update(
            job_id,
            status=JobStatus.failed,
            finished_at=datetime.now(timezone.utc),
            errors=[*store.get(job_id).errors, str(e)] if store.get(job_id) else [str(e)],
            summary=summary,
        )
        raise
    finally:
        if own_graphiti:
            await graphiti.close()

    return {'job_id': job_id, 'summary': summary, 'schemas': {
        'entity_types': list(schemas.entity_types.keys()),
        'edge_types': list(schemas.edge_types.keys()),
        'edge_type_map': {f'{k[0]}->{k[1]}': v for k, v in schemas.edge_type_map.items()},
    }}
