"""Persist Graphiti extraction results into the postgres-mock layer.

Three JSON files per (feed, document) — concepts.json, links.json,
properties.json — laid out as if they were rows of the production
`concepts` / `concept_links` / `concept_properties` tables.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings
from app.services.dynamic_models import DynamicSchemas

try:
    from graphiti_core.graphiti_types import AddEpisodeResults
except ImportError:
    AddEpisodeResults = Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _node_label(node: Any) -> str | None:
    labels = getattr(node, 'labels', None) or []
    for label in labels:
        if label != 'Entity':
            return label
    return labels[0] if labels else None


def _node_attributes(node: Any) -> dict[str, Any]:
    return getattr(node, 'attributes', None) or {}


def write_results(
    *,
    feed_id: int,
    job_id: str,
    document_id: int,
    document_uuid: str,
    schemas: DynamicSchemas,
    results: Any,
) -> dict[str, Any]:
    """Serialise an AddEpisodeResults bundle to JSON files. Returns a summary dict."""

    output_dir: Path = settings.outputs_dir / 'postgres_mock' / f'feed_{feed_id}' / job_id / f'doc_{document_id}'
    output_dir.mkdir(parents=True, exist_ok=True)

    concept_rows: list[dict[str, Any]] = []
    property_rows: list[dict[str, Any]] = []
    link_rows: list[dict[str, Any]] = []

    nodes_by_uuid: dict[str, dict[str, Any]] = {}
    extracted_nodes = getattr(results, 'nodes', None) or []

    for node in extracted_nodes:
        label = _node_label(node)
        concept_type_id = schemas.concept_alias_to_id.get(label or '')
        attributes = _node_attributes(node)
        node_uuid = str(getattr(node, 'uuid', ''))

        concept_row = {
            'uuid': node_uuid,
            'name': getattr(node, 'name', None),
            'concept_type_alias': label,
            'concept_type_id': concept_type_id,
            'group_id': getattr(node, 'group_id', None),
            'document_id': document_id,
            'document_uuid': document_uuid,
            'feed_id': feed_id,
            'job_id': job_id,
            'summary': getattr(node, 'summary', None),
            'created_at': _now_iso(),
        }
        concept_rows.append(concept_row)
        nodes_by_uuid[node_uuid] = concept_row

        for key, value in attributes.items():
            if value is None:
                continue
            property_rows.append({
                'concept_uuid': node_uuid,
                'concept_type_alias': label,
                'concept_type_id': concept_type_id,
                'property_alias': key,
                'value': value,
                'document_id': document_id,
                'feed_id': feed_id,
                'job_id': job_id,
                'created_at': _now_iso(),
            })

    extracted_edges = getattr(results, 'edges', None) or []
    skipped_adhoc = 0
    for edge in extracted_edges:
        edge_name = getattr(edge, 'name', None)
        link_id = schemas.edge_alias_to_id.get(edge_name or '')
        if link_id is None:
            skipped_adhoc += 1
            continue
        link_rows.append({
            'uuid': str(getattr(edge, 'uuid', '')),
            'name': edge_name,
            'link_type_id': link_id,
            'source_concept_uuid': str(getattr(edge, 'source_node_uuid', '')),
            'target_concept_uuid': str(getattr(edge, 'target_node_uuid', '')),
            'fact': getattr(edge, 'fact', None),
            'group_id': getattr(edge, 'group_id', None),
            'valid_at': getattr(edge, 'valid_at', None).isoformat() if getattr(edge, 'valid_at', None) else None,
            'invalid_at': getattr(edge, 'invalid_at', None).isoformat() if getattr(edge, 'invalid_at', None) else None,
            'document_id': document_id,
            'feed_id': feed_id,
            'job_id': job_id,
            'created_at': _now_iso(),
        })

    (output_dir / 'concepts.json').write_text(
        json.dumps(concept_rows, ensure_ascii=False, indent=2, default=str), encoding='utf-8'
    )
    (output_dir / 'properties.json').write_text(
        json.dumps(property_rows, ensure_ascii=False, indent=2, default=str), encoding='utf-8'
    )
    (output_dir / 'links.json').write_text(
        json.dumps(link_rows, ensure_ascii=False, indent=2, default=str), encoding='utf-8'
    )

    return {
        'concepts': len(concept_rows),
        'properties': len(property_rows),
        'links': len(link_rows),
        'skipped_adhoc_links': skipped_adhoc,
        'output_dir': str(output_dir),
    }
