## Часть 1: Резюме существующего кода

Репозиторий `arterm-sedov/cmw-platform-agent` — это **LangChain-native AI-агент** для управления сущностями CMW Platform через естественный язык.

### Ключевые компоненты

| Файл | Класс/Модуль | Роль |
|---|---|---|
| `agent_ng/app_ng_modular.py` | `NextGenApp` | Точка входа, Gradio UI |
| `agent_ng/langchain_agent.py` | `CmwAgent` | Оркестратор агента |
| `agent_ng/llm_manager.py` | `LLMManager` | Управление 6 LLM-провайдерами |
| `agent_ng/session_manager.py` | `SessionManager` | Изоляция сессий пользователей |
| `agent_ng/native_langchain_streaming.py` | `NativeLangChainStreaming` | Стриминг токен-за-токеном |
| `agent_ng/langchain_memory.py` | `ToolAwareMemory` | Управление историей диалога |
| `agent_ng/token_budget.py` | — | Бюджет токенов + компрессия |
| `agent_ng/history_compression.py` | — | Сжатие истории при ≥90% контекста |
| `tools/tools.py` | 49 инструментов | CMW API + утилиты (поиск, код, файлы) |

### Архитектура потока запроса

```mermaid
graph LR
    "User" --> "Gradio UI (NextGenApp)"
    "Gradio UI (NextGenApp)" --> "SessionManager"
    "SessionManager" --> "CmwAgent"
    "CmwAgent" --> "NativeLangChainStreaming"
    "NativeLangChainStreaming" --> "LLMInstance (astream)"
    "NativeLangChainStreaming" --> "Tool Execution (@tool)"
    "NativeLangChainStreaming" --> "ConversationMemory"
    "NativeLangChainStreaming" --> "TokenTracker"
```

