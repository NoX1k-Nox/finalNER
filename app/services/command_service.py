"""Slash-command handlers for the chat interface.

Supported commands:
  /alias <from> = <to>             — add alias, optionally merge duplicate nodes
  /aliases <name>                  — list aliases for a node
  /unmerge <alias> from <name>     — split alias into a separate node
  /merge <name1> | <name2>         — manually merge two nodes
  /link <node1> -> <rel> -> <node2> — add a manual relationship edge
  /communities                     — rebuild community clusters
  /help                            — show available commands
"""
from __future__ import annotations

import logging
import re
import uuid as _uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from graphiti_core import Graphiti

logger = logging.getLogger(__name__)

_HELP_TEXT = """\
Доступные команды:
  /alias <алиас> = <каноническое имя>       — добавить синоним/аббревиатуру
  /aliases <имя>                            — показать алиасы узла
  /unmerge <алиас> from <имя>               — отделить алиас в отдельный узел
  /merge <имя1> | <имя2>                   — объединить два узла
  /link <узел1> -> <связь> -> <узел2>       — добавить связь между узлами
  /communities                              — пересобрать кластеры
  /help                                     — эта справка"""


def parse_command(text: str) -> tuple[str, str]:
    """Return (command, args_string). command is lowercase without slash."""
    parts = text.strip().lstrip('/').split(None, 1)
    cmd = parts[0].lower() if parts else ''
    args = parts[1] if len(parts) > 1 else ''
    return cmd, args


_NODE_RETURN = (
    "RETURN n.uuid AS uuid, n.name AS name, n.aliases AS aliases, "
    "n.group_id AS group_id, labels(n) AS labels"
)


async def _find_node(graphiti: Graphiti, name: str) -> dict[str, Any] | None:
    name = name.strip()
    records, _, _ = await graphiti.driver.execute_query(
        f"MATCH (n:Entity) WHERE toLower(n.name) = toLower($name) {_NODE_RETURN} LIMIT 1",
        name=name,
        routing_='r',
    )
    if records:
        return dict(records[0])
    records, _, _ = await graphiti.driver.execute_query(
        f"MATCH (n:Entity) WHERE any(a IN n.aliases WHERE toLower(a) = toLower($name)) "
        f"{_NODE_RETURN} LIMIT 1",
        name=name,
        routing_='r',
    )
    if records:
        return dict(records[0])
    records, _, _ = await graphiti.driver.execute_query(
        f"MATCH (n:Entity) WHERE toLower(n.name) CONTAINS toLower($name) "
        f"{_NODE_RETURN} ORDER BY size(n.name) ASC LIMIT 1",
        name=name,
        routing_='r',
    )
    return dict(records[0]) if records else None


def _specific_labels(node: dict[str, Any]) -> set[str]:
    """Return non-base labels (everything except 'Entity' and group-id suffixes)."""
    return {
        lbl for lbl in (node.get('labels') or [])
        if lbl != 'Entity' and not lbl.startswith('Entity_')
    }


def _types_compatible(node1: dict[str, Any], node2: dict[str, Any]) -> bool:
    """Allow merge only when nodes share at least one specific type,
    or when at least one of them is a plain untyped Entity."""
    types1 = _specific_labels(node1)
    types2 = _specific_labels(node2)
    if not types1 or not types2:
        return True
    return bool(types1 & types2)


def _type_conflict_message(node1: dict[str, Any], node2: dict[str, Any]) -> str:
    t1 = ', '.join(sorted(_specific_labels(node1))) or 'Entity'
    t2 = ', '.join(sorted(_specific_labels(node2))) or 'Entity'
    return (
        f'Нельзя объединить «{node1["name"]}» ({t1}) '
        f'и «{node2["name"]}» ({t2}): разные типы.'
    )


async def _save_aliases(graphiti: Graphiti, uuid: str, aliases: list[str]) -> None:
    await graphiti.driver.execute_query(
        "MATCH (n:Entity {uuid: $uuid}) SET n.aliases = $aliases",
        uuid=uuid,
        aliases=aliases,
        routing_='w',
    )


