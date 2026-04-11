Вот предлагаемая архитектура для локального Lua-кодингового ассистента.

---

## Выбор модели

Под ограничение 8 GB VRAM с `num_ctx=4096` подходят:

| Модель | VRAM (approx) | Качество кода |
|---|---|---|
| `qwen2.5-coder:7b-instruct-q4_K_M` | ~4.5 GB | Отлично |
| `qwen2.5-coder:7b-instruct-q5_K_M` | ~5.5 GB | Отлично |
| `codellama:7b-instruct-q4_K_M` | ~4.0 GB | Хорошо |

**Рекомендация**: `qwen2.5-coder:7b-instruct-q4_K_M` — лучший баланс качества и VRAM.

```
ollama pull qwen2.5-coder:7b-instruct-q4_K_M
```

---

## C4 — Уровень 1: System Context

```mermaid
graph TB
    User["Пользователь\n(браузер / curl)"]
    System["Lua Coding Assistant\n(локальная агентская система)"]
    Ollama["Ollama\n(локальный LLM-сервер)"]
    Lua["Lua Runtime\n(luac / luacheck)"]

    User -- "Задача на рус./англ." --> System
    System -- "Lua-код + вопросы" --> User
    System -- "Промпты" --> Ollama
    Ollama -- "Сгенерированный текст" --> System
    System -- "Валидация кода" --> Lua
    Lua -- "Ошибки / OK" --> System
```

---

## C4 — Уровень 2: Containers

```mermaid
graph TB
    subgraph "Docker Compose Network"
        API["API Container\nFastAPI :8000\nREST + WebSocket"]
        Agent["Agent Container\nPython Agent Loop\nLangGraph / custom"]
        Ollama["Ollama Container\n:11434\nqwen2.5-coder:7b-q4"]
        Validator["Validator Container\nluac + luacheck\nPython subprocess"]
        VectorDB["VectorDB Container\nChromaDB :8001\nЛокальные шаблоны Lua"]
        UI["UI Container\nGradio / Streamlit :7860"]
    end

    User["Пользователь"] --> UI
    User --> API
    UI --> API
    API --> Agent
    Agent --> Ollama
    Agent --> Validator
    Agent --> VectorDB
```

---

## C4 — Уровень 3: Components (Agent Container)

```mermaid
graph TB
    subgraph "Agent Container"
        Router["Session Router\nУправление сессиями"]
        Intent["Intent Classifier\nНужны уточнения?"]
        RAG["RAG Retriever\nПоиск шаблонов Lua"]
        Generator["Code Generator\nПромпт → Ollama"]
        Validator["Validation Orchestrator"]
        Fixer["Auto-Fixer\nОшибка → Ollama → retry"]
        History["Conversation History\nIn-memory / Redis"]
    end

    subgraph "Validation Tools"
        SyntaxCheck["luac -p\nСинтаксис"]
        StaticCheck["luacheck\nСтатический анализ"]
        TemplateCheck["Template Matcher\nПаттерны задач"]
    end

    Router --> Intent
    Intent -->|"Нужны уточнения"| ClarifyPrompt["Clarify Prompt\n→ пользователю"]
    Intent -->|"Достаточно контекста"| RAG
    RAG --> Generator
    Generator --> Validator
    Validator --> SyntaxCheck
    Validator --> StaticCheck
    Validator --> TemplateCheck
    SyntaxCheck -->|"Ошибка"| Fixer
    StaticCheck -->|"Ошибка"| Fixer
    Fixer -->|"max 3 retry"| Generator
    Validator -->|"OK"| Router
    Router --> History
```

---

## Агентский цикл (Sequence)

```mermaid
sequenceDiagram
    participant U as "Пользователь"
    participant API as "FastAPI"
    participant A as "Agent Loop"
    participant LLM as "Ollama"
    participant V as "Validator"

    U->>API: POST /generate {task, session_id}
    API->>A: run(task, history)

    A->>LLM: classify_intent(task)
    LLM-->>A: {needs_clarification: true, questions: [...]}
    A-->>U: {status: "clarify", questions: [...]}

    U->>API: POST /generate {task, answers, session_id}
    API->>A: run(task + answers, history)

    A->>LLM: retrieve_templates(task) [RAG]
    A->>LLM: generate_code(task, templates, history)
    LLM-->>A: lua_code

    loop max 3 iterations
        A->>V: validate(lua_code)
        V-->>A: {ok: false, errors: [...]}
        A->>LLM: fix_code(lua_code, errors)
        LLM-->>A: lua_code_fixed
    end

    V-->>A: {ok: true}
    A-->>U: {status: "done", code: lua_code, iterations: 2}
```

---

## Структура проекта

```
lua-coding-assistant/
├── docker-compose.yml
├── .env.example
├── api/
│   ├── Dockerfile
│   ├── main.py          # FastAPI endpoints
│   └── schemas.py       # Pydantic models (из OpenAPI spec)
├── agent/
│   ├── Dockerfile
│   ├── agent.py         # Основной цикл агента
│   ├── intent.py        # Классификатор намерений
│   ├── generator.py     # Промпты для генерации Lua
│   ├── fixer.py         # Авто-исправление по ошибкам
│   ├── rag.py           # RAG по шаблонам
│   └── prompts/
│       ├── system_ru.txt
│       ├── generate.txt
│       ├── fix.txt
│       └── clarify.txt
├── validator/
│   ├── Dockerfile       # lua + luacheck установлены
│   └── validator.py     # subprocess luac / luacheck
├── knowledge_base/
│   ├── templates/       # Lua-шаблоны задач
│   └── ingest.py        # Загрузка в ChromaDB
└── ui/
    ├── Dockerfile
    └── app.py           # Gradio UI
```

