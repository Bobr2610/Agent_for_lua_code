# Lua 5.5 Complete Guide for LocalScript AI Agent

## Overview

This is a comprehensive Lua guide for the LocalScript AI agent. The agent generates Lua scripts for LowCode workflow automation. All scripts must be wrapped in `lua{...}lua` format within JSON.

---

## 1. LocalScript Specifics

### 1.1 Output Format (CRITICAL)
The AI agent MUST return only a JSON object in one line:
```json
{"keyName":"lua{<Lua-code>}lua"}
```

**Valid examples:**
```json
{"lastEmail":"lua{return wf.vars.emails[#wf.vars.emails]}lua"}
{"counter":"lua{return wf.vars.count + 1}lua"}
{"result":"lua{local x = 10; return x * x}lua"}
```

### 1.2 Data Access
- **Workflow variables**: `wf.vars.variable_name`
- **Input variables**: `wf.initVariables.variable_name`
- **NEVER use JsonPath** (e.g., `$.a.b` or `$[0]`)

### 1.3 Array Handling
- Use `_utils.array.new()` to create new arrays
- Use `_utils.array.markAsArray(arr)` to mark existing variable as array
- Indexing starts from 1 (NOT 0): `arr[1]`, `arr[#arr]` for last element

---

## 2. Basic Types and Values

### 2.1 Nil Type
```lua
-- nil represents the absence of a useful value
local a = nil
if a == nil then print("a is nil") end
```

### 2.2 Boolean Type
```lua
local b = true
local c = false
if b then print("b is true") end
-- Falsy values in Lua: nil and false
-- Truthy values: everything else including 0 and ""
```

### 2.3 Number Type
```lua
-- Integers and floating-point numbers
local i = 42
local f = 3.14
local hex = 0x1A  -- hexadecimal: 26
local scientific = 1.5e-2  -- 0.015
```

### 2.4 String Type
```lua
local s1 = "hello"
local s2 = 'world'
local s3 = [[multi-line string]]
local s4 = [=[string with [brackets]]=]
```

### 2.5 Table Type (CRITICAL - used for arrays and dictionaries)
```lua
-- Array-like table
local arr = {10, 20, 30, 40, 50}
print(arr[1])  -- 10
print(#arr)    -- 5 (length operator)

-- Dictionary-like table
local dict = {name = "John", age = 30}
print(dict.name)  -- John
print(dict["age"]) -- 30

-- Nested tables
local nested = {
    level1 = {
        level2 = {
            value = 100
        }
    }
}
print(nested.level1.level2.value)  -- 100
```

### 2.6 Function Type
```lua
-- Function definition
local function add(a, b)
    return a + b
end

-- Anonymous function
local mul = function(a, b) return a * b end

-- Multiple return values
local function divide(a, b)
    if b == 0 then return nil, "division by zero" end
    return a / b
end
```

---

## 3. Expressions and Operators

### 3.1 Arithmetic Operators
```lua
+   -- addition
-   -- subtraction
*   -- multiplication
/   -- division
%   -- modulo
^   -- exponentiation
-   -- unary minus (negation)
```

**Examples:**
```lua
local x = 10 + 5      -- 15
local y = 10 - 5     -- 5
local z = 10 * 5     -- 50
local w = 10 / 5     -- 2
local m = 10 % 3     -- 1
local e = 2 ^ 3      -- 8
local n = -x         -- -15
```

### 3.2 Relational Operators
```lua
==  -- equality
~=  -- inequality
<   -- less than
>   -- greater than
<=  -- less or equal
>=  -- greater or equal
```

**Examples:**
```lua
local a = (10 == 10)    -- true
local b = (10 ~= 5)     -- true
local c = (10 < 20)     -- true
local d = (10 >= 10)    -- true
```

### 3.3 Logical Operators
```lua
and -- logical AND
or  -- logical OR
not -- logical NOT
```

