# LocalScript Agent Architecture (cmw-rag Style)

## 1. System Overview

**Purpose:** Local AI agent system for generating Lua code in LowCode environment without external LLM vendors.

**Key Requirements:**
- 100% local execution (Ollama + lightweight models)
- GPU ≤8GB VRAM constraint
- Iterative refinement with validation
- Bilingual (Russian/English)
- No external API calls in runtime

## 2. Architecture Layers

```
┌─────────────────────────────────────────────────────────────┐
│                     PRESENTATION LAYER                       │
│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐ │
│  │  FastAPI REST   │  │  Gradio Web UI  │  │  WebSocket   │ │
│  │  /api/generate  │  │   :7860/chat    │  │   Streaming  │ │
│  └────────┬────────┘  └────────┬────────┘  └──────┬───────┘ │
└───────────┼──────────────────────┼──────────────────┼─────────┘
            │                      │                  │
            ▼                      ▼                  ▼
┌─────────────────────────────────────────────────────────────┐
│                    APPLICATION LAYER                         │
│  ┌─────────────────────────────────────────────────────────┐│
│  │              AgentChatHandler (orchestrator)             ││
│  │   - Session management                                   ││
│  │   - Event streaming (SSE)                                ││
│  │   - History management                                   ││
│  └─────────────────────────────────────────────────────────┘│
└───────────┬──────────────────────┬──────────────────┬─────────┘
            │                      │                  │
            ▼                      ▼                  ▼
┌─────────────────────────────────────────────────────────────┐
│                      AGENT LAYER                             │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────┐ │
│  │   SGR Tool   │  │  SubAgent    │  │   Refinement Loop  │ │
│  │(analyze_req) │  │   Layer      │  │  (validate→refine) │ │
│  └──────┬───────┘  └──────┬───────┘  └─────────┬──────────┘ │
└─────────┼─────────────────┼───────────────────┼────────────┘
          │                 │                   │
          ▼                 ▼                   ▼
┌─────────────────────────────────────────────────────────────┐
│                     CORE ENGINE LAYER                        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  LLMManager │  │   Retriever │  │  ValidationOrchestr │  │
│  │  (Ollama)   │  │  (RAG+KB)   │  │  (luacheck+luac)    │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
            │                 │                   │
            ▼                 ▼                   ▼
┌─────────────────────────────────────────────────────────────┐
│                      DATA LAYER                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   Session   │  │  Vector DB  │  │   Knowledge Base    │  │
│  │   Store     │  │  (Qdrant)   │  │   (Lua templates)   │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 3. Core Components

### 3.1 LLMManager (`llm/llm_manager.py`)

**Purpose:** Unified multi-provider LLM interface with fallback support.

**Architecture:**
```
┌─────────────────┐
│   LLMManager    │  ← Public API
└────────┬────────┘
         │
    ┌────┴────┐
    ▼         ▼
┌───────┐ ┌───────┐
│Ollama │ │Fallback│  (extensible)
│Provider│ │Provider│
└───────┘ └───────┘
```

**Features:**
- Primary: Ollama (local)
- Fallback: OpenAI-compatible API
- Streaming support
- Retry logic with exponential backoff
- Token counting

**Configuration (from `.env`):**
```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5-coder:3b
OLLAMA_NUM_CTX=4096
OLLAMA_NUM_PREDICT=256
OLLAMA_TIMEOUT_SEC=120
```

### 3.2 RAGRetriever (`kb/retriever/`)

**Purpose:** Retrieve relevant Lua code examples from knowledge base.

**Pipeline:**
```
User Prompt → Query Embedding → Vector Search → Reranking → Examples
```

**Components:**
- `Embedder`: sentence-transformers (multilingual)
- `VectorStore`: Qdrant (local)
- `Reranker`: cross-encoder (optional)

**Features:**
- Multi-query retrieval (expand query synonyms)
- Score threshold filtering
- Top-K examples with metadata
- Fallback to keyword search

### 3.3 SGR Planning Tool (`llm/tools/analyse_user_request.py`)

**Purpose:** Structured analysis of user request before code generation.

**Schema (Pydantic):**
```python
class SGRPlanResult(BaseModel):
    user_intent: str           # 10-100 words
    category: TaskCategory     # LAST_ELEMENT, COUNTER, etc.
    ambiguity_score: float    # 0.0-1.0
    clarification_questions: list[str]
    knowledge_base_queries: list[str]
    action: Literal["PROCEED", "ASK_CLARIFICATION", "DECLINE"]