---

## Ключевые промпты

**System prompt** (хранится локально в `prompts/system_ru.txt`):
```
Ты — эксперт по языку Lua. Ты работаешь локально и не отправляешь данные наружу.
Генерируй только синтаксически корректный Lua-код.
Если задача неясна — задай уточняющие вопросы на том же языке, что и запрос.
При исправлении кода объясняй, что именно было неверно.
```

**Fix prompt** (передаёт ошибки валидатора обратно в LLM):
```
Код содержит следующие ошибки:
{errors}

Исправь код, сохранив исходную логику:
{code}
```

---

## Валидация

```python
# validator/validator.py
import subprocess

def validate_lua(code: str) -> dict:
    # 1. Синтаксическая проверка через luac
    result = subprocess.run(
        ["luac", "-p", "-"],
        input=code.encode(), capture_output=True
    )
    if result.returncode != 0:
        return {"ok": False, "errors": result.stderr.decode(), "stage": "syntax"}

    # 2. Статический анализ через luacheck
    result = subprocess.run(
        ["luacheck", "--stdin", "--no-color"],
        input=code.encode(), capture_output=True
    )
    warnings = result.stdout.decode()
    return {"ok": True, "warnings": warnings, "stage": "static"}
```

---

## docker-compose.yml (скелет)

```yaml
services:
  ollama:
    image: ollama/ollama:latest
    volumes: ["ollama_data:/root/.ollama"]
    deploy:
      resources:
        reservations:
          devices: [{driver: nvidia, count: 1, capabilities: [gpu]}]

  validator:
    build: ./validator   # lua + luacheck в образе
    ports: ["8002:8002"]

  agent:
    build: ./agent
    environment:
      OLLAMA_URL: http://ollama:11434
      VALIDATOR_URL: http://validator:8002
      MODEL: qwen2.5-coder:7b-instruct-q4_K_M
      NUM_CTX: 4096
    depends_on: [ollama, validator]

  api:
    build: ./api
    ports: ["8000:8000"]
    depends_on: [agent]

  ui:
    build: ./ui
    ports: ["7860:7860"]
    depends_on: [api]
```

---

## Оценка по критериям задачи

| Критерий | Как покрывается |
|---|---|
| Качество Lua-кода (0-50) | `qwen2.5-coder` + RAG по шаблонам + авто-фикс до 3 итераций |
| Агентность и итерации (0-25) | Intent classifier → clarify loop → fix loop с историей |
| Локальность и воспроизводимость (0-25) | Всё в Docker, Ollama локально, ChromaDB локально, нет внешних API |

Существующий репозиторий [1](#0-0)  содержит паттерны tool-calling loop и трассировки, которые можно переиспользовать для агентского цикла. Паттерн `_run_tool_calling_loop` и декораторы трассировки из `agent.py` хорошо ложатся на предложенный `agent/agent.py`. [2](#0-1)

### Citations

**File:** agent.py (L1-50)
```python
"""
GAIA Unit 4 Agent
By Arte(r)m Sedov
==================================

This module implements the main agent logic for the abridged GAIA Unit 4 benchmark. 

Usage:
    agent = GaiaAgent(provider="google")
    answer = agent(question)

Environment Variables:
    - GEMINI_KEY: API key for Gemini model (if using Google provider)
    - SUPABASE_URL: URL for Supabase instance
    - SUPABASE_KEY: Key for Supabase access

Files required in the same directory:
    - system_prompt.json
"""
import os
import json
import csv
import datetime
import time
import random
import re
import numpy as np
import tempfile
import base64
import tiktoken
import io
import sys
from io import StringIO
from typing import List, Dict, Any, Optional
from tools import *
# Import tools module to get its functions
import tools
from langchain_core.tools import BaseTool
# For LLM and retriever integration
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint, HuggingFaceEmbeddings
from langchain_community.vectorstores import SupabaseVectorStore
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage, AIMessage
from langchain_core.tools import tool
from langchain.tools.retriever import create_retriever_tool
from supabase.client import create_client
from langchain_openai import ChatOpenAI  # Add at the top with other imports
# Import the utils helper
from utils import TRACES_DIR, upload_init_summary, ensure_valid_answer
```

**File:** tools.py (L1-55)
```python
# tools.py - Consolidated tools
# Dependencies are included

import os
import io
import json
import uuid
import base64
import shutil
import requests
import tempfile
import urllib.parse
import numpy as np
import pandas as pd
import subprocess
import sys
import sqlite3
import cmath
import time
import re
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
from typing import Any, Dict, List, Optional, Union
import chess

# Try to import matplotlib, but make it optional
try:
    import matplotlib.pyplot as plt
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    plt = None

# Try to import pytesseract for OCR
try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False
    pytesseract = None

# Try to import chess for chess analysis
try:
    import chess
    import chess.engine
    CHESS_AVAILABLE = True
except ImportError:
    CHESS_AVAILABLE = False
    chess = None

# Always import the tool decorator - it's essential
from langchain_core.tools import tool

# Global configuration for search tools
SEARCH_LIMIT = 5  # Maximum number of results for all search tools (Tavily, Wikipedia, Arxiv)

```
