# LocalScript Agent (Python)

Локальная агентская система для генерации Lua-кода по C4-архитектуре из задания.

## Что реализовано

- FastAPI endpoint `POST /generate`
- Агентный цикл: normalize -> clarify -> retrieve -> generate -> validate -> refine
- Локальный вызов Ollama (`/api/generate`)
- Валидация через `luac -p` и `luacheck` (если установлены)
- Локальные Lua-шаблоны в `kb/templates`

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

3. Запустите API:

```bash
uvicorn api.main:app --reload --host 0.0.0.0 --port 8080
```

## Однострочный запуск через Docker

```bash
docker compose up --build
```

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

## Тесты

Добавлены unit-тесты под ограничения LowCode и публичные примеры (last email, try_count, initVariables, запрет JsonPath).

Запуск:

```bash
python -m unittest discover -s tests -p "test_*.py"
```
