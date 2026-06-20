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
from .prompt_helpers import to_prompt_json


class Edge(BaseModel):
    source_entity_name: str = Field(
        ..., description='The name of the source entity from the ENTITIES list'
    )
    target_entity_name: str = Field(
        ..., description='The name of the target entity from the ENTITIES list'
    )
    relation_type: str = Field(
        ...,
        description='The type of relationship between the entities, in SCREAMING_SNAKE_CASE (e.g., WORKS_AT, LIVES_IN, IS_FRIENDS_WITH)',
    )
    fact: str = Field(
        ...,
        description='A natural language description of the relationship between the entities, paraphrased from the source text',
    )
    valid_at: str | None = Field(
        None,
        description='The date and time when the relationship described by the edge fact became true or was established. Use ISO 8601 format (YYYY-MM-DDTHH:MM:SS.SSSSSSZ)',
    )
    invalid_at: str | None = Field(
        None,
        description='The date and time when the relationship described by the edge fact stopped being true or ended. Use ISO 8601 format (YYYY-MM-DDTHH:MM:SS.SSSSSSZ)',
    )
    episode_indices: list[int] = Field(
        default_factory=lambda: [0],
        description='List of episode numbers (0-indexed) that this fact was derived from. '
        'When processing a single episode, this should be [0].',
    )


class ExtractedEdges(BaseModel):
    edges: list[Edge]


class EdgeTimestamps(BaseModel):
    """Temporal bounds extracted from a fact."""

    valid_at: str | None = Field(
        None,
        description='When the fact became true. ISO 8601 with Z suffix (e.g., 2025-04-30T00:00:00Z)',
    )
    invalid_at: str | None = Field(
        None,
        description='When the fact stopped being true. ISO 8601 with Z suffix (e.g., 2025-04-30T00:00:00Z)',
    )


class BatchEdgeTimestamps(BaseModel):
    """Temporal bounds for a batch of facts."""

    timestamps: list[EdgeTimestamps] = Field(
        ..., description='Timestamps for each fact, in the same order as the input facts'
    )


class Prompt(Protocol):
    edge: PromptVersion
    extract_attributes: PromptVersion
    extract_timestamps: PromptVersion
    extract_timestamps_batch: PromptVersion


class Versions(TypedDict):
    edge: PromptFunction
    extract_attributes: PromptFunction
    extract_timestamps: PromptFunction
    extract_timestamps_batch: PromptFunction


def edge(context: dict[str, Any]) -> list[Message]:
    edge_types_section = ''
    if context.get('edge_types'):
        edge_types_section = f"""
<ТИПЫ_ФАКТОВ>
{to_prompt_json(context['edge_types'])}
</ТИПЫ_ФАКТОВ>
"""

    return [
        Message(
            role='system',
            content='Ты — эксперт по извлечению фактов из текста в виде троек. '
            '1. Извлекаемые тройки фактов должны включать релевантную информацию о датах. '
            '2. ТЕКУЩЕЕ_СООБЩЕНИЕ может содержать несколько эпизодов, каждый со своей временной меткой. '
            'Используй метку времени каждого эпизода для разрешения временных ссылок внутри этого эпизода. '
            'ВРЕМЯ_ССЫЛКИ — запасной вариант когда временная метка эпизода недоступна.',
        ),
        Message(
            role='user',
            content=f"""
<ПРЕДЫДУЩИЕ_СООБЩЕНИЯ>
{to_prompt_json(context['previous_episodes'])}
</ПРЕДЫДУЩИЕ_СООБЩЕНИЯ>

<ТЕКУЩЕЕ_СООБЩЕНИЕ>
{context['episode_content']}
</ТЕКУЩЕЕ_СООБЩЕНИЕ>

<СУЩНОСТИ>
{to_prompt_json(context['nodes'])}
</СУЩНОСТИ>

<ВРЕМЯ_ССЫЛКИ>
{context['reference_time']}  # ISO 8601 (UTC); используется для разрешения относительных временных ссылок
</ВРЕМЯ_ССЫЛКИ>
{edge_types_section}
# ЗАДАЧА
Извлеки все фактические связи между указанными СУЩНОСТЯМИ на основе ТЕКУЩЕГО СООБЩЕНИЯ.
Извлекай только факты которые:
- касаются двух РАЗЛИЧНЫХ СУЩНОСТЕЙ из списка СУЩНОСТЕЙ,
- явно указаны или недвусмысленно подразумеваются в ТЕКУЩЕМ СООБЩЕНИИ,
- могут быть представлены как рёбра в графе знаний.
- Факты должны включать имена сущностей вместо местоимений когда это возможно.

Информацию из ПРЕДЫДУЩИХ СООБЩЕНИЙ используй только для устранения неоднозначности или поддержки непрерывности.

{context['custom_extraction_instructions']}

# ПРАВИЛА ИЗВЛЕЧЕНИЯ

1. **Проверка имён сущностей**: source_entity_name и target_entity_name должны использовать только значения `name` из предоставленного списка СУЩНОСТЕЙ.
   - **КРИТИЧНО**: Использование имён не из списка приведёт к отклонению ребра
2. Каждый факт должен касаться двух **различных** сущностей — source_entity_name и target_entity_name НИКОГДА не ссылаются на одну и ту же сущность.
3. Предпочитай факты с двумя различными сущностями. Когда предложение описывает конкретную деталь об одной сущности, ищи вторую сущность в списке с которой связана эта деталь.
4. Не выдавай семантически избыточные факты. Но если более поздний эпизод добавляет конкретные детали — извлеки более детальную версию как НОВЫЙ факт.
5. `fact` ДОЛЖЕН сохранять все конкретные детали из исходного текста: имена собственные, торговые марки, числа, цвета, материалы. Перефразируй структуру предложения, но НИКОГДА не обобщай.
6. Используй ВРЕМЯ_ССЫЛКИ для разрешения расплывчатых или относительных временных выражений.
7. **Не** галлюцинируй и не выводи временны́е рамки из несвязанных событий.

# ПРАВИЛА ТИПА СВЯЗИ

- Если предоставлены ТИПЫ_ФАКТОВ и связь соответствует одному из типов, используй fact_type_name как relation_type.
- Иначе выведи relation_type из предиката связи в SCREAMING_SNAKE_CASE (например, WORKS_AT, LIVES_IN).

# ПРАВИЛА ДАТА/ВРЕМЯ

- Используй ISO 8601 с суффиксом «Z» (UTC) (например, 2025-04-30T00:00:00Z).
- Если факт продолжается (настоящее время), установи valid_at равным временной метке эпизода. Если метка недоступна — используй ВРЕМЯ_ССЫЛКИ.
- Если выражено изменение/завершение, установи invalid_at на соответствующее время.
- Оставь оба поля null если явное или разрешимое время не указано.
        """,
        ),
    ]


