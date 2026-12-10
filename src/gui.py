import html
import subprocess
import sys
import threading
import webbrowser
from copy import deepcopy
from contextlib import redirect_stdout
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from pathlib import Path
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from src.errors import SourceLocationError, format_diagnostic
from src.interpreter import interpret
from src.ide.gist_sync import (
    GitHubSyncError,
    is_newer_timestamp,
    make_settings_payload,
    poll_for_access_token,
    request_device_code,
    sync_private_gist,
    validate_synced_settings,
)
from src.ide.plugin_manager import PluginManager
from src.ide.settings import (
    DEFAULT_SETTINGS,
    PROFILE_KEYS,
    activate_profile,
    load_settings,
    mark_settings_modified,
    save_profile,
    save_settings,
)
from src.language_config import SUPPORTED_LANGUAGE_CODES, get_keyword_profile
from src.lexer import tokenize_with_locations, translate_keywords
from src.parser import Parser

DEFAULT_SOURCE = (
    "fn add(a, b) {\n"
    "  return a + b;\n"
    "}\n\n"
    'print(add(20, 22));\n'
)

DEFAULT_SNIPPETS = {
    "Function": "fn functionName(arg) {\n  return arg;\n}\n",
    "If / Else": "if condition {\n  print(\"true\");\n} else {\n  print(\"false\");\n}\n",
    "Let binding": "let value = 0;\n",
    "Print": 'print("Hello, NetraLang!");\n',
}


