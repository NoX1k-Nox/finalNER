"""
Copyright 2024, Zep Software, Inc.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""

from typing import Any, Protocol, TypedDict

from pydantic import BaseModel, Field

from .models import Message, PromptFunction, PromptVersion


class EdgeDuplicate(BaseModel):
    duplicate_facts: list[int] = Field(
        ...,
        description='List of idx values of duplicate facts (only from EXISTING FACTS range). Empty list if none.',
    )
    contradicted_facts: list[int] = Field(
        ...,
        description='List of idx values of contradicted facts (from full idx range). Empty list if none.',
    )


class Prompt(Protocol):
    resolve_edge: PromptVersion


class Versions(TypedDict):
    resolve_edge: PromptFunction


def resolve_edge(context: dict[str, Any]) -> list[Message]:
    return [
        Message(
            role='system',
            content='Ты — ассистент по дедупликации фактов. '
            'НИКОГДА не помечай факты с ключевыми различиями как дубликаты.',
        ),
        Message(
            role='user',
            content=f"""
НИКОГДА не помечай факты как дубликаты если у них есть ключевые различия, особенно в числах, датах или важных квалификаторах.

ВАЖНЫЕ ограничения:
- duplicate_facts: ТОЛЬКО значения idx из СУЩЕСТВУЮЩИХ ФАКТОВ (НИКОГДА не включай КАНДИДАТОВ НА АННУЛИРОВАНИЕ)
- contradicted_facts: значения idx из ОБОИХ списков
- Значения idx непрерывны по обоим спискам (КАНДИДАТЫ НА АННУЛИРОВАНИЕ начинаются где заканчиваются СУЩЕСТВУЮЩИЕ ФАКТЫ)

<СУЩЕСТВУЮЩИЕ ФАКТЫ>
{context['existing_edges']}
</СУЩЕСТВУЮЩИЕ ФАКТЫ>

<КАНДИДАТЫ НА АННУЛИРОВАНИЕ>
{context['edge_invalidation_candidates']}
</КАНДИДАТЫ НА АННУЛИРОВАНИЕ>

<НОВЫЙ ФАКТ>
{context['new_edge']}
</НОВЫЙ ФАКТ>

Ты получаешь ДВА списка фактов с НЕПРЕРЫВНОЙ нумерацией idx по обоим спискам.
СУЩЕСТВУЮЩИЕ ФАКТЫ индексируются первыми, затем КАНДИДАТЫ НА АННУЛИРОВАНИЕ.

1. ОБНАРУЖЕНИЕ ДУБЛИКАТОВ:
   - Если НОВЫЙ ФАКТ представляет идентичную фактическую информацию как любой факт из СУЩЕСТВУЮЩИХ ФАКТОВ, верни их idx в duplicate_facts.
   - Если дубликатов нет, верни пустой список для duplicate_facts.

2. ОБНАРУЖЕНИЕ ПРОТИВОРЕЧИЙ:
   - Определи какие факты НОВЫЙ ФАКТ опровергает из любого списка.
   - Факт из СУЩЕСТВУЮЩИХ ФАКТОВ может быть одновременно дубликатом И противоречащим (например, семантически то же самое, но новый факт обновляет/заменяет его).
   - Верни все противоречащие idx в contradicted_facts.
   - Если противоречий нет, верни пустой список.

<ПРИМЕР>
СУЩЕСТВУЮЩИЙ ФАКТ: idx=0, «Алиса вступила в Acme Corp в 2020 году»
НОВЫЙ ФАКТ: «Алиса вступила в Acme Corp в 2020 году»
Результат: duplicate_facts=[0], contradicted_facts=[] (идентичная фактическая информация)

СУЩЕСТВУЮЩИЙ ФАКТ: idx=1, «Алиса работает в Acme Corp инженером-программистом»
НОВЫЙ ФАКТ: «Алиса работает в Acme Corp старшим инженером»
Результат: duplicate_facts=[], contradicted_facts=[1] (та же связь, но обновлённая должность — противоречие, не дубликат)

СУЩЕСТВУЮЩИЙ ФАКТ: idx=2, «Боб пробежал 5 миль во вторник»
НОВЫЙ ФАКТ: «Боб пробежал 3 мили в среду»
Результат: duplicate_facts=[], contradicted_facts=[] (разные события в разные дни)
</ПРИМЕР>
""",
        ),
    ]


versions: Versions = {'resolve_edge': resolve_edge}