async def _update_node_summary_aliases(
    graphiti: Graphiti, uuid: str, aliases: list[str]
) -> None:
    """Append/replace the 'Алиасы: …' line in the node summary."""
    records, _, _ = await graphiti.driver.execute_query(
        "MATCH (n:Entity {uuid: $uuid}) RETURN n.summary AS summary",
        uuid=uuid,
        routing_='r',
    )
    if not records:
        return
    current = records[0]['summary'] or ''
    base = re.sub(r'\s*\nАлиасы:.*$', '', current, flags=re.DOTALL).strip()
    if aliases:
        aliases_str = ', '.join(f'«{a}»' for a in aliases)
        new_summary = f'{base}\nАлиасы: {aliases_str}'.strip()
    else:
        new_summary = base
    await graphiti.driver.execute_query(
        "MATCH (n:Entity {uuid: $uuid}) SET n.summary = $summary",
        uuid=uuid,
        summary=new_summary,
        routing_='w',
    )


async def _reembed_node(graphiti: Graphiti, uuid: str) -> None:
    """Regenerate embedding for a node and re-upsert to Qdrant.

    Loads the node AFTER aliases are already written so the embedding
    text includes them. Uses a targeted SET to avoid overwriting aliases.
    """
    from graphiti_core.nodes import EntityNode
    node = await EntityNode.get_by_uuid(graphiti.driver, uuid)
    if node is None:
        return
    await node.generate_name_embedding(graphiti.embedder)
    await graphiti.driver.execute_query(
        "MATCH (n:Entity {uuid: $uuid}) "
        "CALL db.create.setNodeVectorProperty(n, 'name_embedding', $emb)",
        uuid=uuid,
        emb=node.name_embedding,
        routing_='w',
    )
    if hasattr(graphiti.driver, '_qdrant'):
        await graphiti.driver._qdrant.upsert_node(node)



async def cmd_help(*_: Any) -> str:
    return _HELP_TEXT


async def cmd_aliases(graphiti: Graphiti, feed_ids: list[int], args: str) -> str:
    name = args.strip()
    if not name:
        return 'Использование: /aliases <имя узла>'
    node = await _find_node(graphiti, name)
    if node is None:
        return f'Узел «{name}» не найден в графе.'
    aliases = node.get('aliases') or []
    if not aliases:
        return f'У узла «{node["name"]}» нет алиасов.'
    return f'Алиасы «{node["name"]}»: {", ".join(aliases)}'


async def cmd_alias(graphiti: Graphiti, feed_ids: list[int], args: str) -> str:
    if '=' not in args:
        return 'Использование: /alias <алиас> = <каноническое имя>'

    alias_part, canonical_part = args.split('=', 1)
    alias = alias_part.strip()
    canonical = canonical_part.strip()

    if not alias or not canonical:
        return 'Использование: /alias <алиас> = <каноническое имя>'

    canonical_node = await _find_node(graphiti, canonical)
    alias_node = await _find_node(graphiti, alias)

    if canonical_node and not alias_node:
        existing = canonical_node.get('aliases') or []
        if alias not in existing:
            existing = [*existing, alias]
            await _save_aliases(graphiti, canonical_node['uuid'], existing)
            await _update_node_summary_aliases(graphiti, canonical_node['uuid'], existing)
            await _reembed_node(graphiti, canonical_node['uuid'])
        return f'✓ Алиас «{alias}» добавлен к узлу «{canonical_node["name"]}».'

    if canonical_node and alias_node:
        if canonical_node['uuid'] == alias_node['uuid']:
            return f'«{alias}» и «{canonical}» — это один и тот же узел.'

        if not _types_compatible(canonical_node, alias_node):
            return _type_conflict_message(canonical_node, alias_node)

        await _merge_nodes(graphiti, keep_uuid=canonical_node['uuid'], drop_uuid=alias_node['uuid'])
        existing = canonical_node.get('aliases') or []
        if alias not in existing:
            existing = [*existing, alias]
            await _save_aliases(graphiti, canonical_node['uuid'], existing)
        await _update_node_summary_aliases(graphiti, canonical_node['uuid'], existing)
        await _reembed_node(graphiti, canonical_node['uuid'])
        return (
            f'✓ Узел «{alias_node["name"]}» объединён с «{canonical_node["name"]}», '
            f'алиас добавлен.'
        )

    if not canonical_node:
        if alias_node:
            existing = alias_node.get('aliases') or []
            if canonical not in existing:
                existing = [*existing, canonical]
                await _save_aliases(graphiti, alias_node['uuid'], existing)
                await _update_node_summary_aliases(graphiti, alias_node['uuid'], existing)
                await _reembed_node(graphiti, alias_node['uuid'])
            return f'✓ Алиас «{canonical}» добавлен к узлу «{alias_node["name"]}».'
        return f'Ни узел «{alias}», ни «{canonical}» не найдены в графе.'

    return 'Неизвестная ошибка при добавлении алиаса.'