def filter_snippets(snippets, custom_names, query="", category="All"):
    normalized_query = query.casefold().strip()
    return sorted(
        (
            name
            for name, source in snippets.items()
            if (
                category == "All"
                or (name in custom_names) == (category == "Custom")
            )
            and (
                not normalized_query
                or normalized_query in name.casefold()
                or normalized_query in source.casefold()
            )
        ),
        key=str.casefold,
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


def app_icon_path():
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root is None:
        bundle_root = Path(__file__).resolve().parents[1]
    return Path(bundle_root) / "assets" / "netraforge.ico"


class NetraLangStudio:
    def __init__(self, root):
        self.root = root
        self.root.title("NetraForge Studio — NetraLang")
        self.root.geometry("1320x860")
        self.root.minsize(900, 600)
        icon = app_icon_path()
        if sys.platform == "win32" and icon.is_file():
            self.root.iconbitmap(default=str(icon))
        self.style = ttk.Style(root)
        self.style.theme_use("clam")

        self.documents = {}
        self.workspace = Path.cwd()
        self.active_server = None
        self.server_thread = None
        self.github_token = None
        self.sync_running = False
        self.closing = False
        try:
            self.settings = load_settings()
        except (OSError, ValueError) as exc:
            self.settings = deepcopy(DEFAULT_SETTINGS)
            messagebox.showwarning(
                "Studio Settings",
                f"Could not load saved settings. Defaults will be used.\n\n{exc}",
                parent=root,
            )
        configured_workspace = self.settings.get("workspace")
        if configured_workspace and Path(configured_workspace).is_dir():
            self.workspace = Path(configured_workspace).resolve()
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
        self.root.bind("<Control-a>", lambda _event: self._shortcut_action(self.select_all))
        self.root.bind("<Control-f>", lambda _event: self.find())
        self.root.bind("<F5>", self._run_shortcut)
        self.root.bind("<Control-comma>", lambda _event: self.show_settings())
        self.root.bind("<Control-space>", lambda _event: self.show_snippets())
        self.root.bind("<Control-plus>", lambda _event: self.zoom_editor(1))
        self.root.bind("<Control-equal>", lambda _event: self.zoom_editor(1))
        self.root.bind("<Control-minus>", lambda _event: self.zoom_editor(-1))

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
                    ("Restart Studio...", self.restart_studio),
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
                    ("Code Snippets...", self.show_snippets),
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
                "Language",
                [
                    ("Language Lens...", self.show_language_lens),
                ],
            ),
            (
                "View",
                [
                    ("Toggle Preview", self.toggle_preview),
                    ("Dashboard", self.show_dashboard),
                    ("Extensions...", self.show_extensions),
                    None,
                    ("Zoom In", lambda: self.zoom_editor(1)),
                    ("Zoom Out", lambda: self.zoom_editor(-1)),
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
                    ("Keyboard Shortcuts", self.show_keyboard_shortcuts),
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
        ttk.Button(
            header_right,
            text="Snippets",
            command=self.show_snippets,
        ).pack(side="left", padx=4)
        ttk.Button(
            header_right,
            text="Extensions",
            command=self.show_extensions,
        ).pack(side="left", padx=4)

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
        self.diagnostic_status = tk.StringVar(self.root, value="")
        ttk.Label(
            self.status_bar,
            textvariable=self.diagnostic_status,
            style="Muted.TLabel",
        ).pack(side="left", padx=(12, 0))
        self.cursor_position = tk.StringVar(self.root, value="Ln 1, Col 1")
        ttk.Label(
            self.status_bar,
            textvariable=self.cursor_position,
            style="Muted.TLabel",
        ).pack(side="right", padx=(10, 0))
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

        self.source_mode_picker = ttk.Combobox(
            action_bar,
            textvariable=self.source_mode,
            values=("Use profile", "English keywords"),
            state="readonly",
            width=17,
        )
        self.source_mode_picker.pack(side="left", padx=(4, 8))
        self.source_mode_picker.bind(
            "<<ComboboxSelected>>",
            self._source_mode_changed,
        )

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
        page.columnconfigure(1, weight=1)
        line_numbers = tk.Canvas(
            page,
            width=52,
            background=self.colors["editor"],
            highlightthickness=0,
            borderwidth=0,
        )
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
        editor.tag_configure("source_error", foreground="#ff637d", underline=True)

        def editor_scrolled(first, last):
            vertical.set(first, last)
            self._draw_line_numbers(editor, line_numbers)

        editor.configure(yscrollcommand=editor_scrolled, xscrollcommand=horizontal.set)
        line_numbers.grid(row=0, column=0, sticky="ns")
        editor.grid(row=0, column=1, sticky="nsew")
        vertical.grid(row=0, column=2, sticky="ns")
        horizontal.grid(row=1, column=1, sticky="ew")
        document = {
            "page": page,
            "editor": editor,
            "line_numbers": line_numbers,
            "path": Path(path) if path else None,
            "dirty": False,
            "title": title,
            "diagnostic_after": None,
        }
        self.documents[str(page)] = document
        editor.insert("1.0", content)
        editor.edit_modified(False)
        editor.bind(
            "<<Modified>>",
            lambda _event, current=document: self._document_modified(current),
        )
        editor.bind("<KeyRelease>", self._update_cursor_status, add="+")
        editor.bind("<ButtonRelease-1>", self._update_cursor_status, add="+")
        editor.bind("<FocusIn>", self._update_cursor_status, add="+")
        editor.bind(
            "<Configure>",
            lambda _event, current=editor, gutter=line_numbers: self._draw_line_numbers(
                current,
                gutter,
            ),
            add="+",
        )
        editor.bind("<Tab>", self._insert_indent)
        editor.bind("<Shift-Tab>", lambda _event: self._outdent_current_line())
        self._draw_line_numbers(editor, line_numbers)
        self._schedule_document_validation(document)
        self.editor_tabs.add(page, text=title)
        self.editor_tabs.select(page)
        editor.focus_set()
        return document

    def _draw_line_numbers(self, editor, gutter):
        gutter.delete("line_number")
        height = editor.winfo_height()
        if height <= 1:
            return
        try:
            top_index = editor.index("@0,0")
            first_line = int(top_index.split(".")[0])
            last_line = int(editor.index(f"@0,{height - 1}").split(".")[0])
        except tk.TclError:
            return
        for line in range(first_line, last_line + 1):
            line_info = (
                editor.dlineinfo(top_index)
                if line == first_line
                else editor.dlineinfo(f"{line}.0")
            )
            if line_info is None:
                continue
            _, y, _, line_height, _ = line_info
            if y + line_height < 0 or y > height:
                continue
            gutter.create_text(
                45,
                y + line_height / 2,
                text=str(line),
                anchor="e",
                fill=self.colors["muted"],
                font=("Consolas", self.settings["editor_font_size"]),
                tags="line_number",
            )

    def _schedule_document_validation(self, document):
        pending = document["diagnostic_after"]
        if pending is not None:
            self.root.after_cancel(pending)
        document["diagnostic_after"] = self.root.after(
            350,
            lambda current=document: self._validate_document(current),
        )

    def _validate_document(self, document):
        document["diagnostic_after"] = None
        source = document["editor"].get("1.0", "end-1c")
        try:
            tokens = tokenize_with_locations(
                source,
                keywords=get_keyword_profile(self._selected_language()),
            )
            Parser(tokens).parse_program()
        except SourceLocationError as exc:
            self._show_source_error(document, exc)
            self.diagnostic_status.set(
                f"Syntax error: Ln {exc.line}, Col {exc.column}"
            )
            return

        self._clear_source_error(document)
        if self._current_document() is document:
            self.diagnostic_status.set("No syntax errors")

    def _show_source_error(self, document, error, focus=False):
        line = getattr(error, "line", None)
        column = getattr(error, "column", None)
        if line is None or column is None:
            return
        editor = document["editor"]
        editor.tag_remove("source_error", "1.0", "end")
        start = f"{line}.{max(0, column - 1)}"
        end = f"{line}.{max(1, getattr(error, 'end_column', column + 1) - 1)}"
        editor.tag_add("source_error", start, end)
        if focus:
            editor.see(start)
            editor.mark_set("insert", start)
            editor.focus_set()

    def _clear_source_error(self, document):
        document["editor"].tag_remove("source_error", "1.0", "end")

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
            self._draw_line_numbers(editor, document["line_numbers"])
            self._schedule_document_validation(document)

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
            self._update_cursor_status()

    def _update_cursor_status(self, _event=None):
        document = self._current_document()
        if document:
            line, column = document["editor"].index("insert").split(".")
            self.cursor_position.set(f"Ln {line}, Col {int(column) + 1}")

    def _source_mode_changed(self, _event=None):
        document = self._current_document()
        if document is not None:
            self._schedule_document_validation(document)

    def zoom_editor(self, amount):
        font_size = self.settings["editor_font_size"]
        updated_size = max(8, min(32, font_size + amount))
        if updated_size != font_size:
            updated = deepcopy(self.settings)
            updated["editor_font_size"] = updated_size
            if self.apply_settings(updated):
                self.status.set(f"Editor zoom: {updated_size} pt")
        return "break"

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
        workspace_value = str(self.workspace)
        if self.settings.get("workspace") != workspace_value:
            self.settings["workspace"] = workspace_value
            self._save_preferences(syncable_changed=False)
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

    def show_language_lens(self):
        if self._current_document() is None:
            messagebox.showinfo(
                "Language Lens",
                "Open or create a source file before translating its keywords.",
                parent=self.root,
            )
            return

        source_language = self._selected_language()
        default_target = next(
            language
            for language in SUPPORTED_LANGUAGE_CODES
            if language != source_language
        )
        dialog = tk.Toplevel(self.root)
        dialog.title("Language Lens")
        dialog.geometry("430x205")
        dialog.transient(self.root)
        dialog.grab_set()

        content = ttk.Frame(dialog, padding=18)
        content.pack(fill="both", expand=True)
        ttk.Label(
            content,
            text=f"Translate keywords from {source_language} to:",
            style="Section.TLabel",
        ).pack(anchor="w")
        target_language = tk.StringVar(dialog, value=default_target)
        picker = ttk.Combobox(
            content,
            textvariable=target_language,
            values=SUPPORTED_LANGUAGE_CODES,
            state="readonly",
            width=12,
        )
        picker.pack(anchor="w", pady=(8, 10))
        ttk.Label(
            content,
            text="Identifiers and text inside quotes are kept unchanged.",
            wraplength=390,
            style="Muted.TLabel",
        ).pack(anchor="w")
        buttons = ttk.Frame(content)
        buttons.pack(side="bottom", fill="x", pady=(14, 0))
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")

        def apply_translation():
            if self.translate_code_to(target_language.get()):
                dialog.destroy()

        ttk.Button(
            buttons,
            text="Translate",
            command=apply_translation,
            style="Accent.TButton",
        ).pack(side="right", padx=(0, 8))
        dialog.bind("<Return>", lambda _event: apply_translation())
        picker.focus_set()

    def translate_code_to(self, target_language):
        document = self._current_document()
        if document is None:
            return False

        source_language = self._selected_language()
        editor = document["editor"]
        source = editor.get("1.0", "end-1c")
        try:
            translated = translate_keywords(
                source,
                source_keywords=get_keyword_profile(source_language),
                target_keywords=get_keyword_profile(target_language),
            )
        except (TypeError, ValueError) as exc:
            messagebox.showerror("Language Lens", str(exc), parent=self.root)
            self.status.set("Keyword translation failed")
            return False

        if translated != source:
            editor.delete("1.0", "end")
            editor.insert("1.0", translated)
        self.language.set(target_language)
        self.source_mode.set("Use profile")
        self._language_changed()
        self.status.set(f"Language Lens: {source_language} → {target_language}")
        return True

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
            result = f"Error: {format_diagnostic(exc)}\n"
            self._show_source_error(document, exc, focus=True)
            line = getattr(exc, "line", None)
            column = getattr(exc, "column", None)
            if line is not None and column is not None:
                self.diagnostic_status.set(f"Error: Ln {line}, Col {column}")
            self._set_output("Output", result)
            self._set_output("Preview", result)
            self._append_terminal(f"Run failed: {format_diagnostic(exc)}")
            self.status.set("Run failed")
            return result, False

        self._clear_source_error(document)
        self.diagnostic_status.set("No syntax errors")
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
            return False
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
        return True

    def show_settings(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("NetraLang Studio Settings")
        dialog.geometry("570x740")
        dialog.minsize(540, 680)
        dialog.transient(self.root)
        dialog.grab_set()

        content = ttk.Frame(dialog, padding=18)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="Settings", style="Brand.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12)
        )

        theme = tk.StringVar(dialog, value=self.theme_name.get())
        language = tk.StringVar(dialog, value=self.language.get())
        profile = tk.StringVar(dialog, value=self.settings["active_profile"])
        font_size = tk.IntVar(dialog, value=self.settings["editor_font_size"])
        tab_width = tk.StringVar(dialog, value=str(self.settings["tab_width"]))
        density = tk.StringVar(dialog, value=self.settings["layout_density"])
        word_wrap = tk.BooleanVar(dialog, value=self.settings["word_wrap"])
        auto_save = tk.BooleanVar(
            dialog,
            value=self.settings["auto_save_before_run"],
        )
        show_status = tk.BooleanVar(
            dialog,
            value=self.settings["show_status_bar"],
        )
        snippets_enabled = tk.BooleanVar(
            dialog,
            value=self.settings["snippets_enabled"],
        )
        sync_enabled = tk.BooleanVar(
            dialog,
            value=self.settings["settings_sync_enabled"],
        )
        client_id = tk.StringVar(dialog, value=self.settings["github_client_id"])
        gist_id = tk.StringVar(dialog, value=self.settings["github_gist_id"])

        profile_row = ttk.Frame(content)
        profile_row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(profile_row, text="Profile").pack(side="left", padx=(0, 12))
        profile_picker = ttk.Combobox(
            profile_row,
            textvariable=profile,
            values=tuple(self.settings["profiles"]),
            state="readonly",
            width=22,
        )
        profile_picker.pack(side="left", padx=(0, 6))

        def populate_profile_controls(profile_settings):
            theme.set(profile_settings["theme"])
            language.set(profile_settings["language"])
            font_size.set(profile_settings["editor_font_size"])
            tab_width.set(str(profile_settings["tab_width"]))
            density.set(profile_settings["layout_density"])
            word_wrap.set(profile_settings["word_wrap"])
            auto_save.set(profile_settings["auto_save_before_run"])
            show_status.set(profile_settings["show_status_bar"])
            snippets_enabled.set(profile_settings["snippets_enabled"])

        def load_selected_profile():
            try:
                loaded = activate_profile(self.settings, profile.get())
            except ValueError as exc:
                messagebox.showerror("Settings Profile", str(exc), parent=dialog)
                return
            populate_profile_controls(loaded)

        def save_selected_profile():
            selected = collect_settings()
            if selected is None:
                return
            name = simpledialog.askstring(
                "Save Profile",
                "Profile name:",
                initialvalue=profile.get(),
                parent=dialog,
            )
            if not name:
                return
            try:
                updated = save_profile(selected, name)
            except ValueError as exc:
                messagebox.showerror("Save Profile", str(exc), parent=dialog)
                return
            self.settings = updated
            if not self._save_preferences():
                return
            profile_picker.configure(values=tuple(updated["profiles"]))
            profile.set(self.settings["active_profile"])
            self.status.set(f"Saved profile: {name}")

        ttk.Button(
            profile_row,
            text="Load",
            command=load_selected_profile,
        ).pack(side="left", padx=2)
        ttk.Button(
            profile_row,
            text="Save As...",
            command=save_selected_profile,
        ).pack(side="left", padx=2)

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
            ("Layout density", ttk.Combobox(
                content,
                textvariable=density,
                values=("Compact", "Comfortable", "Spacious"),
                state="readonly",
            )),
        )
        for row, (label, control) in enumerate(controls, start=2):
            ttk.Label(content, text=label).grid(
                row=row, column=0, sticky="w", pady=5, padx=(0, 16)
            )
            control.grid(row=row, column=1, sticky="ew", pady=5)

        ttk.Checkbutton(
            content,
            text="Wrap long editor lines",
            variable=word_wrap,
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Checkbutton(
            content,
            text="Auto-save named files before running",
            variable=auto_save,
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Checkbutton(
            content,
            text="Show status bar",
            variable=show_status,
        ).grid(row=9, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Checkbutton(
            content,
            text="Enable code snippets",
            variable=snippets_enabled,
        ).grid(row=10, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Checkbutton(
            content,
            text="Enable GitHub Gist settings sync",
            variable=sync_enabled,
        ).grid(row=11, column=0, columnspan=2, sticky="w", pady=3)

        ttk.Label(content, text="GitHub OAuth App client ID").grid(
            row=12, column=0, sticky="w", pady=4, padx=(0, 16)
        )
        ttk.Entry(content, textvariable=client_id).grid(
            row=12, column=1, sticky="ew", pady=4
        )
        ttk.Label(content, text="Private Gist ID (blank creates one)").grid(
            row=13, column=0, sticky="w", pady=4, padx=(0, 16)
        )
        ttk.Entry(content, textvariable=gist_id).grid(
            row=13, column=1, sticky="ew", pady=4
        )
        ttk.Label(
            content,
            text=(
                "Device sign-in uses GitHub's gist scope. Access tokens stay in "
                "memory and are not written to settings."
            ),
            wraplength=500,
            style="Muted.TLabel",
        ).grid(row=14, column=0, columnspan=2, sticky="w", pady=(3, 5))

        buttons = ttk.Frame(content)
        buttons.grid(row=15, column=0, columnspan=2, sticky="ew", pady=(14, 0))

        def collect_settings():
            try:
                selected_font_size = font_size.get()
            except (tk.TclError, ValueError):
                messagebox.showerror(
                    "Invalid setting",
                    "Editor font size must be a number from 8 to 32.",
                    parent=dialog,
                )
                return None
            selected = dict(self.settings)
            selected.update({
                "theme": theme.get(),
                "custom_accent": (
                    self.settings["custom_accent"]
                    if theme.get() == "Custom"
                    else None
                ),
                "language": language.get(),
                "editor_font_size": selected_font_size,
                "tab_width": int(tab_width.get()),
                "layout_density": density.get(),
                "word_wrap": word_wrap.get(),
                "auto_save_before_run": auto_save.get(),
                "show_status_bar": show_status.get(),
                "snippets_enabled": snippets_enabled.get(),
                "active_profile": profile.get(),
                "settings_sync_enabled": sync_enabled.get(),
                "github_client_id": client_id.get().strip(),
                "github_gist_id": gist_id.get().strip(),
            })
            return selected

        def save_and_close():
            selected = collect_settings()
            if selected is not None and self.apply_settings(selected):
                dialog.destroy()

        def save_and_sync():
            selected = collect_settings()
            if selected is None or not self.apply_settings(selected):
                return
            self.sync_now()

        def save_and_restart():
            selected = collect_settings()
            if selected is not None and self.apply_settings(selected):
                dialog.destroy()
                self.restart_studio()

        ttk.Button(
            buttons,
            text="Restart Studio",
            command=save_and_restart,
        ).pack(side="left")
        ttk.Button(
            buttons,
            text="Sync Now",
            command=save_and_sync,
        ).pack(side="left", padx=(8, 0))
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

    def apply_settings(self, settings, synchronize=True, modified_at=None):
        if settings["theme"] not in THEMES and settings["theme"] != "Custom":
            messagebox.showerror("Invalid setting", "Choose a listed theme.", parent=self.root)
            return False
        if settings["theme"] == "Custom" and not settings["custom_accent"]:
            settings["custom_accent"] = self.colors["accent"]
        updated = dict(self.settings)
        updated.update(settings)
        updated["workspace"] = str(self.workspace)
        try:
            updated = save_profile(updated, updated["active_profile"])
            syncable_changed = any(
                updated[key] != self.settings[key] for key in PROFILE_KEYS
            ) or (
                updated["profiles"] != self.settings["profiles"]
                or updated["custom_snippets"] != self.settings["custom_snippets"]
            )
            if modified_at is not None:
                updated["last_modified"] = modified_at
            elif syncable_changed:
                updated = mark_settings_modified(updated)
            else:
                updated["last_modified"] = self.settings.get("last_modified")
            save_settings(updated)
        except (OSError, ValueError) as exc:
            messagebox.showerror(
                "Could not save settings",
                str(exc),
                parent=self.root,
            )
            return False

        was_sync_enabled = self.settings["settings_sync_enabled"]
        self.settings = updated
        if was_sync_enabled and not updated["settings_sync_enabled"]:
            self.github_token = None
        self.theme_name.set(updated["theme"])
        self.language.set(updated["language"])
        if updated["theme"] == "Custom":
            self.colors = dict(THEMES["Netra Night (Default)"])
            self.colors["accent"] = updated["custom_accent"]
            self.colors["accent_active"] = updated["custom_accent"]
        else:
            self.colors = dict(THEMES[updated["theme"]])

        for document in self.documents.values():
            editor = document["editor"]
            editor.configure(
                font=("Consolas", updated["editor_font_size"]),
                wrap="word" if updated["word_wrap"] else "none",
                tabs=(updated["tab_width"] * updated["editor_font_size"],),
            )
            self._draw_line_numbers(editor, document["line_numbers"])
            self._schedule_document_validation(document)
        if updated["show_status_bar"]:
            if not self.status_bar.winfo_manager():
                self.status_bar.pack(fill="x")
        else:
            self.status_bar.pack_forget()
        self.apply_theme()
        self.status.set("Settings saved")
        if synchronize and updated["settings_sync_enabled"] and self.github_token:
            self._schedule_gist_sync()
        elif updated["settings_sync_enabled"] and not self.github_token:
            self.status.set("Settings saved; use Sync Now to connect GitHub")
        return True

    def _save_preferences(self, syncable_changed=True):
        try:
            updated = save_profile(
                self.settings,
                self.settings["active_profile"],
            )
            if syncable_changed:
                updated = mark_settings_modified(updated)
            else:
                updated["last_modified"] = self.settings.get("last_modified")
            updated["workspace"] = str(self.workspace)
            save_settings(updated)
            self.settings = updated
        except (OSError, ValueError) as exc:
            messagebox.showerror(
                "Could not save settings",
                str(exc),
                parent=self.root,
            )
            return False
        if self.settings["settings_sync_enabled"] and self.github_token:
            self._schedule_gist_sync()
        return True

    def _language_changed(self, _event=None):
        self.settings["language"] = self.language.get()
        self._save_preferences()
        document = self._current_document()
        if document is not None:
            self._schedule_document_validation(document)
        self.status.set(f"Language: {self.language.get()}")

    def _insert_indent(self, _event=None):
        document = self._current_document()
        if document is None:
            return "break"
        document["editor"].insert("insert", " " * self.settings["tab_width"])
        return "break"

    def _outdent_current_line(self):
        self.change_indent(-self.settings["tab_width"])

    def sync_now(self):
        if not self.settings["settings_sync_enabled"]:
            messagebox.showinfo(
                "Settings Sync",
                "Turn on GitHub Gist settings sync in Studio Settings first.",
                parent=self.root,
            )
            return
        if not self.settings["github_client_id"].strip():
            messagebox.showerror(
                "Settings Sync",
                "Enter the client ID for your GitHub OAuth App in Studio Settings.",
                parent=self.root,
            )
            return
        if self.sync_running:
            self.status.set("Settings sync is already running")
            return
        if self.github_token:
            self._start_gist_sync()
        else:
            self._start_device_authorization()

    def _start_device_authorization(self):
        self.sync_running = True
        client_id = self.settings["github_client_id"]
        self.status.set("Requesting GitHub device authorization")

        def authorize():
            try:
                device = request_device_code(client_id)
                if self.closing:
                    return
                self.root.after(0, self._show_device_code, device)
                token = poll_for_access_token(client_id, device)
                if not self.closing:
                    self.root.after(0, self._complete_device_authorization, token)
            except (GitHubSyncError, OSError, ValueError, KeyError) as exc:
                if not self.closing:
                    self.root.after(0, self._sync_failed, str(exc))

        threading.Thread(target=authorize, daemon=True).start()

    def _show_device_code(self, device):
        self.status.set("Waiting for GitHub authorization")
        webbrowser.open(device["verification_uri"])
        messagebox.showinfo(
            "Authorize NetraLang Studio",
            "GitHub sign-in is waiting for approval.\n\n"
            f"Open {device['verification_uri']} and enter this one-time code:\n\n"
            f"{device['user_code']}\n\n"
            "This code is temporary. Do not share it with anyone.",
            parent=self.root,
        )

    def _complete_device_authorization(self, token):
        if not self.settings["settings_sync_enabled"]:
            self.sync_running = False
            self.status.set("Settings sync is off")
            return
        self.github_token = token
        self.sync_running = False
        self._start_gist_sync()

    def _start_gist_sync(self):
        if (
            self.sync_running
            or not self.github_token
            or not self.settings["settings_sync_enabled"]
        ):
            return
        self.sync_running = True
        settings_snapshot = deepcopy(self.settings)
        token = self.github_token
        payload = make_settings_payload(settings_snapshot)
        self.status.set("Syncing Studio settings with GitHub Gist")

        def sync():
            try:
                result = sync_private_gist(
                    token,
                    settings_snapshot["github_gist_id"],
                    payload,
                )
                if not self.closing:
                    self.root.after(0, self._finish_gist_sync, result)
            except (GitHubSyncError, OSError, ValueError, KeyError) as exc:
                if not self.closing:
                    self.root.after(0, self._sync_failed, str(exc))

        threading.Thread(target=sync, daemon=True).start()

    def _finish_gist_sync(self, result):
        self.sync_running = False
        if not self.settings["settings_sync_enabled"]:
            updated = deepcopy(self.settings)
            updated["github_gist_id"] = result.gist_id
            try:
                save_settings(updated)
            except (OSError, ValueError) as exc:
                self._sync_failed(str(exc))
                return
            self.settings = updated
            self.status.set("Settings sync is off")
            return
        current_timestamp = self.settings.get("last_modified")
        if (
            result.direction == "downloaded"
            and current_timestamp
            and is_newer_timestamp(current_timestamp, result.updated_at)
        ):
            updated = deepcopy(self.settings)
            updated["github_gist_id"] = result.gist_id
            try:
                save_settings(updated)
            except (OSError, ValueError) as exc:
                self._sync_failed(str(exc))
                return
            self.settings = updated
            self._schedule_gist_sync()
            return
        if result.direction == "downloaded":
            try:
                updated = validate_synced_settings(result.settings, self.settings)
            except GitHubSyncError as exc:
                self._sync_failed(str(exc))
                return
            updated["github_gist_id"] = result.gist_id
            if not self.apply_settings(
                updated,
                synchronize=False,
                modified_at=result.updated_at,
            ):
                return
        else:
            updated = deepcopy(self.settings)
            updated["github_gist_id"] = result.gist_id
            if not current_timestamp or not is_newer_timestamp(
                current_timestamp,
                result.updated_at,
            ):
                updated["last_modified"] = result.updated_at
            try:
                save_settings(updated)
            except (OSError, ValueError) as exc:
                self._sync_failed(str(exc))
                return
            self.settings = updated
            if current_timestamp and is_newer_timestamp(
                current_timestamp,
                result.updated_at,
            ):
                self._schedule_gist_sync()
                return
        self.status.set(f"Settings {result.direction} to private Gist {result.gist_id}")
        self._append_terminal(
            f"Settings {result.direction} to private GitHub Gist {result.gist_id}."
        )

    def _sync_failed(self, error):
        self.sync_running = False
        if "HTTP 401" in error:
            self.github_token = None
        self.status.set("Settings sync failed")
        messagebox.showerror("Settings Sync", error, parent=self.root)

    def _schedule_gist_sync(self):
        if self.settings["settings_sync_enabled"] and self.github_token and not self.closing:
            self.root.after(300, self._start_gist_sync)

    def change_theme(self, _event=None):
        name = self.theme_name.get()
        if name == "Custom":
            if self.custom_colors is None:
                if not self.customize_theme():
                    self.theme_name.set(self.settings["theme"])
                    return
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
        density = {
            "Compact": {"padding": (5, 2), "tab_padding": (7, 3), "rowheight": 19},
            "Comfortable": {
                "padding": (8, 5),
                "tab_padding": (10, 5),
                "rowheight": 23,
            },
            "Spacious": {
                "padding": (12, 8),
                "tab_padding": (14, 8),
                "rowheight": 29,
            },
        }[self.settings["layout_density"]]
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
            padding=density["padding"],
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
            padding=density["padding"],
        )
        self.style.map(
            "Accent.TButton",
            background=[("active", colors["accent_active"])],
        )
        self.style.configure(
            "Browser.TButton",
            background="#087e9d",
            foreground="#ffffff",
            padding=density["padding"],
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
            padding=density["tab_padding"],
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
            rowheight=density["rowheight"],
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
            document["line_numbers"].configure(background=colors["editor"])
            self._draw_line_numbers(
                document["editor"],
                document["line_numbers"],
            )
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

    def show_keyboard_shortcuts(self):
        shortcuts = (
            ("New file", "Ctrl+N"),
            ("Open file", "Ctrl+O"),
            ("Save", "Ctrl+S"),
            ("Save as", "Ctrl+Shift+S"),
            ("Select all", "Ctrl+A"),
            ("Find", "Ctrl+F"),
            ("Run current source", "Ctrl+Enter or F5"),
            ("Open Settings", "Ctrl+,"),
            ("Insert a code snippet", "Ctrl+Space"),
            ("Zoom editor in / out", "Ctrl++ / Ctrl+-"),
            ("Indent current line or selection", "Tab (insert spaces) / Selection > Indent"),
            ("Outdent current line or selection", "Shift+Tab / Selection > Outdent"),
        )
        dialog = tk.Toplevel(self.root)
        dialog.title("Keyboard Shortcuts")
        dialog.geometry("520x420")
        dialog.transient(self.root)
        frame = ttk.Frame(dialog, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Keyboard Shortcuts", style="Brand.TLabel").pack(
            anchor="w", pady=(0, 10)
        )
        table = ttk.Treeview(
            frame,
            columns=("action", "shortcut"),
            show="headings",
            height=len(shortcuts),
        )
        table.heading("action", text="Action")
        table.heading("shortcut", text="Shortcut")
        table.column("action", width=290, anchor="w")
        table.column("shortcut", width=180, anchor="w")
        for action, shortcut in shortcuts:
            table.insert("", "end", values=(action, shortcut))
        table.pack(fill="both", expand=True)
        ttk.Button(frame, text="Close", command=dialog.destroy).pack(
            anchor="e", pady=(10, 0)
        )

    def show_extensions(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("NetraLang Extensions")
        dialog.geometry("720x440")
        dialog.transient(self.root)
        frame = ttk.Frame(dialog, padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Installed Extensions", style="Brand.TLabel").pack(
            anchor="w", pady=(0, 4)
        )
        ttk.Label(
            frame,
            text="Manifests are listed for inspection. Extension code is not executed.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(0, 10))
        table = ttk.Treeview(
            frame,
            columns=("version", "directory"),
            show="tree headings",
            selectmode="browse",
        )
        table.heading("#0", text="Name")
        table.heading("version", text="Version")
        table.heading("directory", text="Directory")
        table.column("#0", width=150, anchor="w")
        table.column("version", width=90, anchor="w")
        table.column("directory", width=400, anchor="w")
        table.pack(fill="both", expand=True)
        details = tk.StringVar(dialog, value="")
        ttk.Label(frame, textvariable=details, wraplength=680).pack(
            anchor="w", pady=(8, 0)
        )
        try:
            extensions = PluginManager().discover()
        except (OSError, ValueError) as exc:
            messagebox.showerror("Extension Discovery", str(exc), parent=dialog)
            extensions = ()
        for extension in extensions:
            table.insert(
                "",
                "end",
                iid=extension.name,
                text=extension.name,
                values=(extension.version, str(extension.directory)),
            )

        def show_selected(_event=None):
            selection = table.selection()
            if not selection:
                details.set("")
                return
            selected = next(
                (extension for extension in extensions if extension.name == selection[0]),
                None,
            )
            if selected:
                details.set(selected.description)

        table.bind("<<TreeviewSelect>>", show_selected)
        if not extensions:
            details.set("No extensions with valid manifests were found.")
        ttk.Button(frame, text="Close", command=dialog.destroy).pack(
            anchor="e", pady=(10, 0)
        )

    def show_snippets(self):
        if not self.settings["snippets_enabled"]:
            messagebox.showinfo(
                "Code Snippets",
                "Code snippets are disabled in Studio Settings.",
                parent=self.root,
            )
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Snippet Studio")
        dialog.geometry("860x570")
        dialog.minsize(720, 470)
        dialog.transient(self.root)
        frame = ttk.Frame(dialog, padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Snippet Studio", style="Brand.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            frame,
            text="Find a starting point, preview it, then insert at your cursor.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(2, 10))

        toolbar = ttk.Frame(frame)
        toolbar.pack(fill="x", pady=(0, 8))
        search = tk.StringVar(dialog)
        search_entry = ttk.Entry(toolbar, textvariable=search)
        search_entry.pack(side="left", fill="x", expand=True)
        ttk.Label(toolbar, text="Show").pack(side="left", padx=(10, 5))
        category = tk.StringVar(dialog, value="All")
        category_picker = ttk.Combobox(
            toolbar,
            textvariable=category,
            values=("All", "Built-in", "Custom"),
            state="readonly",
            width=11,
        )
        category_picker.pack(side="left")

        split = ttk.Panedwindow(frame, orient="horizontal")
        split.pack(fill="both", expand=True)
        list_frame = ttk.Frame(split)
        preview_frame = ttk.Frame(split)
        split.add(list_frame, weight=2)
        split.add(preview_frame, weight=3)
        table = ttk.Treeview(
            list_frame,
            columns=("type",),
            show="tree headings",
            selectmode="browse",
        )
        table.heading("#0", text="Snippet")
        table.heading("type", text="Type")
        table.column("#0", width=175, anchor="w")
        table.column("type", width=90, anchor="center")
        table.pack(fill="both", expand=True)
        result_count = tk.StringVar(dialog)
        ttk.Label(
            list_frame,
            textvariable=result_count,
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(5, 0))

        preview_title = tk.StringVar(dialog, value="Choose a snippet")
        preview_details = tk.StringVar(dialog, value="The preview will appear here.")
        ttk.Label(
            preview_frame,
            textvariable=preview_title,
            style="Section.TLabel",
        ).pack(anchor="w", pady=(0, 3))
        ttk.Label(
            preview_frame,
            textvariable=preview_details,
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(0, 7))
        preview_box = ttk.Frame(preview_frame)
        preview_box.pack(fill="both", expand=True)
        preview = tk.Text(
            preview_box,
            wrap="none",
            font=("Consolas", 10),
            height=12,
            padx=10,
            pady=8,
            state="disabled",
        )
        preview_scroll = ttk.Scrollbar(
            preview_box,
            orient="vertical",
            command=preview.yview,
        )
        preview_scroll_horizontal = ttk.Scrollbar(
            preview_box,
            orient="horizontal",
            command=preview.xview,
        )
        preview.configure(
            yscrollcommand=preview_scroll.set,
            xscrollcommand=preview_scroll_horizontal.set,
        )
        preview_box.rowconfigure(0, weight=1)
        preview_box.columnconfigure(0, weight=1)
        preview.grid(row=0, column=0, sticky="nsew")
        preview_scroll.grid(row=0, column=1, sticky="ns")
        preview_scroll_horizontal.grid(row=1, column=0, sticky="ew")
        self._style_text(preview)

        def catalog():
            return {**DEFAULT_SNIPPETS, **self.settings["custom_snippets"]}

        def update_actions(_event=None):
            selection = table.selection()
            has_selection = bool(selection)
            is_custom = (
                has_selection
                and selection[0] in self.settings["custom_snippets"]
            )
            insert_button.configure(
                state="normal" if has_selection else "disabled"
            )
            edit_button.configure(state="normal" if is_custom else "disabled")
            delete_button.configure(state="normal" if is_custom else "disabled")

        def show_selected(_event=None):
            selection = table.selection()
            if not selection:
                return
            name = selection[0]
            source = catalog()[name]
            source_type = (
                "Custom" if name in self.settings["custom_snippets"] else "Built-in"
            )
            preview.configure(state="normal")
            preview.delete("1.0", "end")
            preview.insert("1.0", source)
            preview.configure(state="disabled")
            preview_title.set(name)
            line_count = len(source.splitlines()) or 1
            preview_details.set(
                f"{source_type}  ·  {line_count} lines  ·  {len(source)} characters"
            )
            update_actions()

        def refresh():
            previous = table.selection()
            selected_before = previous[0] if previous else None
            existing = table.get_children()
            if existing:
                table.delete(*existing)
            visible_names = filter_snippets(
                catalog(),
                self.settings["custom_snippets"],
                search.get(),
                category.get(),
            )
            for name in visible_names:
                source_type = (
                    "Custom"
                    if name in self.settings["custom_snippets"]
                    else "Built-in"
                )
                table.insert("", "end", iid=name, text=name, values=(source_type,))
            result_count.set(
                f"{len(visible_names)} snippet"
                f"{'' if len(visible_names) == 1 else 's'}"
            )
            selected = (
                selected_before
                if selected_before in visible_names
                else (visible_names[0] if visible_names else None)
            )
            if selected:
                table.selection_set(selected)
                table.focus(selected)
                table.see(selected)
                show_selected()
            else:
                preview_title.set("No matching snippets")
                preview_details.set("Try another search or choose a different filter.")
                preview.configure(state="normal")
                preview.delete("1.0", "end")
                preview.configure(state="disabled")
            update_actions()

        def insert_selected():
            selection = table.selection()
            document = self._current_document()
            if not selection or document is None:
                return
            editor = document["editor"]
            try:
                insertion_point = editor.index("sel.first")
                editor.delete("sel.first", "sel.last")
            except tk.TclError:
                insertion_point = editor.index("insert")
            source = catalog()[selection[0]]
            editor.insert(insertion_point, source)
            editor.mark_set("insert", f"{insertion_point}+{len(source)}c")
            editor.see("insert")
            editor.focus_set()
            self._update_cursor_status()
            self.status.set(f"Inserted snippet: {selection[0]}")
            dialog.destroy()

        def delete_selected():
            selection = table.selection()
            if not selection or selection[0] not in self.settings["custom_snippets"]:
                return
            del self.settings["custom_snippets"][selection[0]]
            if not self._save_preferences():
                return
            refresh()

        table.bind("<<TreeviewSelect>>", show_selected)
        table.bind("<Return>", lambda _event: (insert_selected(), "break")[1])
        table.bind("<Double-1>", lambda _event: (insert_selected(), "break")[1])
        table.bind("<<TreeviewSelect>>", update_actions, add="+")
        search_entry.bind("<KeyRelease>", lambda _event: refresh())
        category_picker.bind("<<ComboboxSelected>>", lambda _event: refresh())

        def focus_first_result(_event=None):
            children = table.get_children()
            if children:
                table.selection_set(children[0])
                table.focus(children[0])
                table.focus_set()
                show_selected()
            return "break"

        search_entry.bind("<Down>", focus_first_result)
        search_entry.bind("<Return>", lambda _event: (insert_selected(), "break")[1])
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(
            buttons,
            text="New Snippet...",
            command=lambda: self.edit_snippet(refresh=refresh),
        ).pack(side="left")
        edit_button = ttk.Button(
            buttons,
            text="Edit Custom",
            command=lambda: self.edit_snippet(
                name=table.selection()[0]
                if table.selection()
                and table.selection()[0] in self.settings["custom_snippets"]
                else None,
                refresh=refresh,
            ),
            state="disabled",
        )
        edit_button.pack(side="left", padx=5)
        delete_button = ttk.Button(
            buttons,
            text="Delete Custom",
            command=delete_selected,
            state="disabled",
        )
        delete_button.pack(side="left", padx=5)
        ttk.Button(
            buttons,
            text="Close",
            command=dialog.destroy,
        ).pack(side="right")
        insert_button = ttk.Button(
            buttons,
            text="Insert",
            style="Accent.TButton",
            command=insert_selected,
            state="disabled",
        )
        insert_button.pack(side="right", padx=5)
        ttk.Label(
            frame,
            text="Tip: Ctrl+Space opens this browser; select a snippet and press Enter to insert.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(8, 0))
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        refresh()
        search_entry.focus_set()

    def edit_snippet(self, name=None, refresh=None):
        dialog = tk.Toplevel(self.root)
        dialog.title("Create Code Snippet")
        dialog.geometry("560x420")
        dialog.transient(self.root)
        frame = ttk.Frame(dialog, padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Snippet name").pack(anchor="w")
        name_var = tk.StringVar(dialog, value=name or "")
        ttk.Entry(frame, textvariable=name_var).pack(fill="x", pady=(3, 10))
        source_frame = ttk.Frame(frame)
        source_frame.pack(fill="both", expand=True)
        source_frame.rowconfigure(0, weight=1)
        source_frame.columnconfigure(0, weight=1)
        source = tk.Text(
            source_frame,
            wrap="none",
            font=("Consolas", 10),
            height=14,
        )
        source.grid(row=0, column=0, sticky="nsew")
        source_vertical = ttk.Scrollbar(
            source_frame,
            orient="vertical",
            command=source.yview,
        )
        source_horizontal = ttk.Scrollbar(
            source_frame,
            orient="horizontal",
            command=source.xview,
        )
        source.configure(
            yscrollcommand=source_vertical.set,
            xscrollcommand=source_horizontal.set,
        )
        source_vertical.grid(row=0, column=1, sticky="ns")
        source_horizontal.grid(row=1, column=0, sticky="ew")
        self._style_text(source)
        if name and name in self.settings["custom_snippets"]:
            source.insert("1.0", self.settings["custom_snippets"][name])

        def save():
            snippet_name = name_var.get().strip()
            snippet_source = source.get("1.0", "end-1c")
            if not snippet_name or len(snippet_name) > 64 or not snippet_source:
                messagebox.showerror(
                    "Invalid Snippet",
                    "Enter a name (up to 64 characters) and non-empty source.",
                    parent=dialog,
                )
                return
            previous_settings = self.settings
            updated_settings = deepcopy(self.settings)
            if name and name != snippet_name:
                updated_settings["custom_snippets"].pop(name, None)
            updated_settings["custom_snippets"][snippet_name] = snippet_source
            self.settings = updated_settings
            if not self._save_preferences():
                self.settings = previous_settings
                return
            if refresh:
                refresh()
            dialog.destroy()

        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(8, 0))
        ttk.Button(actions, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(actions, text="Save", command=save, style="Accent.TButton").pack(
            side="right", padx=(0, 6)
        )

    def _shortcut_action(self, action):
        action()
        return "break"

    def _confirm_save_changes(self):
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
                return False
            if answer and not self._save_document(document):
                return False
        return True

    def restart_studio(self):
        if not messagebox.askyesno(
            "Restart Studio",
            "Restart NetraLang Studio now? Save unsaved files when prompted.",
            parent=self.root,
        ):
            return
        if not self._confirm_save_changes():
            return
        try:
            subprocess.Popen(
                _legacy_studio_command(),
                cwd=str(self.workspace),
            )
        except OSError as exc:
            messagebox.showerror("Restart Studio", str(exc), parent=self.root)
            return
        self._shutdown_and_destroy()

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

    def _shutdown_and_destroy(self):
        self.closing = True
        for document in self.documents.values():
            if document["diagnostic_after"] is not None:
                self.root.after_cancel(document["diagnostic_after"])
                document["diagnostic_after"] = None
        if self.active_server:
            server = self.active_server
            server.shutdown()
            server.server_close()
            self.active_server = None
        self.root.destroy()

    def close(self):
        if not self._confirm_save_changes():
            return
        self._shutdown_and_destroy()


def main_tk():
    root = tk.Tk()
    NetraLangStudio(root)
    root.mainloop()


def _legacy_studio_command():
    if getattr(sys, "frozen", False):
        return [sys.executable, "--legacy"]
    return [sys.executable, "-m", "src.gui", "--legacy"]


def main():
    if "--legacy" in sys.argv[1:]:
        return main_tk()
    try:
        from src.ide.qt_studio import main as qt_main
    except ModuleNotFoundError as exc:
        if not (exc.name and exc.name.startswith("PySide6")):
            raise
        print(
            "Qt WebEngine is not installed; launching legacy Tk Studio. "
            'Install the "studio" extra to use the embedded browser.',
            file=sys.stderr,
        )
        return main_tk()
    return qt_main()


if __name__ == "__main__":
    main()
