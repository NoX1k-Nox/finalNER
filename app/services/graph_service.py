"""Read-side helpers: dump the Neo4j subgraph for a feed and answer chat questions."""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timezone
from typing import Any

from graphiti_core import Graphiti
from graphiti_core.search.search_config_recipes import (
    EDGE_HYBRID_SEARCH_RRF,
    NODE_HYBRID_SEARCH_RRF,
)
from graphiti_core.search.search_filters import DateFilter, SearchFilters
from graphiti_core.prompts.models import Message

from app.repositories._loader import load_mock
from app.services.graphiti_factory import build_graphiti
from graphiti_core.trust.applicator import normalize_edge_name
from datetime import datetime


def _known_link_aliases() -> set[str]:
    return {normalize_edge_name(l['alias']) for l in load_mock('concept_type_links.json') if l.get('alias')}

logger = logging.getLogger(__name__)


_GRAPH_QUERY = """
MATCH (ep:Episodic)-[:MENTIONS]->(fn:Entity)
WHERE ep.group_id IN $group_ids
WITH collect(DISTINCT fn.uuid) AS feed_node_ids
MATCH (n:Entity)-[r:RELATES_TO]->(m:Entity)
WHERE n.uuid IN feed_node_ids
  AND m.uuid IN feed_node_ids
  AND r.expired_at IS NULL
RETURN
    n.uuid AS n_uuid, n.name AS n_name, labels(n) AS n_labels,
    n.summary AS n_summary, properties(n) AS n_props,
    r.uuid AS r_uuid, r.name AS r_name, r.fact AS r_fact,
    r.valid_at AS r_valid_at, r.invalid_at AS r_invalid_at,
    r.group_id AS r_group_id, r.source_id AS r_source_id,
    properties(r) AS r_props,
    m.uuid AS m_uuid, m.name AS m_name, labels(m) AS m_labels,
    m.summary AS m_summary, properties(m) AS m_props
"""

_COMMUNITY_QUERY = """
MATCH (c:Community)-[:HAS_MEMBER]->(n:Entity)
WHERE c.group_id IN $group_ids
RETURN
    c.uuid AS c_uuid, c.name AS c_name, c.summary AS c_summary,
    c.group_id AS c_group_id,
    collect(n.uuid) AS member_uuids
"""

_NODE_SYSTEM_PROPS = frozenset({
    'uuid', 'name', 'name_embedding', 'summary', 'aliases', 'attributes',
})

_EDGE_SYSTEM_PROPS = frozenset({
    'uuid', 'name', 'fact', 'valid_at', 'invalid_at',
    'group_id', 'source_id', 'expired_at', 'name_embedding',
    'source_node_uuid', 'target_node_uuid',
})


def _serialize_prop(v: Any) -> Any:
    if hasattr(v, 'iso_format'):
        return v.iso_format()
    if isinstance(v, list):
        return [_serialize_prop(x) for x in v]
    return v


def _node_attributes(props: dict | None) -> dict:
    if not props:
        return {}
    return {
        k: _serialize_prop(v)
        for k, v in props.items()
        if k not in _NODE_SYSTEM_PROPS and v is not None
    }


def _edge_attributes(props: dict | None) -> dict:
    if not props:
        return {}
    return {
        k: _serialize_prop(v)
        for k, v in props.items()
        if k not in _EDGE_SYSTEM_PROPS and v is not None
    }


def _label_for(labels: list[str] | None) -> str | None:
    if not labels:
        return None
    for lbl in labels:
        if lbl != 'Entity':
            return lbl
    return labels[0]


