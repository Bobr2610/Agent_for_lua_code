# Архитектура проекта (C4) — LocalScript Agent

## 1. Цель решения

Система локально принимает задачу на русском или английском языке и возвращает Lua-код в LowCode-совместимом формате.

Что реально реализовано в проекте:
- FastAPI endpoints: `POST /generate` и `POST /generate/stream` (SSE).
- Агентный цикл в `agent/core/orchestrator.py`: normalize -> clarify -> retrieve -> generate -> validate -> refine.
- Role-based subagents через `SubagentLayer`: explorer -> generator -> validator.
- Валидация кода через `luac -p`, `luacheck` (если установлен), плюс проверка LowCode-политики (запрет JsonPath).
- Локальный вызов Ollama (`/api/generate`) через `httpx`.
- Гибридный retriever с file-first индексированием и опциональным Qdrant.
- Мониторинг пикового VRAM в API через `pynvml` (если библиотека установлена).

Ограничения LowCode, которые поддерживаются кодом:
- Возврат кода как JsonString с `lua{...}lua` внутри JSON-объекта.
- Запрет JsonPath.
- Поддержка прямого доступа к данным (`wf.vars`, `wf.initVariables`) на уровне генерации/шаблонов.

Важно: в runtime нет вызовов внешних AI API; генерация идет через локальный Ollama endpoint.

---

## 2. Модель и runtime-параметры

Модель и параметры задаются через `.env`:
- `OLLAMA_MODEL` (в `.env.example`: `qwen2.5-coder:3b-instruct-q4_K_M`)
- `OLLAMA_NUM_CTX=4096`
- `OLLAMA_NUM_PREDICT=256`
- `OLLAMA_BATCH=1`
- `OLLAMA_PARALLEL=1`
- `OLLAMA_TIMEOUT_SEC=900`

Дополнительно:
- `OLLAMA_NUM_THREADS`
- `OLLAMA_NUM_GPU_LAYERS`

Команда загрузки модели (пример из README):

```bash
ollama pull qwen2.5-coder:3b-instruct-q4_K_M
```

---

## 3. C4 Level 1 — System Context

```mermaid
flowchart TB
    U[Пользователь]
    S[LocalScript Agent API]
    O[Ollama Local LLM]
    Q[Qdrant Local Vector DB]
    F[Локальные файлы проекта и шаблоны]

    U -->|HTTP POST /generate| S
    U -->|HTTP POST /generate/stream| S
    S -->|/api/generate| O
    S -->|vector search optional| Q
    S -->|file-first retrieval| F
    S -->|JSON ответ с LowCode Lua payload| U
```

Ключевая граница системы:
- Основная бизнес-логика (`agent/`, `validator/`, `kb/`) выполняется внутри API-приложения.
- Ollama и Qdrant подключаются как локальные сервисы (контейнеры или локальные процессы).

---

## 4. C4 Level 2 — Containers

### Реальные сервисы в `docker-compose.yml`

1. `api` (обязательный)
- FastAPI (`api/main.py`, `api/routes_generate.py`)
- Внутри этого же контейнера работает агентный runtime (`agent/core/*`) и валидатор (`validator/*`)

2. `ollama` (опциональный профиль `ollama`/`full`)
- локальная LLM на `11434`

3. `qdrant` (опциональный профиль `qdrant`/`full`)
- векторная БД на `6333`

```mermaid
flowchart LR
    U[User Browser or CLI] --> API[API service FastAPI 8080]
    API --> OLL[Ollama service 11434 optional]
    API --> QDR[Qdrant service 6333 optional]
    API --> FS[Local templates and indexed files]
```

### Профили запуска

| Профиль/режим | Что запускается | Команда |
|---|---|---|
| `full` | API + Ollama + Qdrant | `docker compose --profile full up -d` |
| `api` | API (и зависимости по умолчанию из compose) | `docker compose up -d` |
| `ollama` | Только Ollama | `docker compose --profile ollama up -d` |
| `qdrant` | Только Qdrant | `docker compose --profile qdrant up -d` |
| `no-ai` (скрипт-алиас) | Только API | `run.bat no-ai` / `./run.sh no-ai` |

Однострочный запуск (базовый):

```bash
docker compose up --build
```

---

## 5. C4 Level 3 — Components (внутри API runtime)

Основные компоненты в `agent/core/`:

