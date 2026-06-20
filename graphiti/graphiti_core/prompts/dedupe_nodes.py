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


class NodeDuplicate(BaseModel):
    id: int = Field(..., description='integer id of the entity')
    name: str = Field(
        ...,
        description='Name of the entity. Should be the most complete and descriptive name of the entity. Do not include any JSON formatting in the Entity name such as {}.',
    )
    duplicate_candidate_id: int = Field(
        ...,
        description='candidate_id of the matching EXISTING ENTITY, or -1 if no duplicate exists.',
    )


class NodeResolutions(BaseModel):
    entity_resolutions: list[NodeDuplicate] = Field(..., description='List of resolved nodes')


class Prompt(Protocol):
    node: PromptVersion
    node_list: PromptVersion
    nodes: PromptVersion


class Versions(TypedDict):
    node: PromptFunction
    node_list: PromptFunction
    nodes: PromptFunction


def node(context: dict[str, Any]) -> list[Message]:
    return [
        Message(
            role='system',
            content='Ты — ассистент по дедупликации сущностей. '
            'НИКОГДА не придумывай имена сущностей и не помечай различные сущности как дубликаты.',
        ),
        Message(
            role='user',
            content=f"""
<ПРЕДЫДУЩИЕ СООБЩЕНИЯ>
{to_prompt_json(context['previous_episodes'])}
</ПРЕДЫДУЩИЕ СООБЩЕНИЯ>

<ТЕКУЩЕЕ СООБЩЕНИЕ>
{context['episode_content']}
</ТЕКУЩЕЕ СООБЩЕНИЕ>

<НОВАЯ СУЩНОСТЬ>
{to_prompt_json(context['extracted_node'])}
</НОВАЯ СУЩНОСТЬ>

<ОПИСАНИЕ ТИПА СУЩНОСТИ>
{to_prompt_json(context['entity_type_description'])}
</ОПИСАНИЕ ТИПА СУЩНОСТИ>

<СУЩЕСТВУЮЩИЕ СУЩНОСТИ>
{to_prompt_json(context['existing_nodes'])}
</СУЩЕСТВУЮЩИЕ СУЩНОСТИ>

Сущности считаются дубликатами только если они относятся к *одному и тому же реальному объекту или понятию*.
Семантическая эквивалентность: если описательный ярлык в СУЩЕСТВУЮЩИХ СУЩНОСТЯХ явно относится к именованной сущности в контексте, считай их дубликатами.
Транслитерация: имя на латинице и его кириллическое написание — один и тот же человек (например «Herman Gref» = «Герман Греф», «Alexei Miller» = «Алексей Миллер»).

НИКОГДА не помечай сущности как дубликаты если:
- Они принадлежат к разным доменам (Человек vs Место, Организация vs Место, Событие vs Договор и т.д.).
- Одна является частью, членом или подразделением другой (Стамбул — город В Турции, а не сама Турция).
- У них похожие названия, но они относятся к разным реальным экземплярам или понятиям.

Разные типы НЕ являются препятствием если оба типа описывают людей:
- Person и Executive, Person и Official, Person и Politician, Executive и Manager — один человек, разные роли → дубликат.

Задача:
1. Сравни НОВУЮ СУЩНОСТЬ с каждой СУЩЕСТВУЮЩЕЙ СУЩНОСТЬЮ (идентифицированной по candidate_id).
2. Если она относится к тому же реальному объекту или понятию, верни candidate_id этого совпадения.
3. Верни duplicate_candidate_id = -1 когда совпадения нет или ты не уверен.

<ПРИМЕР>
НОВАЯ СУЩНОСТЬ: «Herman Gref» (Person)
СУЩЕСТВУЮЩИЕ СУЩНОСТИ: [{{"candidate_id": 0, "name": "Герман Греф", "entity_types": ["Executive"], "summary": "Глава Сбербанка"}}]
Результат: duplicate_candidate_id = 0 (транслитерация; Person и Executive — один человек)

НОВАЯ СУЩНОСТЬ: «NYC»
СУЩЕСТВУЮЩИЕ СУЩНОСТИ: [{{"candidate_id": 0, "name": "Нью-Йорк", "entity_types": ["Location"]}}, {{"candidate_id": 1, "name": "Knicks", "entity_types": ["Organization"]}}]
Результат: duplicate_candidate_id = 0 (то же место, сокращённое название)

НОВАЯ СУЩНОСТЬ: «Java» (язык программирования)
СУЩЕСТВУЮЩИЕ СУЩНОСТИ: [{{"candidate_id": 0, "name": "Java", "entity_types": ["Location"], "summary": "Остров в Индонезии"}}]
Результат: duplicate_candidate_id = -1 (одинаковое название, но разные реальные вещи)

НОВАЯ СУЩНОСТЬ: «Стамбул» (Место)
СУЩЕСТВУЮЩИЕ СУЩНОСТИ: [{{"candidate_id": 0, "name": "Турция", "entity_types": ["Location"], "summary": "Страна в Евразии"}}]
Результат: duplicate_candidate_id = -1 (Стамбул — город В Турции, а не сама Турция)
</ПРИМЕР>
""",
        ),
    ]


