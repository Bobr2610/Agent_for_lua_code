# Lua String Patterns and UTF-8 Notes

Source baseline:
- Lua manual string library and patterns section

## 1. Pattern syntax essentials

Lua patterns are not full regex but cover many parsing tasks.

Character classes:
- `%a` letters
- `%d` digits
- `%s` spaces
- `%w` alnum
- `%p` punctuation
- `%x` hex digits
- `%l` lower, `%u` upper

Quantifiers:
- `+` one or more
- `*` zero or more (greedy)
- `-` zero or more (non-greedy)
- `?` optional

Other official pattern items:
- `%bxy` balanced pair (e.g., parentheses)
- `%f[set]` frontier pattern (boundary match)

Captures:
```lua
local user, domain = string.match(email, "^([^@]+)@(.+)$")
```

## 2. Common extraction recipes

Trim spaces:
```lua
local t = s:gsub("^%s+", ""):gsub("%s+$", "")
```

Normalize many spaces to one:
```lua
local t = s:gsub("%s+", " ")
```

Read all numbers from text:
```lua
local out = {}
for num in s:gmatch("%d+") do
  out[#out + 1] = tonumber(num)
end
```

## 3. Escaping magic characters

Magic characters include: `()%.+-*?[^$`.
Escape with `%` when matching literally.

Example:
```lua
local dot = string.match("a.b", "a%.b")
```

Balanced parentheses content:
```lua
local inner = string.match("f(a(b)c)", "%b()")
```

Frontier example (whole-word like boundary):
```lua
local found = string.match("id=42 user", "%f[%a]user%f[^%a]")
```

## 4. UTF-8 caveats

`#str` returns byte length, not character count.
For user-facing text length, use `utf8.len`.

```lua
local n = utf8.len(text) or 0
```

## 5. RAG-oriented guidance

- Prefer `string.match` for single extraction.
- Prefer `string.gmatch` for iteration.
- Prefer `string.gsub` for normalization and replacement.
- When prompts mention regex, map to Lua pattern equivalent.

RAG cues:
- lua pattern classes percent escapes
- gsub gmatch match captures
- utf8 len vs byte length