1. `RequestNormalizer`
- нормализация запроса
- детект языка

2. `IntentAndAmbiguityAnalyzer`
- определяет, нужны ли уточнения

3. `ClarificationManager`
- хранит/применяет ответы на уточняющие вопросы

4. `Retriever`
- file-first индексация проекта
- lexical scoring
- опционально: spaCy, embeddings, reranker
- опционально: граф связности кода (NetworkX)
- опционально: Qdrant backend

5. `PromptBuilder`
- сборка prompt с примерами и ограничениями

6. `CodeGenerator`
- вызов локального Ollama `/api/generate`
- retry/backoff по настраиваемым кодам и timeout

7. `ValidationOrchestrator`
- `ValidatorService` (`luac` + `luacheck`)
- `LowCodePolicy` (включая запрет JsonPath)

8. `LowCodeContract`
- извлечение Lua-кода из ответа модели
- сборка JSON-строки формата `lua{...}lua`

9. `RefinementEngine`
- iterative refine до `MAX_REFINE_STEPS`

10. `ResponseFormatter`
- формирует API-ответ с блоками `generation`, `runtime`, `validation`

11. `PermissionManager`
- policy `allow/deny/ask` для внутренних действий (`task.explore`, `task.generate`, `task.validate`, `session.compact`)

12. `SubagentLayer`
- role-separated вызовы explorer/generator/validator

13. `ContextCompactor`
- сжатие истории сессии при длинном контексте

```mermaid
flowchart TB
    IN[Input prompt] --> N[RequestNormalizer]
    N --> IA[IntentAndAmbiguityAnalyzer]
    IA -->|need details| C[ClarificationManager]
    IA -->|enough context| R[Retriever]
    C --> R
    R --> P[PromptBuilder]
    P --> G[CodeGenerator]
    G --> LC[LowCodeContract]
    LC --> V[ValidationOrchestrator]
    V -->|ok| OUT[ResponseFormatter]
    V -->|errors and retries remain| F[RefinementEngine]
    F --> V
```

Примечание: `agent/core/memory_layer.py` присутствует в проекте, но в текущем `AgentOrchestrator` не подключен в runtime-пайплайн.

---

## 6. C4 Level 4 — Code/Module Design

Актуальная структура (ключевые модули):

```text
mts-true-tech/
  docker-compose.yml
  Dockerfile
  README.md
  requirements.txt
  requirements-heavy.txt
  requirements-ml.txt
  api/
    main.py
    routes_generate.py
    schemas.py
  agent/
    core/
      orchestrator.py
      session_store.py
      config.py
      request_normalizer.py
      intent_analyzer.py
      clarification_manager.py
      retriever.py
      prompt_builder.py
      code_generator.py
      validation_orchestrator.py
      lowcode_contract.py
      lowcode_policy.py
      refinement_engine.py
      response_formatter.py
      context_compactor.py
      permission_manager.py
      subagent_layer.py
      memory_layer.py
      prompts/
        system_lua_ru_en.txt
        clarify.txt
        refine_from_errors.txt
  validator/
    validator_service.py
    runners/
      run_luac.py
      run_luacheck.py
  kb/
    templates/
      *.lua
    retriever/
      synonyms.json
      ignore_dirs.txt
    vector_docs/
      lua_complete_guide.md
  vector_store/
    qdrant_client.py
  ui/
    app.py
  tests/
```

---

## 7. Runtime сценарий (Sequence)

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI route
    participant AG as AgentOrchestrator
    participant RET as Retriever
    participant LLM as Ollama
    participant VAL as Validator

    U->>API: POST /generate
    API->>AG: run(prompt, session_id, replies)
    AG->>AG: normalize + language detect + permission checks

    alt need_clarification
        AG-->>API: response.final status=need_clarification
        API-->>U: JSON
    else continue
        AG->>RET: top_k_with_scores(prompt)
        RET-->>AG: examples + scores
        AG->>LLM: /api/generate
        LLM-->>AG: raw text
        AG->>AG: extract_lua_code
        AG->>VAL: validate_full(code)

        loop while syntax not ok and iterations < MAX_REFINE_STEPS
            AG->>LLM: refine(code, errors)
            LLM-->>AG: refined raw text
            AG->>VAL: validate_full(refined_code)
        end

        AG-->>API: response.final (ok/partial/error)
        API-->>U: JSON
    end