**Examples:**
```lua
local a = true and true   -- true
local b = true and false  -- false
local c = true or false   -- true
local d = not true        -- false

-- Short-circuit evaluation
local x = a and b or c  -- if a is true, returns b, else returns c

-- Common pattern for default values
local name = user_input or "Anonymous"
```

### 3.4 Concatenation
```lua
local s = "Hello" .. " " .. "World"  -- "Hello World"
local num = "Value: " .. 42  -- "Value: 42"
```

### 3.5 Length Operator
```lua
local arr = {1, 2, 3, 4, 5}
local len = #arr  -- 5

local str = "hello"
local slen = #str  -- 5
```

### 3.6 Precedence (highest to lowest)
```
^
unary -   not   #
*   /   %
+   -
.. 
==   ~=   <   >   <=   >=
and
or
```

---

## 4. Statements

### 4.1 Assignment (CRITICAL)
```lua
-- Simple assignment
a = "hello"
b = 42

-- Multiple assignment
a, b = 10, 20
x, y = y, x  -- swap values

-- Table assignment
t = {}
t.key = "value"
t["key"] = "value"
```

### 4.2 Control Structures

#### if...then...elseif...else
```lua
if condition then
    -- code
elseif another_condition then
    -- code
else
    -- code
end
```

**Examples:**
```lua
-- Simple condition
if x > 0 then
    print("positive")
end

-- With else
if x > 0 then
    print("positive")
else
    print("non-positive")
end

-- Multiple conditions
if x > 10 then
    print("big")
elseif x > 5 then
    print("medium")
else
    print("small")
end
```

#### while...do
```lua
while condition do
    -- code
end
```

**Examples:**
```lua
-- Count from 1 to 5
local i = 1
while i <= 5 do
    print(i)
    i = i + 1
end

-- Process until nil
local items = {"a", "b", "c", nil, "d"}
local j = 1
while items[j] ~= nil do
    print(items[j])
    j = j + 1
end
```

#### repeat...until
```lua
repeat
    -- code
until condition
```

**Example:**
```lua
local x = 1
repeat
    print(x)
    x = x + 1
until x > 3
```

#### for numeric
```lua
for var = start, stop, step do
    -- code
end
```

**Examples:**
```lua
-- 1 to 10
for i = 1, 10 do
    print(i)
end

-- 1 to 10, step 2
for i = 1, 10, 2 do
    print(i)  -- 1, 3, 5, 7, 9
end

-- 10 to 1 (negative step)
for i = 10, 1, -1 do
    print(i)
end
```

#### for iterator (ipairs and pairs) - CRITICAL
```lua
-- ipairs: iterate over array-like tables (numerical indices)
for index, value in ipairs(array) do
    -- code
end

-- pairs: iterate over all key-value pairs
for key, value in pairs(table) do
    -- code
end
```

**Examples:**
```lua
-- ipairs example
local fruits = {"apple", "banana", "cherry"}
for i, fruit in ipairs(fruits) do
    print(i, fruit)  -- 1 apple, 2 banana, 3 cherry
end

-- pairs example
local data = {name = "John", age = 30, city = "NYC"}
for key, value in pairs(data) do
    print(key, value)
end

-- Filter pattern (from documentation)
local result = _utils.array.new()
local items = wf.vars.parsedCsv
for _, item in ipairs(items) do
    if (item.Discount ~= "" and item.Discount ~= nil) or (item.Markdown ~= "" and item.Markdown ~= nil) then
        table.insert(result, item)
    end
end
return result

-- Cleanup pattern (from documentation)
result = wf.vars.RESTbody.result
for _, filteredEntry in pairs(result) do
    for key, value in pairs(filteredEntry) do
        if key ~= "ID" and key ~= "ENTITY_ID" and key ~= "CALL" then
            filteredEntry[key] = nil
        end
    end
end
return result
```

---

## 5. Functions