async def _merge_nodes(graphiti: Graphiti, keep_uuid: str, drop_uuid: str) -> None:
    """Move all edges from drop_uuid to keep_uuid, then delete drop node."""
    await graphiti.driver.execute_query(
        """
        MATCH (drop:Entity {uuid: $drop_uuid})
        MATCH (keep:Entity {uuid: $keep_uuid})
        MATCH (drop)-[r:RELATES_TO]->(m:Entity)
        WHERE m.uuid <> $keep_uuid
        MERGE (keep)-[r2:RELATES_TO {uuid: r.uuid}]->(m)
        ON CREATE SET r2 = properties(r)
        """,
        keep_uuid=keep_uuid, drop_uuid=drop_uuid, routing_='w',
    )
    await graphiti.driver.execute_query(
        """
        MATCH (drop:Entity {uuid: $drop_uuid})
        MATCH (keep:Entity {uuid: $keep_uuid})
        MATCH (n:Entity)-[r:RELATES_TO]->(drop)
        WHERE n.uuid <> $keep_uuid
        MERGE (n)-[r2:RELATES_TO {uuid: r.uuid}]->(keep)
        ON CREATE SET r2 = properties(r)
        """,
        keep_uuid=keep_uuid, drop_uuid=drop_uuid, routing_='w',
    )
    await graphiti.driver.execute_query(
        """
        MATCH (drop:Entity {uuid: $drop_uuid})
        MATCH (keep:Entity {uuid: $keep_uuid})
        MATCH (ep:Episodic)-[:MENTIONS]->(drop)
        MERGE (ep)-[:MENTIONS]->(keep)
        """,
        keep_uuid=keep_uuid, drop_uuid=drop_uuid, routing_='w',
    )
    await graphiti.driver.execute_query(
        'MATCH (drop:Entity {uuid: $drop_uuid}) DETACH DELETE drop',
        drop_uuid=drop_uuid, routing_='w',
    )


async def cmd_merge(graphiti: Graphiti, feed_ids: list[int], args: str) -> str:
    if '|' not in args:
        return 'Использование: /merge <имя1> | <имя2>'

    name1, name2 = [p.strip() for p in args.split('|', 1)]
    node1 = await _find_node(graphiti, name1)
    node2 = await _find_node(graphiti, name2)

    if not node1:
        return f'Узел «{name1}» не найден.'
    if not node2:
        return f'Узел «{name2}» не найден.'
    if node1['uuid'] == node2['uuid']:
        return 'Это один и тот же узел.'

    if not _types_compatible(node1, node2):
        return _type_conflict_message(node1, node2)

    await _merge_nodes(graphiti, keep_uuid=node1['uuid'], drop_uuid=node2['uuid'])
    await _reembed_node(graphiti, node1['uuid'])
    return f'✓ Узел «{node2["name"]}» объединён с «{node1["name"]}».'