async def fetch_graph(
    feed_ids: list[int],
    *,
    graphiti: Graphiti | None = None,
    only_known_links: bool = True,
) -> dict[str, Any]:
    own = False
    if graphiti is None:
        graphiti = build_graphiti()
        own = True

    nodes_by_uuid: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    known_aliases = _known_link_aliases() if only_known_links else None
    skipped = 0

    try:
        records, _, _ = await graphiti.driver.execute_query(
            _GRAPH_QUERY,
            group_ids=[str(fid) for fid in feed_ids],
        )
        for rec in records:
            if known_aliases is not None and (rec['r_name'] or '').lower() not in known_aliases:
                skipped += 1
                continue

            n_uuid = rec['n_uuid']
            m_uuid = rec['m_uuid']

            if n_uuid and n_uuid not in nodes_by_uuid:
                n_props = rec['n_props'] or {}
                nodes_by_uuid[n_uuid] = {
                    'id': n_uuid,
                    'name': rec['n_name'],
                    'label': _label_for(rec['n_labels']),
                    'labels': [l for l in (rec['n_labels'] or []) if l != 'Entity'],
                    'summary': rec['n_summary'],
                    'aliases': n_props.get('aliases') or [],
                    'attributes': _node_attributes(n_props),
                }
            if m_uuid and m_uuid not in nodes_by_uuid:
                m_props = rec['m_props'] or {}
                nodes_by_uuid[m_uuid] = {
                    'id': m_uuid,
                    'name': rec['m_name'],
                    'label': _label_for(rec['m_labels']),
                    'labels': [l for l in (rec['m_labels'] or []) if l != 'Entity'],
                    'summary': rec['m_summary'],
                    'aliases': m_props.get('aliases') or [],
                    'attributes': _node_attributes(m_props),
                }
            if rec['r_uuid']:
                r_valid = rec['r_valid_at']
                r_invalid = rec['r_invalid_at']
                edges.append({
                    'id': rec['r_uuid'],
                    'source': n_uuid,
                    'target': m_uuid,
                    'name': rec['r_name'],
                    'fact': rec['r_fact'],
                    'valid_at': r_valid.iso_format() if hasattr(r_valid, 'iso_format') else (str(r_valid) if r_valid else None),
                    'invalid_at': r_invalid.iso_format() if hasattr(r_invalid, 'iso_format') else (str(r_invalid) if r_invalid else None),
                    'trust_group': rec.get('r_group_id'),
                    'source_id': rec.get('r_source_id'),
                    'attributes': _edge_attributes(rec.get('r_props')),
                })
    finally:
        if own:
            await graphiti.close()

    try:
        c_records, _, _ = await graphiti.driver.execute_query(
            _COMMUNITY_QUERY,
            group_ids=[str(fid) for fid in feed_ids],
        )
        for rec in c_records:
            c_uuid = rec['c_uuid']
            member_uuids: list[str] = rec['member_uuids'] or []
            visible_members = [u for u in member_uuids if u in nodes_by_uuid]
            if len(visible_members) < 2:
                continue
            if c_uuid not in nodes_by_uuid:
                nodes_by_uuid[c_uuid] = {
                    'id': c_uuid,
                    'name': rec['c_name'] or 'Кластер',
                    'label': 'Community',
                    'labels': ['Community'],
                    'summary': rec['c_summary'],
                    'aliases': [],
                    'attributes': {'member_count': len(visible_members)},
                    'is_community': True,
                }
            for member_uuid in visible_members:
                edges.append({
                    'id': f'hm-{c_uuid}-{member_uuid}',
                    'source': c_uuid,
                    'target': member_uuid,
                    'name': 'has_member',
                    'fact': None,
                    'valid_at': None,
                    'invalid_at': None,
                    'trust_group': 'main',
                    'source_id': None,
                    'attributes': {},
                    'is_member_edge': True,
                })
    except Exception:
        logger.exception('Failed to fetch community nodes')

    return {
        'feed_ids': feed_ids,
        'nodes': list(nodes_by_uuid.values()),
        'edges': edges,
        'skipped_adhoc_edges': skipped,
    }


_TRUST_LABELS = {
    'main': '[ПОДТВЕРЖДЕНО]',
    'awaiting_evidence': '[ОЖИДАЕТ ПОДТВЕРЖДЕНИЯ]',
    'quarantine': '[КАРАНТИН — СПОРНЫЙ ФАКТ]',
}

