# Lua Standard Library Reference (RAG-Oriented)

Official source:
- Lua 5.4/5.5 manual section 6 (standard libraries)

## 1. Base library essentials

Key functions:
- `assert`, `error`, `pcall`, `xpcall`
- `type`, `tostring`, `tonumber`
- `pairs`, `ipairs`, `next`
- `select`

```lua
local ok, value = pcall(tonumber, "123")
if ok then
  return value
end
```

## 2. string library

Most used:
- `string.find`, `string.match`, `string.gsub`, `string.gmatch`
- `string.sub`, `string.lower`, `string.upper`, `string.format`

```lua
local clean = string.gsub(input, "%s+", " ")
local id = string.match(text, "ID:(%d+)")
```

## 3. table library

Most used:
- `table.insert`, `table.remove`, `table.sort`, `table.concat`
- `table.move`, `table.pack`, `table.unpack`

## 4. math library

Most used:
- `math.min`, `math.max`, `math.floor`, `math.ceil`, `math.abs`
- `math.random`, `math.randomseed`

Determinism note:
- For reproducible output, seed random explicitly if randomization is needed.

## 5. utf8 library

Use for Unicode-aware operations:
- `utf8.len`, `utf8.codes`, `utf8.codepoint`, `utf8.offset`, `utf8.char`
- Note: Lua stdlib has no `utf8.sub`; slicing is usually done with offsets.

Example UTF-8 safe prefix by codepoints:
```lua
local function utf8_prefix(s, n)
  local i = utf8.offset(s, n + 1)
  if i then
    return string.sub(s, 1, i - 1)
  end
  return s
end
```

## 6. os/io/debug/package libraries

For hackathon runtime safety, generated scripts should minimize usage of:
- `os.execute`, `io.popen`, debug hooks

Prefer pure-data transformations over side effects.

Also avoid dynamic module loading unless required:
- `load`, `loadfile`, `dofile`, custom `package.searchers`

## 7. Coroutine library

Primary APIs:
- `coroutine.create`
- `coroutine.resume`
- `coroutine.yield`
- `coroutine.status`

RAG cues:
- base library pcall xpcall assert
- string.find match gsub patterns
- table.insert sort concat unpack
- avoid unsafe os execute io popen