Провайдеры LLM: OpenRouter, Gemini, Groq, Mistral, HuggingFace, GigaChat — все через `ChatOpenAI`-совместимый интерфейс LangChain. [1](#0-0) 

Инструменты регистрируются через декоратор `@tool` и биндятся к LLM через `llm.bind_tools(tools_list)`. [2](#0-1) 

Системный промпт хранится в `agent_ng/system_prompt.json` и задаёт workflow: **Intent → Plan → Validate → Execute → Result**. [3](#0-2) 

---

## Часть 2: Форма реализации для ТЗ

### Концептуальная архитектура (C4 Context)

```mermaid
graph TB
    subgraph "Пользователь"
        U["Браузер / CLI"]
    end

    subgraph "Агентская система (локально)"
        UI["Gradio UI\n(адаптированный NextGenApp)"]
        ORCH["LuaAgent\n(адаптированный CmwAgent)"]
        subgraph "Агентский цикл"
            CLARIFY["Агент уточнения\n(clarify_agent)"]
            GEN["Агент генерации\n(generate_lua_tool)"]
            VAL["Агент валидации\n(validate_lua_tool)"]
            REFINE["Агент доработки\n(refine_lua_tool)"]
        end
        MEM["ConversationMemory\n(LangChain)"]
        KB["База знаний\n(Lua-шаблоны, RAG локально)"]
    end

    subgraph "Локальная LLM"
        OLLAMA["Ollama\n(qwen2.5-coder:7b-instruct-q4_K_M)"]
    end

    U --> UI
    UI --> ORCH
    ORCH --> CLARIFY
    ORCH --> GEN
    ORCH --> VAL
    ORCH --> REFINE
    ORCH --> MEM
    GEN --> KB
    ORCH --> OLLAMA
```

---

### Что переиспользуется из существующего кода

| Компонент | Что делать |
|---|---|
| `CmwAgent` | Переименовать в `LuaAgent`, заменить системный промпт |
| `LLMManager` | Добавить провайдер `OLLAMA` через `ChatOpenAI(base_url="http://localhost:11434/v1")` |
| `NativeLangChainStreaming` | Использовать без изменений |
| `SessionManager` | Использовать без изменений |
| `ConversationMemory` | Использовать без изменений |
| `TokenTracker` | Использовать без изменений (num_ctx=4096) |
| Gradio UI | Упростить до 2 вкладок: Chat + Stats |

---

### Новые инструменты (`tools/lua_tools/`)

**1. `generate_lua_code`** — основная генерация:
```python
@tool
def generate_lua_code(task_description: str, context: str = "") -> str:
    """Generate Lua code from natural language task description."""
    # Промпт с few-shot примерами из KB
    # Возвращает: {"code": "...", "explanation": "..."}
```

**2. `validate_lua_syntax`** — синтаксическая проверка:
```python
@tool
def validate_lua_syntax(lua_code: str) -> str:
    """Validate Lua code syntax using luac -p or luaparse."""
    # subprocess.run(["luac", "-p", "-"], input=lua_code)
    # Fallback: regex/AST через python-lua или luaparser
```

**3. `clarify_requirements`** — уточняющие вопросы:
```python
@tool
def clarify_requirements(task: str, missing_info: list[str]) -> str:
    """Ask user clarifying questions about the Lua task."""
    # Возвращает список вопросов для пользователя
```

**4. `retrieve_lua_examples`** — RAG по шаблонам:
```python
@tool
def retrieve_lua_examples(query: str) -> str:
    """Retrieve relevant Lua code examples from local knowledge base."""
    # FAISS/ChromaDB локально, без внешних API
```

---

### Системный промпт для Lua-агента

Заменить `agent_ng/system_prompt.json` на:

```json
{
  "role": "You are a local Lua code generation agent. You help users write correct, idiomatic Lua code.",
  "core_workflow": {
    "structured_approach": "Clarify → Retrieve Examples → Generate → Validate → Refine",
    "language_preference": "Respond in the same language as the user (Russian or English).",
    "iteration_policy": "Always validate generated code. If syntax errors found, auto-refine up to 3 times."
  },
  "generation_rules": [
    "Always use luacheck-compatible style",
    "Add comments in the user's language",
    "Prefer local variables over globals",
    "Handle errors with pcall/xpcall patterns"
  ]
}
```

---

### Агентский цикл (pipeline)

```mermaid
sequenceDiagram
    participant U as "Пользователь"
    participant A as "LuaAgent"
    participant C as "clarify_requirements"
    participant R as "retrieve_lua_examples"
    participant G as "generate_lua_code"
    participant V as "validate_lua_syntax"

    U->>A: "Задача на RU/EN"
    A->>C: "Проверить полноту задачи"
    C-->>U: "Уточняющие вопросы (если нужно)"
    U-->>A: "Ответы"
    A->>R: "Найти похожие примеры в KB"
    R-->>A: "Lua-шаблоны"
    A->>G: "Сгенерировать код"
    G-->>A: "Lua-код v1"
    A->>V: "Проверить синтаксис"
    alt "Ошибки найдены"
        V-->>A: "Список ошибок"
        A->>G: "Исправить (до 3 итераций)"
    end
    A-->>U: "Финальный Lua-код + объяснение"
```

---

### Выбор модели (≤8GB VRAM)

| Модель | VRAM (Q4_K_M) | Качество кода | Команда |
|---|---|---|---|
| `qwen2.5-coder:7b-instruct-q4_K_M` | ~5.5 GB | Отличное | `ollama pull qwen2.5-coder:7b-instruct-q4_K_M` |
| `deepseek-coder:6.7b-instruct-q4_0` | ~4.5 GB | Хорошее | `ollama pull deepseek-coder:6.7b-instruct-q4_0` |
| `codellama:7b-instruct-q4_0` | ~4.5 GB | Среднее | `ollama pull codellama:7b-instruct-q4_0` |

Рекомендуется `qwen2.5-coder:7b-instruct-q4_K_M` — лучший баланс качества и VRAM.

Параметры запуска (фиксированные по ТЗ):
```bash
ollama run qwen2.5-coder:7b-instruct-q4_K_M \
  --num_ctx 4096 --num_predict 256 --batch 1 --parallel 1
```

---

### Подключение Ollama к существующему `LLMManager`

В `agent_ng/llm_manager.py` добавить новый провайдер `OLLAMA`:

```python
class LLMProvider(Enum):
    # ... существующие ...
    OLLAMA = "ollama"
```

Инициализация через `ChatOpenAI` с локальным base_url (Ollama совместим с OpenAI API):

```python
def _initialize_ollama_llm(self, config, model_config):
    llm = ChatOpenAI(
        model=model_config["model"],
        api_key="ollama",  # фиктивный ключ
        base_url="http://localhost:11434/v1",
        temperature=0,
        max_tokens=256,
        streaming=True
    )
    return llm
``` [4](#0-3) 

---

### Структура файлов нового решения

```
lua-code-agent/
├── agent_ng/                    # Переиспользуется из cmw-platform-agent
│   ├── app_ng_modular.py        # Упрощённый UI (2 вкладки)
│   ├── langchain_agent.py       # LuaAgent (адаптированный CmwAgent)
│   ├── llm_manager.py           # + OLLAMA провайдер
│   ├── system_prompt.json       # Новый промпт для Lua
│   └── ...                      # Остальное без изменений
├── tools/
│   └── lua_tools/
│       ├── generate_lua_code.py
│       ├── validate_lua_syntax.py
│       ├── clarify_requirements.py
│       └── retrieve_lua_examples.py
├── knowledge_base/
│   ├── lua_examples/            # Примеры из публичной выборки LocalScript.pdf
│   └── embeddings/              # FAISS-индекс (локально)
├── docker-compose.yml
├── Dockerfile
└── README.md                    # ollama pull <tag> + параметры
```

---

### docker-compose.yml (однострочный запуск)

```yaml
version: "3.9"
services:
  ollama:
    image: ollama/ollama
    ports: ["11434:11434"]
    volumes: ["ollama_data:/root/.ollama"]
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]

  lua-agent:
    build: .
    ports: ["7860:7860"]
    environment:
      - AGENT_PROVIDER=ollama
      - OLLAMA_BASE_URL=http://ollama:11434/v1
    depends_on: [ollama]

volumes:
  ollama_data:
```

Запуск: `docker compose up --build`

---

### Критерии оценки → Реализация

| Критерий | Реализация |
|---|---|
| **Качество Lua (0-50)** | Few-shot промпт + RAG по шаблонам из LocalScript.pdf |
| **Агентность (0-25)** | `clarify_requirements` + цикл валидации до 3 итераций |
| **Локальность (0-25)** | Ollama + FAISS локально, нет внешних AI API |

### Citations

**File:** agent_ng/llm_manager.py (L69-76)
```python
class LLMProvider(Enum):
    """Enumeration of supported LLM providers"""
    GEMINI = "gemini"
    GROQ = "groq"
    HUGGINGFACE = "huggingface"
    OPENROUTER = "openrouter"
    MISTRAL = "mistral"
    GIGACHAT = "gigachat"
```

**File:** agent_ng/llm_manager.py (L400-421)
```python
    def _initialize_openrouter_llm(self, config: LLMConfig, model_config: Dict[str, Any]) -> Optional[Any]:
        """Initialize OpenRouter LLM instance"""
        api_key = self._get_api_key(config)
        if not api_key:
            return None

        try:
            base_url = os.getenv(config.api_base_env, "https://openrouter.ai/api/v1")
            llm = ChatOpenAI(
                model=model_config["model"],
                api_key=api_key,
                base_url=base_url,
                temperature=model_config.get("temperature", 0),
                max_tokens=model_config.get("max_tokens", 2048),
                streaming=True  # Enable streaming
            )
            # LangSmith tracing is handled via @traceable decorators
            self._log_initialization(f"Successfully initialized {config.name} - {model_config['model']}")
            return llm
        except Exception as e:
            self._log_initialization(f"Failed to initialize {config.name}: {str(e)}", "ERROR")
            return None
```

**File:** agent_ng/llm_manager.py (L598-603)
```python
                if use_tools and self.LLM_CONFIGS.get(provider_enum, {}).tool_support:
                    tools_list = self.get_tools()
                    if tools_list:
                        try:
                            instance.llm = instance.llm.bind_tools(tools_list)
                            instance.bound_tools = True
```

**File:** agent_ng/system_prompt.json (L5-7)
```json
        "structured_approach": "Always follow and show: Intent → Plan → Validate → Execute → Result (Намерение → План → Проверка → Выполнение → Результат)",
        "language_preference": "Respond in the same language as the user's question. Use English for internal reasoning unless user requests otherwise.",
        "output_format": "Use Markdown formatting for human readability. Present information clearly and concisely.",
```
