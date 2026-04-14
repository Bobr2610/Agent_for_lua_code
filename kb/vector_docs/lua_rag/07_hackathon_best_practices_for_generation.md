# Hackathon Best Practices: Lua Generation for LocalScript RAG

This file is optimized for retrieval in your pipeline.

## 1. Output contract first

Generated answer must obey project contract:
- One-line JSON object.
- Lua code wrapped as `lua{...}lua`.
- Stable key name meaningful to task.

Example:
```json
{"result":"lua{local x = wf.vars.x or 0; return x + 1}lua"}
```

## 2. LocalScript data model conventions

Preferred access:
- `wf.vars.<name>` for workflow variables
- `wf.initVariables.<name>` for init values

Forbidden by project policy:
- JsonPath expressions like `$.a.b`

## 3. Array conventions

Lua arrays are 1-based.
- first element: `arr[1]`
- last element: `arr[#arr]`

If platform utility exists, preserve it:
- `_utils.array.new()`
- `_utils.array.markAsArray(arr)`

## 4. Generation quality heuristics

- Prefer concise readable Lua over clever metatable tricks.
- Add nil guards around nested data.
- Use local variables to avoid globals.
- Keep side effects minimal.

## 5. Retrieval-friendly prompting hints

When asking generator for code, include explicit constraints:
- language: `Lua`
- contract: `json + lua{...}lua`
- data source: `wf.vars` / `wf.initVariables`
- safety: no external calls, deterministic logic

Suggested instruction snippet:
```text
Write Lua code only for LocalScript. Use wf.vars/wf.initVariables. No JsonPath.
Return one-line JSON with lua{...}lua.
```

## 6. Common task templates

Get last email:
```lua
local emails = (wf and wf.vars and wf.vars.emails) or {}
return emails[#emails]
```

Increment counter:
```lua
local c = (wf and wf.vars and wf.vars.try_count) or 0
return c + 1
```

Filter non-empty strings:
```lua
local src = (wf and wf.vars and wf.vars.items) or {}
local out = {}
for _, v in ipairs(src) do
  if type(v) == "string" and v ~= "" then
    out[#out + 1] = v
  end
end
return out
```

## 7. Anti-patterns to avoid

- Returning plain Lua without JSON wrapper.
- Mixing comments/explanations outside JSON payload.
- Creating accidental globals.
- Accessing unknown external modules.
- Using file system and shell APIs unless explicitly requested.

RAG cues:
- localscript contract json lua wrapper
- wf vars initVariables
- no jsonpath
- deterministic safe lua generation
