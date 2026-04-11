Вот предлагаемая архитектура в нотации C4 для локального Lua-ассистента.

---

## Выбор модели

Для ограничения 8 GB VRAM с параметрами `num_ctx=4096, num_predict=256`:

| Модель | VRAM (q4_K_M) | Качество кода | Русский язык |
|---|---|---|---|
| `qwen2.5-coder:7b-instruct-q4_K_M` | ~4.7 GB | отлично | хорошо |
| `codellama:7b-instruct-q4_K_M` | ~3.8 GB | хорошо | слабо |
| `deepseek-coder:6.7b-instruct-q4_K_M` | ~4.1 GB | хорошо | удовл. |

**Рекомендация**: `qwen2.5-coder:7b-instruct-q4_K_M` — лучший баланс качества кода, понимания русского языка и VRAM.

---

## C4 Level 1 — System Context

```mermaid
graph TB
    User["Пользователь\n(разработчик/аналитик)\nRU/EN запрос"]
    System["Lua Coding Assistant\n(локальная агентская система)"]
    Ollama["Ollama Runtime\n(локальный LLM-сервер)"]
    LuaRuntime["Lua Runtime / luac\n(валидатор синтаксиса)"]

    User -->|"HTTP REST / Web UI"| System
    System -->|"OpenAI-compatible API\nlocalhost:11434"| Ollama
    System -->|"subprocess: luac -p"| LuaRuntime
```

---

## C4 Level 2 — Containers

```mermaid
graph TB
    subgraph "Docker Compose Network"
        UI["Web UI Container\nStreamlit / Gradio\nPort 8501"]
        API["API Gateway Container\nFastAPI\nPort 8080\nOpenAPI-совместимый"]
        Agent["Agent Orchestrator Container\nPython + LangGraph\nАгентная сеть"]
        VectorDB["Knowledge Base Container\nChromaDB\nLua-шаблоны + примеры"]
        OllamaC["Ollama Container\nqwen2.5-coder:7b-q4_K_M\nPort 11434\nGPU passthrough"]
    end

    User["Пользователь"] -->|"HTTP"| UI
    User -->|"REST API"| API
    UI -->|"HTTP"| API
    API -->|"gRPC/HTTP"| Agent
    Agent -->|"Embedding + Search"| VectorDB
    Agent -->|"Generate / Chat"| OllamaC
    Agent -->|"luac -p"| LuaVal["luac validator\n(в контейнере Agent)"]
```

---

## C4 Level 3 — Components (Agent Orchestrator)

```mermaid
graph TB
    subgraph "Agent Orchestrator (LangGraph State Machine)"
        Router["Intent Router\nОпределяет тип задачи\nи нужны ли уточнения"]
        Clarifier["Clarification Agent\nЗадаёт уточняющие вопросы\nесли задача неоднозначна"]
        Retriever["RAG Retriever\nИщет релевантные Lua-шаблоны\nв ChromaDB"]
        Generator["Code Generator Agent\nSystem prompt: Lua expert\nFew-shot из RAG"]
        Validator["Validation Agent\n1. luac -p (синтаксис)\n2. luacheck (статика)\n3. LLM self-check"]
        Refiner["Refinement Agent\nИсправляет ошибки\nпо фидбеку валидатора"]
        Responder["Response Formatter\nФинальный ответ + объяснение"]
    end

    Input["Входящий запрос"] --> Router
    Router -->|"задача ясна"| Retriever
    Router -->|"нужны уточнения"| Clarifier
    Clarifier -->|"ответ пользователя"| Retriever
    Retriever --> Generator
    Generator --> Validator
    Validator -->|"OK"| Responder
    Validator -->|"ошибки (до 3 итераций)"| Refiner
    Refiner --> Validator
    Responder --> Output["Ответ пользователю\n+ Lua-код + объяснение"]
```

---

## C4 Level 4 — Ключевые компоненты кода

### Структура проекта

```
lua-agent/
├── docker-compose.yml
├── Dockerfile
├── README.md
├── app/
│   ├── main.py              # FastAPI entrypoint
│   ├── api/
│   │   └── routes.py        # OpenAPI-совместимые эндпоинты
│   ├── agents/
│   │   ├── graph.py         # LangGraph StateGraph
│   │   ├── router.py        # Intent Router
│   │   ├── clarifier.py     # Clarification Agent
│   │   ├── generator.py     # Code Generator
│   │   ├── validator.py     # Validation Agent
│   │   └── refiner.py       # Refinement Agent
│   ├── rag/
│   │   ├── store.py         # ChromaDB client
│   │   └── ingest.py        # Загрузка шаблонов из /knowledge
│   ├── prompts/
│   │   ├── system_lua.txt   # System prompt для генерации
│   │   ├── clarify.txt      # Prompt для уточнений
│   │   └── refine.txt       # Prompt для исправлений
│   └── knowledge/
│       ├── templates/       # Lua-шаблоны (из публичной выборки)
│       └── examples/        # Примеры из LocalScript.pdf
└── ui/
    └── app.py               # Streamlit UI
```

---

## Агентный цикл (State Machine)

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> CLARIFY: задача неоднозначна
    INTAKE --> RETRIEVE: задача ясна
    CLARIFY --> RETRIEVE: пользователь ответил
    RETRIEVE --> GENERATE
    GENERATE --> VALIDATE
    VALIDATE --> DONE: синтаксис OK + self-check OK
    VALIDATE --> REFINE: ошибки, итерация < 3
    REFINE --> VALIDATE
    VALIDATE --> DONE: итерации исчерпаны (возврат лучшего)
    DONE --> [*]
```

---

## Ключевые технические решения

### 1. Валидация (многоуровневая)

```
Уровень 1: luac -p <file>          → синтаксическая проверка
Уровень 2: luacheck --globals ...  → статический анализ
Уровень 3: LLM self-check prompt   → логическая корректность
```

### 2. RAG для Lua-шаблонов

Шаблоны из `LocalScript.pdf` индексируются в ChromaDB при старте. При генерации — top-3 релевантных примера добавляются в few-shot контекст. Это критично для качества при малом `num_predict=256`.

### 3. System prompt (ключевой для качества)

```
You are a Lua 5.x expert. Generate ONLY valid Lua code.
No markdown fences. No explanations unless asked.
Use local variables. Handle errors with pcall.
[FEW-SHOT EXAMPLES FROM RAG]
Task: {user_request}
```

### 4. Ограничения VRAM

При `num_ctx=4096` и `q4_K_M` пиковое потребление ~5.2 GB — остаётся запас до 8 GB. Параметры фиксируются в `Modelfile` или передаются через API Ollama.

---

## Запуск (однострочный)

```bash
docker compose up --build
```

`docker-compose.yml` поднимает: Ollama (с `ollama pull qwen2.5-coder:7b-instruct-q4_K_M`), FastAPI-агент, ChromaDB, Streamlit UI.

---

## Соответствие критериям оценки

| Критерий | Решение |
|---|---|
| Качество Lua-кода (50 б.) | qwen2.5-coder + RAG few-shot + 3 итерации валидации |
| Агентность (25 б.) | LangGraph: clarifier → generator → validator → refiner |
| Локальность (25 б.) | Ollama + ChromaDB + luac — всё в Docker, нет внешних вызовов |