### 5.1 Basic Function Definition
```lua
-- No parameters, no return
function greet()
    print("Hello!")
end

-- With parameters
function add(a, b)
    return a + b
end

-- With multiple return values
function div(a, b)
    if b == 0 then return nil, "error" end
    return a / b
end

-- Variable number of arguments
function sum(...)
    local total = 0
    for _, v in ipairs({...}) do
        total = total + v
    end
    return total
end
```

### 5.2 Closures (CRITICAL for patterns)
```lua
-- Closure example for counter
function createCounter()
    local count = 0
    return function()
        count = count + 1
        return count
    end
end
local counter = createCounter()
print(counter())  -- 1
print(counter())  -- 2
```

### 5.3 Common Patterns from Documentation

**Ensure Array (convert single item or dict to array):**
```lua
function ensureArray(t)
    if type(t) ~= "table" then
        return {t}
    end
    local isArray = true
    for k, v in pairs(t) do
        if type(k) ~= "number" or math.floor(k) ~= k then
            isArray = false
            break
        end
    end
    return isArray and t or {t}
end
```

**Safe substring (from documentation):**
```lua
local function safe_sub(str, start, finish)
    local s = string.sub(str, start, math.min(finish, #str))
    return s ~= "" and s or "00"
end
```

**Leap year check:**
```lua
local function is_leap_year(year)
    return (year % 4 == 0 and year % 100 ~= 0) or (year % 400 == 0)
end
```

---

## 6. String Manipulation (CRITICAL)

### 6.1 Basic Functions
```lua
string.len(s)           -- length
string.sub(s, i, j)     -- substring from i to j
string.upper(s)         -- uppercase
string.lower(s)         -- lowercase
string.reverse(s)       -- reversed
string_rep(s, n)        -- repeat n times
```

### 6.2 Pattern Matching (find, match, gsub)
```lua
-- string.find(s, pattern)
local s = "Hello World"
local i, j = string.find(s, "World")  -- 7, 11

-- string.match(s, pattern) - returns captured groups
local date = "2023-10-15"
local year, month, day = string.match(date, "(%d+)-(%d+)-(%d+)")

-- string.gsub(s, pattern, replacement)
local s = "hello world"
local new = string.gsub(s, "world", "lua")  -- "hello lua"
```

### 6.3 Pattern Syntax (IMPORTANT)
```lua
-- Character classes:
.   -- any character
%d  -- any digit (0-9)
%a  -- any letter
%w  -- any alphanumeric
%s  -- any whitespace
%l  -- any lowercase letter
%u  -- any uppercase letter
%p  -- any punctuation

-- Anchors:
^   -- beginning of string
$   -- end of string

-- Quantifiers:
*   -- 0 or more (greedy)
+   -- 1 or more (greedy)
-   -- 0 or more (lazy)
?   -- 0 or 1

-- Groups:
()  -- capture group
%1  -- first capture
```

**Examples:**
```lua
-- Check for ISO date format
local iso_time = "2023-10-15T15:30:00"
if not iso_time:match("^%d%d%d%d%-%d%d%-%d%dT") then
    return nil
end

-- Extract parts from date string
DATUM = wf.vars.json.IDOC.ZCDF_HEAD.DATUM  -- "20231015"
year = string.sub(DATUM, 1, 4)   -- "2023"
month = string.sub(DATUM, 5, 6) -- "10"
day = string.sub(DATUM, 7, 8)   -- "15"
```

### 6.4 string.format (IMPORTANT for date formatting)
```lua
-- Format specifiers:
%s  -- string
%d  -- integer
%f  -- floating point
%x  -- hexadecimal
%02d -- padded to 2 digits
%04d -- padded to 4 digits

-- Examples:
string.format("%s-%s-%s", "2023", "10", "15")     -- "2023-10-15"
string.format("%04d-%02d-%02d", 2023, 10, 15)    -- "2023-10-15"
string.format("%.2f", 3.14159)                   -- "3.14"
```

---

## 7. Mathematical Functions

