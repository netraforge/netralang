# NetraLang roadmap

## Phase 1: interpreter bootstrap

- Tokenizer
- Parser
- AST
- Evaluator
- Minimal REPL
- Function calls
- Conditionals

## Phase 2: usability

- print() built-in
- loops
- variable reassignment
- better errors
- tests for each language feature

## Phase 3: runtime engineering

- Ruby scripting helpers
- C++ runtime/backend experiments
- bytecode or compiler prototype

## Phase 4: ecosystem

- standard library
- NetraLang-native package registry and import system (the current `netra install`
  command installs Python environment packages from PyPI)
- formatter
- linter
- debugger

## Phase 5: language maturity

- user-defined data structures
- modules and imports
- exception handling
- type hints / static checks
- function closures and first-class values
- deterministic performance profiling

## Phase 6: developer experience

- richer REPL with history and inspection
- language server and editor tooling
- structured diagnostics and debug output
- benchmark suite and perf regression tracking
- docs, examples, and tutorial programs

## Phase 7: adoption and platform work

- official package registry
- CI and release matrix
- cross-platform support
- web playground and documentation site
- stable public syntax and compatibility promises

## Phase 8: long-term vision

- ahead-of-time compilation path
- optional JIT or native runtime backend
- interoperability with Ruby, C++, and host ecosystems
- community-driven standard library and plugins
- production-grade tooling for real projects
