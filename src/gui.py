import html
import threading
import webbrowser
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from pathlib import Path
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from src.interpreter import interpret
from src.ide.settings import DEFAULT_SETTINGS, load_settings, save_settings
from src.language_config import get_keyword_profile

DEFAULT_SOURCE = (
    "fn add(a, b) {\n"
    "  return a + b;\n"
    "}\n\n"
    'print(add(20, 22));\n'
)

THEMES = {
    "Netra Night (Default)": {
        "background": "#0b1020",
        "panel": "#111827",
        "editor": "#080d19",
        "foreground": "#e6edf7",
        "muted": "#9aa9bd",
        "accent": "#2454df",
        "accent_active": "#3671f3",
        "border": "#263349",
        "selection": "#264579",
    },
    "Light": {
        "background": "#e9edf4",
        "panel": "#ffffff",
        "editor": "#ffffff",
        "foreground": "#1b2535",
        "muted": "#59677b",
        "accent": "#2454df",
        "accent_active": "#3671f3",
        "border": "#c5ceda",
        "selection": "#b9d1ff",
    },
    "Deep Blue": {
        "background": "#071827",
        "panel": "#0b2438",
        "editor": "#06121e",
        "foreground": "#e2f2ff",
        "muted": "#91b5cc",
        "accent": "#087e9d",
        "accent_active": "#0a9db7",
        "border": "#1d455c",
        "selection": "#14516c",
    },
    "Midnight": {
        "background": "#11111b",
        "panel": "#181825",
        "editor": "#11111b",
        "foreground": "#cdd6f4",
        "muted": "#9399b2",
        "accent": "#cba6f7",
        "accent_active": "#b4befe",
        "border": "#313244",
        "selection": "#45475a",
    },
    "Dracula": {
        "background": "#282a36",
        "panel": "#21222c",
        "editor": "#191a21",
        "foreground": "#f8f8f2",
        "muted": "#a7a9be",
        "accent": "#bd93f9",
        "accent_active": "#ff79c6",
        "border": "#44475a",
        "selection": "#44475a",
    },
    "Monokai": {
        "background": "#272822",
        "panel": "#1e1f1c",
        "editor": "#1e1f1c",
        "foreground": "#f8f8f2",
        "muted": "#a6a69c",
        "accent": "#a6e22e",
        "accent_active": "#e6db74",
        "border": "#49483e",
        "selection": "#49483e",
    },
    "Nord": {
        "background": "#2e3440",
        "panel": "#3b4252",
        "editor": "#242933",
        "foreground": "#eceff4",
        "muted": "#aeb9ca",
        "accent": "#88c0d0",
        "accent_active": "#8fbcbb",
        "border": "#4c566a",
        "selection": "#434c5e",
    },
    "Solarized Dark": {
        "background": "#002b36",
        "panel": "#073642",
        "editor": "#00212b",
        "foreground": "#eee8d5",
        "muted": "#93a1a1",
        "accent": "#268bd2",
        "accent_active": "#2aa198",
        "border": "#586e75",
        "selection": "#073642",
    },
    "Solarized Light": {
        "background": "#fdf6e3",
        "panel": "#eee8d5",
        "editor": "#fffbf0",
        "foreground": "#586e75",
        "muted": "#839496",
        "accent": "#268bd2",
        "accent_active": "#2aa198",
        "border": "#d3cbb7",
        "selection": "#eee8d5",
    },
    "Forest": {
        "background": "#14201b",
        "panel": "#1c2b24",
        "editor": "#101a15",
        "foreground": "#e0eadf",
        "muted": "#a0b6a2",
        "accent": "#72b788",
        "accent_active": "#98c9a3",
        "border": "#31483a",
        "selection": "#315943",
    },
    "Rose Pine": {
        "background": "#191724",
        "panel": "#1f1d2e",
        "editor": "#16141f",
        "foreground": "#e0def4",
        "muted": "#908caa",
        "accent": "#ebbcba",
        "accent_active": "#f6c177",
        "border": "#393552",
        "selection": "#403d52",
    },
    "Gruvbox Dark": {
        "background": "#282828",
        "panel": "#32302f",
        "editor": "#1d2021",
        "foreground": "#ebdbb2",
        "muted": "#a89984",
        "accent": "#fabd2f",
        "accent_active": "#fe8019",
        "border": "#504945",
        "selection": "#504945",
    },
    "High Contrast": {
        "background": "#000000",
        "panel": "#101010",
        "editor": "#000000",
        "foreground": "#ffffff",
        "muted": "#d0d0d0",
        "accent": "#00aaff",
        "accent_active": "#44ccff",
        "border": "#777777",
        "selection": "#0055aa",
    },
}


def run_source(source, language="en"):
    output = StringIO()
    with redirect_stdout(output):
        result = interpret(source, keywords=get_keyword_profile(language))

    emitted = output.getvalue()
    if emitted:
        return emitted
    if result is not None:
        return f"{result}\n"
    return ""


def _brace_delta(line):
    delta = 0
    in_string = False
    escaped = False
    for character in line:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character == "{":
            delta += 1
        elif character == "}":
            delta -= 1
    return delta


