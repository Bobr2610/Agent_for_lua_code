# Error Handling, Debugging, and Safety in Lua

## 1. Error handling primitives

Raise error:
```lua
error("invalid input")
```

Protected call:
```lua
local ok, result = pcall(function()
  return risky_op()
end)
if not ok then
  return nil
end
return result
```

Protected call with custom traceback:
```lua
local ok, result = xpcall(run, debug.traceback)
```

## 2. Defensive coding patterns

Nil-safe indexing:
```lua
local vars = wf and wf.vars or {}
local emails = vars.emails or {}
return emails[#emails]
```

Type checks before operations:
```lua
if type(v) ~= "number" then
  return 0
end
```

## 3. Deterministic behavior

- Avoid random behavior unless explicitly needed.
- Avoid time-dependent logic unless required.
- Keep transformations pure: input -> deterministic output.

## 4. Restricted or risky APIs for generated code

Avoid in generated snippets unless task explicitly asks:
- `os.execute`
- `io.popen`
- dynamic `load` on untrusted content

## 5. Validation-friendly output style

- Return one clear value from main script body.
- Prefer simple control flow over heavy metaprogramming.
- Keep snippets short and testable by `luac` and `luacheck`.

## 6. Failure mode templates

Fallback return:
```lua
local ok, out = pcall(transform, input)
if not ok then
  return nil
end
return out
```

Error with context:
```lua
if not wf or not wf.vars then
  error("wf.vars is required")
end
```

RAG cues:
- pcall xpcall traceback
- nil-safe guards
- luac luacheck friendly coding
- avoid os.execute io.popen load untrusted
