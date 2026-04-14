# Lua Complete Syntax Map (Manual-Oriented)

Primary source:
- Lua Reference Manual section "The Complete Syntax of Lua" (5.4/5.5)

This file is a retrieval-oriented compact grammar map.

## 1. Chunk and block

```text
chunk ::= block
block ::= {stat} [retstat]
retstat ::= return [explist] [';']
```

## 2. Statement families

Assignment:
```text
varlist '=' explist
```

Local declaration:
```text
local namelist ['=' explist]
```

Function declaration:
```text
function funcname funcbody
local function Name funcbody
```

Labels and goto:
```text
'::' Name '::'
goto Name
```

Control flow:
```text
if exp then block {elseif exp then block} [else block] end
while exp do block end
repeat block until exp
for Name '=' exp ',' exp [',' exp] do block end
for namelist in explist do block end
do block end
break
```

Function call statement:
```text
functioncall
```

## 3. Variables and prefixes

```text
var ::= Name | prefixexp '[' exp ']' | prefixexp '.' Name
prefixexp ::= var | functioncall | '(' exp ')'
```

## 4. Expressions

Expression classes:
- literals (`nil`, `false`, `true`, numerals, strings)
- vararg (`...`)
- function definition
- table constructor
- unary operation
- binary operation
- function call / method call forms

Binary operators group:
`+ - * / // % ^ .. < > <= >= ~= == and or & | ~ << >>`

Unary operators group:
`- not # ~`

## 5. Function call forms

```text
functioncall ::= prefixexp args | prefixexp ':' Name args
args ::= '(' [explist] ')' | tableconstructor | LiteralString
```

## 6. Table constructor forms

```text
tableconstructor ::= '{' [fieldlist] '}'
fieldlist ::= field {fieldsep field} [fieldsep]
field ::= '[' exp ']' '=' exp | Name '=' exp | exp
fieldsep ::= ',' | ';'
```

## 7. RAG retrieval keywords

- lua complete syntax
- chunk block retstat
- stat assignment local declaration
- for numeric for generic for
- functioncall prefixexp tableconstructor