```

**Task Categories (from `config/lua_tasks.yaml`):**
- `LAST_ELEMENT` - Get last array element
- `COUNTER` - Increment counter
- `CLEANUP_VARS` - Clean specific variables
- `ISO8601_CONVERT` - Date/time to ISO 8601
- `TYPE_CHECK` - Data type validation
- `ARRAY_FILTER` - Filter array elements
- `CODE_COMPLETION` - Add to existing code
- `TIME_CONVERT` - Time format conversion

### 3.4 Subagent Layer (`agent/components/subagent_layer.py`)

**Purpose:** Role-separated execution units.

```
┌─────────────┐
│   Explorer  │  → Retrieve examples from KB
├─────────────┤
│   Generator │  → Generate Lua code
├─────────────┤
│  Validator  │  → Syntax + static analysis
├─────────────┤
│   Refiner   │  → Iterative improvement
└─────────────┘
```

### 3.5 AgentContext (`utils/context_tracker.py`)

**Purpose:** Token tracking and budget management.

**Thresholds:**
- Pre-agent: 90% → fallback to larger model
- Tool results: 85% → proportional compression
- Conversation: 80% → history summarization

**Middleware:**
- `update_context_budget()`: Before each LLM call
- `compress_tool_results()`: Before final LLM call
- `ToolBudgetMiddleware`: Before each tool call

### 3.6 Validation Orchestrator (`validator/`)

**Purpose:** Verify generated Lua code correctness.

**Layers:**
1. **Syntax** (`luac -p`) - Lua parser
2. **Static** (`luacheck`) - Linter with custom rules
3. **Policy** - LowCode restrictions (no `io.*`, `os.*`, etc.)

## 4. Request Lifecycle

```
┌────────────────────────────────────────────────────────────┐
│                     REQUEST LIFECYCLE                        │
└────────────────────────────────────────────────────────────┘

  1. HTTP Request
        │
        ▼
  2. Session Load/Create
        │
        ▼
  3. SGR Planning (forced tool call)
        │  → analyse_user_request
        ▼
  4. Intent Analysis + Category Detection
        │  → TaskCategory enum
        ▼
  5. Explorer Agent (retrieval)
        │  → RAGRetriever.top_k()
        ▼
  6. Generator Agent (code generation)
        │  → LLMManager.generate()
        ▼
  7. Validator Agent (syntax + policy)
        │  → ValidationOrchestrator
        ▼
  8. Refinement Loop (if invalid)
        │  → max 3 iterations
        ▼
  9. Response Formatting
        │  → LowCode JSON string
        ▼
 10. SSE Stream Response
```

## 5. Data Flow

```
User: "Из последнего массива email получи последний"

┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Normalizer │────▶│   Intent    │────▶│   SGR Tool  │
│  (RU→EN)    │     │  Analyzer   │     │  (Category) │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                                │
                                                ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Retriever │◀────│   Explorer  │────▶│   Generator │
│  (RAG+KB)  │     │  (examples) │     │  (LLM call) │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                                │
                                                ▼
                                         ┌─────────────┐
                                         │  Validator │
                                         │ (luacheck) │
                                         └──────┬──────┘
                                                │
                     ┌─────────────┐     ┌──────▼──────┐
                     │   Valid?    │────▶│ Refinement  │
                     └─────────────┘     │   (loop)    │
                                         └──────┬──────┘
                                                │
                                                ▼
                                         ┌─────────────┐
                                         │  Formatter  │
                                         │ (JSON Lua)  │
                                         └─────────────┘
```

## 6. Component Map

| cmw-rag Component | LocalScript Component | File Location |
|-------------------|----------------------|---------------|
| LLMManager | CodeGenerator + LLMManager | `llm/llm_manager.py` |
| RAGRetriever | Retriever | `agent/components/retriever.py` |
| ChromaStore | QdrantClient | `kb/vector_store/qdrant_client.py` |
| SGR Tool | IntentAnalyzer + SGR Tool | `llm/tools/analyse_user_request.py` |
| AgentFactory | SubagentLayer | `agent/components/subagent_layer.py` |
| AgentContext | SessionStore + ContextCompactor | `agent/session_store.py` |
| PlatformConnector | N/A | - |
| Prompts | Prompts | `llm/prompts.py` |
| Schemas | Schemas | `llm/schemas.py` |
| Compression | ContextCompactor | `agent/components/context_compactor.py` |

## 7. API Endpoints

### 7.1 REST API (`api/main.py`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/generate` | Generate Lua code |
| GET | `/api/health` | Health check |
| GET | `/api/sessions/{id}` | Get session |
| DELETE | `/api/sessions/{id}` | Delete session |

### 7.2 WebSocket (`api/main.py`)

| Event | Direction | Description |
|-------|-----------|-------------|
| `generate` | Client→Server | Start generation |
| `response.delta` | Server→Client | Streaming chunk |
| `response.final` | Server→Client | Final response |
| `validation.updated` | Server→Client | Validation status |
| `phase.*` | Server→Client | Phase events |

### 7.3 Gradio UI (`ui/app.py`)

- URL: `http://localhost:7860`
- Features: Chat, history, examples

## 8. Configuration Files

### 8.1 `config/models.yaml`

```yaml
models:
  ollama:
    default: qwen2.5-coder:3b
    fallback:
      - codellama:7b
      - mistral:7b
    constraints:
      max_vram_gb: 8
      quantization: q4_K_M
```

### 8.2 `config/lua_tasks.yaml`

```yaml
categories:
  LAST_ELEMENT:
    description: "Get last element of array"
    examples: 5
    max_code_lines: 10
  
  COUNTER:
    description: "Increment counter"
    examples: 5
    
clarification:
  template: "Clarify_{category}"
  max_questions: 3
```

