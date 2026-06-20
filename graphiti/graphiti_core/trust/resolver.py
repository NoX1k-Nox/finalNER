"""LLM-based fact classification for the trust routing pipeline.

llm_classify_replacement — используется движком промоции.
Когда факт из awaiting_evidence продвигается в main и вытесняет существующий main-факт,
LLM определяет: старый факт был истинным (сукцессия) или изначально ложным (противоречие).
  succession   → старый факт был верным, реальность изменилась → штрафа нет
  contradiction → старый факт был ложью/ошибкой → штрафуем источник
  uncertain    → неясно → штрафа нет (benefit of the doubt)
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel

from graphiti_core.prompts.models import Message

if TYPE_CHECKING:
    from graphiti_core.edges import EntityEdge
    from graphiti_core.llm_client.client import LLMClient

logger = logging.getLogger(__name__)

ConflictVerdict = Literal['new_wins', 'old_wins', 'succession', 'uncertain']
ReplacementVerdict = Literal['succession', 'contradiction', 'uncertain']


class _VerdictResponse(BaseModel):
    verdict: Literal['NEW_WINS', 'OLD_WINS', 'SUCCESSION', 'UNCERTAIN']
    reasoning: str


def _build_prompt(new_edge: 'EntityEdge', invalidated_edges: list['EntityEdge']) -> str:
    old_parts = []
    for e in invalidated_edges:
        if not e.fact:
            continue
        date_str = f' (дата: {e.valid_at})' if e.valid_at else ''
        old_parts.append(f'- "{e.fact}"{date_str}')

    old_text = '\n'.join(old_parts) if old_parts else '(текст недоступен)'
    new_date = f'\nДата публикации: {new_edge.valid_at}' if new_edge.valid_at else ''

    return (
        'Ты — система верификации фактов в графе знаний новостных событий.\n'
        'Два утверждения об одном и том же отношении находятся в противоречии.\n'
        'Определи характер противоречия.\n\n'
        f'НОВОЕ УТВЕРЖДЕНИЕ (только что получено):\n"{new_edge.fact}"{new_date}\n\n'
        f'СУЩЕСТВУЮЩЕЕ УТВЕРЖДЕНИЕ (уже в графе):\n{old_text}\n\n'
        'Выбери ОДИН вердикт:\n'
        '- NEW_WINS: существующее утверждение фактически ошибочно, новое — правильнее '
        '(пример: "с 1999" vs "с 2012" — разные даты об одном факте)\n'
        '- OLD_WINS: новое утверждение фактически ошибочно, существующее — правильнее\n'
        '- SUCCESSION: существующее утверждение было верным, но устарело — новое отражает '
        'изменение реального положения дел (пример: "возглавляет" → "покинул пост")\n'
        '- UNCERTAIN: нельзя однозначно определить\n\n'
        'ВАЖНО: SUCCESSION — это смена факта со временем, а не ошибка источника. '
        'NEW_WINS и OLD_WINS — это ситуации, когда один источник солгал или ошибся.\n\n'
        'Отвечай строго по схеме JSON.'
    )


async def llm_resolve_conflict(
    llm_client: 'LLMClient',
    new_edge: 'EntityEdge',
    invalidated_edges: list['EntityEdge'],
) -> ConflictVerdict:
    """Сравнивает конфликтующие факты и возвращает вердикт.

    Возвращает 'uncertain' при любой ошибке — чтобы не блокировать пайплайн.
    """
    if not invalidated_edges or not new_edge.fact:
        return 'uncertain'

    old_facts = [e for e in invalidated_edges if e.fact]
    if not old_facts:
        return 'uncertain'

    prompt = _build_prompt(new_edge, old_facts)
    messages = [Message(role='user', content=prompt)]

    try:
        result = await llm_client.generate_response(
            messages=messages,
            response_model=_VerdictResponse,
        )
        raw = result.get('verdict', 'UNCERTAIN')
        if raw == 'NEW_WINS':
            verdict: ConflictVerdict = 'new_wins'
        elif raw == 'OLD_WINS':
            verdict = 'old_wins'
        elif raw == 'SUCCESSION':
            verdict = 'succession'
        else:
            verdict = 'uncertain'

        logger.info(
            'LLM conflict verdict=%s for edge "%s" | reasoning: %s',
            verdict,
            new_edge.name,
            result.get('reasoning', ''),
        )
        return verdict

    except Exception:
        logger.exception(
            'LLM conflict resolution failed for edge "%s", defaulting to uncertain',
            new_edge.name,
        )
        return 'uncertain'


class _ReplacementResponse(BaseModel):
    verdict: Literal['SUCCESSION', 'CONTRADICTION', 'UNCERTAIN']
    reasoning: str


def _build_replacement_prompt(old_fact: str, new_fact: str) -> str:
    return (
        'Ты — система верификации фактов в графе знаний.\n\n'
        'Два утверждения об одном и том же отношении между одними и теми же сущностями:\n\n'
        f'УТВЕРЖДЕНИЕ A (старое, теперь вытесненное): "{old_fact}"\n'
        f'УТВЕРЖДЕНИЕ B (новое, теперь считается верным): "{new_fact}"\n\n'
        'Определи характер замены:\n\n'
        'SUCCESSION — Утверждение A было верным в своё время, затем реальность изменилась '
        'и B стало верным. Источник A не врал — просто произошли события.\n'
        'Примеры: "X возглавляет Y" → "X покинул Y"; "Ставка 16%" → "Ставка 21%"; '
        '"X замужем за Y" → "X развелась с Y"\n\n'
        'CONTRADICTION — Утверждение A было фактически неверным с самого начала. '
        'B исправляет ошибку или ложь.\n'
        'Примеры: "X в должности с 1999 года" → "X в должности с 2012 года"; '
        '"Встреча состоялась 15 января" → "Встреча состоялась 18 января"; '
        '"Сделка на $1 млрд" → "Сделка на $500 млн"\n\n'
        'UNCERTAIN — По тексту нельзя однозначно определить.\n\n'
        'ВАЖНО: SUCCESSION — это изменение реальности, CONTRADICTION — это исходная ошибка '
        'или дезинформация. Отвечай строго по схеме JSON.'
    )


async def llm_classify_replacement(
    llm_client: 'LLMClient',
    old_fact: str,
    new_fact: str,
) -> ReplacementVerdict:
    """Classify whether new_fact naturally succeeds old_fact or contradicts it.

    Called at promotion time to decide whether to penalize the source of old_fact.
    Returns 'uncertain' on any error — never blocks the promotion pipeline.
    """
    if not old_fact or not new_fact:
        return 'uncertain'

    prompt = _build_replacement_prompt(old_fact, new_fact)
    messages = [Message(role='user', content=prompt)]

    try:
        result = await llm_client.generate_response(
            messages=messages,
            response_model=_ReplacementResponse,
        )
        raw = result.get('verdict', 'UNCERTAIN')
        if raw == 'SUCCESSION':
            verdict: ReplacementVerdict = 'succession'
        elif raw == 'CONTRADICTION':
            verdict = 'contradiction'
        else:
            verdict = 'uncertain'

        logger.info(
            'LLM replacement verdict=%s | old="%s" new="%s" | reasoning: %s',
            verdict,
            old_fact[:80],
            new_fact[:80],
            result.get('reasoning', ''),
        )
        return verdict

    except Exception:
        logger.exception('LLM replacement classification failed, defaulting to uncertain')
        return 'uncertain'
