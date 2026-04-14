# Lua Docs Pack for RAG

Purpose: high-signal retrieval documents for Lua code generation.

Primary official sources:
- https://www.lua.org/docs.html
- https://www.lua.org/manual/5.5/
- https://www.lua.org/manual/5.4/
- https://www.lua.org/pil/

Version policy for this KB:
- Main semantic target: Lua 5.4/5.5 language model.
- If runtime behaves like Lua 5.3, prefer compatible constructs and avoid 5.4+ only features.
- Avoid assumptions about external Lua modules not documented in official stdlib.

RAG indexing intent:
- Keep short topic-focused files with explicit keywords.
- Use executable snippets that can be reused by generator.
- Include both conceptual terms and concrete syntax tokens.

Core topic map:
- 01_syntax_lexical_and_expressions.md
- 02_semantics_runtime_model.md
- 03_control_flow_functions_tables.md
- 04_standard_library_reference.md
- 05_strings_patterns_utf8.md
- 06_errors_debugging_safety.md
- 07_hackathon_best_practices_for_generation.md
- 08_complete_syntax_grammar_map.md
- 09_version_compatibility_53_54_55.md
- 10_metatables_and_metamethods_reference.md
- 11_modules_require_and_package.md
- 12_official_manual_sections_index.md

Retrieval keywords:
- lua syntax, lexical conventions, expressions, precedence, statements
- metatables, metamethods, closures, varargs, multiple return
- table library, string library, math library, utf8
- pcall, xpcall, error handling, stack trace
- deterministic lua, lowcode output, no jsonpath, wf.vars
- complete syntax grammar, chunk block stat retstat
- compatibility lua 5.3 5.4 5.5
- require package.path package.cpath package.searchers
