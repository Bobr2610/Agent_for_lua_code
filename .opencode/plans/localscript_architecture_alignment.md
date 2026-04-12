# Plan: Aligning LocalScript Agent Architecture to cmw-rag Pattern

## Analysis Summary

**Reference Project:** cmw-rag (https://deepwiki.com/arterm-sedov/cmw-rag)

**Current State:** LocalScript agent already has a working agentic architecture with:
- AgentOrchestrator (workflow orchestration)
- Multiple sub-components (intent_analyzer, clarification_manager, retriever, etc.)
- Validation orchestrator
- FastAPI endpoints

**Target State:** Align to cmw-rag architecture with enhanced features.

---

## Gap Analysis

| cmw-rag Component | Current LocalScript | Gap |
|-------------------|---------------------|-----|
| SGR Planning (schema-guided request) | intent_analyzer | Add structured schema output with dynamic categories |
| Multi-provider LLM Manager | code_generator | Add abstraction layer with fallback support |
| Context Management (AgentContext) | session_store + context_compactor | Add token tracking middleware |
| Tool Result Compression | context_compactor | Enhance with budget thresholds |
| Model Fallback Strategies | None | Add automatic fallback on budget exhaustion |
| RAGRetriever | retriever | Enhance with multi-vector search + reranking |
| PlatformConnector | None | Not needed for LocalScript |
| Configuration via YAML | config.py | Add cmw_platform.yaml style configs |

---

## Implementation Plan

### Phase 1: Architecture Alignment

1. **Rename folders to match cmw-rag convention**
   - `agent/` → `rag_engine/` (or keep as `agent/` for domain clarity)
   - Keep `api/`, `validator/`, `kb/`, `tools/`

2. **Create llm/ folder with:**
   - `llm_manager.py` - Multi-provider LLM interface
   - `prompts.py` - Prompt templates
   - `schemas.py` - Pydantic schemas for SGR/SRP
   - `fallback.py` - Model fallback strategies

3. **Create tools/ folder** (move from root tools/)
   - `analyse_user_request.py` - SGR tool
   - `generate_resolution_plan.py` - SRP tool
   - Keep existing `retrieval_eval.py`

### Phase 2: Core Components Implementation

4. **SGR Planning Tool** (`rag_engine/tools/analyse_user_request.py`)
   - Pydantic schema with dynamic category enums
   - Categories: CODE_GENERATION, DATA_TRANSFORM, TIME_CONVERT, etc.
   - Fields: user_intent, category, ambiguity_score, clarification_questions

5. **LLM Manager** (`rag_engine/llm/llm_manager.py`)
   - Multi-provider: Ollama (primary), OpenAI (fallback), Anthropic (fallback)
   - Structured output via Pydantic
   - Streaming support

6. **Context Management** (`rag_engine/utils/context_tracker.py`)
   - AgentContext with token tracking
   - Middleware: update_context_budget(), compress_tool_results()
   - Thresholds: 90% pre-agent, 85% tool results, 80% memory

7. **RAG Retriever Enhancement** (`rag_engine/retrieval/retriever.py`)
   - Multi-query retrieval
   - Reranking support
   - Article reconstruction

### Phase 3: Agent Integration

8. **Enhance AgentOrchestrator with SGR pipeline:**
   - Execute `analyse_user_request` tool first
   - Extract category and search queries
   - Route to appropriate subagent

9. **Refine SubagentLayer:**
   - Explorer (retrieval)
   - Generator (code generation)
   - Validator (syntax check, tests)
   - Refiner (iteration loop)

### Phase 4: Configuration & Deployment

10. **Configuration System:**
    - `config/models.yaml` - Model metadata
    - `config/lua_tasks.yaml` - Task categories
    - Keep `.env` for secrets

11. **Deployment Modes:**
    - FastAPI (existing)
    - Gradio UI (existing)
    - Docker-compose ready

---

## Phase 2: Server-Side Agent Architecture (cmw-rag style)

Following cmw-rag architecture patterns, creating full server-side agent system with:

### New Components
- `rag_engine/` - Main agent engine (mirroring cmw-rag structure)
- LangChain-style agent with tools
- Middleware pipeline for token budgeting
- RAGRetriever with multi-vector search
- AgentChatHandler for orchestration
- REST API + Gradio UI

### Architecture
```
rag_engine/
├── api/
│   └── app.py          # Main FastAPI app with Gradio
├── llm/
│   ├── llm_manager.py  # Multi-provider LLM interface
│   ├── agent_factory.py # Agent creation factory
│   ├── prompts.py      # Prompt templates
│   ├── schemas.py      # Pydantic schemas
│   └── compression.py  # Context compression
├── tools/
│   ├── __init__.py     # Tool registry
│   ├── retrieve_context.py  # RAG retrieval tool
│   ├── analyse_user_request.py  # SGR planning
│   └── generate_resolution_plan.py  # SRP generation
├── retrieval/
│   ├── retriever.py    # RAGRetriever
│   ├── embedder.py     # Embedding providers
│   └── reranker.py     # Reranking
├── storage/
│   └── vector_store.py # ChromaDB wrapper
├── utils/
│   ├── context_tracker.py # AgentContext
│   └── conversation_store.py # Memory
├── config/
│   ├── settings.py    # Pydantic settings
│   └── model_registry.py # Model configs
└── cmw_platform/       # (not needed for LocalScript)
```

### Completed
- ✅ Created comprehensive plan document
- ✅ Implemented `llm/llm_manager.py` - Multi-provider LLM interface (Ollama + OpenAI fallback)
- ✅ Implemented `llm/schemas.py` - Pydantic schemas (SGRPlanResult, SRPResult, etc.)
- ✅ Implemented `llm/prompts.py` - Prompt templates (SGR, SRP, Code Generation, Validation, Refinement)
- ✅ Implemented `llm/tools/analyse_user_request.py` - SGR tool with category detection
- ✅ Implemented `utils/context_tracker.py` - Token tracking, budget management, compression
- ✅ Implemented `llm/fallback.py` - Model fallback strategies
- ✅ Created `config/lua_tasks.yaml` - Task categories and clarification templates
- ✅ Created `config/models.yaml` - Model configurations and constraints
- ✅ Created `llm/tools/__init__.py`
- ✅ All modules tested and imported successfully

### Integration Status
The new components are ready to be integrated into the orchestrator. The key integration points are:

1. **SGR Planning**: Replace or enhance `intent_analyzer` with `AnalyseUserRequestTool`
2. **Context Management**: Wrap orchestrator execution with `AgentContext` from `utils/context_tracker.py`
3. **Fallback**: Use `ModelFallbackManager` in `CodeGenerator` for automatic failover

### Pending
- [ ] Integrate SGR tool into orchestrator
- [ ] Integrate context tracking into orchestrator  
- [ ] Enhance existing components to use new llm manager
- [ ] Run tests to verify integration

```
MTS_True_Tech/
├── api/                    # FastAPI endpoints
│   ├── main.py
│   ├── routes_generate.py
│   └── schemas.py
├── agent/                  # Core orchestration (renamed from rag_engine)
│   ├── orchestrator.py    # AgentOrchestrator
│   ├── session_store.py   # Session management
│   ├── config.py         # Settings
│   └── components/
│       ├── intent_analyzer.py   # → tools/analyse_user_request.py
│       ├── code_generator.py    # → llm/llm_manager.py
│       ├── retriever.py         # → retrieval/retriever.py
│       ├── validation_orchestrator.py
│       ├── clarification_manager.py
│       ├── refinement_engine.py
│       └── ...
├── llm/                   # NEW - LLM management
│   ├── llm_manager.py    # Multi-provider interface
│   ├── prompts.py        # Prompt templates
│   ├── schemas.py        # Pydantic schemas (SGR/SRP)
│   └── fallback.py       # Fallback strategies
├── retrieval/             # NEW - RAG retrieval system
│   ├── retriever.py      # Multi-vector search
│   ├── embeddings.py     # Embedding providers
│   └── reranker.py        # Reranking
├── utils/                # NEW - Utilities
│   └── context_tracker.py # Token tracking
├── kb/                   # Knowledge base
│   ├── ingest.py
│   └── vector_store/
├── validator/            # Lua validation
│   └── runners/
├── tools/                # Agent tools
│   └── retrieval_eval.py
├── tests/                # Unit tests
├── config/               # NEW - YAML configs
│   ├── models.yaml
│   └── lua_tasks.yaml
└── ui/                   # Web UI
    └── app.py
```

---

## Key Implementation Details

### SGR Schema (from cmw-rag)
```python
class SGRPlanResult(BaseModel):
    user_intent: str          # 10-100 words
    category: CategoryEnum   # Dynamic from YAML
    ambiguity_score: float   # 0.0-1.0
    clarification_questions: list[str]
    action: Literal["PROCEED", "ASK_CLARIFICATION", "DECLINE"]
```

### Context Budget Thresholds
- Pre-agent: 90% → fallback to larger model
- Tool results: 85% → proportional compression
- Conversation: 80% → history summarization

### Task Categories (from Public Selection)
1. LAST_ELEMENT - Get last element of array
2. COUNTER - Increment counter
3. CLEANUP_VARS - Clean specific variables
4. ISO8601_CONVERT - Date/time to ISO 8601
5. TYPE_CHECK - Data type validation
6. ARRAY_FILTER - Filter array elements
7. CODE_COMPLETION - Add to existing code
8. TIME_CONVERT - Time format conversion

---

## References
- cmw-rag DeepWiki: https://deepwiki.com/arterm-sedov/cmw-rag
- Task.md requirements: See Documentation/References/Task.md
- Public selection examples: See Documentation/Публичная_выборка_LocalScript.md