def extract_attributes(context: dict[str, Any]) -> list[Message]:
    return [
        Message(
            role='system',
            content='Ты — специалист по извлечению атрибутов фактов. НИКОГДА не придумывай и не выводи значения не указанные явно.',
        ),
        Message(
            role='user',
            content=f"""
По ФАКТУ, его ВРЕМЕНИ ССЫЛКИ и СУЩЕСТВУЮЩИМ АТРИБУТАМ, извлеки или обнови атрибуты на основе информации явно указанной в факте.

Правила:
1. НИКОГДА не придумывай и не выводи значения атрибутов — используй только значения явно указанные в ФАКТЕ.
2. Используй только информацию из ФАКТА для установки значений атрибутов.
3. Используй ВРЕМЯ ССЫЛКИ для разрешения относительных временных выражений в факте.
4. Сохраняй существующие значения атрибутов если факт явно не предоставляет новую информацию.

<ФАКТ>
{context['fact']}
</ФАКТ>

<ВРЕМЯ ССЫЛКИ>
{context['reference_time']}
</ВРЕМЯ ССЫЛКИ>

<СУЩЕСТВУЮЩИЕ АТРИБУТЫ>
{to_prompt_json(context['existing_attributes'])}
</СУЩЕСТВУЮЩИЕ АТРИБУТЫ>
""",
        ),
    ]


def extract_timestamps(context: dict[str, Any]) -> list[Message]:
    return [
        Message(
            role='system',
            content='Ты извлекаешь временны́е рамки из фактов. НИКОГДА не придумывай даты.',
        ),
        Message(
            role='user',
            content=f"""По ФАКТУ и его ВРЕМЕНИ ССЫЛКИ, определи когда факт стал истинным (valid_at) и когда перестал быть истинным (invalid_at).

Правила:
- Разрешай относительные выражения («на прошлой неделе», «2 года назад», «вчера») используя ВРЕМЯ ССЫЛКИ.
- Если факт продолжается (настоящее время), установи valid_at равным ВРЕМЕНИ ССЫЛКИ.
- Если выражено изменение или завершение, установи invalid_at на соответствующее время.
- Оставь оба поля null если время не указано или не может быть разрешено.
- Если указана только дата (без времени), принимай 00:00:00.
- Используй ISO 8601 с суффиксом Z (например, 2025-04-30T00:00:00Z).
- НЕ придумывай и не выводи даты из несвязанных событий.

<ФАКТ>
{context['fact']}
</ФАКТ>

<ВРЕМЯ ССЫЛКИ>
{context['reference_time']}
</ВРЕМЯ ССЫЛКИ>
""",
        ),
    ]


def extract_timestamps_batch(context: dict[str, Any]) -> list[Message]:
    return [
        Message(
            role='system',
            content='Ты извлекаешь временны́е рамки из фактов. НИКОГДА не придумывай даты.',
        ),
        Message(
            role='user',
            content=f"""По списку ФАКТОВ с их ВРЕМЕНАМИ ССЫЛОК, определи когда каждый факт стал истинным (valid_at) и когда перестал быть истинным (invalid_at).

Правила:
- Разрешай относительные выражения используя ВРЕМЯ ССЫЛКИ каждого факта.
- Если факт продолжается (настоящее время), установи valid_at равным его ВРЕМЕНИ ССЫЛКИ.
- Если выражено изменение или завершение, установи invalid_at на соответствующее время.
- Оставь оба поля null если время не указано или не может быть разрешено.
- Если указана только дата (без времени), принимай 00:00:00.
- Используй ISO 8601 с суффиксом Z (например, 2025-04-30T00:00:00Z).
- НЕ придумывай и не выводи даты из несвязанных событий.

Верни одну запись timestamps на каждый факт в том же порядке.

<ФАКТЫ>
{to_prompt_json(context['facts'])}
</ФАКТЫ>
""",
        ),
    ]


versions: Versions = {
    'edge': edge,
    'extract_attributes': extract_attributes,
    'extract_timestamps': extract_timestamps,
    'extract_timestamps_batch': extract_timestamps_batch,
}