def format_source(source, indent_width=2):
    depth = 0
    formatted = []
    for line in source.splitlines():
        stripped = line.strip()
        if not stripped:
            formatted.append("")
            continue
        leading_closers = len(stripped) - len(stripped.lstrip("}"))
        line_depth = max(0, depth - leading_closers)
        formatted.append(" " * (indent_width * line_depth) + stripped)
        depth = max(0, depth + _brace_delta(stripped))
    result = "\n".join(formatted)
    if source.endswith(("\n", "\r")):
        result += "\n"
    return result


def build_preview_html(output):
    escaped_output = html.escape(output)
    return (
        "<!doctype html>\n"
        '<html lang="en"><meta charset="utf-8">\n'
        "<title>NetraLang Preview</title>\n"
        "<style>"
        "body{background:#080d19;color:#e6edf7;font:15px/1.6 "
        "Consolas,monospace;margin:2rem}"
        "pre{white-space:pre-wrap}"
        "</style>\n"
        f"<pre>{escaped_output}</pre>\n"
        "</html>"
    )


class NetraLangStudio:
    def __init__(self, root):
        self.root = root
        self.root.title("NetraLang Studio")
        self.root.geometry("1320x860")
        self.root.minsize(900, 600)
        self.style = ttk.Style(root)
        self.style.theme_use("clam")

        self.documents = {}
        self.workspace = Path.cwd()
        self.active_server = None
        self.server_thread = None
        try:
            self.settings = load_settings()
        except (OSError, ValueError) as exc:
            self.settings = dict(DEFAULT_SETTINGS)
            messagebox.showwarning(
                "Studio Settings",
                f"Could not load saved settings. Defaults will be used.\n\n{exc}",
                parent=root,
            )
        if self.settings["theme"] not in THEMES and self.settings["theme"] != "Custom":
            self.settings["theme"] = DEFAULT_SETTINGS["theme"]
        selected_theme = self.settings["theme"]
        self.custom_colors = None
        self.colors = dict(THEMES.get(selected_theme, THEMES["Netra Night (Default)"]))
        if selected_theme == "Custom" and self.settings["custom_accent"]:
            self.colors["accent"] = self.settings["custom_accent"]
            self.colors["accent_active"] = self.settings["custom_accent"]
        self.language = tk.StringVar(root, value=self.settings["language"])
        self.source_mode = tk.StringVar(root, value="Use profile")
        self.theme_name = tk.StringVar(root, value=selected_theme)
        self.status = tk.StringVar(root, value="Ready")

        self._build_menus()
        self._build_layout()
        self.apply_theme()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Control-Return>", self._run_shortcut)
        self.root.bind("<Control-s>", lambda _event: self.save_current())
        self.root.bind("<Control-Shift-S>", lambda _event: self.save_as())
        self.root.bind("<Control-n>", lambda _event: self.new_file())
        self.root.bind("<Control-o>", lambda _event: self.open_file())

        self.new_file(content=DEFAULT_SOURCE)
        self.set_workspace(self.workspace)

    def _build_menus(self):
        self.menubar = tk.Menu(self.root, tearoff=False)
        self.menus = []
        menu_specs = [
            (
                "File",
                [
                    ("New File", self.new_file),
                    ("Open File...", self.open_file),
                    ("Open Folder...", self.open_folder),
                    None,
                    ("Save", self.save_current),
                    ("Save As...", self.save_as),
                    None,
                    ("Exit", self.close),
                ],
            ),
            (
                "Edit",
                [
                    ("Undo", self.undo),
                    ("Redo", self.redo),
                    None,
                    ("Find...", self.find),
                    ("Select All", self.select_all),
                ],
            ),
            (
                "Selection",
                [
                    ("Select All", self.select_all),
                    ("Indent", lambda: self.change_indent(self.settings["tab_width"])),
                    ("Outdent", lambda: self.change_indent(-self.settings["tab_width"])),
                ],
            ),
            (
                "View",
                [
                    ("Toggle Preview", self.toggle_preview),
                    ("Dashboard", self.show_dashboard),
                ],
            ),
            (
                "Go",
                [
                    ("Go to Line...", self.go_to_line),
                    ("Next Tab", lambda: self.change_tab(1)),
                    ("Previous Tab", lambda: self.change_tab(-1)),
                ],
            ),
            (
                "Run",
                [
                    ("Run", self.run_program),
                    ("Run in Browser", self.run_in_browser),
                    ("Stop Server", self.stop_server),
                ],
            ),
            (
                "Terminal",
                [
                    ("Show Terminal", lambda: self.select_bottom_tab(self.terminal_tab)),
                    ("Clear", self.clear_active_panel),
                    ("Stop Server", self.stop_server),
                ],
            ),
            (
                "Help",
                [
                    ("About NetraLang Studio", self.show_about),
                ],
            ),
        ]
        for label, entries in menu_specs:
            menu = tk.Menu(self.menubar, tearoff=False)
            for entry in entries:
                if entry is None:
                    menu.add_separator()
                else:
                    text, command = entry
                    menu.add_command(label=text, command=command)
            self.menubar.add_cascade(label=label, menu=menu)
            self.menus.append(menu)
        self.root.configure(menu=self.menubar)

    def _build_layout(self):
        header = ttk.Frame(self.root, padding=(12, 8))
        header.pack(fill="x")
        ttk.Label(header, text="NetraLang", style="Brand.TLabel").pack(side="left")
        ttk.Label(
            header,
            text="WORKBENCH / LANGUAGE STUDIO",
            style="Muted.TLabel",
        ).pack(side="left", padx=(12, 0), pady=(4, 0))

        header_right = ttk.Frame(header)
        header_right.pack(side="right")
        language_picker = ttk.Combobox(
            header_right,
            textvariable=self.language,
            values=("en", "rw", "fr"),
            state="readonly",
            width=5,
        )
        language_picker.pack(side="left", padx=4)
        language_picker.bind("<<ComboboxSelected>>", self._language_changed)
        ttk.Button(
            header_right,
            text="Customize Theme",
            command=self.customize_theme,
        ).pack(side="left", padx=4)
        self.theme_picker = ttk.Combobox(
            header_right,
            textvariable=self.theme_name,
            values=(*THEMES.keys(), "Custom"),
            state="readonly",
            width=23,
        )
        self.theme_picker.pack(side="left", padx=4)
        self.theme_picker.bind("<<ComboboxSelected>>", self.change_theme)

        workspace = ttk.Panedwindow(self.root, orient="horizontal")
        workspace.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        sidebar = ttk.Frame(workspace, width=220, padding=6)
        center = ttk.Frame(workspace)
        workspace.add(sidebar, weight=1)
        workspace.add(center, weight=5)

        self._build_sidebar(sidebar)
        self._build_editor(center)

        self.status_bar = ttk.Frame(self.root, padding=(8, 4))
        self.status_bar.pack(fill="x")
        ttk.Label(self.status_bar, textvariable=self.status).pack(side="left")
        ttk.Label(
            self.status_bar,
            text="NetraLang v0.1.0",
            style="Muted.TLabel",
        ).pack(side="right")

    def _build_sidebar(self, sidebar):
        ttk.Label(sidebar, text="Explorer", style="Section.TLabel").pack(
            anchor="w", pady=(2, 8)
        )
        actions = (
            ("Open Folder", self.open_folder),
            ("New File", self.new_file),
            ("Save", self.save_current),
            ("Run", self.run_program),
            ("Run in Browser", self.run_in_browser),
        )
        for label, command in actions:
            style = "Browser.TButton" if label == "Run in Browser" else "Accent.TButton"
            ttk.Button(sidebar, text=label, command=command, style=style).pack(
                fill="x", pady=2
            )

        ttk.Separator(sidebar).pack(fill="x", pady=8)
        self.workspace_label = ttk.Label(
            sidebar, text=str(self.workspace), style="Muted.TLabel"
        )
        self.workspace_label.pack(anchor="w", pady=(0, 4))
        self.explorer = ttk.Treeview(sidebar, show="tree", selectmode="browse")
        self.explorer.pack(fill="both", expand=True)
        self.explorer.bind("<<TreeviewOpen>>", self._populate_tree_item)
        self.explorer.bind("<Double-1>", self._open_tree_selection)
        ttk.Separator(sidebar).pack(side="bottom", fill="x", pady=(8, 4))
        ttk.Button(
            sidebar,
            text="Settings",
            command=self.show_settings,
            style="TButton",
        ).pack(side="bottom", fill="x", pady=(0, 3))

    def _build_editor(self, center):
        action_bar = ttk.Frame(center, padding=(4, 4))
        action_bar.pack(fill="x")
        actions = (
            ("+", self.new_file, "Accent.TButton"),
            ("Format Document", self.format_document, "TButton"),
            ("Save", self.save_current, "TButton"),
            ("Save As...", self.save_as, "TButton"),
            ("Run in Browser", self.run_in_browser, "Browser.TButton"),
            ("Hide Preview", self.toggle_preview, "TButton"),
            ("Dashboard", self.show_dashboard, "Accent.TButton"),
        )
        for label, command, style in actions:
            button = ttk.Button(action_bar, text=label, command=command, style=style)
            button.pack(side="left", padx=2)
            if label == "Hide Preview":
                self.preview_toggle_button = button

        ttk.Combobox(
            action_bar,
            textvariable=self.source_mode,
            values=("Use profile", "English keywords"),
            state="readonly",
            width=17,
        ).pack(side="left", padx=(4, 8))

        self.editor_tabs = ttk.Notebook(center)
        self.editor_tabs.pack(fill="both", expand=True, padx=4, pady=(0, 5))
        self.editor_tabs.bind("<<NotebookTabChanged>>", self._tab_changed)

        self.bottom = ttk.Frame(center, height=230)
        self.bottom.pack(side="bottom", fill="x", padx=4)
        self.bottom.pack_propagate(False)
        bottom_toolbar = ttk.Frame(self.bottom, padding=(4, 3))
        bottom_toolbar.pack(fill="x")
        ttk.Button(
            bottom_toolbar,
            text="Clear",
            command=self.clear_active_panel,
            style="Accent.TButton",
        ).pack(side="left", padx=2)
        self.stop_button = ttk.Button(
            bottom_toolbar,
            text="Stop Server",
            command=self.stop_server,
            state="disabled",
        )
        self.stop_button.pack(side="left", padx=2)

        self.bottom_tabs = ttk.Notebook(self.bottom)
        self.bottom_tabs.pack(fill="both", expand=True)
        self.terminal_tab = self._make_output_tab("Terminal")
        self.preview_tab = self._make_output_tab("Preview")
        self.output_tab = self._make_output_tab("Output")
        self.output_widgets = {
            "Terminal": self.terminal_tab[1],
            "Preview": self.preview_tab[1],
            "Output": self.output_tab[1],
        }

    def _make_output_tab(self, label):
        frame = ttk.Frame(self.bottom_tabs, padding=4)
        text = tk.Text(frame, wrap="word", height=7, state="disabled", font=("Consolas", 10))
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.bottom_tabs.add(frame, text=label)
        return frame, text

    def _add_document(self, title, content="", path=None):
        page = ttk.Frame(self.editor_tabs)
        page.rowconfigure(0, weight=1)
        page.columnconfigure(0, weight=1)
        editor = tk.Text(
            page,
            undo=True,
            maxundo=-1,
            wrap="word" if self.settings["word_wrap"] else "none",
            font=("Consolas", self.settings["editor_font_size"]),
            padx=8,
            pady=8,
        )
        editor.configure(tabs=(self.settings["tab_width"] * self.settings["editor_font_size"],))
        vertical = ttk.Scrollbar(page, orient="vertical", command=editor.yview)
        horizontal = ttk.Scrollbar(page, orient="horizontal", command=editor.xview)
        editor.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        editor.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        document = {
            "page": page,
            "editor": editor,
            "path": Path(path) if path else None,
            "dirty": False,
            "title": title,
        }
        self.documents[str(page)] = document
        editor.insert("1.0", content)
        editor.edit_modified(False)
        editor.bind(
            "<<Modified>>",
            lambda _event, current=document: self._document_modified(current),
        )
        editor.bind("<Tab>", self._insert_indent)
        editor.bind("<Shift-Tab>", lambda _event: self._outdent_current_line())
        self.editor_tabs.add(page, text=title)
        self.editor_tabs.select(page)
        editor.focus_set()
        return document

    def new_file(self, content=""):
        number = 1
        while any(
            document["path"] is None and document["title"] == f"untitled-{number}"
            for document in self.documents.values()
        ):
            number += 1
        self._add_document(f"untitled-{number}", content)
        self.status.set("New file")

    def _document_modified(self, document):
        editor = document["editor"]
        if editor.edit_modified():
            document["dirty"] = True
            editor.edit_modified(False)
            self._update_document_label(document)

    def _update_document_label(self, document):
        name = document["path"].name if document["path"] else document["title"]
        label = f"{name}{' *' if document['dirty'] else ''}"
        self.editor_tabs.tab(document["page"], text=label)
        self._tab_changed()

    def _current_document(self):
        return self.documents.get(self.editor_tabs.select())

    def _tab_changed(self, _event=None):
        document = self._current_document()
        if document:
            name = document["path"].name if document["path"] else document["title"]
            self.status.set(f"Editing {name}")

    def open_file(self, path=None):
        if path is None:
            selected = filedialog.askopenfilename(
                parent=self.root,
                initialdir=self.workspace,
                filetypes=(
                    ("NetraLang files", "*.nt"),
                    ("Text files", "*.txt"),
                    ("All files", "*.*"),
                ),
            )
            if not selected:
                return
            path = Path(selected)
        else:
            path = Path(path)

        resolved = str(path.resolve())
        for document_id, document in self.documents.items():
            if document["path"] and str(document["path"].resolve()) == resolved:
                self.editor_tabs.select(document_id)
                return
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("Open File", str(exc), parent=self.root)
            return
        self._add_document(path.name, content, path)
        self.status.set(f"Opened {path.name}")

    def open_folder(self):
        selected = filedialog.askdirectory(
            parent=self.root,
            initialdir=self.workspace,
            title="Open Project Folder",
        )
        if selected:
            self.set_workspace(Path(selected))

    def set_workspace(self, path):
        self.workspace = Path(path).resolve()
        self.workspace_label.configure(text=self.workspace.name or str(self.workspace))
        self.explorer.delete(*self.explorer.get_children())
        root_item = self.explorer.insert(
            "",
            "end",
            text=self.workspace.name or str(self.workspace),
            values=(str(self.workspace),),
            open=True,
        )
        self._insert_directory_children(root_item, self.workspace)
        self.status.set(f"Workspace: {self.workspace}")

    def _insert_directory_children(self, item, path):
        try:
            entries = sorted(
                path.iterdir(),
                key=lambda entry: (not entry.is_dir(), entry.name.casefold()),
            )
        except OSError as exc:
            self._append_terminal(f"Explorer error: {exc}")
            return
        for entry in entries:
            child = self.explorer.insert(
                item,
                "end",
                text=entry.name,
                values=(str(entry),),
            )
            if entry.is_dir() and not entry.is_symlink():
                self.explorer.insert(child, "end", text="(loading)")

    def _populate_tree_item(self, _event=None):
        item = self.explorer.focus()
        children = self.explorer.get_children(item)
        if not children or self.explorer.item(children[0], "text") != "(loading)":
            return
        self.explorer.delete(*children)
        values = self.explorer.item(item, "values")
        if values:
            self._insert_directory_children(item, Path(values[0]))

    def _open_tree_selection(self, _event=None):
        item = self.explorer.focus()
        values = self.explorer.item(item, "values")
        if not values:
            return
        path = Path(values[0])
        if path.is_file():
            self.open_file(path)

    def save_current(self):
        document = self._current_document()
        if document is None:
            self.new_file()
            document = self._current_document()
        if document["path"] is None:
            return self.save_as()
        return self._save_document(document)

    def _save_document(self, document):
        if document["path"] is None:
            return False
        try:
            document["path"].write_text(
                document["editor"].get("1.0", "end-1c"),
                encoding="utf-8",
            )
        except OSError as exc:
            messagebox.showerror("Save File", str(exc), parent=self.root)
            return False
        document["dirty"] = False
        document["editor"].edit_modified(False)
        self._update_document_label(document)
        self.status.set(f"Saved {document['path'].name}")
        return True

    def save_as(self):
        document = self._current_document()
        if document is None:
            self.new_file()
            document = self._current_document()
        initial_file = (
            document["path"].name if document["path"] else document["title"] + ".nt"
        )
        selected = filedialog.asksaveasfilename(
            parent=self.root,
            initialdir=self.workspace,
            initialfile=initial_file,
            defaultextension=".nt",
            filetypes=(("NetraLang files", "*.nt"), ("All files", "*.*")),
        )
        if not selected:
            return False
        document["path"] = Path(selected)
        return self._save_document(document)

    def format_document(self):
        document = self._current_document()
        if document is None:
            return
        editor = document["editor"]
        formatted = format_source(
            editor.get("1.0", "end-1c"),
            indent_width=self.settings["tab_width"],
        )
        editor.delete("1.0", "end")
        editor.insert("1.0", formatted)
        self.status.set("Document formatted")

    def _selected_language(self):
        if self.source_mode.get() == "English keywords":
            return "en"
        return self.language.get()

    def _execute_source(self):
        document = self._current_document()
        if document is None:
            return "", False
        if self.settings["auto_save_before_run"] and document["dirty"]:
            if document["path"] is None:
                self._append_terminal("Auto-save skipped: save this untitled file first.")
            elif not self._save_document(document):
                return "", False
        try:
            result = run_source(
                document["editor"].get("1.0", "end-1c"),
                self._selected_language(),
            )
        except (ValueError, SyntaxError, NameError, TypeError, ZeroDivisionError) as exc:
            result = f"Error: {exc}\n"
            self._set_output("Output", result)
            self._set_output("Preview", result)
            self._append_terminal(f"Run failed: {exc}")
            self.status.set("Run failed")
            return result, False

        self._set_output("Output", result)
        self._set_output("Preview", result)
        self._append_terminal("Execution finished.")
        self.status.set("Run finished")
        return result, True

    def run_program(self):
        result, succeeded = self._execute_source()
        self.select_bottom_tab(self.output_tab)
        return result if succeeded else None

    def run_in_browser(self):
        result, succeeded = self._execute_source()
        if not succeeded:
            self.select_bottom_tab(self.output_tab)
            return
        self.select_bottom_tab(self.preview_tab)
        self._start_preview_server(result)

    def _start_preview_server(self, output):
        self.stop_server()
        page = build_preview_html(output)

        class PreviewHandler(BaseHTTPRequestHandler):
            def do_GET(handler_self):
                if handler_self.path != "/":
                    handler_self.send_error(404)
                    return
                body = page.encode("utf-8")
                handler_self.send_response(200)
                handler_self.send_header("Content-Type", "text/html; charset=utf-8")
                handler_self.send_header("Content-Length", str(len(body)))
                handler_self.end_headers()
                handler_self.wfile.write(body)

            def log_message(handler_self, _format, *_args):
                return

        try:
            server = ThreadingHTTPServer(("127.0.0.1", 0), PreviewHandler)
        except OSError as exc:
            messagebox.showerror("Browser Preview", str(exc), parent=self.root)
            self.status.set("Could not start preview server")
            return
        server.daemon_threads = True
        self.active_server = server
        self.server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        self.server_thread.start()
        self.stop_button.configure(state="normal")
        url = f"http://127.0.0.1:{server.server_port}/"
        self._append_terminal(f"Preview server started: {url}")
        if webbrowser.open(url):
            self.status.set("Preview opened in browser")
        else:
            self.status.set(f"Preview server running at {url}")
            self._append_terminal("The browser did not open automatically; use the URL above.")

    def stop_server(self):
        if self.active_server is None:
            self.status.set("No preview server is running")
            return
        server = self.active_server
        server.shutdown()
        server.server_close()
        if self.server_thread:
            self.server_thread.join(timeout=1)
        self.active_server = None
        self.server_thread = None
        self.stop_button.configure(state="disabled")
        self._append_terminal("Preview server stopped.")
        self.status.set("Preview server stopped")

    def _set_output(self, panel, content):
        widget = self.output_widgets[panel]
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    def _append_terminal(self, message):
        terminal = self.output_widgets["Terminal"]
        terminal.configure(state="normal")
        terminal.insert("end", message + "\n")
        terminal.see("end")
        terminal.configure(state="disabled")

    def clear_active_panel(self):
        selected = self.bottom_tabs.select()
        for name, (frame, _widget) in (
            ("Terminal", self.terminal_tab),
            ("Preview", self.preview_tab),
            ("Output", self.output_tab),
        ):
            if selected == str(frame):
                self._set_output(name, "")
                self.status.set(f"{name} cleared")
                return
        self._set_output("Terminal", "")

    def select_bottom_tab(self, tab):
        self.bottom_tabs.select(tab[0])

    def toggle_preview(self):
        if self.bottom_tabs.tab(self.preview_tab[0], "state") == "hidden":
            self.bottom_tabs.tab(self.preview_tab[0], state="normal")
            self.preview_toggle_button.configure(text="Hide Preview")
            self.status.set("Preview tab shown")
        else:
            if self.bottom_tabs.select() == str(self.preview_tab[0]):
                self.select_bottom_tab(self.output_tab)
            self.bottom_tabs.tab(self.preview_tab[0], state="hidden")
            self.preview_toggle_button.configure(text="Show Preview")
            self.status.set("Preview tab hidden")

    def customize_theme(self):
        selected = colorchooser.askcolor(
            color=self.colors["accent"],
            parent=self.root,
            title="Choose accent color",
        )[1]
        if not selected:
            return
        self.custom_colors = dict(self.colors)
        self.custom_colors["accent"] = selected
        self.custom_colors["accent_active"] = selected
        self.theme_name.set("Custom")
        self.colors = dict(self.custom_colors)
        self.apply_theme()
        self.settings["theme"] = "Custom"
        self.settings["custom_accent"] = selected
        self._save_preferences()
        self.status.set("Custom theme applied")

    def show_settings(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("NetraLang Studio Settings")
        dialog.geometry("440x420")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        content = ttk.Frame(dialog, padding=18)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="Settings", style="Brand.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12)
        )

        theme = tk.StringVar(dialog, value=self.theme_name.get())
        language = tk.StringVar(dialog, value=self.language.get())
        font_size = tk.IntVar(dialog, value=self.settings["editor_font_size"])
        tab_width = tk.StringVar(dialog, value=str(self.settings["tab_width"]))
        word_wrap = tk.BooleanVar(dialog, value=self.settings["word_wrap"])
        auto_save = tk.BooleanVar(
            dialog,
            value=self.settings["auto_save_before_run"],
        )
        show_status = tk.BooleanVar(
            dialog,
            value=self.settings["show_status_bar"],
        )

        controls = (
            ("Color theme", ttk.Combobox(
                content,
                textvariable=theme,
                values=(*THEMES.keys(), "Custom"),
                state="readonly",
            )),
            ("Language profile", ttk.Combobox(
                content,
                textvariable=language,
                values=("en", "rw", "fr"),
                state="readonly",
            )),
            ("Editor font size", ttk.Spinbox(
                content,
                from_=8,
                to=32,
                textvariable=font_size,
                width=8,
            )),
            ("Indent width", ttk.Combobox(
                content,
                textvariable=tab_width,
                values=("2", "4", "8"),
                state="readonly",
                width=8,
            )),
        )
        for row, (label, control) in enumerate(controls, start=1):
            ttk.Label(content, text=label).grid(
                row=row, column=0, sticky="w", pady=5, padx=(0, 16)
            )
            control.grid(row=row, column=1, sticky="ew", pady=5)

        ttk.Checkbutton(
            content,
            text="Wrap long editor lines",
            variable=word_wrap,
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(
            content,
            text="Auto-save named files before running",
            variable=auto_save,
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(
            content,
            text="Show status bar",
            variable=show_status,
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=4)

        buttons = ttk.Frame(content)
        buttons.grid(row=8, column=0, columnspan=2, sticky="e", pady=(18, 0))

        def save_and_close():
            try:
                selected_font_size = font_size.get()
            except (tk.TclError, ValueError):
                messagebox.showerror(
                    "Invalid setting",
                    "Editor font size must be a number from 8 to 32.",
                    parent=dialog,
                )
                return
            selected = {
                "theme": theme.get(),
                "custom_accent": (
                    self.settings["custom_accent"]
                    if theme.get() == "Custom"
                    else None
                ),
                "language": language.get(),
                "editor_font_size": selected_font_size,
                "tab_width": int(tab_width.get()),
                "word_wrap": word_wrap.get(),
                "auto_save_before_run": auto_save.get(),
                "show_status_bar": show_status.get(),
            }
            if self.apply_settings(selected):
                dialog.destroy()

        ttk.Button(
            buttons,
            text="Cancel",
            command=dialog.destroy,
        ).pack(side="right", padx=(6, 0))
        ttk.Button(
            buttons,
            text="Save Settings",
            style="Accent.TButton",
            command=save_and_close,
        ).pack(side="right")
        content.columnconfigure(1, weight=1)

    def apply_settings(self, settings):
        if settings["theme"] not in THEMES and settings["theme"] != "Custom":
            messagebox.showerror("Invalid setting", "Choose a listed theme.", parent=self.root)
            return False
        if settings["theme"] == "Custom" and not settings["custom_accent"]:
            settings["custom_accent"] = self.colors["accent"]
        try:
            save_settings(settings)
        except (OSError, ValueError) as exc:
            messagebox.showerror(
                "Could not save settings",
                str(exc),
                parent=self.root,
            )
            return False

        self.settings = dict(settings)
        self.theme_name.set(settings["theme"])
        self.language.set(settings["language"])
        if settings["theme"] == "Custom":
            self.colors = dict(THEMES["Netra Night (Default)"])
            self.colors["accent"] = settings["custom_accent"]
            self.colors["accent_active"] = settings["custom_accent"]
        else:
            self.colors = dict(THEMES[settings["theme"]])

        for document in self.documents.values():
            editor = document["editor"]
            editor.configure(
                font=("Consolas", settings["editor_font_size"]),
                wrap="word" if settings["word_wrap"] else "none",
                tabs=(settings["tab_width"] * settings["editor_font_size"],),
            )
        if settings["show_status_bar"]:
            if not self.status_bar.winfo_manager():
                self.status_bar.pack(fill="x")
        else:
            self.status_bar.pack_forget()
        self.apply_theme()
        self.status.set("Settings saved")
        return True

    def _save_preferences(self):
        try:
            save_settings(self.settings)
        except (OSError, ValueError) as exc:
            messagebox.showerror(
                "Could not save settings",
                str(exc),
                parent=self.root,
            )

    def _language_changed(self, _event=None):
        self.settings["language"] = self.language.get()
        self._save_preferences()
        self.status.set(f"Language: {self.language.get()}")

    def _insert_indent(self, _event=None):
        document = self._current_document()
        if document is None:
            return "break"
        document["editor"].insert("insert", " " * self.settings["tab_width"])
        return "break"

    def _outdent_current_line(self):
        self.change_indent(-self.settings["tab_width"])

    def change_theme(self, _event=None):
        name = self.theme_name.get()
        if name == "Custom":
            if self.custom_colors is None:
                self.customize_theme()
            else:
                self.colors = dict(self.custom_colors)
                self.apply_theme()
        else:
            self.colors = dict(THEMES[name])
            self.apply_theme()
        self.settings["theme"] = name
        if name != "Custom":
            self.settings["custom_accent"] = None
        elif self.custom_colors:
            self.settings["custom_accent"] = self.custom_colors["accent"]
        self._save_preferences()
        self.status.set(f"Theme: {self.theme_name.get()}")

    def apply_theme(self):
        colors = self.colors
        background = colors["background"]
        panel = colors["panel"]
        foreground = colors["foreground"]
        self.root.configure(background=background)
        self.style.configure(".", background=background, foreground=foreground)
        self.style.configure("TFrame", background=background)
        self.style.configure("TLabel", background=background, foreground=foreground)
        self.style.configure(
            "Muted.TLabel",
            background=background,
            foreground=colors["muted"],
        )
        self.style.configure(
            "Brand.TLabel",
            background=background,
            foreground=foreground,
            font=("Segoe UI", 16, "bold"),
        )
        self.style.configure(
            "Section.TLabel",
            background=background,
            foreground=foreground,
            font=("Segoe UI", 10, "bold"),
        )
        self.style.configure(
            "TButton",
            background=panel,
            foreground=foreground,
            padding=(8, 5),
            borderwidth=1,
        )
        self.style.map(
            "TButton",
            background=[("active", colors["border"])],
            foreground=[("disabled", colors["muted"])],
        )
        self.style.configure(
            "Accent.TButton",
            background=colors["accent"],
            foreground="#ffffff",
            padding=(8, 5),
        )
        self.style.map(
            "Accent.TButton",
            background=[("active", colors["accent_active"])],
        )
        self.style.configure(
            "Browser.TButton",
            background="#087e9d",
            foreground="#ffffff",
            padding=(8, 5),
        )
        self.style.map("Browser.TButton", background=[("active", "#0a9db7")])
        self.style.configure(
            "TNotebook",
            background=background,
            borderwidth=0,
        )
        self.style.configure(
            "TNotebook.Tab",
            background=panel,
            foreground=foreground,
            padding=(10, 5),
        )
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", colors["accent"])],
            foreground=[("selected", "#ffffff")],
        )
        self.style.configure(
            "Treeview",
            background=panel,
            fieldbackground=panel,
            foreground=foreground,
            rowheight=23,
            bordercolor=colors["border"],
        )
        self.style.map(
            "Treeview",
            background=[("selected", colors["selection"])],
            foreground=[("selected", foreground)],
        )
        self.style.configure(
            "TCombobox",
            fieldbackground=panel,
            background=panel,
            foreground=foreground,
            arrowcolor=foreground,
        )
        self.style.configure(
            "TPanedwindow",
            background=background,
            sashrelief="flat",
        )
        self.menubar.configure(
            background=background,
            foreground=foreground,
            activebackground=colors["accent"],
            activeforeground="#ffffff",
        )
        for menu in self.menus:
            menu.configure(
                background=background,
                foreground=foreground,
                activebackground=colors["accent"],
                activeforeground="#ffffff",
            )
        for document in self.documents.values():
            self._style_text(document["editor"])
        if hasattr(self, "output_widgets"):
            for widget in self.output_widgets.values():
                self._style_text(widget)

    def _style_text(self, widget):
        widget.configure(
            background=self.colors["editor"],
            foreground=self.colors["foreground"],
            insertbackground=self.colors["foreground"],
            selectbackground=self.colors["selection"],
            selectforeground=self.colors["foreground"],
            relief="flat",
            borderwidth=0,
        )

    def show_dashboard(self):
        dashboard = tk.Toplevel(self.root)
        dashboard.title("NetraLang Dashboard")
        dashboard.geometry("420x300")
        dashboard.transient(self.root)
        frame = ttk.Frame(dashboard, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Dashboard", style="Brand.TLabel").pack(anchor="w")
        ttk.Label(
            frame,
            text=f"Workspace: {self.workspace}",
            wraplength=370,
        ).pack(anchor="w", pady=(12, 4))
        ttk.Label(
            frame,
            text=f"Open documents: {len(self.documents)}    Language profile: {self.language.get()}",
        ).pack(anchor="w", pady=4)
        ttk.Button(
            frame,
            text="New File",
            style="Accent.TButton",
            command=lambda: (self.new_file(), dashboard.destroy()),
        ).pack(fill="x", pady=(12, 4))
        ttk.Button(
            frame,
            text="Run Current File",
            command=lambda: (self.run_program(), dashboard.destroy()),
        ).pack(fill="x", pady=4)
        ttk.Button(
            frame,
            text="Open Folder...",
            command=lambda: (dashboard.destroy(), self.open_folder()),
        ).pack(fill="x", pady=4)

    def show_about(self):
        messagebox.showinfo(
            "About NetraLang Studio",
            "NetraLang Studio\nA small editor and runner for the NetraLang interpreter.",
            parent=self.root,
        )

    def undo(self):
        self._edit_action("edit_undo")

    def redo(self):
        self._edit_action("edit_redo")

    def _edit_action(self, action):
        document = self._current_document()
        if document is None:
            return
        try:
            getattr(document["editor"], action)()
        except tk.TclError:
            self.status.set("Nothing to undo" if action == "edit_undo" else "Nothing to redo")

    def select_all(self):
        document = self._current_document()
        if document:
            editor = document["editor"]
            editor.tag_add("sel", "1.0", "end-1c")
            editor.mark_set("insert", "1.0")
            editor.focus_set()

    def find(self):
        document = self._current_document()
        if document is None:
            return
        query = simpledialog.askstring("Find", "Find text:", parent=self.root)
        if not query:
            return
        editor = document["editor"]
        start = editor.index("insert")
        match = editor.search(query, start, stopindex="end", nocase=True)
        if not match:
            match = editor.search(query, "1.0", stopindex=start, nocase=True)
        if match:
            end = f"{match}+{len(query)}c"
            editor.tag_remove("sel", "1.0", "end")
            editor.tag_add("sel", match, end)
            editor.mark_set("insert", end)
            editor.see(match)
            editor.focus_set()
            self.status.set(f"Found: {query}")
        else:
            self.status.set(f"Not found: {query}")

    def go_to_line(self):
        document = self._current_document()
        if document is None:
            return
        line = simpledialog.askinteger(
            "Go to Line",
            "Line number:",
            parent=self.root,
            minvalue=1,
        )
        if line is None:
            return
        editor = document["editor"]
        editor.mark_set("insert", f"{line}.0")
        editor.see("insert")
        editor.focus_set()

    def change_tab(self, amount):
        count = len(self.editor_tabs.tabs())
        if not count:
            return
        current = self.editor_tabs.index(self.editor_tabs.select())
        self.editor_tabs.select((current + amount) % count)

    def change_indent(self, amount):
        document = self._current_document()
        if document is None:
            return
        editor = document["editor"]
        try:
            first = int(editor.index("sel.first linestart").split(".")[0])
            last = int(editor.index("sel.last linestart").split(".")[0])
        except tk.TclError:
            first = last = int(editor.index("insert").split(".")[0])
        for line in range(first, last + 1):
            start = f"{line}.0"
            if amount > 0:
                editor.insert(start, " " * amount)
            else:
                current = editor.get(start, f"{line}.{abs(amount)}")
                remove = min(len(current) - len(current.lstrip(" ")), abs(amount))
                if remove:
                    editor.delete(start, f"{line}.{remove}")

    def _run_shortcut(self, _event=None):
        self.run_program()
        return "break"

    def toggle_preview(self):
        if self.bottom_tabs.tab(self.preview_tab[0], "state") == "hidden":
            self.bottom_tabs.tab(self.preview_tab[0], state="normal")
            self.preview_toggle_button.configure(text="Hide Preview")
            self.status.set("Preview tab shown")
        else:
            if self.bottom_tabs.select() == str(self.preview_tab[0]):
                self.select_bottom_tab(self.output_tab)
            self.bottom_tabs.tab(self.preview_tab[0], state="hidden")
            self.preview_toggle_button.configure(text="Show Preview")
            self.status.set("Preview tab hidden")

    def close(self):
        for document in self.documents.values():
            if not document["dirty"]:
                continue
            name = document["path"].name if document["path"] else document["title"]
            answer = messagebox.askyesnocancel(
                "Unsaved Changes",
                f"Save changes to {name}?",
                parent=self.root,
            )
            if answer is None:
                return
            if answer and not self._save_document(document):
                return
        if self.active_server:
            server = self.active_server
            server.shutdown()
            server.server_close()
            self.active_server = None
        self.root.destroy()


def main():
    root = tk.Tk()
    NetraLangStudio(root)
    root.mainloop()


if __name__ == "__main__":
    main()
