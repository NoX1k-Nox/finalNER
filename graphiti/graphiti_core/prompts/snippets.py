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

from graphiti_core.utils.text_utils import MAX_SUMMARY_CHARS

summary_instructions = f"""Правила:
        1. Только фактический контент. Никогда не объясняй что делаешь и не упоминай ограничения.
        2. Используй только предоставленные сообщения, сущность и её контекст.
        3. Резюме должно быть информационно насыщенным и специфичным для сущности. ИЗЛАГАЙ ФАКТЫ ПРЯМО, МЕНЕЕ {MAX_SUMMARY_CHARS} СИМВОЛОВ.
        4. Сохраняй все значимые имена, роли, места, даты, числа и временны́е квалификаторы.
        5. Предпочитай краткие фактические предложения расплывчатым формулировкам.
        6. Когда суть факта — содержание сказанного, излагай содержание прямо, а не пересказывай что кто-то это сказал.
        7. Используй глаголы коммуникации только когда сам акт высказывания является важным фактом.
        8. Никогда не используй слова «упомянул», «описал», «заявил», «сообщил», «отметил», «обсудил», «сослался», если сам акт коммуникации не является фактом.
        9. Включай временны́е привязки когда они есть в сообщениях и помогают обосновать факт.
        10. Начинай с имени сущности или прямого факта, не с «А», «Это» или «Данный».

        Пример резюме:
        ПЛОХО: «Контекст показывает что Джон заказал пиццу. Из-за ограничений другие детали опущены.»
        ХОРОШО: «Джон заказал пиццу пепперони в Mario's в 19:30 и доставил в офис.»
        """