def nodes(context: dict[str, Any]) -> list[Message]:
    source_language = context.get('source_language')
    language_note = (
        f'\nПримечание: ТЕКУЩЕЕ СООБЩЕНИЕ на языке «{source_language}». '
        'Имена сущностей могут быть транслитерацией или переводом имён с других языков — '
        'считай их потенциальными дубликатами если они относятся к одной реальной сущности.'
        if source_language
        else ''
    )
    return [
        Message(
            role='system',
            content='Ты — ассистент по дедупликации сущностей. '
            'НИКОГДА не придумывай имена сущностей и не помечай различные сущности как дубликаты.',
        ),
        Message(
            role='user',
            content=f"""
<ПРЕДЫДУЩИЕ СООБЩЕНИЯ>
{to_prompt_json(context['previous_episodes'])}
</ПРЕДЫДУЩИЕ СООБЩЕНИЯ>

<ТЕКУЩЕЕ СООБЩЕНИЕ>
{context['episode_content']}
</ТЕКУЩЕЕ СООБЩЕНИЕ>

<СУЩНОСТИ>
{to_prompt_json(context['extracted_nodes'])}
</СУЩНОСТИ>

<СУЩЕСТВУЮЩИЕ СУЩНОСТИ>
{to_prompt_json(context['existing_nodes'])}
</СУЩЕСТВУЮЩИЕ СУЩНОСТИ>
{language_note}
Каждая из приведённых СУЩНОСТЕЙ была извлечена из ТЕКУЩЕГО СООБЩЕНИЯ.
Для каждой сущности определи является ли она дубликатом какой-либо СУЩЕСТВУЮЩЕЙ СУЩНОСТИ.
Сущности считаются дубликатами только если они относятся к *одному и тому же реальному объекту или понятию*.
Транслитерация: имя на латинице и его кириллическое написание — один и тот же человек (например «Herman Gref» = «Герман Греф», «Alexei Miller» = «Алексей Миллер»).

НИКОГДА не помечай сущности как дубликаты если:
- Они принадлежат к разным доменам (Человек vs Место, Организация vs Место, Событие vs Договор и т.д.).
- Одна является частью, членом или подразделением другой.
- У них похожие названия, но они относятся к разным реальным экземплярам или понятиям.

Разные типы НЕ препятствуют совпадению если оба типа описывают людей:
- Person и Executive, Person и Official, Person и Politician, Executive и Manager — один человек → дубликат.

Задача:
СУЩНОСТИ содержит {len(context['extracted_nodes'])} сущностей с ID от 0 до {len(context['extracted_nodes']) - 1}.
Твой ответ ДОЛЖЕН содержать РОВНО {len(context['extracted_nodes'])} разрешений с ID от 0 до {len(context['extracted_nodes']) - 1}. Не пропускай и не добавляй ID.

Для каждой сущности укажи:
- `id`: целочисленный id из СУЩНОСТЕЙ
- `name`: лучшее полное имя сущности (сохрани исходное имя если только у дубликата нет более полного)
- `duplicate_candidate_id`: candidate_id СУЩЕСТВУЮЩЕЙ СУЩНОСТИ являющейся лучшим дубликатом, или -1 если дубликата нет

<ПРИМЕР>
СУЩНОСТЬ: «Herman Gref» (Person)
СУЩЕСТВУЮЩИЕ СУЩНОСТИ: [{{"candidate_id": 0, "name": "Герман Греф", "entity_types": ["Executive"], "summary": "Председатель Сбербанка"}}]
Результат: duplicate_candidate_id = 0 (транслитерация; Person и Executive совместимы)

СУЩНОСТЬ: «NYC»
СУЩЕСТВУЮЩИЕ СУЩНОСТИ: [{{"candidate_id": 0, "name": "Нью-Йорк", "entity_types": ["Location"]}}, {{"candidate_id": 1, "name": "Knicks", "entity_types": ["Organization"]}}]
Результат: duplicate_candidate_id = 0

СУЩНОСТЬ: «Java» (язык программирования)
СУЩЕСТВУЮЩИЕ СУЩНОСТИ: [{{"candidate_id": 0, "name": "Java", "entity_types": ["Location"], "summary": "Остров в Индонезии"}}]
Результат: duplicate_candidate_id = -1
</ПРИМЕР>
""",
        ),
    ]


def node_list(context: dict[str, Any]) -> list[Message]:
    return [
        Message(
            role='system',
            content='Ты — ассистент по дедупликации, группирующий дублирующиеся узлы по UUID.',
        ),
        Message(
            role='user',
            content=f"""
Дедуплицируй список узлов:

<УЗЛЫ>
{to_prompt_json(context['nodes'])}
</УЗЛЫ>

Задача:
1. Сгруппируй узлы так, чтобы все дубликаты были в одном списке UUID.
2. Все дублирующиеся UUID должны быть сгруппированы вместе.
3. Также верни новое резюме, синтезирующее резюме группы.

Правила:
1. Каждый UUID из списка узлов должен появиться в ответе РОВНО один раз.
2. Если узел не имеет дубликатов, он должен присутствовать в ответе в списке из одного UUID.

<ПРИМЕР>
Входные узлы:
[
  {{"uuid": "a1", "name": "NYC", "summary": "Нью-Йорк"}},
  {{"uuid": "b2", "name": "Нью-Йорк", "summary": "Город Нью-Йорк"}},
  {{"uuid": "c3", "name": "Лос-Анджелес", "summary": "Город в Калифорнии"}}
]

Результат:
[
  {{"uuids": ["a1", "b2"], "summary": "Нью-Йорк, также известный как NYC"}},
  {{"uuids": ["c3"], "summary": "Город в Калифорнии"}}
]
</ПРИМЕР>
""",
        ),
    ]


versions: Versions = {'node': node, 'node_list': node_list, 'nodes': nodes}
