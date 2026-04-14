# Архитектура проекта (C4) — Локальный Lua Coding Assistant

## 1. Цель решения

Сделать локальную агентскую систему, которая:
- принимает задачу на русском или английском языке;
- генерирует рабочий Lua 5.5-код;
- при необходимости задает уточняющие вопросы;
- проверяет код автоматически;
- исправляет ошибки итеративно;
- не отправляет данные во внешние AI-сервисы.

Система реализована с:
- FastAPI endpoints `/generate` и `/generate/stream` (SSE streaming)
- Agent Orchestrator в `agent/core/orchestrator.py` с поддержкой `run_stream()` для SSE
- Гибридный retriever: lexical + spaCy + BGE embeddings + BGE reranker
- Qdrant для file-first индексации кодовой базы
- GPUMonitor для отслеживания пикового VRAM
- Async endpoint с `run_in_executor()` для изоляции блокирующего LLM вызова
- Timeout 900 сек для генераций до 10+ минут

Ограничения LowCode (обязательные):
- скрипт возвращается в JsonString формате `lua{...}lua` внутри JSON-объекта;
- обращения к данным только прямые, без JsonPath;
- переменные сценария читаются через `wf.vars`;
- входные переменные запуска читаются через `wf.initVariables`.

Система проектируется под ограничения конкурса:
- только локальная open-source модель через Ollama;
- GPU 8 GB VRAM;
- фиксированные параметры: `num_ctx=4096`, `num_predict=256`, `batch=1`, `parallel=1`;
- пиковое потребление VRAM не больше 8 GB;
- timeout генерации 900 сек для поддержки длительных задач (до 10+ минут);

---

## 2. Выбор модели под 8 GB VRAM

Рекомендуемая модель:
- `qwen2.5-coder:3b-instruct-q4_K_M`

Почему:
- стабильно помещается в лимит VRAM;
- хорошо пишет код;
- лучше других 3B-вариантов понимает русский язык;
- работает на CPU без проблем.

Команда загрузки:

```bash
ollama pull qwen2.5-coder:3b-instruct-q4_K_M
```

Параметры запуска на демо:

```bash
ollama run qwen2.5-coder:3b-instruct-q4_K_M --num_ctx 2048 --num_predict 256
```

### Производительность

Система поддерживает настройку через env переменные:

- `OLLAMA_NUM_THREADS` — кол-во CPU потоков (0 = авто, рекомендуется 6 для Ryzen 5 2600)
- `OLLAMA_NUM_GPU_LAYERS` — слои на GPU (0 = выкл, рекомендуется для AMD GPU)
- `RETRIEVER_STEM_MATCH_SCORE=2.5` — вес стемминга
- `RETRIEVER_TOKEN_MATCH_SCORE=1.25` — вес токенов
- `RETRIEVER_BLOB_MATCH_SCORE=0.5` — вес blob
- `RETRIEVER_EMBEDDING_USE_QUANTIZED=true` — использовать квантованные embedding через OpenVINO

---

## 3. C4 Level 1 — System Context

### Назначение
Показать границы системы: кто с ней взаимодействует и какие внешние (но локальные) сервисы участвуют.

```mermaid
flowchart TB
    U[Пользователь / Жюри]
    S[Lua Coding Assistant]
    O[Ollama Local LLM]
    V[Lua Validator luac or luacheck]
    KB[Локальная база шаблонов Lua]

    U -->|HTTP запрос с задачей| S
    S -->|JSON с lua{...}lua + уточнения + статус| U
    S -->|Промпт генерации| O
    O -->|Ответ модели| S
    S -->|Проверка кода| V
    V -->|Ошибки или OK| S
    S -->|Поиск примеров| KB
    KB -->|Релевантные шаблоны| S
```

### Что важно
- внешний интернет не участвует в runtime;
- все компоненты запускаются в локальном контуре;
- безопасность обеспечивается архитектурно, а не только политиками.

---

## 4. C4 Level 2 — Containers

### Контейнеры системы

1. `api` (FastAPI):
 - `api/main.py` — точка входа FastAPI
 - `api/routes_generate.py` — реализует контракт `POST /generate` и `POST /generate/stream`
 - валидирует входные данные, управляет сессией

2. `rag_engine/api` (слой API внутри rag_engine):
 - `rag_engine/api/routes_generate.py` — содержит логику генерации с GPUMonitor
 - `rag_engine/api/schemas.py` — схемы запросов/ответов
 - использует тот же `AgentOrchestrator`

