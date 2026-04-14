# Control Flow, Functions, and Tables (Lua)

## 1. Conditionals

```lua
if cond1 then
  -- ...
elseif cond2 then
  -- ...
else
  -- ...
end
```

## 2. Loops

While:
```lua
while i < n do
  i = i + 1
end
```

Repeat-until:
```lua
repeat
  i = i + 1
until i >= n
```

Numeric for:
```lua
for i = 1, 10, 2 do
  -- i = 1,3,5,7,9
end
```

Generic for:
```lua
for k, v in pairs(tbl) do
  -- map-like iteration
end

for i, v in ipairs(arr) do
  -- array-like iteration from 1..n
end
```

## 3. Functions

Variadic:
```lua
local function sum(...)
  local args = {...}
  local s = 0
  for _, x in ipairs(args) do
    s = s + x
  end
  return s
end
```

Multiple return:
```lua
local function divmod(a, b)
  return a // b, a % b
end
```

## 4. Tables as arrays and dictionaries

Array-like:
```lua
local a = {"x", "y", "z"}
local first = a[1]
local last = a[#a]
```

Dictionary-like:
```lua
local user = {name = "Ada", age = 30}
local name = user.name
```

Safe update pattern:
```lua
local stats = stats or {}
stats.count = (stats.count or 0) + 1
```

## 5. Table library patterns

```lua
table.insert(a, "new")
local x = table.remove(a)       -- pop
table.sort(a)
local s = table.concat(a, ",")
```

## 6. Deterministic coding tips for generated scripts

- Prefer explicit local variables.
- Avoid dependence on unordered `pairs` output when order matters.
- Normalize nil/default handling with `or` carefully.
- Always guard indexing on maybe-nil parents.

Example nil-safe nested access:
```lua
local vars = wf and wf.vars or {}
local emails = vars.emails or {}
return emails[#emails]
```

RAG cues:
- numeric for vs generic for
- ipairs vs pairs semantics
- table.insert remove sort concat
- nil-safe nested table access
