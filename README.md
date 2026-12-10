# NetraLang

NetraLang is an experimental programming language with a Python reference
interpreter. Its goal is to let programmers write familiar language constructs
using keywords and identifiers from their own language.

## Goals

- Unicode identifiers and configurable translations for language keywords
- Readable, Ruby-inspired syntax with optional statement-ending semicolons
- A small, approachable language with a path toward a compiled runtime

## Try it

Install NetraLang from PyPI once it has been published:

```powershell
python -m pip install netralang
netra --help
```

For local development, install the project in editable mode with
`python -m pip install -e .`.

```text
let greeting = "Hello, world!";
print(greeting);
```

Run the REPL with `netra`, or execute a source file with
`netra run examples/hello.nt` (the legacy `python -m src.main` commands still
work). Launch the desktop editor and runner with `netraforge` or
`netra studio`. The studio
includes file tabs and an explorer, save/format/run actions, selectable themes,
and a local browser preview that can be stopped from the Terminal panel.

### Installing project dependencies

`netra install PACKAGE` installs a package from PyPI into the active Python
environment and records its name in the current folder's `package.json`.
This is Python-environment dependency management; it does not add an import
system or third-party module support to NetraLang source code.

The `netra pay` command is intentionally unavailable until a payment provider
and region are configured. It does not initiate a payment or dial a USSD code.

### NetraForge site

The project overview is [NetraForge](docs/index.html). To publish it with
GitHub Pages, configure the repository's Pages source to the `docs` folder on
its publishing branch. The page is static and can also be hosted by any static
site provider.

To write keywords in another language, create a UTF-8 JSON file mapping the
English keyword names to translated words:

```json
{
  "let": "اجعل",
  "fn": "دالة",
  "return": "أرجع",
  "if": "إذا",
  "else": "وإلا",
  "print": "اطبع"
}
```

Pass it to the REPL or source-file runner with
`python -m src.main --keywords keywords.json examples/hello.nt`. The same
mapping can be passed to the Python API as `interpret(source, keywords=...)`.
English keywords remain available, and identifiers may use Unicode.

The built-in `en`, `rw`, and `fr` keyword profiles can be selected with
`--language`. For example, `python -m src.main --language fr examples/hello.nt`.
Use `--save-language` with `--language` to make that profile the default.

The language currently supports integers, strings, booleans, arithmetic and
comparison operators, conditionals, lexical block scopes, and functions with
closures and `return`. See [the language spec](docs/language-spec.md) for
details.

The experimental C backend is in `netra_c`; it compiles a documented subset
of the language through generated C and GCC. Launch the same desktop studio
through `python -m src.ide.studio`. Extension manifests are discovered by
`src.ide.plugin_manager`; extension code is not executed automatically.
Studio preferences are available from the bottom of the Explorer sidebar and
persist in `~/.netralang_studio.json`. They include the theme, language, editor
font size, indentation width, line wrapping, save-before-run, and status-bar
visibility.

## Performance and implementation status

The current Python tree-walking interpreter is a reference implementation;
it is not expected to outperform Python. Higher performance is a future goal
for a compiled or native backend. The Ruby and C++ directories currently hold
placeholders, not production runtimes.