3. `agent` (Python orchestrator в `agent/core/`):
 - логика агентного цикла
 - роутинг между этапами Clarify → Retrieve → Generate → Validate → Refine
 - все компоненты агента в `agent/core/` (следует паттерну cmw-rag)

4. `rag_engine` (вспомогательные модули):
 - `rag_engine/retrieval/` — Retriever с гибридным поиском
 - `rag_engine/llm/` — LLM менеджер, agent_factory, middleware, compression
 - `rag_engine/kb/` — Knowledge base, vector store (Qdrant), templates
 - `rag_engine/validator/` — валидация через luac/luacheck
 - `rag_engine/config/` — настройки, models.yaml, lua_tasks.yaml

5. `ollama` (Docker-сервис):
 - локальная LLM
 - работает на GPU
 - без внешних API

6. `qdrant` (Docker-сервис):
 - векторная база данных для плотного поиска
 - используется для file-first индексации кодовой базы

7. `validator` (отдельный Python-пакет):
  - синтаксическая проверка (`luac -p`)
  - статический анализ (`luacheck`, если включен)
  - форматированный ответ об ошибках

8. `kb` (локальные шаблоны):
  - набор Lua-шаблонов в `kb/templates/`
  - локальный индекс (Qdrant для векторного поиска)
  - также включает `kb/vector_docs/` с документацией для векторизации (lua_complete_guide.md)

9. `ui` (опционально):
  - демо-интерфейс для питча
  - может работать поверх того же API
  - Gradio интерфейс в `rag_engine/ui/gradio_app.py`

```mermaid
flowchart LR
    U[User Browser or CLI] --> API[API Container FastAPI 8080]
    API --> AG[Agent Container Orchestrator]
    AG --> OLL[Ollama Container 11434 GPU]
    AG --> RAG[rag_engine Container]
    RAG --> KB[KB + Templates + Retriever]
    RAG --> QDR[Qdrant Container 6333]
    AG --> VAL[Validator Container Lua tools]
    API --> RAGAPI[rag_engine API Route]
```

### Docker Compose профили запуска

| Профиль | Описание | Команда |
|---------|----------|---------|
| `full` | Полный стек (API + Ollama + Qdrant) | `docker compose --profile full up -d` |
| `api` | Только API сервис | `docker compose up -d` |
| `ollama` | Только Ollama модель | `docker compose --profile ollama up -d` |
| `qdrant` | Только Qdrant векторная БД | `docker compose --profile qdrant up -d` |

### Однострочный запуск

```bash
docker compose up --build
```

---

## 5. C4 Level 3 — Components (внутри Agent Container)

> **Важно**: Все компоненты агента находятся в `agent/core/`. API layer использует `rag_engine/api/` для маршрутизации.

### Основные компоненты в agent/core/

1. `RequestNormalizer`
 - очищает и нормализует пользовательский запрос
 - определяет язык ответа (RU/EN)

2. `IntentAndAmbiguityAnalyzer`
 - определяет, достаточно ли данных для генерации
 - если данных мало, формирует уточняющие вопросы

3. `ClarificationManager`
 - хранит вопросы и ответы по сессии
 - возвращает статус `need_clarification`

4. `Retriever` (также в `rag_engine/retrieval/retriever.py`)
 - находит релевантные локальные Lua-примеры
 - гибридный поиск: lexical + spaCy + BGE embeddings + BGE reranker
 - file-first индексация кодовой базы через Qdrant

5. `PromptBuilder`
 - собирает безопасный системный промпт
 - добавляет правила генерации Lua и ограничения

6. `CodeGenerator`
 - вызывает Ollama через `/api/generate`
 - получает первичный Lua-код

7. `ValidationOrchestrator`
 - запускает `luac -p`
 - при наличии запускает `luacheck`
 - проверяет запрет JsonPath и нормализует ошибки для следующего шага

8. `LowCodeContract`
 - извлекает Lua-код из ответа модели (если модель вернула JSON/обертку)
 - нормализует итог в формат JSON-объекта с `lua{...}lua`

9. `RefinementEngine`
 - при ошибках делает до 3 циклов исправления
 - на выходе возвращает лучший валидный вариант

10. `ResponseFormatter`
 - возвращает результат в формате API
 - если код не удалось довести до OK, отдает лучшую версию + список ошибок

11. `PermissionManager`
 - управляет allow/deny/ask для внутренних действий агента

12. `SubagentLayer`
 - role-based subagents: explorer -> generator -> validator
 - инкапсулирует логику работы с под-агентами

