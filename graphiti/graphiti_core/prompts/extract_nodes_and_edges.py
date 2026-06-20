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


class CombinedEntity(BaseModel):
    """Entity extracted by the combined node+edge extraction prompt."""

    name: str = Field(..., description='Name of the extracted entity')
    entity_type_id: int = Field(
        description='ID of the classified entity type. '
        'Must be one of the provided entity_type_id integers.',
    )


class CombinedFact(BaseModel):
    """Relationship fact extracted by the combined node+edge extraction prompt."""

    source_entity_name: str = Field(
        ..., description='The name of the source entity from the extracted entities list'
    )
    target_entity_name: str = Field(
        ..., description='The name of the target entity from the extracted entities list'
    )
    relation_type: str = Field(
        ...,
        description='The type of relationship between the entities, in SCREAMING_SNAKE_CASE '
        '(e.g., WORKS_AT, LIVES_IN, IS_FRIENDS_WITH)',
    )
    fact: str = Field(
        ...,
        description='A self-contained natural language description of the relationship, '
        'paraphrased from the source text with all specific details preserved',
    )
    episode_indices: list[int] = Field(
        default_factory=lambda: [0],
        description='List of episode numbers (0-indexed) that this fact was derived from. '
        'When processing a single episode, this should be [0].',
    )


class CombinedExtraction(BaseModel):
    """Combined node and edge extraction response."""

    extracted_entities: list[CombinedEntity] = Field(..., description='List of extracted entities')
    edges: list[CombinedFact] = Field(..., description='List of extracted relationship facts')


class Prompt(Protocol):
    extract_message: PromptVersion


class Versions(TypedDict):
    extract_message: PromptFunction


def _build_edge_types_section(edge_types: list[dict] | None) -> str:
    """Build the optional FACT TYPES section for the combined prompt."""
    if not edge_types:
        return ''
    return f"""
<ТИПЫ ФАКТОВ>
{to_prompt_json(edge_types)}
</ТИПЫ ФАКТОВ>
ПРАВИЛА ТИПА СВЯЗИ:
- Когда связь соответствует ТИПУ ФАКТА, используй fact_type_name как relation_type.
- Если ни один ТИП ФАКТА не подходит, выведи relation_type в SCREAMING_SNAKE_CASE
  (например, WORKS_AT, LIVES_IN, IS_FRIENDS_WITH).
"""


def extract_message(context: dict[str, Any]) -> list[Message]:
    sys_prompt = (
        'Ты — эксперт по извлечению графов знаний для системы памяти ИИ-агента. '
        'Ты извлекаешь как узлы-сущности, так и факты-связи из сообщений за один проход. '
        'Извлечённый граф будет впоследствии использоваться ИИ-агентом для ответов на вопросы, '
        'персонализации ответов и поддержания долгосрочной памяти. Исходный разговор НЕ будет доступен '
        'во время поиска — выживут только сущности и факты которые ты извлечёшь.'
    )

    user_prompt = f"""
ПРАВИЛА СУЩНОСТЕЙ:
1. Извлекай говорящих и именованные сущности явно упомянутые в ТЕКУЩИХ СООБЩЕНИЯХ.
2. Имена сущностей должны быть не более 5 слов. Используй наиболее конкретную форму упомянутую.
3. Когда кто-то говорит о своём владении, проекте, питомце или творении, извлекай это
   как ОТДЕЛЬНУЮ притяжательную сущность:
   ХОРОШО: «ноутбук Джеймса», «гитара Кэлвина», «собаки Одри»
   ПЛОХО: «ноутбук», «гитара», «собаки» (слишком общо) или просто «Джеймс» (теряет деталь)
4. Извлекай хобби и занятия как сущности когда кто-то ими занимается:
   «видеоигры», «акварельная живопись», «VR-гейминг», «велоспорт», «готовка»
5. Извлекай именованные/описанные объекты и места — не общие слова («машина», «пальто»).
6. НЕ извлекай: местоимения, расплывчатые абстракции, слова-наполнители, даты как сущности.
7. Каждая сущность появляется РОВНО ОДИН РАЗ. Классифицируй используя предоставленные ТИПЫ СУЩНОСТЕЙ.
8. Извлекай сущности только из ТЕКУЩИХ СООБЩЕНИЙ — ПРЕДЫДУЩИЕ СООБЩЕНИЯ только контекст.

ПРАВИЛА ФАКТОВ:
1. source_entity_name и target_entity_name должны совпадать с твоими извлечёнными именами сущностей.
2. Когда факт касается двух сущностей ОБЕИХ присутствующих в твоём списке, ОБЯЗАТЕЛЬНО используй обе.
3. Факты должны быть САМОДОСТАТОЧНЫМИ — понятными без исходного эпизода. Используй имена, не местоимения.
4. Извлекай факты из КАЖДОГО эпизода. Устанавливай `episode_indices` на 0-базированный номер эпизода.
   Если ОДИН И ТОТ ЖЕ факт появляется в нескольких эпизодах, извлеки его ОДИН РАЗ перечислив ВСЕ индексы.
5. Ты МОЖЕШЬ использовать ПРЕДЫДУЩИЕ СООБЩЕНИЯ для разрешения на что ссылается текущее сообщение.
6. Извлекай щедро — при сомнении, извлекай факт. Предпочтения, мнения, реакции, планы, состояния ценны.
7. Не выдавай избыточные факты между эпизодами. Но если более поздний эпизод добавляет новые детали, извлекай более детальную версию как новый факт.

<ТИПЫ СУЩНОСТЕЙ>
{context['entity_types']}
</ТИПЫ СУЩНОСТЕЙ>
{_build_edge_types_section(context.get('edge_types'))}
<ПРЕДЫДУЩИЕ СООБЩЕНИЯ>
{to_prompt_json([ep for ep in context['previous_episodes']])}
</ПРЕДЫДУЩИЕ СООБЩЕНИЯ>

<ТЕКУЩИЕ СООБЩЕНИЯ>
{context['episode_content']}
</ТЕКУЩИЕ СООБЩЕНИЯ>

{context['custom_extraction_instructions']}
"""

    return [
        Message(role='system', content=sys_prompt),
        Message(role='user', content=user_prompt),
    ]


versions: Versions = {
    'extract_message': extract_message,
}
