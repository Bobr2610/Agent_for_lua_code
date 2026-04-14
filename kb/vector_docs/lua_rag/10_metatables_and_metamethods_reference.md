# Metatables and Metamethods Reference (Lua)

Official source:
- Lua manual section 2.4 (metatables and metamethods)

## 1. Access behavior

- `__index`: fallback read behavior for missing keys
- `__newindex`: interception for writes

```lua
local mt = {
  __index = function(t, k) return rawget(t, "_default") end
}
local t = setmetatable({_default = 0}, mt)
```

## 2. Arithmetic and bitwise metamethods

- `__add`, `__sub`, `__mul`, `__div`, `__mod`, `__pow`, `__unm`
- `__idiv`
- `__band`, `__bor`, `__bxor`, `__bnot`, `__shl`, `__shr`

## 3. Relational and concat/len/call

- `__eq`, `__lt`, `__le`
- `__concat`, `__len`, `__call`

## 4. String and iteration related

- `__tostring`
- `__pairs` (version/runtime dependent behavior should be verified)

## 5. Resource/lifecycle hooks

- `__gc` for userdata finalization contexts
- `__close` for to-be-closed variables (newer Lua feature)

## 6. Practical generation guidance

- Prefer plain tables unless task explicitly requires operator overloading.
- Avoid complex metatable magic in generated snippets intended for validators.
- If using metatables, keep behavior obvious and minimal.

RAG cues:
- __index __newindex fallback
- __add __eq __len __call
- metatable setmetatable getmetatable
