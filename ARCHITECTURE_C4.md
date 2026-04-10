# Архитектура проекта (C4) — Локальный Lua Coding Assistant

## 1. Цель решения

Сделать локальную агентскую систему, которая:
- принимает задачу на русском или английском языке;
- генерирует рабочий Lua-код;
- при необходимости задает уточняющие вопросы;
- проверяет код автоматически;
- исправляет ошибки итеративно;
- не отправляет данные во внешние AI-сервисы.

Система проектируется под ограничения конкурса:
- только локальная open-source модель через Ollama;
- GPU 8 GB VRAM;
- фиксированные параметры: `num_ctx=4096`, `num_predict=256`, `batch=1`, `parallel=1`;
- пиковое потребление VRAM не больше 8 GB.

---

## 2. Выбор модели под 8 GB VRAM

Рекомендуемая модель:
- `qwen2.5-coder:7b-instruct-q4_K_M`

Почему:
- стабильно помещается в лимит VRAM;
- хорошо пишет код;
- лучше других 7B-вариантов понимает русский язык.

Команда загрузки:

```bash
ollama pull qwen2.5-coder:7b-instruct-q4_K_M
```

Параметры запуска на демо:

```bash
ollama run qwen2.5-coder:7b-instruct-q4_K_M --num_ctx 4096 --num_predict 256
```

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
    S -->|Lua-код + уточнения + статус| U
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
- реализует контракт `POST /generate`;
- валидирует входные данные;
- управляет сессией.

2. `agent` (Python orchestrator):
- логика агентного цикла;
- роутинг между этапами Clarify → Retrieve → Generate → Validate → Refine.

3. `ollama`:
- локальная LLM;
- работает на GPU;
- без внешних API.

4. `validator`:
- синтаксическая проверка (`luac -p`);
- статический анализ (`luacheck`, если включен);
- форматированный ответ об ошибках.

5. `kb` (локальный retrieval):
- набор шаблонов и типовых задач Lua;
- локальный индекс (например, Chroma/FAISS).

6. `ui` (опционально):
- демо-интерфейс для питча;
- может работать поверх того же API.

```mermaid
flowchart LR
    U[User Browser or CLI] --> API[API Container FastAPI 8080]
    API --> AG[Agent Container Orchestrator]
    AG --> OLL[Ollama Container 11434 GPU]
    AG --> VAL[Validator Container Lua tools]
    AG --> KB[KB Container Local retrieval]
    API --> UI[Optional UI Container]
```

### Однострочный запуск

```bash
docker compose up --build
```

---

## 5. C4 Level 3 — Components (внутри Agent Container)

### Основные компоненты

1. `RequestNormalizer`
- очищает и нормализует пользовательский запрос;
- определяет язык ответа (RU/EN).

2. `IntentAndAmbiguityAnalyzer`
- определяет, достаточно ли данных для генерации;
- если данных мало, формирует уточняющие вопросы.

3. `ClarificationManager`
- хранит вопросы и ответы по сессии;
- возвращает статус `need_clarification`.

4. `Retriever`
- находит релевантные локальные Lua-примеры;
- готовит few-shot контекст.

5. `PromptBuilder`
- собирает безопасный системный промпт;
- добавляет правила генерации Lua и ограничения.

6. `CodeGenerator`
- вызывает Ollama;
- получает первичный Lua-код.

7. `ValidationOrchestrator`
- запускает `luac -p`;
- при наличии запускает `luacheck`;
- нормализует ошибки для следующего шага.

8. `RefinementEngine`
- при ошибках делает до 3 циклов исправления;
- на выходе возвращает лучший валидный вариант.

9. `ResponseFormatter`
- возвращает результат в формате API;
- если код не удалось довести до OK, отдает лучшую версию + список ошибок.

```mermaid
flowchart TB
    IN[Input prompt] --> N[RequestNormalizer]
    N --> IA[IntentAndAmbiguityAnalyzer]
    IA -->|need details| C[ClarificationManager]
    IA -->|enough context| R[Retriever]
    C --> R
    R --> P[PromptBuilder]
    P --> G[CodeGenerator]
    G --> V[ValidationOrchestrator]
    V -->|ok| OUT[ResponseFormatter]
    V -->|errors and retries < 3| F[RefinementEngine]
    F --> V
```

---

## 6. C4 Level 4 — Code/Module Design

Рекомендуемая структура проекта:

```text
localscript-agent/
  docker-compose.yml
  README.md
  .env.example
  api/
    main.py
    schemas.py
    routes_generate.py
  agent/
    orchestrator.py
    session_store.py
    components/
      request_normalizer.py
      intent_analyzer.py
      clarification_manager.py
      retriever.py
      prompt_builder.py
      code_generator.py
      validation_orchestrator.py
      refinement_engine.py
      response_formatter.py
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
    ingest.py
    index_store/
    templates/
  ui/
    app.py
```

Назначение модулей:
- `api`: внешний контракт и транспорт;
- `agent`: вся бизнес-логика агентности;
- `validator`: отдельный и проверяемый контур валидации;
- `kb`: локальные знания и воспроизводимость;
- `ui`: только слой демонстрации.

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
        LLM-->>AG: code_v1

        loop max 3
            AG->>VAL: validate(code)
            VAL-->>AG: ok or errors
            alt errors
                AG->>LLM: refine using errors
                LLM-->>AG: code_next
            else ok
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

## 9. API-контракт (из localscript-openapi)

Минимально обязательный endpoint:

- `POST /generate`
- Вход:

```json
{ "prompt": "Функция factorial(n) для n >= 0" }
```

- Выход:

```json
{ "code": "function factorial(n) ... end" }
```

Рекомендуемое расширение (обратно совместимое):

```json
{
  "code": "...",
  "status": "done|need_clarification|partial",
  "questions": ["..."],
  "validation": {
    "syntax": "ok|error",
    "static": "ok|warn|error",
    "iterations": 2
  }
}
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

## 14. Что берем из подхода opencode (и адаптируем)

Из репозитория opencode полезно взять архитектурные принципы:
- разделение ролей агента (например, режимы `build` и `plan`);
- клиент-серверный подход;
- инструментальный вызов шагов вместо «одного большого ответа»;
- сессионность и управляемый workflow.

Для этого проекта адаптация такая:
- только локальные инструменты и локальная LLM;
- упор на проверяемый pipeline генерации Lua;
- строгая валидация перед финальным ответом.

---

## 15. Короткий итог

Эта архитектура закрывает все обязательные требования:
- C4-описание от контекста до модулей кода;
- агентный цикл с уточнениями и доработкой;
- локальный runtime без внешних AI API;
- проверяемая валидация Lua;
- воспроизводимый запуск через Docker.
