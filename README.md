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

The embedded-browser Studio uses PySide6 WebEngine. Install the optional
desktop extra with `python -m pip install -e ".[studio]"`; without it, the
`netraforge` command continues to launch the legacy Tk Studio. The Qt Studio
can also be built as a Windows app with the build and studio extras.

### Build and install the Windows desktop app

On a Windows build machine with Python installed, build the standalone studio
application (the installed app itself does not need Python):

```powershell
python -m pip install -e ".[build,studio]"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\windows\build.ps1
```

This creates `dist\windows-diagnostics\NetraForge.exe`. To install it for the current
Windows user and create a Start Menu shortcut plus a desktop shortcut, run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\windows\install.ps1
```

The installer copies the app to `%LOCALAPPDATA%\Programs\NetraForge`, so it
does not require administrator access. The desktop shortcut is optional:
`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\windows\install.ps1 -NoDesktopShortcut`.
Uninstall with
`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\windows\install.ps1 -Uninstall`.

The bundled icon is used by the app window and shortcuts. Windows builds must
be produced on Windows; PyInstaller does not cross-compile executables.

```text
let greeting = "Hello, world!";
print(greeting);
```

Run the REPL with `netra`, or execute a source file with
`netra run examples/hello.nt` (the legacy `python -m src.main` commands still
work). Launch the desktop editor and runner with `netraforge` or
`netra studio`. The Qt Studio includes file tabs, a project explorer,
save/run actions, workspace search, a welcome page with recent files and URLs,
and an embedded browser for sign-in, web search, and Ask AI. The previous Tk
Studio remains available with `python -m src.gui --legacy`. Both studios offer
a searchable Snippet Studio with built-in/custom filters, source preview, and
editor insertion; the Qt Studio also supports creating, editing, and deleting
custom snippets. The legacy Tk Studio retains its broader theme, settings-sync,
diagnostics, and extension tools.

### Language Lens

The legacy Tk Studio can translate a file's NetraLang keywords between English,
Kinyarwanda, and French. Choose **Language → Language Lens...**, select the
target profile, and the editor converts the keywords while leaving identifiers
and quoted text intact. The selected profile is updated so the translated
program is ready to run. If a variable name would become a reserved keyword in
the target language, the translation is rejected rather than breaking the
program. The editor marks translated text as unsaved; review and save it when
ready.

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
`src.ide.plugin_manager`; extension code is not executed automatically. The
manifest browser and language translation controls are available in the legacy
Tk Studio.
Legacy Studio preferences are available from the bottom of the Explorer
sidebar and persist in `~/.netralang_studio.json`. They include layout density,
editor preferences, named profiles, searchable custom code snippets, a
keyboard-shortcut guide, and an extension manifest browser. The Snippet Studio
filters by name or source, previews line counts, and inserts at the cursor or
replaces selected editor text.

The Qt Studio keeps website sessions in a local WebEngine profile; NetraLang
does not read or synchronize passwords or browser cookies. Recent files and
URLs are also local-only. Each successful project run updates a persistent
local preview URL, which remains available from the welcome page.

The legacy Tk Studio's settings sync is opt-in. To use it, register a GitHub OAuth App with device
flow enabled, enter its public client ID in Studio Settings, enable Gist sync,
and choose **Sync Now**. Studio requests the `gist` permission and creates a
private Gist. Settings and snippets are compared by modification time; a new
device downloads an existing profile, otherwise the newer preferences are
used. The OAuth access token remains in memory for the current Studio session
and must be authorized again after restarting. Source documents and workspace
contents are not synced.

## Performance and implementation status

The current Python tree-walking interpreter is a reference implementation;
it is not expected to outperform Python. Higher performance is a future goal
for a compiled or native backend. The Ruby and C++ directories currently hold
placeholders, not production runtimes.