def _inject_trust_labels(answer: str, citations: list[dict], is_multi_group: bool) -> str:
    """Post-process LLM answer: insert trust-status label after each citation reference.

    Handles both [#N] (ideal) and bare #N (what GigaChat actually produces) formats.
    When context has multiple trust groups, ALL facts get their status label so the
    user can distinguish confirmed / awaiting / quarantine facts.
    Single-group answers are left untouched.
    """
    if not is_multi_group or not citations:
        return answer

    index_to_label: dict[int, str] = {}
    for c in citations:
        idx = c.get('index')
        group = c.get('trust_group', 'main')
        if isinstance(idx, int):
            index_to_label[idx] = _TRUST_LABELS.get(group, _TRUST_LABELS['main'])

    if not index_to_label:
        return answer

    def _replace(m: re.Match) -> str:
        n = int(m.group(1) if m.group(1) is not None else m.group(2))
        label = index_to_label.get(n)
        if label is None:
            return m.group(0)
        after = answer[m.end():m.end() + len(label)]
        if after == label:
            return m.group(0)
        return f'{m.group(0)}{label}'

    return re.sub(r'\[#(\d+)\]|(?<![^\W\d])#(\d+)', _replace, answer)

_TRUST_ONLY_NOISE = {
    'выведи', 'покажи', 'список', 'все', 'всех', 'факты', 'факт', 'информацию',
    'show', 'list', 'all', 'facts', 'fact', 'information',
}

_RU_STOP_WORDS = {
    'выведи', 'покажи', 'расскажи', 'напиши', 'найди', 'перечисли', 'дай', 'скажи',
    'факты', 'факт', 'информацию', 'сведения', 'данные', 'список',
    'по', 'о', 'об', 'из', 'в', 'на', 'с', 'и', 'или', 'все', 'всех', 'про',
    'который', 'которая', 'которое', 'которые', 'что', 'как', 'где', 'когда',
    'мне', 'нам', 'для', 'к', 'у', 'а', 'но', 'это', 'все', 'всё',
}


def _is_trust_only_query(question: str) -> bool:
    """True if question is purely about trust group with no specific topic."""
    words = set(question.lower().split())
    meaningful = words - _TRUST_ONLY_NOISE - {'по', 'о', 'об', 'из', 'в', 'на', 'с', 'и', 'или'}
    return len(meaningful) == 0


def _extract_search_query(question: str) -> str:
    """Strip common stop/query words to focus node search on entity names."""
    words = question.split()
    filtered = [w for w in words if w.lower() not in _RU_STOP_WORDS]
    return ' '.join(filtered) if filtered else question


def _has_cyrillic(text: str) -> bool:
    return any('Ѐ' <= c <= 'ӿ' for c in text)


async def _normalize_query_for_nodes(question: str, graphiti: Graphiti) -> str:
    """Extract entity names (nominative case + transliteration) via LLM with a hard timeout."""
    if not _has_cyrillic(question):
        return _extract_search_query(question)

    from graphiti_core.prompts.models import Message
    from graphiti_core.llm_client.config import ModelSize
    messages = [
        Message(role='system', content=(
            'Извлеки имена собственных (людей, организаций, мест) из запроса '
            'и приведи их в именительный падеж. '
            'Для каждого имени добавь его транслитерацию на латинице рядом. '
            'Пример: «Яндекс Yandex, Греф Gref, Сбербанк Sberbank». '
            'Верни только имена (кириллица и латиница) через запятую, без пояснений. '
            'Если имён нет — верни исходный запрос.'
        )),
        Message(role='user', content=question),
    ]
    try:
        raw = await asyncio.wait_for(
            graphiti.llm_client.generate_response(
                messages,
                response_model=None,
                model_size=ModelSize.small,
            ),
            timeout=8.0,
        )
        result = (
            raw.get('content') if isinstance(raw, dict) and 'content' in raw
            else (raw if isinstance(raw, str) else None)
        )
        if result and result.strip():
            return result.strip()
    except Exception:
        pass
    return _extract_search_query(question)