### 7.1 Basic Math
```lua
math.abs(x)       -- absolute value
math.ceil(x)      -- round up
math.floor(x)     -- round down
math.max(x, y,...)-- maximum
math.min(x, y,...)-- minimum
math.sqrt(x)      -- square root
math.pow(x, y)    -- x^y
math.exp(x)       -- e^x
math.log(x)       -- natural log
math.log10(x)     -- base 10 log

-- Trigonometry
math.sin(x), math.cos(x), math.tan(x)
math.asin(x), math.acos(x), math.atan(x)
math.deg(x), math.rad(x)
```

### 7.2 Constants
```lua
math.pi           -- 3.141592653589793
math.huge         -- infinity
math.maxinteger   -- maximum integer
math.mininteger   -- minimum integer
```

### 7.3 Examples
```lua
-- Round to integer
local rounded = math.floor(3.7)  -- 3
local ceil = math.ceil(3.2)     -- 4

-- Check for integer
local is_int = math.type(x) == "integer"

-- Integer division (Lua 5.3+)
local result = 10 // 3  -- 3
```

---

## 8. Table Manipulation

### 8.1 Table Functions
```lua
table.insert(t, pos, value)  -- insert value at position (or end)
table.remove(t, pos)         -- remove and return element at position (or last)
table.concat(t, sep)         -- concatenate table elements to string
table.sort(t, comp)          -- sort table
table.move(a, f, e, t)       -- move elements
table.create(n, i)            -- preallocate table
table.unpack(t, i, j)        -- unpack table to arguments
table.pack(...)              -- pack arguments to table
```

### 8.2 Examples
```lua
-- Create and populate array
local arr = _utils.array.new()  -- for LocalScript
table.insert(arr, "first")
table.insert(arr, "second")

-- Remove last element
table.remove(arr)

-- Sort array
table.sort(arr, function(a, b) return a < b end)

-- Convert array to string
local s = table.concat(arr, ", ")

-- Unpack array
local a, b, c = table.unpack(arr)
```

---

## 9. Type Checking

### 9.1 type() function
```lua
type(nil)        --> "nil"
type(true)       --> "boolean"
type(42)         --> "number"
type("hello")    --> "string"
type({})         --> "table"
type(print)      --> "function"
type(io.stdin)   --> "userdata"
```

### 9.2 Practical Type Checks
```lua
-- Check if table is array
local function isArray(t)
    if type(t) ~= "table" then return false end
    for k, v in pairs(t) do
        if type(k) ~= "number" or math.floor(k) ~= k then
            return false
        end
    end
    return true
end

-- Check for nil or empty
local function isEmpty(v)
    return v == nil or v == ""
end
```

---

## 10. Common Workflow Patterns from Documentation

### 10.1 Get Last Element of Array
```lua
return wf.vars.emails[#wf.vars.emails]
```
Output: `{"lastEmail":"lua{return wf.vars.emails[#wf.vars.emails]}lua"}`

### 10.2 Increment Counter
```lua
return wf.vars.try_count_n + 1
```
Output: `{"try_count_n":"lua{return wf.vars.try_count_n + 1}lua"}`

### 10.3 Parse YYYYMMDD to ISO 8601
```lua
DATUM = wf.vars.json.IDOC.ZCDF_HEAD.DATUM
TIME = wf.vars.json.IDOC.ZCDF_HEAD.TIME

local function safe_sub(str, start, finish)
    local s = string.sub(str, start, math.min(finish, #str))
    return s ~= "" and s or "00"
end

year = safe_sub(DATUM, 1, 4)
month = safe_sub(DATUM, 5, 6)
day = safe_sub(DATUM, 7, 8)
hour = safe_sub(TIME, 1, 2)
minute = safe_sub(TIME, 3, 4)
second = safe_sub(TIME, 5, 6)

iso_date = string.format(
    '%s-%s-%sT%s:%s:%s.00000Z',
    year, month, day, hour, minute, second
)

return iso_date
```

