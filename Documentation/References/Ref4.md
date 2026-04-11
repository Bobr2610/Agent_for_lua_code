Вот мой пошаговый подход к индексации кодовой базы — на примере вашего репозитория `arterm-sedov/cmw-rag`.

---

## Шаг 1: Читай вики — это карта всего проекта

Первый инструмент — `read_wiki`. Он даёт архитектурный обзор, список ключевых файлов и диаграммы.

Для вашего репо это дало:
- Список всех подсистем (Indexing, Retrieval, LLM, Safety, API)
- Mermaid-диаграмму потока данных
- Оглавление из 9 разделов

```
read_wiki(repo_name="arterm-sedov/cmw-rag")
```

---

## Шаг 2: Смотри структуру директорий — это скелет

После вики — `list_dir` от корня, потом рекурсивно вглубь.

```
list_dir(path=".")           → видишь: rag_engine/, docs/, ui/, README.md, AGENTS.md
list_dir(path="rag_engine")  → видишь: api/, core/, llm/, retrieval/, storage/, tests/...
```

Из структуры `rag_engine/` сразу понятно разделение по функциям:


---

## Шаг 3: Читай README и AGENTS.md — это контракт проекта

`README.md` описывает фичи и архитектуру на уровне файлов.
`AGENTS.md` — правила для агентов: как запускать, тестировать, стилизовать код.

```
read_file(file_path="README.md", end_line=60)
read_file(file_path="AGENTS.md")
```

Из `README.md` сразу видна карта пайплайнов: [1](#0-0) 

Из `AGENTS.md` — команды запуска и тестирования: [2](#0-1) 

---

## Шаг 4: Семантический поиск — для понимания конкретных концепций

Когда нужно найти, *как* что-то работает — `codebase_search` с концептуальным запросом:

```
codebase_search(query="how documents are chunked and indexed")
codebase_search(query="query segmentation multi-vector retrieval")
codebase_search(query="LLM provider abstraction streaming")
```

Это семантический поиск — пиши *что ты хочешь понять*, а не точное имя функции.

---

## Шаг 5: grep_search — для точных паттернов

Когда знаешь конкретное имя класса, функции или паттерна:

```
grep_search(pattern="class RAGRetriever", repo_name="arterm-sedov/cmw-rag")
grep_search(pattern="kbId", include="rag_engine/**/*.py")
grep_search(pattern="def retrieve", include="rag_engine/retrieval/*.py")
```

---

## Шаг 6: read_file — для глубокого чтения конкретных файлов

После того как нашёл нужный файл — читай его целиком или по диапазону строк:

```
read_file(file_path="rag_engine/retrieval/retriever.py")
read_file(file_path="rag_engine/api/app.py", start_line=1, end_line=60)
```

---

## Итоговая последовательность

```mermaid
graph TD
    "1. read_wiki" --> "2. list_dir (корень → подпапки)"
    "2. list_dir (корень → подпапки)" --> "3. read_file README + AGENTS.md"
    "3. read_file README + AGENTS.md" --> "4. codebase_search (концепции)"
    "4. codebase_search (концепции)" --> "5. grep_search (точные имена)"
    "5. grep_search (точные имена)" --> "6. read_file (конкретные файлы)"
```

---

## Ключевые принципы

| Принцип | Суть |
|---|---|
| **Параллельность** | Всегда вызывай несколько инструментов одновременно — они независимы |
| **От общего к частному** | Вики → структура → README → поиск → файл |
| **`codebase_search` без `repos`** | Первый поиск всегда без фильтра по репо — даёт лучшие результаты |
| **Семантика vs. точность** | `codebase_search` — для концепций; `grep_search` — для точных имён |
| **`glob_search` для файлов** | Ищешь файл по имени — используй `glob_search`, не `grep_search` |

### Citations

**File:** README.md (L37-58)
```markdown
### Indexing Pipeline (`rag_engine/core/`)

- **`indexer.py` - RAGIndexer**: Handles document indexing operations
  - Chunks documents, generates embeddings, writes to vector store
  - Implements incremental reindexing with timestamp-based deduplication
  - Normalizes `kbId` to numeric format for consistent document identification
  - Requires `kbId` in document metadata (from frontmatter); no fallback to `source_file`
  - Located in `core/` alongside other document processing components

- **`document_processor.py`**: Processes markdown files from various sources (folder, file, mkdocs)
- **`chunker.py`**: Token-aware text chunking with overlap
- **`metadata_enricher.py`**: Enriches chunk metadata with code detection, section info, etc.

### Retrieval Pipeline (`rag_engine/retrieval/`)

- **`retriever.py` - RAGRetriever**: Handles query retrieval operations
  - Vector search, reranking, article reconstruction
  - Context budgeting and article summarization
  - Query segmentation and multi-vector retrieval
  - Normalizes `kbId` values during retrieval for robustness (handles edge cases)
  - Groups chunks by normalized `kbId` to ensure consistent article identification
  - **Note**: Indexing has been separated into `RAGIndexer` for better separation of concerns
```

**File:** AGENTS.md (L18-33)
```markdown
- **Run all tests:**
  ```bash
  pytest
  ```
- **Run a specific test file:**
  ```bash
  pytest rag_engine/tests/test_tools_utils.py
  ```
- **Run a specific test function:**
  ```bash
  pytest rag_engine/tests/test_tools_utils.py::test_accumulate_articles
  ```
- **Run with coverage:**
  ```bash
  pytest --cov=rag_engine --cov-report=term-missing
  ```
```