```

---

## 8. Состояния агентного цикла

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> CLARIFY: ambiguity
    INTAKE --> RETRIEVE: enough context
    CLARIFY --> RETRIEVE: answers provided
    RETRIEVE --> GENERATE
    GENERATE --> VALIDATE
    VALIDATE --> DONE: syntax_ok
    VALIDATE --> REFINE: errors and retry budget
    REFINE --> VALIDATE
    VALIDATE --> DONE: retry budget exhausted
    DONE --> [*]
```

---

## 9. API-контракт (по текущему коду)

### POST /generate

Вход:

```json
{
  "prompt": "Функция factorial(n) для n >= 0",
  "session_id": "uuid-optional",
  "clarification_answers": {},
  "permission_replies": {}
}
```

Ключевые статусы ответа:
- `ok`
- `partial`
- `error`
- `need_clarification`
- `need_permission`

Пример структуры ответа:

```json
{
  "code": "{\"result\":\"lua{return 42}lua\"}",
  "status": "ok",
  "questions": [],
  "permission_requests": [],
  "errors": [],
  "session_id": "...",
  "iterations": 0,
  "model": "qwen2.5-coder:3b-instruct-q4_K_M",
  "generation": {
    "source": "model",
    "attempts": 1,
    "used_fallback": false,
    "fallback_reason": ""
  },
  "runtime": {
    "latency_ms": 1200,
    "refine_stop_reason": "syntax_ok",
    "retrieval_top_scores": [{"name": "factorial.lua", "score": 2.95}],
    "retriever_config_errors": [],
    "runtime_config_errors": []
  },
  "validation": {
    "syntax": "ok",
    "static": "ok",
    "iterations": 0
  },
  "metrics": {
    "p95_latency_ms": 1200.0,
    "peak_vram_mb": 0.0
  }
}
```

### POST /generate/stream (SSE)

События, которые реально отправляет `run_stream()`:
- `session.status`
- `phase.started`
- `phase.completed`
- `task.started`
- `task.completed`
- `message.part.delta`
- `validation.updated`
- `permission.asked`
- `permission.replied`
- `context.compacted`
- `response.final`
- завершающий маркер: `data: [DONE]`

---

## 10. Локальность и безопасность

Принципы текущей реализации:
- Генерация через локальный Ollama endpoint (`OLLAMA_BASE_URL`).
- Локальные шаблоны и локальный retrieval индекс.
- Qdrant используется локально и может быть отключен (fallback на локальный retrieval).
- В коде нет интеграции с OpenAI/Anthropic/Gemini runtime API.
- Проверка Lua выполняется локальными утилитами (`luac`, `luacheck`), если доступны в среде.

Проверки для демо:
1. `docker compose ps`
2. `curl -sS http://localhost:8080/health`
3. `curl -X POST http://localhost:8080/generate -H "Content-Type: application/json" -d "{\"prompt\":\"sum(a,b)\"}"`
4. При необходимости: `nvidia-smi` во время генерации

---

## 11. Воспроизводимость

Минимум для воспроизведения:
1. Заполнить `.env` на базе `.env.example`.
2. Поднять сервисы (`docker compose up --build` или `run.bat full` / `./run.sh full`).
3. Загрузить модель в Ollama (если не загружена).
4. Выполнить smoke-запросы в `/generate` и `/generate/stream`.
5. Проверить валидацию и количество refine-итераций в ответе.

---

## 12. Метрики

Фактически отдаваемые runtime-метрики:
- `runtime.latency_ms`
- `runtime.refine_stop_reason`
- `runtime.retrieval_top_scores`
- `validation.syntax/static/iterations`
- `metrics.peak_vram_mb` (через NVML, если доступен)

---

## 13. Привязка к критериям

1. Качество Lua-кода:
- retrieval + validate + refine loop.

2. Агентность:
- clarifications, permissions, итеративные исправления.

3. Локальность и воспроизводимость:
- docker-compose, локальный Ollama, локальный retrieval/Qdrant, отсутствие внешних LLM API.

---

## 14. Короткий итог

Документ отражает текущую реализацию репозитория:
- реальные сервисы compose (`api`, `ollama`, `qdrant`);
- реальный агентный pipeline и события SSE;
- реальные форматы ответа и статусы API;
- реальные точки расширения (опциональный Qdrant, embeddings/reranker, compaction, permission flow).
