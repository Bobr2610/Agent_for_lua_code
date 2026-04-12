# LocalScript Agent (Python)

Локальная агентская система для генерации Lua-кода по C4-архитектуре из задания.

## Что реализовано

- FastAPI endpoint `POST /generate`
- FastAPI endpoint `POST /generate/stream` (SSE, пошаговые события)
- Агентный цикл: normalize -> clarify -> retrieve -> generate -> validate -> refine
- Role-based subagents: explorer -> generator -> validator
- Permission слой `allow/deny/ask` для внутренних действий агента
- Context compaction для длинных сессий
- Локальный вызов Ollama (`/api/generate`)
- Валидация через `luac -p` и `luacheck` (если установлены)
- Локальные Lua-шаблоны в `kb/templates`
- Гибридный retriever: lexical + spaCy + BGE-light embeddings + graph boost (NetworkX)
- Qdrant-поддержка для cosine-векторного поиска по file-first индексу кодовой базы

## Структура

- `api/` — HTTP слой и схемы
- `agent/` — оркестратор и компонентная логика
- `validator/` — проверка Lua-кода
- `kb/` — локальная база шаблонов

## Быстрый запуск (локально)

1. Создайте `.env` из `.env.example`.
2. Установите зависимости:

```bash
pip install -r requirements.txt
```

3. (Рекомендуется) Загрузите модель spaCy для русского языка:

```bash
python -m spacy download ru_core_news_md
```

4. Запустите API:

```bash
uvicorn api.main:app --reload --host 0.0.0.0 --port 8080
```

## Настройки Retriever (CPU-first)

Retriever не захардкожен: все ключевые параметры вынесены в `.env`.

- `RETRIEVER_CPU_ONLY=true` — форсирует запуск моделей на CPU
- `RETRIEVER_USE_SPACY=true` — включает лемматизацию spaCy
- `RETRIEVER_USE_EMBEDDINGS=true` — включает BGE-light эмбеддер
- `RETRIEVER_USE_RERANKER=true` — включает BGE reranker
- `RETRIEVER_SPACY_MODEL=<название spaCy модели>`
- `RETRIEVER_SPACY_FALLBACK_MODELS=model1,model2`
- `RETRIEVER_EMBEDDING_MODEL=<HF model id>`
- `RETRIEVER_RERANKER_MODEL=<HF model id>`
- `RETRIEVER_ENABLE_CODE_GRAPH=true` — включает граф кодовой базы (NetworkX)
- `RETRIEVER_GRAPH_WEIGHT=0.15` — вклад графового сигнала в итоговый скор
- `RETRIEVER_GRAPH_MAX_HOPS=2` — глубина графового распространения релевантности
- `RETRIEVER_SYNONYMS_PATH=kb/retriever/synonyms.json`
- `RETRIEVER_IGNORE_DIRS_PATH=kb/retriever/ignore_dirs.txt`

Если модели spaCy/BGE не установлены или не загрузились, retriever автоматически переключается на lexical fallback и продолжает работу без падения сервиса.

## Однострочный запуск через Docker

```bash
docker compose up --build
```

Это поднимет `api`, `ollama` и `qdrant` (порт `6333`).

## File-first индексация кодовой базы

Retriever индексирует проект по файлам и чанкам строк:

- корень индекса: `RETRIEVER_INDEX_ROOT`
- расширения файлов: `RETRIEVER_INDEX_EXTENSIONS`
- размер чанка: `RETRIEVER_INDEX_CHUNK_LINES`
- перекрытие чанков: `RETRIEVER_INDEX_CHUNK_OVERLAP_LINES`

Индексация и upsert в Qdrant выполняются лениво при первом retrieval-запросе. Отдельный шаг `python -m kb.ingest` формирует embeddings + артефакт графа кодовой базы.

## Qdrant режим retriever

- `RETRIEVER_ENABLE_QDRANT=true` — включить векторный бэкенд Qdrant
- `RETRIEVER_QDRANT_URL=<url>`
- `RETRIEVER_QDRANT_COLLECTION=<collection>`

Если Qdrant недоступен, retriever автоматически работает в локальном режиме (lexical + локальные embeddings).

## Быстрая оценка Retrieval (MRR/NDCG)

Запуск:

```bash
python tools/retrieval_eval.py
```

Скрипт считает `MRR@k` и `NDCG@k` на базовых эталонных запросах.

## Ollama модель и параметры для демо

```bash
ollama pull qwen2.5-coder:7b-instruct-q4_K_M
ollama run qwen2.5-coder:7b-instruct-q4_K_M --num_ctx 4096 --num_predict 256
```

В коде генератора также зафиксированы ограничения `batch=1` и `parallel=1`.

## Пример запроса

```bash
curl -X POST http://localhost:8080/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Напиши функцию factorial(n) на Lua"}'
```

### Пример permission flow

Если политика возвращает `ask`, API отдаст `status=need_permission` и список `permission_requests`.
Повторный вызов выполняется с подтверждением:

```bash
curl -X POST http://localhost:8080/generate \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Напиши функцию factorial(n) на Lua",
    "permission_replies": {"task.generate": "allow", "session.compact": "allow"}
  }'
```

### Пример SSE stream

```bash
curl -N -X POST http://localhost:8080/generate/stream \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Сделай Lua функцию sum(a,b)","permission_replies":{"task.generate":"allow"}}'
```

События включают: `session.status`, `phase.started`, `phase.completed`, `task.started`, `task.completed`, `message.part.delta`, `validation.updated`, `permission.asked`, `response.final`.

## Настройки compaction

- `CONTEXT_COMPACT_MAX_CHARS` — порог длины истории для сжатия (по умолчанию `7000`)
- `CONTEXT_COMPACT_KEEP_RECENT` — сколько последних сообщений оставлять без сжатия (по умолчанию `4`)

## Persistent Memory (MemLayer, NO Hardcode)

Интеграция памяти вынесена в отдельный слой `agent/components/memory_layer.py`.
Провайдер, модель и хранилище задаются только через `.env`, без хардкода в коде.

- `MEMORY_ENABLED` — включить/выключить memory слой (`true/false`)
- `MEMORY_PROVIDER` — провайдер MemLayer: `openai`, `claude`, `gemini`, `ollama`, `lmstudio`
- `MEMORY_MODEL` — модель провайдера (например `gpt-4.1-mini`)
- `MEMORY_STORAGE_PATH` — путь для персистентного хранилища памяти
- `MEMORY_USER_ID_PREFIX` — префикс user id для изоляции сессий
- `MEMORY_OPERATION_MODE` — режим MemLayer: `local`, `online`, `lightweight`
- `MEMORY_PROVIDER_HOST` — host для локальных провайдеров (`ollama`/`lmstudio`)

Как это работает:

1. Перед генерацией оркестратор запрашивает релевантный memory-контекст по `session_id`.
2. Memory-контекст добавляется в prompt генерации.
3. После ответа агент сохраняет результат шага в persistent memory.

## Тесты

Добавлены unit-тесты под ограничения LowCode и публичные примеры (last email, try_count, initVariables, запрет JsonPath).

Запуск:

```bash
python -m unittest discover -s tests -p "test_*.py"
```