class _EdgeOwnership(BaseModel):
    uuid: str = Field(..., description='UUID of the edge')
    owner: Literal['canonical', 'alias'] = Field(
        ...,
        description=(
            '"canonical" — edge stays with the original node; '
            '"alias" — edge moves to the newly created node'
        ),
    )


class _EdgeOwnershipList(BaseModel):
    alias_entity_type: str = Field(
        default='Entity',
        description=(
            'The most specific entity type for the alias node based on the facts. '
            'Use one of: Person, Organization, Location, Bank, Executive, Politician, '
            'Contract, Statement, or Entity if unsure.'
        ),
    )
    assignments: list[_EdgeOwnership]


_REASSIGN_OUTGOING = """
UNWIND $uuids AS edge_uuid
MATCH (c:Entity {uuid: $canonical_uuid})-[e:RELATES_TO {uuid: edge_uuid}]->(other:Entity)
MATCH (n:Entity {uuid: $new_uuid})
WITH e, other, n, properties(e) AS props
CREATE (n)-[new_e:RELATES_TO]->(other)
SET new_e = props
DELETE e
"""

_REASSIGN_INCOMING = """
UNWIND $uuids AS edge_uuid
MATCH (other:Entity)-[e:RELATES_TO {uuid: edge_uuid}]->(c:Entity {uuid: $canonical_uuid})
MATCH (n:Entity {uuid: $new_uuid})
WITH e, other, n, properties(e) AS props
CREATE (other)-[new_e:RELATES_TO]->(n)
SET new_e = props
DELETE e
"""


async def _fetch_node_edges(graphiti: Graphiti, node_uuid: str) -> list[dict]:
    """Return all non-expired edges connected to *node_uuid* with direction info."""
    records, _, _ = await graphiti.driver.execute_query(
        """
        MATCH (c:Entity {uuid: $uuid})-[e:RELATES_TO]-(other:Entity)
        WHERE e.expired_at IS NULL
        RETURN
            e.uuid          AS uuid,
            e.name          AS name,
            e.fact          AS fact,
            other.name      AS other_name,
            other.labels    AS other_labels,
            (startNode(e).uuid = $uuid) AS is_outgoing
        ORDER BY e.created_at
        """,
        uuid=node_uuid,
        routing_='r',
    )
    return [dict(r) for r in records if r['uuid'] and r['fact']]


async def _llm_assign_edges(
    graphiti: Graphiti,
    canonical_name: str,
    canonical_labels: list[str],
    alias_name: str,
    edges: list[dict],
) -> _EdgeOwnershipList:
    """Ask LLM to decide which edges stay with canonical and which move to alias."""
    from graphiti_core.prompts.models import Message

    canonical_type = ', '.join(l for l in canonical_labels if l != 'Entity') or 'Entity'

    edge_lines = '\n'.join(
        f'{i}. [uuid={e["uuid"]}] '
        f'{"→" if e["is_outgoing"] else "←"} {e["other_name"]!r} | '
        f'relation={e["name"]} | fact: {(e["fact"] or "")[:200]}'
        for i, e in enumerate(edges)
    )

    messages = [
        Message(
            role='system',
            content=(
                'You are a knowledge-graph editor. '
                'Decide which edges belong to each of two entities being split apart.'
            ),
        ),
        Message(
            role='user',
            content=f"""We are splitting a wrongly merged node.

CANONICAL NODE: "{canonical_name}" (type: {canonical_type})
ALIAS BEING SEPARATED: "{alias_name}"

Tasks:
1. Determine the entity type of "{alias_name}" from the facts below.
   Use one of: Person, Organization, Location, Bank, Executive, Politician, Contract, Statement, Entity.

2. For each edge decide: does this fact primarily describe "{alias_name}" itself,
   or does it merely mention it as context for "{canonical_name}"'s action?
   Rule: assign to ALIAS only if "{alias_name}" is the primary subject/object.
   If uncertain, keep with CANONICAL.

EDGES (arrow direction is from canonical node's perspective):
{edge_lines}

Return alias_entity_type and one assignment per edge using the edge uuid.
""",
        ),
    ]

    fallback = _EdgeOwnershipList(
        alias_entity_type='Entity',
        assignments=[_EdgeOwnership(uuid=e['uuid'], owner='canonical') for e in edges],
    )
    try:
        raw = await graphiti.llm_client.generate_response(
            messages,
            response_model=_EdgeOwnershipList,
            prompt_name='unmerge.assign_edges',
        )
        return _EdgeOwnershipList(**raw)
    except Exception as exc:
        logger.warning('LLM edge assignment failed (%s); keeping all edges with canonical.', exc)
        return fallback


