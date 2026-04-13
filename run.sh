#!/bin/bash

case "$1" in
  full)
    docker compose --profile full up -d
    echo ""
    echo "Сервисы запущены:"
    echo "  API:      http://localhost:8080"
    echo "  Ollama:   http://localhost:11434"
    echo "  Qdrant:   http://localhost:6333"
    ;;
  api)
    docker compose up -d
    echo ""
    echo "API запущен: http://localhost:8080"
    ;;
  no-ai)
    docker compose -f docker-compose.no-ai.yml up -d
    echo ""
    echo "API запущен без локального ИИ: http://localhost:8080"
    ;;
  ollama)
    docker compose --profile ollama up -d
    echo ""
    echo "Ollama запущен: http://localhost:11434"
    echo "Для загрузки модели: docker exec localscript-ollama ollama pull qwen2.5-coder:3b"
    ;;
  qdrant)
    docker compose --profile qdrant up -d
    echo ""
    echo "Qdrant запущен: http://localhost:6333"
    ;;
  stop)
    docker compose down
    echo "Все контейнеры остановлены"
    ;;
  logs)
    docker compose logs -f
    ;;
  clean)
    docker compose down -v --remove-orphans
    echo "Контейнеры и тома удалены"
    ;;
  *)
    echo ""
    echo "LocalScript Agent - запуск через Docker Compose"
    echo ""
    echo "Использование: $0 [команда]"
    echo ""
    echo "Команды:"
    echo "  full     - Полный стек: API + Ollama + Qdrant"
    echo "  api      - Только API сервис"
    echo "  no-ai    - API сервис без локального Ollama/Qdrant"
    echo "  ollama   - Только Ollama модель"
    echo "  qdrant   - Только Qdrant векторная БД"
    echo "  stop     - Остановить все контейнеры"
    echo "  logs     - Показать логи контейнеров"
    echo "  clean    - Удалить контейнеры и тома"
    echo ""
    echo "Пример: $0 full"
    ;;
esac