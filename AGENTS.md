# Agent Guide for LocalScript Agent (MTS True Tech)

This document provides essential commands, code style guidelines, and development rules for agents working in this repository.

Plan: lean, dry, minimal, abstract, non-breaking, brilliant, genius code. Deduplicated reusable code following best practices in TDD, SDD, Python, 12-factor agents, FastAPI, and 12-factor software.

## 🛠️ Build, Lint & Test Commands

### 1. Environment Setup
Always ensure the virtual environment is activated before running commands.
- **Linux (native):** `source .venv/bin/activate`
- **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
- **Install Dependencies:** `pip install -r requirements.txt`
- **Download spaCy model (recommended):** `python -m spacy download ru_core_news_md`

### 2. Testing
Use `pytest` for testing.
- **Run all tests:**
  ```bash
  pytest
  ```
- **Run a specific test file:**
  ```bash
  pytest tests/test_routes_generate.py
  ```
- **Run a specific test function:**
  ```bash
  pytest tests/test_retriever.py::TestRetriever.test_hybrid_retrieval
  ```
- **Run with coverage:**
  ```bash
  pytest --cov=. --cov-report=term-missing
  ```

### 3. Test Practices

Following industry best practices from Google Test Primer and IBM Unit Testing Guidelines:

#### Test Behavior, Not Implementation

**Core Principles:**

- Start with test suite before doing the feature itself.
- Tests should validate what code **does**, not **how** it does it.

**❌ BAD - Testing implementation details:**
```python
# Over-specifying internal calls and wire format
def test_infinity_embeddings_implementation_details(mocker):
    mock_post = mocker.patch("agent.core.code_generator.httpx.Client.post")
    client = InfinityEmbeddingClient(config=load_embedding_config("infinity_qwen3_8b"))

    client.embed("hello world")

    mock_post.assert_called_once_with(
        "http://localhost:8000/v1/embeddings",  # Hardcoded internal URL
        json={"input": "hello world"},          # Internal wire format
    )
```

**✅ GOOD - Testing behavior:**
```python
# Verifying observable behavior and public contract
def test_infinity_embeddings_returns_vector_of_expected_size(infinity_client):
    vector = infinity_client.embed("hello world")

    assert isinstance(vector, list)
    assert len(vector) == infinity_client.dim  # Publicly-documented contract
    assert all(isinstance(x, float) for x in vector)
```

**Key Guidelines:**

1. **Test Outcomes, Not Mechanisms**
   - Test that a feature works correctly
   - Don't test internal function calls or implementation paths
   - Example: Test that config returns a valid server endpoint, not which port is used

2. **Avoid Hardcoded Values**
   - Don't assert on specific ports, paths, or internal states
   - Assert on functional requirements and valid patterns
   - Example: Assert endpoint is a valid URL, not "http://localhost:8000"

3. **Test Behavior Contracts**
   - Define what the function should do (inputs → outputs)
   - Test the contract, not the implementation
   - Example: "Given a query, return relevant articles" not "call vector_search()"

4. **Use Mocks Judiciously**
   - Mock external dependencies (databases, APIs)
   - Don't mock internal implementation details
   - Example: Mock ChromaDB client, not internal collection.get()

5. **Test Real Scenarios**
   - Test user-facing behavior
   - Test edge cases and error handling
   - Example: Test "no results found" scenario, not "empty list returned"

**Benefits of Testing Behavior:**
- ✅ Tests remain valid when implementation changes
- ✅ Tests document intended functionality
- ✅ Easier to refactor code without breaking tests
- ✅ Tests serve as specifications

