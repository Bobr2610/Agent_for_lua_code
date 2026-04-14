# Lua Compatibility Guide for Generation (5.3/5.4/5.5)

Goal: generate scripts that stay robust if runtime is not exactly latest Lua.

## 1. Safe baseline subset

Prefer these constructs for cross-version stability:
- `local`, `if/elseif/else`, `while`, `repeat`, `for`
- tables, closures, `pcall`
- `string`, `table`, `math`, `utf8` basic APIs

## 2. Features commonly tied to newer versions

- To-be-closed variables (`local x <close> = ...`) are newer language features.
- Some stdlib details differ across minor versions.

Recommendation:
- Avoid version-specific syntax unless runtime version is known.

## 3. Integer and float behavior notes

Lua 5.3+ distinguishes integer/float internally.
For generation:
- Use `math.floor`/`math.ceil` when exact integral conversion is intended.
- Be explicit with `//` for integer-like division semantics.

## 4. Library compatibility rules

- Assume `table.unpack` exists.
- Avoid relying on niche or recently added functions unless necessary.
- If a function is optional in runtime, implement local fallback wrapper.

Fallback pattern:
```lua
local unpack_fn = table.unpack or unpack
```

## 5. Packaging and modules

`require`/`package.path` behavior can differ by deployment packaging.
For sandboxed generation tasks, avoid new module dependencies.

## 6. Retrieval cues

- lua 5.3 5.4 5.5 compatibility
- avoid version specific syntax
- table.unpack fallback unpack
- deterministic cross-version script
