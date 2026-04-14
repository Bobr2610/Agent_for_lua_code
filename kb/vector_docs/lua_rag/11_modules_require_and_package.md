# Modules, require, and package.* in Lua

Official source:
- Lua manual standard library section for modules/package

## 1. `require` basics

`require("m")` loads module `m` once and caches it in `package.loaded`.
Subsequent calls return cached module value.

## 2. package search paths

- `package.path` for Lua modules
- `package.cpath` for C modules
- `package.searchpath` utility for path resolution
- `package.searchers` chain controls resolution strategy

## 3. Deployment-safe guidance for generated scripts

- Avoid adding new module dependencies in generated snippets.
- Prefer self-contained logic if execution environment is unknown.
- If module usage is required, fail gracefully on missing module.

Safe optional import:
```lua
local ok, mod = pcall(require, "my_module")
if not ok then
  return nil
end
return mod
```

## 4. Why this matters for RAG

Queries often include terms like:
- "require module"
- "package.path"
- "lua module not found"

This file ensures retrieval returns correct package semantics rather than regex-like guesses.

RAG cues:
- require package.loaded package.path package.cpath
- package.searchers package.searchpath
- optional module import with pcall
