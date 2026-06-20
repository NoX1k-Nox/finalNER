# finalNER

NER-сервис над [Graphiti](./graphiti) для извлечения концептов, связей и характеристик из новостных документов российских источников. Концептуально соответствует продакшен-сценарию: Odoo (бекенд + БД) → этот сервис → Neo4j + Postgres.

В этом репозитории Odoo, Postgres и Airflow **замоканы** JSON-файлами — фокус на ядре пайплайна.

## Стек

- **Graphiti** — установлен как локальная зависимость из `./graphiti`
- **LiteLLM** (OpenAI-совместимый) → **GigaChat** (`gigachat/GigaChat-Max`, `gigachat/GigaChat`)
- **Эмбеддер**: `sentence-transformers/distiluse-base-multilingual-cased-v1` (512-dim, мультиязычный)
- **Neo4j** — граф знаний
- **FastAPI** — HTTP API c webhook-эндпоинтами для UI
- **Postgres-mock** — JSON-файлы под `./outputs/postgres_mock/`

## Архитектура

```
UI (React)  ──HTTP──▶  /api/process ──▶  background task
                                           │
                                           ▼
                                  NerProcessor (services/ner_processor.py)
                                  ├─ загружает feed/documents/онтологию (mocks)
                                  ├─ резолвит наследование concept_types (based_id)
                                  ├─ строит динамические Pydantic-модели
                                  ├─ обрезает текст по detection_rules.number_paragraphs
                                  ├─ Graphiti.add_episode (group_id=feed_id, reference_time=publication_date)
                                  │   ├─ LLM:     LiteLLMGigaChatClient  ──▶  http://localhost:4010
                                  │   ├─ Embedder: HuggingFaceEmbedder
                                  │   └─ Cross-encoder: NoOpRerankerClient
                                  ├─ записывает узлы/связи в Neo4j (через Graphiti)
                                  └─ дублирует в Postgres-mock JSON
                                           │
                                           ▼
                                  job_store обновляет статус ◀── /api/jobs/{job_id}
```

## Установка

Требуется Python 3.11–3.12 и [`uv`](https://docs.astral.sh/uv/).

```bash
# из корня репозитория
uv sync --extra dev

cp .env.example .env
# при необходимости — отредактировать .env
```

При первом запуске будет скачана модель эмбеддера (~480 МБ).

## Подготовка инфраструктуры

- **LiteLLM** на `http://localhost:4010/` с моделями `gigachat/GigaChat-Max` и `gigachat/GigaChat`
- **Neo4j** на `bolt://localhost:7687` (UI: `http://localhost:7474`, login `neo4j` / `Dm1003889!`)

## Запуск API

```bash
uv run uvicorn app.api.main:app --reload --port 8000
```

При старте FastAPI прогревается lazy-singleton эмбеддера (HF SentenceTransformer). После этого:

```bash
# список лент
curl http://localhost:8000/api/feeds

# документы ленты
curl http://localhost:8000/api/feeds/101/documents

# запуск обработки (новые документы ленты + дефолтные настройки ленты)
curl -X POST http://localhost:8000/api/process \
  -H 'Content-Type: application/json' \
  -d '{"feed_id": 101, "only_new": true}'

# обработка выбранных документов с переопределением онтологии
curl -X POST http://localhost:8000/api/process \
  -H 'Content-Type: application/json' \
  -d '{
        "feed_id": 101,
        "document_ids": [1001, 1003],
        "selected_concept_type_ids": [10, 11, 12, 20, 21, 30],
        "selected_link_type_ids": [200, 201, 203],
        "selected_property_ids": [300, 301, 304, 310, 311, 320]
      }'

# статус задачи (имитация webhook'а статуса)
curl http://localhost:8000/api/jobs/<job_id>
```

## Запуск из консоли (имитация Celery)

```bash
uv run python -m scripts.run_processor --feed-id 101 --only-new
uv run python -m scripts.run_processor --feed-id 101 --document-ids 1001 1002
uv run python -m scripts.run_processor --feed-id 101 \
    --concept-type-ids 10 11 20 21 \
    --link-type-ids 200 201 203 \
    --property-ids 300 301 310 311
```

## Структура проекта

```
finalNER/
├── graphiti/                 # локальная зависимость (Graphiti core)
├── app/
│   ├── api/                  # FastAPI: routes, schemas, lifespan
│   ├── clients/              # LiteLLM/GigaChat LLMClient, HF embedder, no-op reranker
│   ├── config.py             # pydantic-settings из .env
│   ├── domain/               # Pydantic-модели "наших таблиц"
│   ├── mocks/                # JSON, имитирующие Postgres
│   ├── repositories/         # доступ к mocks
│   ├── services/             # dynamic_models, ner_processor, result_writer, job_store
│   └── utils/                # text + naming helpers
├── scripts/run_processor.py  # CLI-имитатор celery
├── outputs/postgres_mock/    # сюда пишутся concepts.json/links.json/properties.json
├── .env.example
├── pyproject.toml
└── README.md
```

## Mock-онтология

В `app/mocks/concept_types.json` иерархия:

- **Персона** (Person, id=10)
  - **Политик** (Politician, id=11) — наследует свойства Персоны + `party`
  - **Топ-менеджер** (Executive, id=12) — наследует свойства Персоны + `position`
- **Организация** (Organization, id=20)
  - **Банк** (Bank, id=21) — наследует свойства Организации + `assets_amount`
- **Локация** (Location, id=30)
- **Договор** (Contract, id=40, `is_event=true`)

Связи: `WorksAt`, `Leads`, `SignedContractWith`, `LocatedIn`, `Represents`.

При сборке динамических Pydantic-моделей наследование `based_id` разворачивается, и `Politician`/`Executive`/`Bank` получают свойства предков плюс свои собственные.

## Куда пишутся результаты

Каждый job сохраняет три JSON под

```
outputs/postgres_mock/feed_<feed_id>/<job_id>/doc_<document_id>/
  ├─ concepts.json     # → таблица concepts
  ├─ properties.json   # → таблица concept_properties
  └─ links.json        # → таблица concept_links
```

Структура соответствует таблицам, которые позже создадим в реальном Postgres — миграция сведётся к `INSERT … SELECT … FROM jsonb_*`.

## Дальнейшие шаги (не входит в MVP)

- Обернуть `services/ner_processor.run_extraction` в Airflow DAG (PythonOperator); веб-хук на `/api/process` и status-callback с Airflow в Odoo
- Заменить `mocks` на реальные SQLAlchemy/asyncpg-репозитории к Odoo Postgres
- Подключить Celery worker, дёргающий тот же `run_extraction`
- Добавить bulk-API (`add_episode_bulk`) и более тонкий контроль `previous_episode_uuids`
