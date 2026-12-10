# NetraLang language spec

## Goals

NetraLang is a small, readable, interpreted language designed for learning and experimentation.

## Current syntax

```txt
let x = 10;
let y = x + 5;
fn add(a, b) {
  return a + b;
}
if x < y {
  99;
} else {
  0;
}
```

## Keywords

- let
- fn
- return
- if
- else
- print

## Data types

- integers
- strings
- booleans
- functions

## Semantics

- expressions evaluate to values
- `true` and `false` are boolean literals
- blocks create lexical local scopes
- functions are first-class runtime values and capture their defining scope
- `return` exits the current function immediately
- function calls must provide one argument for each parameter
- variable names are resolved in the current lexical environment
- comparison operators are `<`, `>`, `<=`, `>=`, `==`, and `!=`
- strings use double quotes and JSON-style escape sequences
- lexer, parser, and runtime diagnostics report one-based source line and column