_CHAT_SYSTEM_PROMPT = (
    'Ты — ассистент, отвечающий на вопросы по графу знаний из новостных документов российской экономики.\n'
    'Правила:\n'
    '1. Используй ТОЛЬКО информацию из <CONTEXT/>. Если данных нет — скажи об этом.\n'
    '2. Отвечай на языке вопроса. Факты могут быть на любом языке — всё равно отвечай на языке вопроса.\n'
    '3. Формулируй ответ СВОИМИ СЛОВАМИ на основе фактов. Не копируй строки контекста дословно.\n'
    '4. После каждого утверждения ставь [#N] — номер факта из <CONTEXT/>.\n'
    '5. Строки [КОНТЕКСТ] и [КЛАСТЕР] — только справочный фон, их не цитировать.\n'
    '6. Имена могут быть в любом падеже или транслитерации — считай их одной сущностью.\n'
    'ВАЖНО — статусы фактов:\n'
    '  [ПОДТВЕРЖДЕНО] — факт подтверждён несколькими источниками, можно использовать как установленный.\n'
    '  [ОЖИДАЕТ ПОДТВЕРЖДЕНИЯ] — факт из одного источника, ещё не подтверждён. '
    'ОБЯЗАТЕЛЬНО предупреди пользователя: «факт не подтверждён другими источниками».\n'
    '  [КАРАНТИН — СПОРНЫЙ ФАКТ] — факт противоречит другим данным графа. '
    'ОБЯЗАТЕЛЬНО укажи: «факт является спорным и может быть ошибочным».\n'
    'Если в контексте только [ОЖИДАЕТ ПОДТВЕРЖДЕНИЯ] или только [КАРАНТИН] — начни ответ с предупреждения об этом.\n'
)


def _format_context(
    nodes: list[Any],
    edges: list[Any],
    communities: list[Any] | None = None,
    include_node_summaries: bool = True,
    show_trust_labels: bool = True,
) -> tuple[str, list[dict[str, Any]]]:
    citations: list[dict[str, Any]] = []
    lines: list[str] = []
    counter = 1

    for c in (communities or []):
        summary = getattr(c, 'summary', None) or ''
        if summary:
            lines.append(f'[КЛАСТЕР] «{c.name}» — {summary}')

    for n in nodes:
        label = _label_for(getattr(n, 'labels', None))
        attrs = getattr(n, 'attributes', None) or {}
        attrs_str = ', '.join(f'{k}={v}' for k, v in attrs.items() if v not in (None, ''))
        line = f'[КОНТЕКСТ] {label}: «{n.name}»'
        if attrs_str:
            line += f' ({attrs_str})'
        if include_node_summaries:
            summary = getattr(n, 'summary', None) or ''
            if summary:
                line += f' — {summary}'
        lines.append(line)

    for e in edges:
        valid_at = getattr(e, 'valid_at', None)
        trust_group = getattr(e, 'group_id', 'main')
        status = _TRUST_LABELS.get(trust_group, '') if show_trust_labels else ''
        line = f'[#{counter}]{" " + status if status else ""} {e.fact}'.strip()
        if valid_at is not None:
            line += f' (с {valid_at})'
        lines.append(line)
        citations.append({
            'index': counter,
            'kind': 'edge',
            'id': str(e.uuid),
            'name': e.name,
            'trust_group': trust_group,
            'source_id': str(e.source_node_uuid),
            'target_id': str(e.target_node_uuid),
            'fact': e.fact,
        })
        counter += 1

    return '\n'.join(lines), citations


ALL_TRUST_GROUPS = ['main', 'awaiting_evidence', 'quarantine']


