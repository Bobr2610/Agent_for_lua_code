# Lua Semantics and Runtime Model

Source baseline:
- Lua 5.5 manual section 2 (basic concepts)
- Lua 5.4 manual section 2

## 1. Scope and variables

Use `local` by default.
Globals belong to `_G` and are easy to leak accidentally.

```lua
local counter = 0
function inc()
  counter = counter + 1
end
```

If `counter` is not local, this mutates global state.

## 2. Environments

Lua resolves globals via environment table (commonly `_ENV`).
For deterministic scripts, avoid implicit global lookups when possible.

## 3. Tables: identity and mutability

Tables are reference types.

```lua
local a = {x = 1}
local b = a
b.x = 2
-- a.x is now 2
```

## 4. Metatables and metamethods

Common metamethods:
- `__index`, `__newindex`
- `__add`, `__sub`, `__mul`, `__div`, `__mod`, `__pow`
- `__eq`, `__lt`, `__le`
- `__concat`, `__len`, `__call`, `__tostring`

```lua
local mt = {
  __index = function(_, k) return "missing:" .. k end
}
local t = setmetatable({}, mt)
local v = t.foo  -- "missing:foo"
```

## 5. Closures and upvalues

Functions capture outer local variables by reference.

```lua
local function make_counter()
  local n = 0
  return function()
    n = n + 1
    return n
  end
end
```

## 6. Coroutines semantics

Coroutines are cooperative, not preemptive.
Main operations:
- `coroutine.create`
- `coroutine.resume`
- `coroutine.yield`
- `coroutine.status`

## 7. Garbage collection model

Lua has automatic GC (incremental/generational modes).
Design rule for generated code:
- avoid retaining unnecessary large tables in long-lived closures.

## 8. Error semantics

Runtime errors propagate unless caught.
- `error(message)` raises
- `pcall(fn, ...)` catches and returns status
- `xpcall(fn, err_handler)` catches with custom trace formatting

```lua
local ok, result = pcall(function()
  return risky()
end)
if not ok then
  return nil
end
return result
```

RAG cues:
- upvalue capture
- table reference semantics
- metatable fallback
- coroutine resume/yield contract
