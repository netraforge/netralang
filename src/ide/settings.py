import json
import os
from pathlib import Path

DEFAULT_SETTINGS = {
    "theme": "Netra Night (Default)",
    "custom_accent": None,
    "language": "en",
    "editor_font_size": 11,
    "tab_width": 2,
    "word_wrap": False,
    "auto_save_before_run": False,
    "show_status_bar": True,
}


def settings_path():
    return Path.home() / ".netralang_studio.json"


def _validate_settings(settings):
    if not isinstance(settings, dict):
        raise ValueError("Studio settings must be a JSON object")

    merged = dict(DEFAULT_SETTINGS)
    merged.update(settings)
    if not isinstance(merged["theme"], str) or not merged["theme"]:
        raise ValueError("Studio theme must be a non-empty string")
    if merged["language"] not in ("en", "rw", "fr"):
        raise ValueError("Studio language must be en, rw, or fr")
    if (
        not isinstance(merged["editor_font_size"], int)
        or isinstance(merged["editor_font_size"], bool)
        or not 8 <= merged["editor_font_size"] <= 32
    ):
        raise ValueError("Editor font size must be an integer from 8 to 32")
    if merged["tab_width"] not in (2, 4, 8):
        raise ValueError("Tab width must be 2, 4, or 8")
    for key in ("word_wrap", "auto_save_before_run", "show_status_bar"):
        if not isinstance(merged[key], bool):
            raise ValueError(f"{key} must be a boolean")
    accent = merged["custom_accent"]
    if accent is not None and (
        not isinstance(accent, str)
        or len(accent) != 7
        or accent[0] != "#"
        or any(character not in "0123456789abcdefABCDEF" for character in accent[1:])
    ):
        raise ValueError("Custom accent must be a hex color such as #2454df")
    return merged


def load_settings(path=None):
    path = Path(path) if path is not None else settings_path()
    if not path.exists():
        return dict(DEFAULT_SETTINGS)
    try:
        with path.open(encoding="utf-8") as settings_file:
            data = json.load(settings_file)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Could not parse Studio settings in {path}: {exc}") from exc
    return _validate_settings(data)


def save_settings(settings, path=None):
    path = Path(path) if path is not None else settings_path()
    validated = _validate_settings(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")
    try:
        with temporary_path.open("w", encoding="utf-8", newline="\n") as settings_file:
            json.dump(validated, settings_file, ensure_ascii=False, indent=2)
            settings_file.write("\n")
        os.replace(temporary_path, path)
    except OSError:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass
        raise