13. `ContextCompactor`
 - сжимает контекст для длинных сессий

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
    V -->|errors and retries < 3| F[RefinementEngine]
    F --> V
```

---

## 6. C4 Level 4 — Code/Module Design

Структура проекта:

```text
mts-true-tech/
  docker-compose.yml
  README.md
  .env.example
  .env
  .env.local-ai
  requirements.txt
  api/
    main.py
    schemas.py
    routes_generate.py
  agent/
    __init__.py
    core/
      orchestrator.py          # Agent Orchestrator с run_stream() для SSE
      session_store.py
      config.py                 # Настройки с fallback для env variables
      request_normalizer.py
      intent_analyzer.py
      lowcode_contract.py      # Извлечение lua{...}lua из ответа модели
      lowcode_policy.py
      clarification_manager.py
      retriever.py              # Гибридный retriever с file-first indexing
      prompt_builder.py
      code_generator.py
      validation_orchestrator.py
      refinement_engine.py
      response_formatter.py
      context_compactor.py
      permission_manager.py
      subagent_layer.py
      prompts/
        system_lua_ru_en.txt
        clarify.txt
        refine_from_errors.txt
  rag_engine/
    api/
      __init__.py
      main.py
      app.py
      routes.py
      routes_generate.py         # Async SSE endpoint с run_in_executor()
      schemas.py
      stream_helpers.py
    config/
      __init__.py
      settings.py
      models.yaml
      lua_tasks.yaml
    kb/
      __init__.py
      vector_store/
        qdrant_client.py
      retriever/
        synonyms.json
        ignore_dirs.txt
      templates/
        *.lua
      ingest.py
    llm/
      __init__.py
      llm_manager.py
      agent_factory.py
      fallback.py
      schemas.py
      prompts.py
      middleware.py
      compression.py
      tools/
        analyse_user_request.py
    retrieval/
      retriever.py
    validator/
      validator_service.py
      runners/
        run_luac.py
        run_luacheck.py
    utils/
      context_tracker.py
    ui/
      app.py
      gradio_app.py
    tools/
      retrieval_eval.py
    tests/
  validator/
    validator_service.py
    runners/
      run_luac.py
      run_luacheck.py
  kb/
    ingest.py
    vector_store/
      qdrant_client.py
    templates/                 # Lua шаблоны для retrieval
      *.lua
    retriever/
      synonyms.json
      ignore_dirs.txt
    vector_docs/               # Документация для векторизации
      lua_complete_guide.md    # Полный Lua guide для Qdrant
  llm/
    fallback.py
    schemas.py
    prompts.py
    llm_manager.py             # LLM менеджер (дублирует rag_engine/llm)
    tools/
      analyse_user_request.py
  utils/
    context_tracker.py
  ui/
    app.py
  tools/
    retrieval_eval.py
  tests/
```

Назначение модулей:
- `api/` — внешний контракт и транспорт (FastAPI)
- `agent/core/` — бизнес-логика агентности, оркестратор с SSE streaming
- `rag_engine/` — RAG-движок, LLM менеджмент, retrieval, KB
- `validator/` — проверка Lua-кода (дублирует rag_engine/validator)
- `kb/` — Knowledge base, шаблоны, документация для векторизации
- `llm/` — LLM менеджер (дублирует rag_engine/llm)
- `ui/` — слой демонстрации (Gradio)
- `tests/` — тесты (pytest)

---

## 7. Runtime сценарий (Sequence)

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant AG as Agent
    participant KB as Retriever
    participant LLM as Ollama
    participant VAL as Validator

    U->>API: POST /generate { prompt }
    API->>AG: run(prompt, session)

    AG->>AG: analyze ambiguity
    alt Требуются уточнения
        AG-->>API: need_clarification + questions
        API-->>U: status=need_clarification
    else Контекст достаточный
        AG->>KB: top-k Lua examples
        KB-->>AG: examples
        AG->>LLM: generate Lua with context
        LLM-->>AG: raw_response_v1
        AG->>AG: LowCodeContract.extract_lua_code

        loop max 3
            AG->>VAL: validate(code)
            VAL-->>AG: ok or errors
            alt errors
                AG->>LLM: refine using errors
                LLM-->>AG: raw_response_next
                AG->>AG: LowCodeContract.extract_lua_code
            else ok
                AG->>AG: LowCodeContract.build_lowcode_json_string
                AG-->>API: done + code
            end
        end

        API-->>U: JSON response
    end
```

---

