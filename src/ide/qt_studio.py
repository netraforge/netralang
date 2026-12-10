import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from urllib.parse import quote, urlsplit

from PySide6.QtCore import QDir, Qt, QUrl
from PySide6.QtGui import QAction, QFont, QKeySequence, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFileSystemModel,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QSpinBox,
    QTabBar,
    QTabWidget,
    QTreeView,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

from src.gui import (
    DEFAULT_SOURCE,
    DEFAULT_SNIPPETS,
    THEMES,
    _legacy_studio_command,
    build_preview_html,
    filter_snippets,
    run_source,
)
from src.ide.settings import (
    DEFAULT_SETTINGS,
    load_settings,
    mark_settings_modified,
    save_profile,
    save_settings,
)

IGNORED_SEARCH_DIRECTORIES = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "build",
    "dist",
}
MAX_SEARCH_FILES = 5000
MAX_SEARCH_FILE_BYTES = 1_000_000
MAX_SEARCH_TOTAL_BYTES = 25_000_000
MAX_SEARCH_RESULTS = 500
MAX_RECENT_ITEMS = 12


class QtNetraLangStudio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NetraForge Studio — NetraLang")
        self.resize(1380, 900)
        try:
            self.settings = load_settings()
        except (OSError, ValueError) as exc:
            self.settings = deepcopy(DEFAULT_SETTINGS)
            QMessageBox.warning(
                self,
                "Studio Settings",
                f"Could not load saved settings. Defaults will be used.\n\n{exc}",
            )
        self.workspace = Path(self.settings["workspace"] or Path.cwd()).resolve()
        if not self.workspace.is_dir():
            self.workspace = Path.cwd().resolve()
        self.documents = {}
        self._restart_confirmed = False
        self.preview_path = Path.home() / ".netralang_studio" / "preview.html"
        self._build_ui()
        self._build_browser()
        self._build_welcome_page()
        self._build_menus()
        self._load_workspace()
        self._refresh_welcome()
        self._apply_editor_settings()

    def _build_ui(self):
        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 6)
        toolbar = QHBoxLayout()
        for label, callback in (
            ("New", self.new_file),
            ("Open", self.open_file),
            ("Open Folder", self.open_folder),
            ("Save", self.save_current),
            ("Run", self.run_current),
            ("Run in Browser", self.run_in_browser),
            ("Snippets", self.show_snippets),
            ("Search Workspace", self.show_workspace_search),
            ("Settings", self.show_settings),
            ("Legacy Studio", self.open_legacy_studio),
        ):
            button = QPushButton(label)
            button.clicked.connect(
                lambda _checked=False, handler=callback: handler()
            )
            toolbar.addWidget(button)
        layout.addLayout(toolbar)

        splitter = QSplitter(Qt.Orientation.Horizontal, central)
        self.file_tree = QTreeView(splitter)
        self.file_model = QFileSystemModel(splitter)
        self.file_model.setFilter(QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot)
        self.file_tree.setModel(self.file_model)
        self.file_tree.setHeaderHidden(True)
        for column in range(1, 4):
            self.file_tree.hideColumn(column)
        self.file_tree.doubleClicked.connect(self._open_tree_item)
        self.tabs = QTabWidget(splitter)
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.tabs.currentChanged.connect(self._tab_changed)
        splitter.addWidget(self.file_tree)
        splitter.addWidget(self.tabs)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 5)
        layout.addWidget(splitter, 1)

        self.output = QPlainTextEdit(central)
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(150)
        self.output.setPlaceholderText("Run output appears here.")
        layout.addWidget(self.output)
        self.setCentralWidget(central)
        self._apply_theme()
        self.cursor_label = QLabel("Ln 1, Col 1")
        self.statusBar().addPermanentWidget(self.cursor_label)
        self.statusBar().showMessage("Ready")
        self._add_shortcut("Ctrl+N", self.new_file)
        self._add_shortcut("Ctrl+O", self.open_file)
        self._add_shortcut("Ctrl+S", self.save_current)
        self._add_shortcut("Ctrl+Space", self.show_snippets)
        self._add_shortcut("F5", self.run_current)
        self._add_shortcut("Ctrl+Return", self.run_current)

    def _add_shortcut(self, sequence, callback):
        action = QAction(self)
        action.setShortcut(QKeySequence(sequence))
        action.triggered.connect(callback)
        self.addAction(action)

    def _build_menus(self):
        file_menu = self.menuBar().addMenu("&File")
        for label, callback in (
            ("New File", self.new_file),
            ("Open File...", self.open_file),
            ("Open Folder...", self.open_folder),
            ("Save", self.save_current),
            ("Run", self.run_current),
            ("Run in Browser", self.run_in_browser),
        ):
            action = file_menu.addAction(label)
            action.triggered.connect(
                lambda _checked=False, handler=callback: handler()
            )
        file_menu.addSeparator()
        restart = file_menu.addAction("Restart Studio...")
        restart.triggered.connect(self.restart_studio)
        legacy = file_menu.addAction("Open Legacy Tk Studio")
        legacy.triggered.connect(self.open_legacy_studio)
        edit_menu = self.menuBar().addMenu("&Edit")
        search_action = edit_menu.addAction("Search Workspace...")
        search_action.setShortcut(QKeySequence("Ctrl+Shift+F"))
        search_action.triggered.connect(self.show_workspace_search)
        snippets_action = edit_menu.addAction("Code Snippets...")
        snippets_action.triggered.connect(self.show_snippets)
        view_menu = self.menuBar().addMenu("&View")
        browser_action = view_menu.addAction("Browser / Ask")
        browser_action.triggered.connect(
            lambda _checked=False: self.tabs.setCurrentWidget(self.browser_panel)
        )
        help_menu = self.menuBar().addMenu("&Help")
        about_action = help_menu.addAction("About NetraLang Studio")
        about_action.triggered.connect(self.show_about)

    def _build_browser(self):
        self.browser_panel = QWidget()
        layout = QVBoxLayout(self.browser_panel)
        controls = QHBoxLayout()
        self.browser_mode = QComboBox()
        self.browser_mode.addItems(("Web Search", "Ask AI", "Address"))
        controls.addWidget(self.browser_mode)
        self.address_bar = QLineEdit()
        self.address_bar.setPlaceholderText(
            "Search the web, ask ChatGPT, or enter a website address"
        )
        self.address_bar.returnPressed.connect(self.navigate_browser)
        controls.addWidget(self.address_bar, 1)
        for label, callback in (
            ("Go", self.navigate_browser),
            ("Back", lambda: self.browser_view.back()),
            ("Forward", lambda: self.browser_view.forward()),
            ("Reload", lambda: self.browser_view.reload()),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            controls.addWidget(button)
        layout.addLayout(controls)
        self.browser_hint = QLabel(
            "Sign-in uses a local persistent WebEngine profile. NetraLang does not "
            "read or sync passwords or session cookies."
        )
        layout.addWidget(self.browser_hint)

        self.browser_view = QWebEngineView(self.browser_panel)
        profile_root = Path.home() / ".netralang_studio" / "web_profile"
        profile_root.mkdir(parents=True, exist_ok=True)
        self.web_profile = QWebEngineProfile("NetraLangStudio", self)
        self.web_profile.setPersistentStoragePath(str(profile_root / "storage"))
        self.web_profile.setCachePath(str(profile_root / "cache"))
        self.web_profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
        )
        self.browser_view.setPage(QWebEnginePage(self.web_profile, self.browser_view))
        self.browser_view.urlChanged.connect(self._browser_url_changed)
        self.browser_view.loadFinished.connect(self._browser_load_finished)
        layout.addWidget(self.browser_view, 1)
        self.tabs.addTab(self.browser_panel, "Browser / Ask")

    def _build_welcome_page(self):
        page = QWidget()
        self.welcome_page = page
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 24)
        title = QLabel("Welcome to NetraLang Studio")
        title.setObjectName("welcomeTitle")
        layout.addWidget(title)
        subtitle = QLabel(
            "Open a project, continue a recent file, search your workspace, "
            "or ask and search in the embedded browser."
        )
        subtitle.setObjectName("welcomeSubtitle")
        layout.addWidget(subtitle)
        actions = QHBoxLayout()
        for label, callback in (
            ("New File", self.new_file),
            ("Open Example", lambda: self.new_file(DEFAULT_SOURCE)),
            ("Open File", self.open_file),
            ("Open Project", self.open_folder),
            ("Search Workspace", self.show_workspace_search),
            ("Ask / Search Web", lambda: self.tabs.setCurrentWidget(self.browser_panel)),
        ):
            button = QPushButton(label)
            button.clicked.connect(
                lambda _checked=False, handler=callback: handler()
            )
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)

        recent_split = QSplitter(Qt.Orientation.Horizontal, page)
        recent_projects_panel = QWidget(recent_split)
        recent_projects_layout = QVBoxLayout(recent_projects_panel)
        recent_projects_layout.addWidget(QLabel("Recent projects"))
        self.recent_projects_list = QListWidget(recent_projects_panel)
        self.recent_projects_list.itemDoubleClicked.connect(
            self._open_recent_workspace
        )
        recent_projects_layout.addWidget(self.recent_projects_list)

        recent_files_panel = QWidget(recent_split)
        recent_files_layout = QVBoxLayout(recent_files_panel)
        recent_files_layout.addWidget(QLabel("Recent files"))
        self.recent_files_list = QListWidget(recent_files_panel)
        self.recent_files_list.itemDoubleClicked.connect(self._open_recent_file)
        recent_files_layout.addWidget(self.recent_files_list)

        recent_urls_panel = QWidget(recent_split)
        recent_urls_layout = QVBoxLayout(recent_urls_panel)
        recent_urls_layout.addWidget(QLabel("Recent websites and previews"))
        self.recent_urls_list = QListWidget(recent_urls_panel)
        self.recent_urls_list.itemDoubleClicked.connect(self._open_recent_url)
        recent_urls_layout.addWidget(self.recent_urls_list)
        clear_history = QPushButton("Clear recent lists")
        clear_history.clicked.connect(self.clear_recent_items)
        recent_urls_layout.addWidget(clear_history)
        recent_split.addWidget(recent_projects_panel)
        recent_split.addWidget(recent_files_panel)
        recent_split.addWidget(recent_urls_panel)
        layout.addWidget(recent_split, 1)
        self.tabs.insertTab(0, page, "Welcome")
        self.tabs.setCurrentWidget(page)
        for persistent_tab in (page, self.browser_panel):
            tab_index = self.tabs.indexOf(persistent_tab)
            self.tabs.tabBar().setTabButton(
                tab_index,
                QTabBar.ButtonPosition.LeftSide,
                None,
            )
            self.tabs.tabBar().setTabButton(
                tab_index,
                QTabBar.ButtonPosition.RightSide,
                None,
            )

    def _load_workspace(self):
        self.workspace = self.workspace.resolve()
        root_index = self.file_model.setRootPath(str(self.workspace))
        self.file_tree.setRootIndex(root_index)
        self.settings["workspace"] = str(self.workspace)

    def _save_local_settings(self):
        try:
            save_settings(self.settings)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Studio Settings", str(exc))
            return False
        return True

    def _remember_item(self, key, value):
        items = [value]
        items.extend(item for item in self.settings.get(key, []) if item != value)
        self.settings[key] = items[:MAX_RECENT_ITEMS]
        if self._save_local_settings():
            self._refresh_welcome()

    def _remember_file(self, path):
        self._remember_item("recent_files", str(Path(path).resolve()))

    def _remember_url(self, url):
        text = url.toString(QUrl.ComponentFormattingOption.FullyEncoded)
        parsed = urlsplit(text)
        if parsed.scheme not in ("http", "https", "file"):
            return
        if parsed.scheme == "file":
            local_path = Path(url.toLocalFile()).resolve()
            if local_path != self.preview_path.resolve():
                return
        if parsed.scheme in ("http", "https") and (
            not parsed.netloc or parsed.username or parsed.password
        ):
            self.statusBar().showMessage("URL with embedded credentials was not saved.")
            return
        self._remember_item("recent_urls", text)

    def _refresh_welcome(self):
        if not hasattr(self, "recent_files_list"):
            return
        self.recent_files_list.clear()
        self.recent_projects_list.clear()
        for path_text in self.settings.get("recent_workspaces", []):
            path = Path(path_text)
            label = path.name if path.is_dir() else f"{path.name}  (missing)"
            item = QListWidgetItem(label)
            item.setToolTip(path_text)
            item.setData(Qt.ItemDataRole.UserRole, path_text)
            self.recent_projects_list.addItem(item)
        for path_text in self.settings.get("recent_files", []):
            path = Path(path_text)
            label = path.name if path.exists() else f"{path.name}  (missing)"
            item = QListWidgetItem(label)
            item.setToolTip(path_text)
            item.setData(Qt.ItemDataRole.UserRole, path_text)
            self.recent_files_list.addItem(item)
        self.recent_urls_list.clear()
        for url_text in self.settings.get("recent_urls", []):
            url = QUrl(url_text)
            label = url.host() or url.fileName() or url_text
            if url.scheme() in ("http", "https"):
                label = f"{url.host()}  —  {url.path() or '/'}"
            elif url_text == self.preview_path.as_uri():
                label = "Latest NetraLang preview"
            item = QListWidgetItem(label)
            item.setToolTip(url_text)
            item.setData(Qt.ItemDataRole.UserRole, url_text)
            self.recent_urls_list.addItem(item)

    def _apply_theme(self):
        palette = dict(THEMES.get(
            self.settings.get("theme", "Netra Night (Default)"),
            THEMES["Netra Night (Default)"],
        ))
        if (
            self.settings.get("theme") == "Custom"
            and self.settings.get("custom_accent")
        ):
            palette["accent"] = self.settings["custom_accent"]
        background = palette["background"]
        panel = palette["panel"]
        editor = palette["editor"]
        foreground = palette["foreground"]
        muted = palette["muted"]
        accent = palette["accent"]
        border = palette["border"]
        selection = palette["selection"]
        self.setStyleSheet(
            f"""
            QMainWindow, QWidget {{ background: {background}; color: {foreground}; }}
            QLabel#welcomeTitle {{ font-size: 24px; font-weight: 700; }}
            QLabel#welcomeSubtitle {{ color: {muted}; font-size: 13px; }}
            QLineEdit, QPlainTextEdit, QListWidget, QTreeView, QComboBox {{
                background: {editor}; color: {foreground};
                border: 1px solid {border}; padding: 5px;
                selection-background-color: {selection};
            }}
            QPushButton {{
                background: {panel}; color: {foreground};
                border: 1px solid {border}; border-radius: 4px;
                padding: 6px 10px;
            }}
            QPushButton:hover {{ background: {accent}; }}
            QTabWidget::pane {{ border: 1px solid {border}; }}
            QTabBar::tab {{ background: {panel}; padding: 8px 12px; }}
            QTabBar::tab:selected {{ background: {accent}; }}
            QMenuBar, QMenu {{ background: {panel}; color: {foreground}; }}
            QMenu::item:selected {{ background: {accent}; }}
            QStatusBar {{ background: {panel}; color: {muted}; }}
            """
        )

    def clear_recent_items(self, _checked=False):
        answer = QMessageBox.question(
            self,
            "Clear Recent Items",
            "Remove recent file and URL entries from this device?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.settings["recent_files"] = []
        self.settings["recent_workspaces"] = []
        self.settings["recent_urls"] = []
        if self._save_local_settings():
            self._refresh_welcome()

    def _add_document(self, title, source="", path=None):
        editor = QPlainTextEdit()
        editor.setPlainText(source)
        editor.document().setModified(False)
        editor.document().modificationChanged.connect(
            lambda modified, current=editor: self._document_modified(current, modified)
        )
        editor.cursorPositionChanged.connect(self._update_cursor_position)
        self.documents[editor] = {"path": Path(path) if path else None, "title": title}
        index = self.tabs.addTab(editor, title)
        self.tabs.setCurrentIndex(index)
        self._apply_editor_settings(editor)
        return editor

    def _current_editor(self):
        widget = self.tabs.currentWidget()
        return widget if isinstance(widget, QPlainTextEdit) else None

    def _document_modified(self, editor, modified):
        if editor not in self.documents:
            return
        info = self.documents[editor]
        base = info["path"].name if info["path"] else info["title"]
        self.tabs.setTabText(self.tabs.indexOf(editor), base + (" *" if modified else ""))

    def _tab_changed(self, _index):
        self._update_cursor_position()

    def _update_cursor_position(self):
        editor = self._current_editor()
        if editor is None:
            self.cursor_label.setText("")
            return
        cursor = editor.textCursor()
        self.cursor_label.setText(
            f"Ln {cursor.blockNumber() + 1}, Col {cursor.positionInBlock() + 1}"
        )

    def _apply_editor_settings(self, editor=None):
        font_size = self.settings.get("editor_font_size", 11)
        editors = [editor] if editor is not None else list(self.documents)
        for current in editors:
            font = QFont("Consolas", font_size)
            current.setFont(font)
            current.setLineWrapMode(
                QPlainTextEdit.LineWrapMode.WidgetWidth
                if self.settings.get("word_wrap", False)
                else QPlainTextEdit.LineWrapMode.NoWrap
            )
            metrics = current.fontMetrics()
            current.setTabStopDistance(
                metrics.horizontalAdvance(" ") * self.settings.get("tab_width", 2)
            )

    def new_file(self, content=""):
        if not isinstance(content, str):
            content = ""
        number = 1
        existing = {
            entry["title"]
            for entry in self.documents.values()
            if entry["path"] is None
        }
        while f"untitled-{number}" in existing:
            number += 1
        self._add_document(f"untitled-{number}", content)
        return self._current_editor()

    def open_file(self, path=None):
        if path is None or not isinstance(path, (str, Path)):
            selected, _ = QFileDialog.getOpenFileName(
                self,
                "Open NetraLang File",
                str(self.workspace),
                "NetraLang files (*.nt);;All files (*)",
            )
            if not selected:
                return
            path = Path(selected)
        else:
            path = Path(path)
        resolved = path.resolve()
        for editor, info in self.documents.items():
            if info["path"] and info["path"].resolve() == resolved:
                self.tabs.setCurrentWidget(editor)
                self._remember_file(resolved)
                return
        try:
            source = resolved.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            QMessageBox.critical(self, "Open File", str(exc))
            return
        self._add_document(resolved.name, source, resolved)
        self._remember_file(resolved)
        self.statusBar().showMessage(f"Opened {resolved.name}")

    def open_folder(self, _checked=False):
        selected = QFileDialog.getExistingDirectory(
            self,
            "Open Project Folder",
            str(self.workspace),
        )
        if not selected:
            return
        self.workspace = Path(selected).resolve()
        self.settings["workspace"] = str(self.workspace)
        self._load_workspace()
        self._remember_item("recent_workspaces", str(self.workspace))
        self.statusBar().showMessage(f"Workspace: {self.workspace}")

    def _open_tree_item(self, index):
        path = Path(self.file_model.filePath(index))
        if path.is_file():
            self.open_file(path)

    def save_current(self, _checked=False):
        editor = self._current_editor()
        if editor is None:
            return False
        info = self.documents[editor]
        path = info["path"]
        if path is None:
            selected, _ = QFileDialog.getSaveFileName(
                self,
                "Save NetraLang File",
                str(self.workspace / f"{info['title']}.nt"),
                "NetraLang files (*.nt);;All files (*)",
            )
            if not selected:
                return False
            path = Path(selected)
        try:
            path.write_text(editor.toPlainText(), encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Save File", str(exc))
            return False
        info["path"] = path.resolve()
        editor.document().setModified(False)
        self._document_modified(editor, False)
        self._remember_file(info["path"])
        self.statusBar().showMessage(f"Saved {info['path'].name}")
        return True

    def _close_tab(self, index):
        widget = self.tabs.widget(index)
        if widget in (self.welcome_page, self.browser_panel):
            return
        if widget in self.documents and widget.document().isModified():
            answer = QMessageBox.question(
                self,
                "Unsaved Changes",
                f"Save changes to {self.documents[widget]['title']}?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return
            if answer == QMessageBox.StandardButton.Save:
                self.tabs.setCurrentWidget(widget)
                if not self.save_current():
                    return
        self.documents.pop(widget, None)
        self.tabs.removeTab(index)
        widget.deleteLater()

    def _confirm_unsaved(self):
        for editor, info in list(self.documents.items()):
            if not editor.document().isModified():
                continue
            name = info["path"].name if info["path"] else info["title"]
            answer = QMessageBox.question(
                self,
                "Unsaved Changes",
                f"Save changes to {name}?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return False
            if answer == QMessageBox.StandardButton.Save:
                self.tabs.setCurrentWidget(editor)
                if not self.save_current():
                    return False
        return True

    def run_current(self, _checked=False):
        editor = self._current_editor()
        if editor is None:
            self.statusBar().showMessage("Open or create a source file before running.")
            return False
        info = self.documents[editor]
        if self.settings.get("auto_save_before_run") and editor.document().isModified():
            if info["path"] is None:
                self.statusBar().showMessage("Save the untitled file before running.")
            elif not self.save_current():
                return False
        try:
            result = run_source(
                editor.toPlainText(),
                language=self.settings.get("language", "en"),
            )
        except (ValueError, SyntaxError, NameError, TypeError, ZeroDivisionError) as exc:
            result = f"Error: {exc}\n"
            self.output.setPlainText(result)
            self.statusBar().showMessage("Run failed")
            return False
        self.output.setPlainText(result)
        try:
            self.preview_path.parent.mkdir(parents=True, exist_ok=True)
            self.preview_path.write_text(build_preview_html(result), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "Browser Preview", str(exc))
            self.statusBar().showMessage("Could not save the latest preview.")
            return False
        self._remember_url(QUrl.fromLocalFile(str(self.preview_path)))
        if self.browser_view.url().toLocalFile() == str(self.preview_path):
            self.browser_view.reload()
        self.statusBar().showMessage("Run finished; latest preview URL saved.")
        return True

    def run_in_browser(self, _checked=False):
        if self.run_current():
            self.browser_view.setUrl(QUrl.fromLocalFile(str(self.preview_path)))
            self.tabs.setCurrentWidget(self.browser_panel)

    def navigate_browser(self, _checked=False):
        text = self.address_bar.text().strip()
        if not text:
            return
        mode = self.browser_mode.currentText()
        if mode == "Ask AI":
            target = QUrl(
                "https://chatgpt.com/?q=" + quote(text, safe="")
            )
        elif mode == "Web Search":
            if "://" in text or (
                "." in text.split("/", 1)[0] and " " not in text
            ):
                target = QUrl.fromUserInput(text)
            else:
                target = QUrl(
                    "https://duckduckgo.com/?q=" + quote(text, safe="")
                )
        else:
            target = QUrl.fromUserInput(text)
            if target.scheme() not in ("http", "https") or not target.host():
                target = QUrl("https://duckduckgo.com/?q=" + quote(text, safe=""))
        if target.scheme() not in ("http", "https"):
            self.statusBar().showMessage("Only http and https websites can be opened here.")
            return
        if target.userName() or target.password():
            self.statusBar().showMessage("URLs containing credentials are not allowed.")
            return
        self.browser_view.setUrl(target)
        self.tabs.setCurrentWidget(self.browser_panel)

    def _browser_url_changed(self, url):
        self.address_bar.setText(url.toString())

    def _browser_load_finished(self, succeeded):
        url = self.browser_view.url()
        if succeeded and url.scheme() in ("http", "https", "file"):
            self._remember_url(url)

    def _open_recent_url(self, item):
        url_text = item.data(Qt.ItemDataRole.UserRole)
        url = QUrl(url_text)
        if url.scheme() == "file":
            local_path = Path(url.toLocalFile()).resolve()
            if local_path != self.preview_path.resolve() or not local_path.is_file():
                self.statusBar().showMessage("That preview file is no longer available.")
                return
        self.browser_view.setUrl(url)
        self.tabs.setCurrentWidget(self.browser_panel)

    def _refresh_recent_files(self):
        self._refresh_welcome()

    def _open_recent_file(self, item):
        path = item.data(Qt.ItemDataRole.UserRole)
        if Path(path).is_file():
            self.open_file(path)
        else:
            self.statusBar().showMessage(f"Recent file is missing: {path}")

    def _open_recent_workspace(self, item):
        path = Path(item.data(Qt.ItemDataRole.UserRole))
        if not path.is_dir():
            self.statusBar().showMessage(f"Recent project is missing: {path}")
            return
        self.workspace = path.resolve()
        self.settings["workspace"] = str(self.workspace)
        self._load_workspace()
        self._remember_item("recent_workspaces", str(self.workspace))
        self.statusBar().showMessage(f"Workspace: {self.workspace}")

    def show_workspace_search(self, _checked=False):
        dialog = QDialog(self)
        dialog.setWindowTitle("Search Workspace")
        dialog.resize(780, 560)
        layout = QVBoxLayout(dialog)
        query = QLineEdit(dialog)
        query.setPlaceholderText("Search file names and source text")
        layout.addWidget(query)
        results = QListWidget(dialog)
        layout.addWidget(results, 1)
        search_status = QLabel(
            f"Searching {self.workspace} (text files up to 1 MB; generated and dependency folders skipped)."
        )
        layout.addWidget(search_status)

        def search():
            needle = query.text().casefold().strip()
            results.clear()
            if not needle:
                search_status.setText("Enter text to search.")
                return
            checked = 0
            skipped = 0
            total_bytes = 0
            for root, directories, filenames in os.walk(self.workspace):
                directories[:] = [
                    name
                    for name in directories
                    if name not in IGNORED_SEARCH_DIRECTORIES
                    and not Path(root, name).is_symlink()
                ]
                for filename in filenames:
                    path = Path(root, filename)
                    if path.is_symlink():
                        continue
                    checked += 1
                    if checked > MAX_SEARCH_FILES:
                        skipped += 1
                        break
                    try:
                        file_size = path.stat().st_size
                        if (
                            file_size > MAX_SEARCH_FILE_BYTES
                            or total_bytes + file_size > MAX_SEARCH_TOTAL_BYTES
                        ):
                            skipped += 1
                            continue
                        source = path.read_text(encoding="utf-8")
                    except (OSError, UnicodeError):
                        skipped += 1
                        continue
                    total_bytes += file_size
                    if "\x00" in source:
                        skipped += 1
                        continue
                    relative = str(path.relative_to(self.workspace))
                    match_line = 1 if needle in filename.casefold() else None
                    excerpt = "filename match"
                    if match_line is None:
                        for line_number, line in enumerate(source.splitlines(), start=1):
                            if needle in line.casefold():
                                match_line = line_number
                                excerpt = line.strip()[:160]
                                break
                    if match_line is not None:
                        item = QListWidgetItem(
                            f"{relative}:{match_line}  {excerpt}"
                        )
                        item.setData(
                            Qt.ItemDataRole.UserRole,
                            (str(path), match_line),
                        )
                        results.addItem(item)
                        if results.count() >= MAX_SEARCH_RESULTS:
                            skipped += 1
                            break
                if checked > MAX_SEARCH_FILES or results.count() >= MAX_SEARCH_RESULTS:
                    break
            search_status.setText(
                f"Searched {min(checked, MAX_SEARCH_FILES)} files; "
                f"{results.count()} results; {skipped} files skipped or beyond the "
                f"{MAX_SEARCH_TOTAL_BYTES // 1_000_000} MB scan limit."
            )

        def open_result(item):
            path_text, line_number = item.data(Qt.ItemDataRole.UserRole)
            self.open_file(path_text)
            target = Path(path_text).resolve()
            editor = next(
                (
                    candidate
                    for candidate, info in self.documents.items()
                    if info["path"] and info["path"].resolve() == target
                ),
                None,
            )
            if editor is None:
                return
            self.tabs.setCurrentWidget(editor)
            cursor = editor.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            cursor.movePosition(
                QTextCursor.MoveOperation.Down,
                QTextCursor.MoveMode.MoveAnchor,
                max(0, line_number - 1),
            )
            editor.setTextCursor(cursor)
            editor.setFocus()
            dialog.accept()

        query.returnPressed.connect(search)
        results.itemDoubleClicked.connect(open_result)
        actions = QHBoxLayout()
        run_search = QPushButton("Search")
        run_search.clicked.connect(search)
        close = QPushButton("Close")
        close.clicked.connect(dialog.reject)
        actions.addWidget(run_search)
        actions.addWidget(close)
        layout.addLayout(actions)
        dialog.show()
        query.setFocus()

    def show_snippets(self, _checked=False):
        dialog = QDialog(self)
        dialog.setWindowTitle("Snippet Studio")
        dialog.resize(850, 560)
        layout = QVBoxLayout(dialog)
        search_row = QHBoxLayout()
        search = QLineEdit(dialog)
        search.setPlaceholderText("Search snippet names and source")
        search_row.addWidget(search, 1)
        category = QComboBox(dialog)
        category.addItems(("All", "Built-in", "Custom"))
        search_row.addWidget(category)
        layout.addLayout(search_row)

        body = QHBoxLayout()
        snippets = QListWidget(dialog)
        body.addWidget(snippets, 2)
        preview = QPlainTextEdit(dialog)
        preview.setReadOnly(True)
        preview.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        body.addWidget(preview, 3)
        layout.addLayout(body, 1)
        details = QLabel(dialog)
        layout.addWidget(details)

        def catalog():
            return {**DEFAULT_SNIPPETS, **self.settings["custom_snippets"]}

        def selected_name():
            current = snippets.currentItem()
            return current.data(Qt.ItemDataRole.UserRole) if current else None

        def show_selected():
            name = selected_name()
            if not name:
                preview.clear()
                details.setText("No matching snippets.")
                return
            source = catalog()[name]
            preview.setPlainText(source)
            source_type = (
                "Custom" if name in self.settings["custom_snippets"] else "Built-in"
            )
            details.setText(
                f"{source_type} · {len(source.splitlines()) or 1} lines · "
                f"{len(source)} characters"
            )
            update_actions()

        def update_actions():
            name = selected_name()
            custom = name in self.settings["custom_snippets"] if name else False
            insert_button.setEnabled(bool(name))
            edit_button.setEnabled(custom)
            delete_button.setEnabled(custom)

        def refresh():
            current_name = selected_name()
            snippets.clear()
            entries = catalog()
            names = filter_snippets(
                entries,
                self.settings["custom_snippets"],
                search.text(),
                category.currentText(),
            )
            for name in names:
                item = QListWidgetItem(name)
                item.setData(Qt.ItemDataRole.UserRole, name)
                item.setToolTip(
                    "Custom snippet"
                    if name in self.settings["custom_snippets"]
                    else "Built-in snippet"
                )
                snippets.addItem(item)
            if names:
                index = names.index(current_name) if current_name in names else 0
                snippets.setCurrentRow(index)
            else:
                show_selected()
            update_actions()

        def insert_selected():
            name = selected_name()
            editor = self._current_editor()
            if not name or editor is None:
                QMessageBox.information(
                    dialog,
                    "Insert Snippet",
                    "Create or open a source file before inserting a snippet.",
                )
                return
            cursor = editor.textCursor()
            cursor.insertText(catalog()[name])
            editor.setTextCursor(cursor)
            editor.setFocus()
            dialog.accept()
            self.statusBar().showMessage(f"Inserted snippet: {name}")

        def edit_custom(name=None):
            editor_dialog = QDialog(dialog)
            editor_dialog.setWindowTitle(
                "Edit Custom Snippet" if name else "New Custom Snippet"
            )
            editor_layout = QVBoxLayout(editor_dialog)
            name_field = QLineEdit(name or "", editor_dialog)
            name_field.setPlaceholderText("Snippet name")
            source_field = QPlainTextEdit(editor_dialog)
            source_field.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            if name:
                source_field.setPlainText(self.settings["custom_snippets"][name])
            editor_layout.addWidget(QLabel("Name", editor_dialog))
            editor_layout.addWidget(name_field)
            editor_layout.addWidget(QLabel("Source", editor_dialog))
            editor_layout.addWidget(source_field, 1)
            actions = QHBoxLayout()
            save_button = QPushButton("Save", editor_dialog)
            cancel_button = QPushButton("Cancel", editor_dialog)

            def validate_and_accept():
                snippet_name = name_field.text().strip()
                if (
                    not snippet_name
                    or len(snippet_name) > 64
                    or not source_field.toPlainText()
                ):
                    QMessageBox.warning(
                        editor_dialog,
                        "Invalid Snippet",
                        "Enter a name up to 64 characters and non-empty source.",
                    )
                    return
                editor_dialog.accept()

            save_button.clicked.connect(validate_and_accept)
            cancel_button.clicked.connect(editor_dialog.reject)
            actions.addStretch(1)
            actions.addWidget(cancel_button)
            actions.addWidget(save_button)
            editor_layout.addLayout(actions)
            if editor_dialog.exec() != QDialog.DialogCode.Accepted:
                return
            new_name = name_field.text().strip()
            source = source_field.toPlainText()
            updated = deepcopy(self.settings)
            if name and name != new_name:
                updated["custom_snippets"].pop(name, None)
            updated["custom_snippets"][new_name] = source
            try:
                updated = mark_settings_modified(updated)
                updated = save_profile(updated, updated["active_profile"])
                save_settings(updated)
            except (OSError, ValueError) as exc:
                QMessageBox.critical(dialog, "Could Not Save Snippet", str(exc))
                return
            self.settings = updated
            refresh()
            for row in range(snippets.count()):
                if snippets.item(row).data(Qt.ItemDataRole.UserRole) == new_name:
                    snippets.setCurrentRow(row)
                    break

        def delete_custom():
            name = selected_name()
            if not name or name not in self.settings["custom_snippets"]:
                return
            answer = QMessageBox.question(
                dialog,
                "Delete Snippet",
                f"Delete the custom snippet '{name}'?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            updated = deepcopy(self.settings)
            updated["custom_snippets"].pop(name)
            try:
                updated = mark_settings_modified(updated)
                updated = save_profile(updated, updated["active_profile"])
                save_settings(updated)
            except (OSError, ValueError) as exc:
                QMessageBox.critical(dialog, "Could Not Delete Snippet", str(exc))
                return
            self.settings = updated
            refresh()

        snippets.currentItemChanged.connect(
            lambda _current, _previous: show_selected()
        )
        snippets.itemActivated.connect(lambda _item: insert_selected())
        snippets.itemDoubleClicked.connect(lambda _item: insert_selected())
        search.textChanged.connect(refresh)
        category.currentTextChanged.connect(refresh)
        buttons = QHBoxLayout()
        new_button = QPushButton("New...")
        new_button.clicked.connect(lambda _checked=False: edit_custom())
        edit_button = QPushButton("Edit Custom")
        edit_button.clicked.connect(
            lambda _checked=False: edit_custom(selected_name())
        )
        delete_button = QPushButton("Delete Custom")
        delete_button.clicked.connect(delete_custom)
        insert_button = QPushButton("Insert")
        insert_button.clicked.connect(insert_selected)
        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.reject)
        buttons.addWidget(new_button)
        buttons.addWidget(edit_button)
        buttons.addWidget(delete_button)
        buttons.addStretch(1)
        buttons.addWidget(insert_button)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)
        refresh()
        search.setFocus()
        dialog.show()

    def show_settings(self, _checked=False):
        dialog = QDialog(self)
        dialog.setWindowTitle("NetraLang Studio Settings")
        form = QFormLayout(dialog)
        theme = QComboBox(dialog)
        theme.addItems((*THEMES.keys(), "Custom"))
        current_theme = self.settings.get("theme", "Netra Night (Default)")
        if theme.findText(current_theme) >= 0:
            theme.setCurrentText(current_theme)
        language = QComboBox(dialog)
        language.addItems(("en", "rw", "fr"))
        language.setCurrentText(self.settings.get("language", "en"))
        font_size = QSpinBox(dialog)
        font_size.setRange(8, 32)
        font_size.setValue(self.settings.get("editor_font_size", 11))
        wrap = QCheckBox(dialog)
        wrap.setChecked(self.settings.get("word_wrap", False))
        auto_save = QCheckBox(dialog)
        auto_save.setChecked(self.settings.get("auto_save_before_run", False))
        form.addRow("Theme", theme)
        form.addRow("Language profile", language)
        form.addRow("Editor font size", font_size)
        form.addRow("Wrap long lines", wrap)
        form.addRow("Auto-save before run", auto_save)
        save = QPushButton("Save Settings", dialog)
        save.clicked.connect(dialog.accept)
        form.addRow(save)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        updated = deepcopy(self.settings)
        updated.update(
            {
                "theme": theme.currentText(),
                "language": language.currentText(),
                "editor_font_size": font_size.value(),
                "word_wrap": wrap.isChecked(),
                "auto_save_before_run": auto_save.isChecked(),
            }
        )
        try:
            updated = mark_settings_modified(updated)
            updated = save_profile(
                updated,
                updated["active_profile"],
            )
            save_settings(updated)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Studio Settings", str(exc))
            return
        self.settings = updated
        self._apply_theme()
        self._apply_editor_settings()
        self.statusBar().showMessage("Settings saved")

    def open_legacy_studio(self, _checked=False):
        try:
            subprocess.Popen(
                _legacy_studio_command(),
                cwd=str(self.workspace),
            )
        except OSError as exc:
            QMessageBox.critical(self, "Legacy Studio", str(exc))

    def restart_studio(self, _checked=False):
        if not self._confirm_unsaved():
            return
        command = (
            [sys.executable]
            if getattr(sys, "frozen", False)
            else [sys.executable, "-m", "src.gui"]
        )
        try:
            subprocess.Popen(command, cwd=str(self.workspace))
        except OSError as exc:
            QMessageBox.critical(self, "Restart Studio", str(exc))
            return
        self._restart_confirmed = True
        self.close()

    def show_about(self, _checked=False):
        QMessageBox.information(
            self,
            "About NetraLang Studio",
            "NetraLang Studio\nA multilingual editor, runner, and embedded browser.",
        )

    def closeEvent(self, event):
        if self._restart_confirmed or self._confirm_unsaved():
            event.accept()
        else:
            event.ignore()


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    window = QtNetraLangStudio()
    window.show()
    return app.exec()