async def cmd_unmerge(graphiti: Graphiti, feed_ids: list[int], args: str) -> str:
    """Remove an alias from a node and create a new standalone node for it."""
    m = re.match(r'^(.+?)\s+from\s+(.+)$', args.strip(), re.IGNORECASE)
    if not m:
        return 'Использование: /unmerge <алиас> from <имя узла>'

    alias_to_remove = m.group(1).strip()
    node_name = m.group(2).strip()

    node = await _find_node(graphiti, node_name)
    if not node:
        return f'Узел «{node_name}» не найден.'

    aliases = list(node.get('aliases') or [])
    alias_match = next((a for a in aliases if a.lower() == alias_to_remove.lower()), None)
    if not alias_match:
        return f'Алиас «{alias_to_remove}» не найден у узла «{node["name"]}».'

    new_aliases = [a for a in aliases if a.lower() != alias_to_remove.lower()]
    await _save_aliases(graphiti, node['uuid'], new_aliases)
    await _update_node_summary_aliases(graphiti, node['uuid'], new_aliases)
    await _reembed_node(graphiti, node['uuid'])

    from graphiti_core.nodes import EntityNode

    new_node_uuid = str(_uuid.uuid4())
    group_id = node.get('group_id') or (str(feed_ids[0]) if feed_ids else '')
    now = datetime.now(timezone.utc)

    edges = await _fetch_node_edges(graphiti, node['uuid'])

    llm_result = _EdgeOwnershipList(alias_entity_type='Entity', assignments=[])
    if edges:
        llm_result = await _llm_assign_edges(
            graphiti,
            canonical_name=node['name'],
            canonical_labels=list(node.get('labels') or ['Entity']),
            alias_name=alias_match,
            edges=edges,
        )

    alias_uuids = [a.uuid for a in llm_result.assignments if a.owner == 'alias']

    alias_facts = [e['fact'] for e in edges if e['uuid'] in set(alias_uuids) and e.get('fact')]
    if alias_facts:
        alias_summary = f'Сущность «{alias_match}».\n' + '\n'.join(f'• {f}' for f in alias_facts[:5])
    else:
        alias_summary = f'Сущность «{alias_match}», выделена из узла «{node["name"]}».'

    alias_entity_type = llm_result.alias_entity_type or 'Entity'
    alias_labels = ['Entity'] if alias_entity_type == 'Entity' else ['Entity', alias_entity_type]

    new_node = EntityNode(
        uuid=new_node_uuid,
        name=alias_match,
        group_id=group_id,
        labels=alias_labels,
        summary=alias_summary,
        created_at=now,
    )
    await new_node.generate_name_embedding(graphiti.embedder)
    await new_node.save(graphiti.driver)
    if hasattr(graphiti.driver, '_qdrant'):
        await graphiti.driver._qdrant.upsert_node(new_node)

    if alias_uuids:
        await graphiti.driver.execute_query(
            _REASSIGN_OUTGOING,
            canonical_uuid=node['uuid'],
            new_uuid=new_node_uuid,
            uuids=alias_uuids,
            routing_='w',
        )
        await graphiti.driver.execute_query(
            _REASSIGN_INCOMING,
            canonical_uuid=node['uuid'],
            new_uuid=new_node_uuid,
            uuids=alias_uuids,
            routing_='w',
        )

    await graphiti.driver.execute_query(
        """
        MATCH (ep:Episodic)-[:MENTIONS]->(c:Entity {uuid: $canonical_uuid})
        MATCH (n:Entity {uuid: $new_uuid})
        MERGE (ep)-[:MENTIONS]->(n)
        """,
        canonical_uuid=node['uuid'],
        new_uuid=new_node_uuid,
        routing_='w',
    )

    if alias_uuids:
        await _reembed_node(graphiti, node['uuid'])

    moved = len(alias_uuids)
    kept = len(edges) - moved
    return (
        f'✓ Алиас «{alias_match}» выделен из «{node["name"]}» в отдельный узел.\n'
        f'Рёбра: {moved} перенесено → «{alias_match}», {kept} осталось у «{node["name"]}».'
    )


