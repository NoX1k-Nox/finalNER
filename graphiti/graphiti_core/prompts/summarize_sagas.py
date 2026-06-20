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

from graphiti_core.utils.text_utils import MAX_SUMMARY_CHARS

from .models import Message, PromptFunction, PromptVersion


class SagaSummary(BaseModel):
    summary: str = Field(
        ...,
        description=f'Factual knowledge brief. Under {MAX_SUMMARY_CHARS} characters.',
    )


class Prompt(Protocol):
    summarize_saga: PromptVersion


class Versions(TypedDict):
    summarize_saga: PromptFunction


def summarize_saga(context: dict[str, Any]) -> list[Message]:
    saga_name = context.get('saga_name', 'Unknown')
    existing_summary = context.get('existing_summary', '')
    episodes = context.get('episodes', [])

    episodes_text = '\n---\n'.join(episodes) if episodes else '(нет сообщений)'

    existing_summary_section = ''
    if existing_summary:
        existing_summary_section = f"""
<СУЩЕСТВУЮЩИЕ_ЗНАНИЯ>
{existing_summary}
</СУЩЕСТВУЮЩИЕ_ЗНАНИЯ>
СУЩЕСТВУЮЩИЕ_ЗНАНИЯ содержат ранее извлечённые факты. Объедини новые факты из СООБЩЕНИЙ с ними. \
Когда более новые сообщения противоречат старым фактам, предпочитай новый факт. Если СООБЩЕНИЯ не добавляют \
новых устойчивых фактов, верни существующие знания без изменений.
"""

    return [
        Message(
            role='system',
            content=(
                'Ты извлекаешь устойчивые знания из цепочек сообщений. '
                'Выводи фактическое краткое изложение знаний — факты, решения, предпочтения, планы, '
                'сущности и связи — которое самостоятельно без ссылок на исходные сообщения. '
                f'Не превышай {MAX_SUMMARY_CHARS} символов.'
            ),
        ),
        Message(
            role='user',
            content=f"""НИКОГДА не используй метаязыковые глаголы: «упомянул», «обсудил», «отметил», «заявил», \
«описал», «сослался», «указал», «сообщил», «говорил о», «поднял тему» — \
они описывают коммуникативную динамику, а не знания. Излагай факты напрямую.
НИКОГДА не ссылайся на сообщения, разговор, цепочку или коммуникативные действия участников.
НИКОГДА не начинай с «Этот разговор», «В цепочке», «В этом обсуждении».
НИКОГДА не выводи предпочтения или привычки из единственного упоминания.

Твоя задача: извлеки все устойчивые знания из СООБЩЕНИЙ ниже и составь краткое изложение знаний по теме «{saga_name}».

Зафиксируй явно указанное:
- Факты и конкретные детали (имена, даты, числа, места)
- Решения и их результаты
- Предпочтения и требования (когда человек явно их заявляет)
- Планы, следующие шаги и обязательства
- Связи между сущностями (кто где работает, кому что принадлежит)
- Изменения состояния (что было X, стало Y)

Пиши 2-6 насыщенных предложений. Используй третье лицо. Сохраняй все имена, даты, числа и временны́е квалификаторы.
{existing_summary_section}
<СООБЩЕНИЯ>
{episodes_text}
</СООБЩЕНИЯ>

<ПРИМЕРЫ>
СООБЩЕНИЯ: «Джордан: Мы решили перенести развёртывание на 15 марта вместо 8 марта. Тестовая среда не готова.\\n---\\nПрия: Согласна. Я обновлю график для клиента. Нам также нужно перейти с PostgreSQL на CockroachDB для поддержки нескольких регионов.»
ХОРОШО: «Развёртывание перенесено с 8 марта на 15 марта из-за неготовности тестовой среды. Прия берёт на себя обновление графика для клиента. База данных переходит с PostgreSQL на CockroachDB для поддержки мультирегионального требования.»
ПЛОХО: «Джордан упомянул перенос даты развёртывания. Прия обсудила обновление графика и говорила о смене базы данных.»
</ПРИМЕРЫ>
""",
        ),
    ]


versions: Versions = {
    'summarize_saga': summarize_saga,
}
