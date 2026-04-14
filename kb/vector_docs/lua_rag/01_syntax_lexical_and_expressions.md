# Lua Syntax, Lexical Rules, and Expressions

Source baseline:
- Lua 5.5 Reference Manual, sections 3.1 and 3.4
- Lua 5.4 Reference Manual, sections 3.1 and 3.4

## 1. Lexical conventions

Identifiers:
- Pattern: letter or underscore, followed by letters, digits, underscores.
- Case-sensitive: `count` and `Count` are different names.

Reserved words (common):
- `and break do else elseif end false for function goto if in local nil not or repeat return then true until while`

Comments:
```lua
-- single-line comment
--[[ multi-line comment ]]
```

Literals:
- Numbers: decimal, hexadecimal, scientific notation.
- Strings: single quotes, double quotes, long brackets.
```lua
local a = 42
local b = 0x2A
local c = 1.25e2
local s1 = "lua"
local s2 = 'lua'
local s3 = [[multi
line]]
```

## 2. Values and truthiness

Only `false` and `nil` are falsy.
Everything else is truthy, including `0` and empty string `""`.

```lua
if 0 then
  -- executes
end
```

## 3. Operators

Arithmetic:
- `+ - * / // % ^`

Bitwise (5.3+):
- `& | ~ << >>`

Relational:
- `== ~= < <= > >=`

Logical:
- `and or not`

Concat and length:
- `..` for concatenation
- `#` for length

## 4. Operator precedence (high to low)

```text
^ 
unary (not # - ~)
* / // %
+ -
..
<< >>
&
~
|
< > <= >= ~= ==
and
or
```

Notes:
- `^` and `..` are right-associative.

## 5. Expressions with multiple results

Lua functions can return multiple values.

```lua
local function pair()
  return 10, 20
end

local x, y = pair()      -- x=10, y=20
local z = pair()         -- z=10
local t = {pair()}       -- t={10,20}
```

## 6. Table constructors

```lua
local t = {
  10,
  20,
  name = "lua",
  ["key"] = "value",
}
```

## 7. Function definition syntax

```lua
local function add(a, b)
  return a + b
end

local f = function(x)
  return x * x
end
```

Method syntax sugar:
```lua
function obj:inc(v)
  self.x = self.x + v
end
-- equivalent to obj.inc = function(self, v) ... end
```

RAG cues:
- lexical conventions
- precedence table
- multiple return adjustment
- right-associative concat exponent
