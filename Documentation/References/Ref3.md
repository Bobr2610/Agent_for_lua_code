# Локальный хостинг моделей с `cmw-vllm`

`cmw-vllm` — это утилита управления сервером [vLLM](https://github.com/vllm-project/vllm), которая упрощает запуск LLM-моделей локально с OpenAI-совместимым API.

---

## Требования

- Linux + NVIDIA GPU (оптимизировано под 48 ГБ VRAM: RTX 4090, A6000)
- Python 3.10+
- CUDA toolkit
- ~50 ГБ свободного места на диске [1](#0-0) 

---

## Установка

```bash
git clone https://github.com/arterm-sedov/cmw-vllm.git
cd cmw-vllm
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
``` [2](#0-1) 

---

## Быстрый старт (5 шагов)

### 1. Проверка окружения
```bash
cmw-vllm setup
```
Проверяет vLLM, GPU и зависимости. [3](#0-2) 

### 2. Скачать модель
```bash
cmw-vllm download Qwen/Qwen3-30B-A3B-Instruct-2507
``` [4](#0-3) 

### 3. Запустить сервер
```bash
cmw-vllm start --model Qwen/Qwen3-30B-A3B-Instruct-2507 --port 8000
```
Сервер запускается в фоне и предоставляет OpenAI-совместимый API на `http://localhost:8000`. [5](#0-4) 

### 4. Проверить статус
```bash
cmw-vllm status
cmw-vllm status --test-inference   # тест реального запроса
``` [6](#0-5) 

### 5. Остановить сервер
```bash
cmw-vllm stop
```

---

## Конфигурация через `.env`

```bash
cp .env.example .env
```

Ключевые переменные:

| Переменная | По умолчанию | Описание |
|---|---|---|
| `VLLM_MODEL` | `openai/gpt-oss-20b` | ID модели на HuggingFace |
| `VLLM_PORT` | `8000` | Порт сервера |
| `VLLM_MAX_MODEL_LEN` | `40000` | Макс. длина контекста |
| `VLLM_GPU_MEMORY_UTILIZATION` | `0.8` | Доля VRAM |
| `VLLM_TOOL_CALL_PARSER` | `hermes` | Парсер function calling | [7](#0-6) 

---

## Поддерживаемые типы моделей

### LLM (генерация текста)
- `Qwen/Qwen3-30B-A3B-Instruct-2507`
- `mistralai/Ministral-3-14B-Instruct-2512`
- `ai-sage/GigaChat3-10B-A1.8B-bf16` (русскоязычная)

### Embedding-модели
```bash
cmw-vllm start --model Qwen/Qwen3-Embedding-0.6B --port 8100
```

### Reranker-модели
```bash
cmw-vllm start --model BAAI/bge-reranker-v2-m3 --port 8101
```

### Guard/модерация
```bash
cmw-vllm start --model Qwen/Qwen3Guard-Gen-0.6B --port 8105
``` [8](#0-7) 

---

## Мульти-модельный деплой

Можно запускать несколько моделей одновременно на разных портах:

```bash
cmw-vllm start --model Qwen/Qwen3-Embedding-0.6B --port 8100 &
cmw-vllm start --model Qwen/Qwen3-Reranker-0.6B --port 8101 &
cmw-vllm start --model Qwen/Qwen3Guard-Gen-0.6B --port 8105 &
```

Три pooling-модели вместе занимают ~10–15 ГБ VRAM. [9](#0-8) 

---

## Как это работает внутри

```mermaid
graph TD
    "CLI (cmw-vllm start)" --> "ServerConfig (загружает .env + реестр моделей)"
    "ServerConfig (загружает .env + реестр моделей)" --> "VLLMServerManager"
    "VLLMServerManager" --> "vllm_wrapper.py (subprocess)"
    "vllm_wrapper.py (subprocess)" --> "vLLM API Server (OpenAI-совместимый)"
``` [10](#0-9) 

---

## Интеграция с другими сервисами

После запуска сервер доступен как стандартный OpenAI API:

```bash
# В .env вашего приложения
DEFAULT_LLM_PROVIDER=vllm
VLLM_BASE_URL=http://localhost:8000/v1
VLLM_API_KEY=EMPTY
``` [11](#0-10) 

---

Подробнее по темам — в wiki-разделах: **[Getting Started (1.1)]**, **[CLI Reference (2)]**, **[Configuration System (3)]**, **[Multi-Model Deployment (8)]**.

### Citations

**File:** docs/installation.md (L5-8)
```markdown
- Python >= 3.10
- CUDA-capable GPU (recommended, but CPU mode is supported)
- CUDA toolkit (for GPU support)
- At least 50GB free disk space (for model storage)
```

**File:** README.md (L24-34)
```markdown
```bash
# Clone repository
git clone https://github.com/your-org/cmw-vllm.git
cd cmw-vllm

# Install
pip install -e .

# Or install from git
pip install git+https://github.com/your-org/cmw-vllm.git
```
```

**File:** README.md (L38-47)
```markdown
### 1. Setup

```bash
cmw-vllm setup
```

This verifies:
- vLLM installation
- GPU availability
- Required dependencies
```

**File:** README.md (L49-57)
```markdown
### 2. Download Model

```bash
# Download Qwen3-30B-A3B-Instruct-2507 (default)
cmw-vllm download

# Or specify a different model
cmw-vllm download Qwen/Qwen3-30B-A3B-Instruct-2507
```
```

**File:** README.md (L59-67)
```markdown
### 3. Start Server

```bash
# Start with default configuration
cmw-vllm start

# Or customize
cmw-vllm start --model Qwen/Qwen3-30B-A3B-Instruct-2507 --port 8000
```
```

**File:** README.md (L69-80)
```markdown
### 4. Check Status

```bash
# Check if server is running
cmw-vllm status

# Test inference
cmw-vllm status --test-inference

# Get detailed information
cmw-vllm info
```
```

**File:** README.md (L88-96)
```markdown
## Configuration

Configuration is done via environment variables. Create a `.env` file from the example:

```bash
cp .env.example .env
```

**Important:** `.env.example` is the authoritative source of truth for all configuration options. The sections below document only the most commonly used variables. See `.env.example` for complete documentation with inline comments.
```

**File:** README.md (L98-107)
```markdown
### Core Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `VLLM_MODEL` | `openai/gpt-oss-20b` | Model identifier (HuggingFace model ID) |
| `VLLM_PORT` | `8000` | Server port |
| `VLLM_HOST` | `0.0.0.0` | Server host address |
| `VLLM_MAX_MODEL_LEN` | `40000` | Maximum sequence length |
| `VLLM_GPU_MEMORY_UTILIZATION` | `0.8` | GPU memory usage (0.0-1.0) |
| `VLLM_TRUST_REMOTE_CODE` | `false` | Required for some custom tokenizers |
```

**File:** README.md (L154-199)
```markdown
## Supported Models

cmw-vllm supports various model types with optimized configurations:

### LLM Models (Generation)
- `Qwen/Qwen3-30B-A3B-Instruct-2507` - Qwen3 30B Mixture of Experts
- `openai/gpt-oss-20b` - OpenAI GPT OSS 20B
- `mistralai/Ministral-3-14B-Instruct-2512` - Mistral Ministral-3 14B
- `ai-sage/GigaChat3-10B-A1.8B-bf16` - Russian GigaChat3 MoE
- `cerebras/Qwen3-Coder-REAP-25B-A3B` - Qwen3 Coder code-specialized

### Embedding Models (Pooling)

**Note:** vLLM's pooling runner supports models with **last-token pooling** (causal LMs like Qwen3). Models requiring **CLS pooling** (T5-based like FRIDA) are not supported and should use cmw-mosec instead.

Supported:
- `Qwen/Qwen3-Embedding-0.6B` - Qwen3 lightweight embedding (1024 dim, 119+ languages, MRL)
- `Qwen/Qwen3-Embedding-4B` - Qwen3 medium embedding (2560 dim, 119+ languages, MRL)
- `Qwen/Qwen3-Embedding-8B` - Qwen3 large embedding (4096 dim, 119+ languages, MRL)

### Reranker Models (Pooling)
- `Qwen/Qwen3-Reranker-0.6B` - Qwen3 cross-encoder reranker
- `BAAI/bge-reranker-v2-m3` - Multilingual reranker (100+ languages)
- `DiTy/cross-encoder-russian-msmarco` - Russian reranker for MS MARCO

### Guard/Moderator Models (Pooling)
- `Qwen/Qwen3Guard-Gen-0.6B` - Safety moderation model for 119 languages, classifies outputs as Safe, Unsafe, or Controversial

### Starting Embedding/Reranker/Guard Servers

```bash
# Start embedding server
cmw-vllm start --model Qwen/Qwen3-Embedding-0.6B --port 8100

# Start reranker server
cmw-vllm start --model Qwen/Qwen3-Reranker-0.6B --port 8101
cmw-vllm start --model BAAI/bge-reranker-v2-m3 --port 8102

# Start guard/moderation server
cmw-vllm start --model Qwen/Qwen3Guard-Gen-0.6B --port 8105
```

Embedding, reranker, and guard models use vLLM's pooling runner (`--runner pooling`) with appropriate tasks:
- `--task embed` for embedding models
- `--task score` for reranker models
- `--task classify` for guard/moderator models
```

**File:** README.md (L253-291)
```markdown
## Multi-Model Deployment

cmw-vllm supports running multiple pooling models (embedding, reranker, guard) simultaneously using separate vLLM instances.

### Running Models Simultaneously

```bash
# Start embedding server (port 8100)
cmw-vllm start --model Qwen/Qwen3-Embedding-0.6B --port 8100 &

# Start reranker server (port 8101)
cmw-vllm start --model Qwen/Qwen3-Reranker-0.6B --port 8101 &

# Start guard/moderation server (port 8105)
cmw-vllm start --model Qwen/Qwen3Guard-Gen-0.6B --port 8105 &
```

### VRAM Management

**Model sizes and requirements:**

| Model Type | Example | Model Size | KV Cache | Context Window | vLLM Overhead | Total VRAM |
|------------|---------|-----------|----------|----------------|---------------|-----------|
| Embedding | Qwen3-0.6B | 1.2 GB | 1-2 GB | 32K | 1-2 GB | ~4-6 GB |
| Reranker | Qwen3-0.6B | 1.2 GB | 0.5-1 GB | 32K | 1-2 GB | ~3-5 GB |
| Reranker | BGE-M3 | 2.5 GB | 0.5-1 GB | 8K | 1-2 GB | ~4-5 GB |
| Guard | Qwen3Guard | 0.8 GB | 0.5-1 GB | 32K | 1-2 GB | ~3-4 GB |
| Embedding | FRIDA | 1.0 GB | 0.5-1 GB | 512 | 1-2 GB | ~3-4 GB |

**VRAM estimates for common pooling model combinations:**

| Embedder | Reranker | Guard | Total VRAM (approx) |
|----------|----------|-------|-------------------|
| Qwen3-0.6B | Qwen3-0.6B | Qwen3Guard | ~10-15 GB |
| Qwen3-0.6B | BGE-M3 | Qwen3Guard | ~11-16 GB |
| FRIDA | DiTy | Qwen3Guard | ~8-12 GB |

**48GB GPU recommendations:**
- Pooling-only: 3 models easily fit (~10-15 GB)
```

**File:** README.md (L394-406)
```markdown
## Integration with cmw-rag

To use vLLM with `cmw-rag`, configure it as a provider:

```bash
# In cmw-rag/.env
DEFAULT_LLM_PROVIDER=vllm
DEFAULT_MODEL=Qwen/Qwen3-30B-A3B-Instruct-2507
VLLM_BASE_URL=http://localhost:8000/v1
VLLM_API_KEY=EMPTY
```

Then `cmw-rag` will connect to the vLLM server via HTTP (OpenAI-compatible API).
```