async def _fetch_edges_by_group(
    graphiti: Graphiti,
    group_ids: list[str],
    limit: int,
    known_aliases: set[str] | None = None,
) -> list[Any]:
    from graphiti_core.driver.record_parsers import entity_edge_from_record
    records, _, _ = await graphiti.driver.execute_query(
        """
        MATCH (n:Entity)-[e:RELATES_TO]->(m:Entity)
        WHERE e.group_id IN $group_ids
          AND e.expired_at IS NULL
        RETURN
            n.uuid AS source_node_uuid, m.uuid AS target_node_uuid,
            e.uuid AS uuid, e.group_id AS group_id,
            e.name AS name, e.fact AS fact,
            e.valid_at AS valid_at, e.invalid_at AS invalid_at,
            e.created_at AS created_at, e.expired_at AS expired_at,
            e.source_id AS source_id,
            [] AS episodes,
            properties(e) AS attributes
        ORDER BY e.created_at DESC
        LIMIT $limit
        """,
        group_ids=group_ids,
        limit=limit * 2,
        routing_='r',
    )
    edges = [entity_edge_from_record(r) for r in records]
    if known_aliases is not None:
        edges = [e for e in edges if (e.name or '').lower() in known_aliases]
    return edges[:limit]


async def answer_question(
    feed_ids: list[int],
    question: str,
    *,
    history: list[dict[str, str]] | None = None,
    graphiti: Graphiti | None = None,
    num_results: int = 8,
    only_known_links: bool = True,
    trust_groups: list[str] | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    own = False
    if graphiti is None:
        graphiti = build_graphiti()
        own = True

    date_filters: list[DateFilter] = []
    if date_from:
        date_filters.append(DateFilter(
            date=datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc),
            comparison_operator='>=',
        ))
    if date_to:
        date_filters.append(DateFilter(
            date=datetime.fromisoformat(date_to).replace(tzinfo=timezone.utc),
            comparison_operator='<=',
        ))
    edge_search_filter = SearchFilters(valid_at=[date_filters]) if date_filters else None

    try:
        node_query = await _normalize_query_for_nodes(question, graphiti)
        node_results = await graphiti.search_(
            query=node_query,
            config=NODE_HYBRID_SEARCH_RRF,
            group_ids=[str(fid) for fid in feed_ids],
        )
        nodes = (node_results.nodes or [])[:num_results]

        search_groups = trust_groups if trust_groups else ALL_TRUST_GROUPS
        communities: list[Any] = []

        if trust_groups and _is_trust_only_query(question):
            known_aliases = _known_link_aliases() if only_known_links else None
            per_group_limit = 20
            group_edges = []
            for grp in search_groups:
                grp_edges = await _fetch_edges_by_group(graphiti, [grp], per_group_limit, known_aliases)
                group_edges.extend(grp_edges)
            seen: set[str] = set()
            edges = []
            for e in group_edges:
                key = (e.fact or '').strip()
                if key and key not in seen:
                    seen.add(key)
                    edges.append(e)
            edges = edges[:40]
        elif trust_groups and len(trust_groups) > 1:
            per_group = max(num_results, 6)
            known_aliases = _known_link_aliases() if only_known_links else None

            async def _search_grp(grp: str):
                res = await graphiti.search_(
                    query=node_query,
                    config=EDGE_HYBRID_SEARCH_RRF,
                    group_ids=[grp],
                    search_filter=edge_search_filter,
                )
                grp_edges = res.edges or []
                if known_aliases is not None:
                    grp_edges = [e for e in grp_edges if (e.name or '').lower() in known_aliases]
                return grp_edges[:per_group], res.communities or []

            group_results = await asyncio.gather(*[_search_grp(grp) for grp in trust_groups])
            collected: list[Any] = []
            for grp_edges, grp_comms in group_results:
                collected.extend(grp_edges)
                if not communities and grp_comms:
                    communities = grp_comms[:5]
            seen_uuids: set[str] = set()
            edges = []
            for e in collected:
                if e.uuid not in seen_uuids:
                    seen_uuids.add(e.uuid)
                    edges.append(e)
            edges = edges[:num_results * len(trust_groups)]
        else:
            edge_results = await graphiti.search_(
                query=node_query,
                config=EDGE_HYBRID_SEARCH_RRF,
                group_ids=search_groups,
                search_filter=edge_search_filter,
            )
            all_edges = edge_results.edges or []
            communities = (edge_results.communities or [])[:5]
            if only_known_links:
                known_aliases = _known_link_aliases()
                all_edges = [e for e in all_edges if (e.name or '').lower() in known_aliases]
            edges = all_edges[:num_results]

        if not nodes and not edges:
            return {
                'answer': 'В графе для этой ленты пока нет данных, релевантных вопросу.',
                'citations': [],
                'used_nodes': 0,
                'used_edges': 0,
            }

        include_summaries = not trust_groups or 'main' in trust_groups

        present_groups = {getattr(e, 'group_id', 'main') for e in edges}
        is_multi_group = (len(trust_groups) > 1 if trust_groups else len(present_groups) > 1)

        context, citations = _format_context(
            nodes, edges,
            communities=communities if include_summaries else None,
            include_node_summaries=include_summaries,
            show_trust_labels=is_multi_group,
        )

        messages = [Message(role='system', content=_CHAT_SYSTEM_PROMPT)]
        for turn in history or []:
            role = turn.get('role')
            content = turn.get('content', '')
            if role in ('user', 'assistant') and content:
                messages.append(Message(role='user' if role == 'user' else 'system', content=content))
        trust_note = ''
        llm_question = question

        if is_multi_group:
            active_groups = trust_groups if trust_groups else list(present_groups)
            labels_present = ', '.join(
                _TRUST_LABELS[g] for g in ('main', 'awaiting_evidence', 'quarantine')
                if g in active_groups
            )
            trust_note = (
                f'ВНИМАНИЕ: в контексте факты с разными статусами достоверности: {labels_present}. '
                'Каждый факт в контексте помечен своим статусом. '
                'ОБЯЗАТЕЛЬНОЕ ПРАВИЛО: после КАЖДОЙ ссылки [#N] в твоём ответе '
                'СРАЗУ указывай статус этого факта — например: '
                '«компания выросла [#1][ПОДТВЕРЖДЕНО]» или '
                '«по непроверенным данным [#3][ОЖИДАЕТ ПОДТВЕРЖДЕНИЯ]» или '
                '«спорная информация: [#5][КАРАНТИН — СПОРНЫЙ ФАКТ]». '
                'Не объединяй факты разных статусов в одно утверждение без пометки.\n'
            )
            if _is_trust_only_query(question):
                llm_question = 'Перечисли все факты из контекста, для каждого указывая его статус.'
        elif present_groups == {'quarantine'}:
            trust_note = (
                'ВНИМАНИЕ: все факты в контексте имеют статус [КАРАНТИН — СПОРНЫЙ ФАКТ] — '
                'они противоречат другим данным и могут быть ошибочными. '
                'Обязательно предупреди об этом пользователя в начале ответа.\n'
            )
        elif present_groups == {'awaiting_evidence'}:
            trust_note = (
                'ВНИМАНИЕ: все факты в контексте имеют статус [ОЖИДАЕТ ПОДТВЕРЖДЕНИЯ] — '
                'они получены из одного источника и ещё не подтверждены. '
                'Обязательно предупреди об этом пользователя в начале ответа.\n'
            )

        user_prompt = (
            f'{trust_note}<CONTEXT>\n{context}\n</CONTEXT>\n\n'
            f'Вопрос пользователя: {llm_question}'
        )
        messages.append(Message(role='user', content=user_prompt))

        try:
            raw = await asyncio.wait_for(
                graphiti.llm_client.generate_response(
                    messages,
                    response_model=None,
                    group_id=str(feed_ids[0]) if feed_ids else 'multi',
                    prompt_name='chat_qa',
                ),
                timeout=90.0,
            )
        except asyncio.TimeoutError:
            return {
                'answer': 'GigaChat не ответил за 90 секунд. Попробуйте ещё раз.',
                'citations': citations,
                'used_nodes': len(nodes),
                'used_edges': len(edges),
            }
        answer = (
            raw.get('content')
            if isinstance(raw, dict) and 'content' in raw
            else (raw if isinstance(raw, str) else str(raw))
        )
        return {
            'answer': answer,
            'citations': citations,
            'used_nodes': len(nodes),
            'used_edges': len(edges),
        }
    finally:
        if own:
            await graphiti.close()