### 10.4 Ensure All Items Are Arrays
```lua
function ensureArray(t)
    if type(t) ~= "table" then
        return {t}
    end
    local isArray = true
    for k, v in pairs(t) do
        if type(k) ~= "number" or math.floor(k) ~= k then
            isArray = false
            break
        end
    end
    return isArray and t or {t}
end

function ensureAllItemsAreArrays(objectsArray)
    if type(objectsArray) ~= "table" then
        return objectsArray
    end
    for _, obj in ipairs(objectsArray) do
        if type(obj) == "table" and obj.items then
            obj.items = ensureArray(obj.items)
        end
    end
    return objectsArray
end

return ensureAllItemsAreArrays(wf.vars.json.IDOC.ZCDF_HEAD.ZCDF_PACKAGES)
```

### 10.5 ISO 8601 to Unix Timestamp (Complete)
```lua
local iso_time = wf.initVariables.recallTime
local days_in_month = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31}

if not iso_time or not iso_time:match("^%d%d%d%d%-%d%d%-%d%dT") then
    return nil
end

local function is_leap_year(year)
    return (year % 4 == 0 and year % 100 ~= 0) or (year % 400 == 0)
end

local function days_since_epoch(year, month, day)
    local days = 0
    for y = 1970, year - 1 do
        days = days + (is_leap_year(y) and 366 or 365)
    end
    for m = 1, month - 1 do
        days = days + days_in_month[m]
        if m == 2 and is_leap_year(year) then
            days = days + 1
        end
    end
    days = days + (day - 1)
    return days
end

local function parse_iso8601_to_epoch(iso_str)
    if not iso_str then
        error("Дата не задана (nil)")
    end

    local year, month, day, hour, min, sec, ms, offset_sign, offset_hour, offset_min =
        iso_str:match("(%d+)-(%d+)-(%d+)T(%d+):(%d+):(%d+)%.(%d+)([+-])(%d+):(%d+)")

    if not year then
        year, month, day, hour, min, sec, offset_sign, offset_hour, offset_min =
            iso_str:match("(%d+)-(%d+)-(%d+)T(%d+):(%d+):(%d+)([+-])(%d+):(%d+)")
        ms = 0
    end

    if not year then
        error("Невозможно разобрать дату: " .. tostring(iso_str))
    end

    year = tonumber(year); month = tonumber(month); day = tonumber(day)
    hour = tonumber(hour); min = tonumber(min); sec = tonumber(sec)
    ms = tonumber(ms) or 0
    offset_hour = tonumber(offset_hour); offset_min = tonumber(offset_min)

    local total_days = days_since_epoch(year, month, day)
    local total_seconds = total_days * 86400 + hour * 3600 + min * 60 + sec

    local offset_seconds = offset_hour * 3600 + offset_min * 60
    if offset_sign == "-" then offset_seconds = -offset_seconds end

    return total_seconds - offset_seconds
end

local epoch_seconds = parse_iso8601_to_epoch(iso_time)
return epoch_seconds
```

---

## 11. Error Handling

### 11.1 error() and assert()
```lua
-- Throw an error
if not valid then
    error("Validation failed")
end

-- Conditional error
assert(condition, "error message")
```

### 11.2 Protected Call
```lua
-- pcall (protected call)
local success, err = pcall(function()
    -- risky code
    return some_function()
end)

if success then
    print("Result:", err)
else
    print("Error:", err)
end

-- xpcall with custom error handler
local ok, result = xpcall(function()
    return risky()
end, function(err)
    return "Error: " .. err
end)
```

---

## 12. Key Rules Summary for AI Agent

1. **ALWAYS wrap code in lua{...}lua format within JSON**
2. **NEVER use JsonPath** - access directly: `wf.vars.data.field`
3. **Array indices start at 1**, not 0
4. **Use _utils.array.new()** for new arrays in LocalScript
5. **Use return to output results** - NOT print
6. **Check for nil** before accessing nested fields
7. **Use ipairs for arrays, pairs for dictionaries**
8. **Use string functions** for string manipulation (strings are immutable)
9. **Use table functions** for table manipulation
10. **Keep functions simple** - avoid complex closures in workflow scripts