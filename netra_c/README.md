# Native C prototype

This directory contains a small C-to-C native compiler prototype for a subset
of NetraLang. It supports numeric and string literals, booleans, `let`,
`print`, arithmetic, comparisons, and `if`/`else` blocks. Function declarations
and `return` are not implemented in this backend; use the Python interpreter
for those language features.

Build the compiler with a C99 compiler:

```powershell
gcc -std=c99 -Wall -Wextra -Werror netra_c\main.c netra_c\compiler.c netra_c\lexer.c -o netra.exe
```

Compile and run a source file:

```powershell
.\netra.exe examples\native_hello.nt
```

The generated program is built with GCC. Use `--emit-c -o output.c` to emit C
without building the executable.

Identifiers in this prototype must use ASCII letters, digits, and underscores.
The backend is experimental and does not yet implement closures or every
feature supported by the Python interpreter.