**References:**
- [Google Test Primer](https://google.github.io/googletest/primer.html)
- [IBM Unit Testing Best Practices](https://www.ibm.com/think/insights/unit-testing-best-practices)

#### Integration Tests

For endpoints, test actual HTTP requests (e.g., using `httpx` or `TestClient`):
```bash
pytest -m "not slow"  # Run fast unit tests only
pytest -m integration   # Run integration tests only
```

#### Cross-Model Testing

Test multiple models/configurations with same logic. Don't duplicate test code. Use parametrized tests for different configs or inputs.

#### Shared Logic Verification

When multiple endpoints compute the same thing, verify they produce identical results.

### 4. Design Principles

- **TDD:** Write tests first, define behavior contracts before implementation
- **SDD:** Plan with specs, understand requirements before coding
- **Non-breaking:** Never break existing functionality - verify all endpoints still work
- **Lean:** Minimal code, no overengineering, delete unnecessary complexity
- **Pythonic:** Follow Python idioms, use standard library, prefer clarity over cleverness
- **Brilliant:** Simple solutions that work, not complex ones that impress

### 5. Verification Checklist

Before considering work complete:

1. Tests pass
2. Lint passes
3. Shared logic (DRY)
4. All endpoints unchanged (no breakage)
5. README updated if applicable

---

## 📐 Code Style & Conventions

### Formatting & Imports
- **Imports:** Always place imports at the top of the file.
- **Sorting:** `ruff` handles import sorting (isort compatible).
- **Line Length:** 100 characters.
- **Whitespace:** Do not add orphan spaces on empty lines.

### Naming Conventions
- **Variables/Functions:** `snake_case` (e.g., `process_document`, `user_id`)
- **Classes:** `PascalCase` (e.g., `RAGIndexer`, `Settings`)
- **Constants:** `UPPER_CASE` (e.g., `DEFAULT_TIMEOUT`)
- **Private Members:** Prefix with `_` (e.g., `_internal_helper`)

### Typing
- **Type Hints:** Use standard Python type hints for function signatures and variable annotations.
- **Validation:** Use appropriate validation libraries for data validation and settings (e.g., Pydantic).

### Error Handling
- **Philosophy:** Avoid unnecessary try-catches. Prefer robust, explicit logic.
- **Catching:** Catch exceptions only when necessary and meaningful.
- **Fallbacks:** Avoid hardcoded fallbacks. Code should fail gracefully or handle expected edge cases explicitly.

### Logging & Comments
- **Logging:** Do not delete logging; update it if necessary.
- **Comments:** Add comments for *why*, not *what*. Update existing comments; do not delete them.
- **Docs Strings:** Follow PEP 257 docstring conventions (Google style is preferred).

### Documentation Structure

Structure content well per best documentation and executive research practices:

- **Clear hierarchy:** Use consistent heading levels (H1 → H2 → H3). One H1 per file.
- **Front-load value:** Put key conclusions and recommendations first. Executives scan for decisions.
- **SCQA framework:** Situation (Ситуация) → Complication (Проблема) → Question (Вопрос для решения) → Answer (Рекомендуемый ответ) for executive summaries or report intros.
- **Chunked content:** Use bulleted lists, short paragraphs, and visual breaks. Avoid walls of text.
- **Actionable sections:** Each section should answer "So what?" and lead to a decision or next step.
- **Consistent formatting:** Same patterns for similar content types (e.g., all pricing tables look the same).
- **Source traceability:** Every claim needs inline citation. No unsubstantiated assertions.

---

## 🤖 Agent Instructions (OpenCode, Cursor, Copilot)

**Commit Discipline:** Do NOT create or push commits unless explicitly asked by the user.

### Commit Messages
- **Format:** Concise, structured, and strictly relevant to the changes.
- **Content:** Keep length to the necessary minimum. Avoid fluff.
- **Tool:** Use the commit message generation tool but verify content.

### Agent Behavior
- **Information Gathering:**
    - Search docs/internet before coding. Digest best practices from official sources.
    - Do not read just one page; scan the docs, links, and hierarchy to ground actions in truth.
- **Planning:** PLAN your course of action before implementing. Write a plan to `.opencode/plans/` (or `.cursor/plans/` for Cursor agent) that is lean, dry, actionable, step-by-step, verifiable, brilliant, and follows best SWE practices — TDD-first, SDD/DDD, clean architecture.
- **Verification:**
    - Run `ruff check <modified_file>` after making changes.
    - Run relevant tests after changes.
    - Reanalyze changes twice for introduced issues.
- **Secrets:** NEVER hardcode secrets. Use environment variables.
- **.env Files:** NEVER commit `.env` files to version control. Use `.env-example` as a template with placeholder values only. The `.env` file contains sensitive credentials and deployment-specific settings.
- **No Breakage:** Never break existing code.
- **Documentation:** After changes, update `.opencode/README.md` and related docs if affected.

### 12-Factor App Principles

Follow the twelve-factor methodology:

- **Codebase:** One codebase tracked in revision control, many deploys.
- **Dependencies:** Declare all dependencies explicitly in `requirements.txt` (and `pyproject.toml` for build metadata). See Environment Setup section for isolation commands.
- **Config:** Store all environment-specific config in env vars (never in code). Use `.env` files for local development, ensure the codebase could be open-sourced without compromising credentials.
- **Backing Services:** Treat vector stores, databases, caches as attached resources accessed via URLs/credentials in config. No distinction between local and third-party services in code.
- **Build, Release, Run:** Strictly separate build and run stages. Build with Docker via `docker compose up --build`.
- **Processes:** Execute the app as one or more stateless processes. Session data in backing services (in-memory for dev, Redis for production recommended).
- **Port Binding:** Export services via port binding. App should be self-contained and bind to a port specified via env var (default: `8080`).
- **Concurrency:** Scale out via the process model. Use thread pools for non-blocking operation under multi-user load.
- **Disposability:** Maximize robustness with fast startup and graceful shutdown. Processes should start quickly and shut down gracefully on SIGTERM, finishing current requests before exiting.
- **Dev/Prod Parity:** Keep development, staging, and production as similar as possible. Use the same backing services (types and versions) across all environments.
- **Logs:** Treat logs as event streams. Prefer stdout for containerized deployments; file logging optional via `LOG_FILE_ENABLED` env var. Default to both for local dev.
- **Admin Processes:** Run admin/management tasks as one-off processes using the same codebase and config as the main app.

### Project Specifics
- **API:** FastAPI app is in `api/main.py`, routes in `api/routes_generate.py`
- **Agent:** Orchestrator and components in `agent/`
- **Validator:** Lua validation logic in `validator/`
- **KB:** Knowledge base (templates, prompts) in `kb/`
- **Tools:** Utilities like retrieval evaluation in `tools/`
- **Docs:** Put reports in `docs/progress_reports/` if applicable.
- **Tests:** Unit tests at root `tests/` directory, run with pytest.
- **Updates:** Always update `README.md` if changes affect it.
- **Refactoring:** When refactoring, change only the relevant parts.

## IMPORTANT

**Make sure: code is:** clean, lean, brilliant, dry, minimalistic, abstract, non-duplicating, non-breaking, perfect, genius, and pythonic.
