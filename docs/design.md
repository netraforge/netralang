# NetraLang design

## Core idea

NetraLang is a small language designed to be easy to parse and evaluate.

## Current syntax

```txt
let x = 10;
let y = x + 5;
fn add(a, b) {
  return a + b;
}

print(add(x, y));

if x < y {
  print("x is smaller");
} else {
  print("x is not smaller");
}
```

## Implementation plan

1. Build tokenizer
2. Build parser
3. Build evaluator
4. Add REPL
5. Add standard library
6. Add Ruby and C++ runtime wrappers