### 8.3 Environment (`.env`)

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5-coder:3b
OLLAMA_NUM_CTX=4096
OLLAMA_NUM_PREDICT=256
OLLAMA_BATCH=1
OLLAMA_PARALLEL=1

QDRANT_HOST=localhost
QDRANT_PORT=6333

EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-mpnet

LOG_LEVEL=INFO
```

## 9. Deployment

### 9.1 Docker Compose

```yaml
services:
  localscript-agent:
    build: .
    ports:
      - "7860:7860"
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./kb:/app/kb
    environment:
      - OLLAMA_BASE_URL=http://host.docker.internal:11434

  qdrant:
    image: qdrant/qdrant:v1.7.0
    ports:
      - "6333:6333"
    volumes:
      - ./data/qdrant:/qdrant/storage
```

### 9.2 Single-Command Launch

```bash
# Full stack
docker-compose up --build -d

# Or with Ollama on host
docker-compose up -d
```

## 10. Key Design Patterns

### 10.1 Middleware Pipeline

```python
# Before each LLM call
middleware_chain = [
    update_context_budget,
    compress_tool_results,
]
```

### 10.2 Forced Tool Execution

```python
# SGR tool always executes first
agent = create_agent(tool_choice="analyse_user_request")
```

### 10.3 Model Fallback

```python
# On context exhaustion → switch model
if budget > 0.9:
    fallback_manager.switch_to_larger_model()
```

### 10.4 Iterative Refinement

```python
max_iterations = 3
for i in range(max_iterations):
    if validation_passed:
        break
    code = refiner.refine(code, errors)
```

## 11. Security & Constraints

### 11.1 Model Constraints
- Max VRAM: 8GB
- Quantization: Q4_K_M or Q5_K_S
- Context: 4096 tokens
- Max predict: 256 tokens

### 11.2 Policy Restrictions (Lua)
- No `io.*` (file I/O)
- No `os.*` (system calls)
- No `require` (module loading)
- No `loadstring` / `load`
- Only `_utils.array.new()` for arrays

### 11.3 No External Calls
- 100% local execution
- No OpenAI/Anthropic API
- No cloud services

## 12. Testing Strategy

### 12.1 Unit Tests
- `tests/test_retriever.py` - RAG retrieval
- `tests/test_orchestrator.py` - Workflow
- `tests/test_llm_manager.py` - LLM interface
- `tests/test_schemas.py` - Validation schemas

### 12.2 Integration Tests
- `tests/test_routes_generate.py` - API endpoints
- `tests/test_public_examples.py` - Public selection

### 12.3 Run Commands
```bash
pytest                           # All tests
pytest tests/test_routes_generate.py  # Specific file
pytest --cov=. --cov-report=term-missing  # Coverage
```

## 13. File Structure

```
MTS_True_Tech/
├── api/
│   ├── main.py              # FastAPI app
│   ├── routes_generate.py   # Generate endpoint
│   └── schemas.py           # Request/response schemas
│
├── agent/
│   ├── orchestrator.py      # Main agent orchestrator
│   ├── session_store.py     # Session management
│   ├── config.py           # Settings
│   └── components/
│       ├── subagent_layer.py     # Subagents (explorer/generator/validator)
│       ├── retriever.py          # RAG retrieval
│       ├── code_generator.py     # LLM wrapper
│       ├── intent_analyzer.py   # Intent detection
│       ├── clarification_manager.py
│       ├── refinement_engine.py
│       ├── validation_orchestrator.py
│       ├── lowcode_contract.py   # JSON string formatting
│       └── response_formatter.py
│
├── llm/
│   ├── llm_manager.py       # Multi-provider LLM
│   ├── prompts.py          # Prompt templates
│   ├── schemas.py          # Pydantic schemas
│   ├── fallback.py         # Model fallback
│   └── tools/
│       ├── __init__.py
│       └── analyse_user_request.py  # SGR tool
│
├── kb/
│   ├── vector_store/
│   │   └── qdrant_client.py
│   ├── templates/           # Lua code examples
│   ├── retriever/
│   │   ├── synonyms.json
│   │   └── ignore_dirs.txt
│   └── ingest.py           # KB indexing
│
├── validator/
│   ├── validator_service.py
│   └── runners/
│       ├── run_luacheck.py
│       └── run_luac.py
│
├── utils/
│   └── context_tracker.py  # Token tracking
│
├── config/
│   ├── models.yaml
│   └── lua_tasks.yaml
│
├── ui/
│   └── app.py              # Gradio UI
│
├── tests/                  # Test suite
│
├── docker-compose.yml
├── Dockerfile
└── README.md
```

## 14. Summary

This architecture follows cmw-rag patterns adapted for LocalScript:

1. **SGR Planning**: Forced tool execution for structured analysis
2. **Subagent Layer**: Explorer/Generator/Validator/Refiner roles
3. **LLM Manager**: Ollama with fallback support
4. **RAG Retrieval**: Multi-query with knowledge base examples
5. **Validation**: Syntax + policy enforcement
6. **Middleware**: Token budget management
7. **Streaming**: Real-time SSE response
8. **100% Local**: No external API dependencies