## 8. Состояния агентного цикла (State)

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> CLARIFY: запрос неоднозначен
    INTAKE --> RETRIEVE: запрос достаточен
    CLARIFY --> RETRIEVE: ответы получены
    RETRIEVE --> GENERATE
    GENERATE --> VALIDATE
    VALIDATE --> DONE: код валиден
    VALIDATE --> REFINE: есть ошибки и retries < 3
    REFINE --> VALIDATE
    VALIDATE --> DONE: лимит итераций исчерпан
    DONE --> [*]
```

---

## 9. API-контракт

### Основные endpoints

#### POST /generate (из `api/routes_generate.py` и `rag_engine/api/routes_generate.py`)

Вход:

```json
{
  "prompt": "Функция factorial(n) для n >= 0",
  "session_id": "uuid (опционально)",
  "clarification_answers": {},
  "permission_replies": {}
}
```

Выход (LowCode-совместимый):

```json
{
  "code": "{\"result\":\"lua{return 42}lua\"}",
  "status": "ok|need_clarification|partial",
  "questions": [],
  "permission_requests": [],
  "errors": [],
  "session_id": "uuid",
  "iterations": 0,
  "model": "qwen2.5-coder:7b",
  "generation": {
    "source": "model",
    "attempts": 1,
    "used_fallback": false,
    "fallback_reason": ""
  },
  "runtime": {
    "latency_ms": 1500,
    "refine_stop_reason": "none",
    "retrieval_top_scores": [{"name": "factorial.lua", "score": 0.95}],
    "retriever_config_errors": [],
    "runtime_config_errors": []
  },
  "validation": {
    "syntax": "ok|error",
    "static": "ok|warn|error",
    "iterations": 2
  },
  "metrics": {
    "p95_latency_ms": 2000.0,
    "peak_vram_mb": 6144.0
  }
}
```

#### POST /generate/stream (SSE)

Пошаговая генерация событий:
- `start` — начало генерации
- `retrieval` — результаты retrieval
- `generation` — генерация от модели
- `validation` — результаты валидации
- `refine` — итерация refinement
- `done` — завершение

### Примеры LowCode-формата

Сценарий "функция factorial":

```json
{ "code": "{\"result\":\"lua{return 42}lua\"}" }
```

Сценарий "последний email":

```json
{ "code": "{\"lastEmail\":\"lua{return wf.vars.emails[#wf.vars.emails]}lua\"}" }
```

---

## 10. Локальность и безопасность

### Принципы
- Нет сетевых вызовов к OpenAI/Anthropic/Gemini и т.д.
- Все данные: только локальные контейнеры.
- Логи без чувствительных секретов.
- Режим запуска может быть с `network_mode: bridge` и без внешних egress-правил.

### Проверки для жюри
1. Показать `docker compose ps`.
2. Показать, что endpoint работает локально: `curl http://localhost:8080/generate`.
3. Показать отсутствие внешних запросов в логах.
4. Показать `nvidia-smi` во время генерации и пик VRAM ≤ 8 GB.

---

## 11. Воспроизводимость и DevOps

### Требования к README
Нужно зафиксировать:
- точный тег модели (`ollama pull <tag>`);
- параметры запуска модели;
- однострочный запуск;
- команды smoke-тестов;
- как проверить VRAM-пик.

### Минимальный smoke test
1. Запустить стек.
2. Отправить 3 контрольных запроса (простой, средний, edge-case).
3. Для каждого запроса сохранить:
- вход;
- финальный код;
- результат `luac -p`;
- число итераций исправления.

---

## 12. Метрики качества

### Функциональные
- `valid_syntax_rate`: доля ответов, проходящих `luac -p`.
- `first_pass_success`: доля задач, где код валиден без доработок.
- `avg_refine_iterations`: среднее число итераций.

### Нефункциональные
- `p95_latency_ms` для `/generate`.
- `peak_vram_mb`.
- `local_only_compliance`: бинарный чек отсутствия внешних API.

---

## 13. Привязка к критериям оценки

1. Качество Lua-кода (0-50)
- усиливается за счет Retrieval + Validator + Refine loop.

2. Агентность и итерации (0-25)
- обеспечивается явным циклом Clarify/Generate/Validate/Refine.

3. Локальность и воспроизводимость (0-25)
- обеспечивается контейнеризацией, Ollama локально, фиксированными параметрами и проверками.

---

## 14. Короткий итог

Эта архитектура закрывает все обязательные требования:
- C4-описание от контекста до модулей кода;
- агентный цикл с уточнениями и доработкой;
- локальный runtime без внешних AI API;
- проверяемая валидация Lua;
- воспроизводимый запуск через Docker.