async def cmd_link(graphiti: Graphiti, feed_ids: list[int], args: str) -> str:
    """Add a manual RELATES_TO edge between two nodes."""
    m = re.match(r'^(.+?)\s*->\s*(.+?)\s*->\s*(.+)$', args.strip())
    if not m:
        return 'Использование: /link <узел1> -> <связь> -> <узел2>'

    name1 = m.group(1).strip()
    relation = m.group(2).strip()
    name2 = m.group(3).strip()

    node1 = await _find_node(graphiti, name1)
    node2 = await _find_node(graphiti, name2)

    if not node1:
        return f'Узел «{name1}» не найден.'
    if not node2:
        return f'Узел «{name2}» не найден.'

    from graphiti_core.edges import EntityEdge

    group_id = (
        node1.get('group_id')
        or node2.get('group_id')
        or (str(feed_ids[0]) if feed_ids else '')
    )
    now = datetime.now(timezone.utc)
    edge = EntityEdge(
        uuid=str(_uuid.uuid4()),
        source_node_uuid=node1['uuid'],
        target_node_uuid=node2['uuid'],
        name=relation,
        fact=f'{node1["name"]} {relation} {node2["name"]}',
        group_id=group_id,
        created_at=now,
        valid_at=now,
    )
    await edge.generate_embedding(graphiti.embedder)
    await edge.save(graphiti.driver)

    return f'✓ Связь «{node1["name"]} → {relation} → {node2["name"]}» добавлена в граф.'


async def cmd_communities(graphiti: Graphiti, feed_ids: list[int], args: str) -> str:
    """Rebuild community clusters in background via graphiti.build_communities."""
    import asyncio

    group_ids = [str(fid) for fid in feed_ids] if feed_ids else []

    entity_count = 0
    try:
        rec, _, _ = await graphiti.driver.execute_query(
            'MATCH (n:Entity) WHERE n.group_id IN $gids RETURN count(n) AS cnt',
            gids=group_ids, routing_='r',
        )
        if rec:
            entity_count = rec[0]['cnt']
    except Exception:
        pass

    async def _build() -> None:
        logger.info('Community build started for group_ids=%s, nodes=%d', group_ids, entity_count)
        try:
            await graphiti.build_communities(group_ids or None)
            logger.info('Community build done for group_ids=%s', group_ids)
        except Exception:
            logger.exception('Community build failed')

    asyncio.create_task(_build())
    return (
        f'⏳ Сборка кластеров запущена в фоне для {entity_count} узлов. '
        f'Это может занять несколько минут.'
    )



_HANDLERS = {
    'help': cmd_help,
    'alias': cmd_alias,
    'aliases': cmd_aliases,
    'unmerge': cmd_unmerge,
    'merge': cmd_merge,
    'link': cmd_link,
    'communities': cmd_communities,
}


async def run_command(
    text: str,
    graphiti: Graphiti,
    feed_ids: list[int],
) -> str:
    cmd, args = parse_command(text)
    handler = _HANDLERS.get(cmd)
    if handler is None:
        known = ', '.join(f'/{k}' for k in _HANDLERS)
        return f'Неизвестная команда /{cmd}. Доступны: {known}'
    if cmd == 'help':
        return await handler()
    return await handler(graphiti, feed_ids, args)
