@echo off
setlocal enabledelayedexpansion

if "%1"=="" goto help
if "%1"=="full" goto full
if "%1"=="api" goto api
if "%1"=="no-ai" goto no_ai
if "%1"=="ollama" goto ollama
if "%1"=="qdrant" goto qdrant
if "%1"=="stop" goto stop
if "%1"=="logs" goto logs
if "%1"=="clean" goto clean

:help
echo.
echo LocalScript Agent - запуск через Docker Compose
echo.
echo Использование: run.bat [команда]
echo.
echo Команды:
echo   full     - Полный стек: API + Ollama + Qdrant
echo   api      - Только API сервис
echo   no-ai    - API сервис без локального Ollama/Qdrant
echo   ollama   - Только Ollama модель
echo   qdrant   - Только Qdrant векторная БД
echo   stop     - Остановить все контейнеры
echo   logs     - Показать логи контейнеров
echo   clean    - Удалить контейнеры и тома
echo.
echo Пример: run.bat full
goto :eof

:full
    docker compose --profile full up -d
    echo.
    echo Сервисы запущены:
    echo   API:      http://localhost:8080
    echo   Ollama:   http://localhost:11434
    echo   Qdrant:   http://localhost:6333
    goto :eof

:api
    docker compose up -d
    echo.
    echo API запущен: http://localhost:8080
    goto :eof

:no_ai
    docker compose -f docker-compose.no-ai.yml up -d
    echo.
    echo API запущен без локального ИИ: http://localhost:8080
    goto :eof

:ollama
    docker compose --profile ollama up -d
    echo.
    echo Ollama запущен: http://localhost:11434
    echo Для загрузки модели: docker exec localscript-ollama ollama pull qwen2.5-coder:3b
    goto :eof

:qdrant
    docker compose --profile qdrant up -d
    echo.
    echo Qdrant запущен: http://localhost:6333
    goto :eof

:stop
    docker compose down
    echo Все контейнеры остановлены
    goto :eof

:logs
    docker compose logs -f
    goto :eof

:clean
    docker compose down -v --remove-orphans
    echo Контейнеры и тома удалены
    goto :eof