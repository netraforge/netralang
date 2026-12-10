import json
import os
import re
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

PROFILE_DEFAULTS = {
    "theme": "Netra Night (Default)",
    "custom_accent": None,
    "language": "en",
    "editor_font_size": 11,
    "tab_width": 2,
    "word_wrap": False,
    "auto_save_before_run": False,
    "show_status_bar": True,
    "layout_density": "Comfortable",
    "snippets_enabled": True,
}

DEFAULT_SETTINGS = {
    **PROFILE_DEFAULTS,
    "active_profile": "Default",
    "profiles": {"Default": dict(PROFILE_DEFAULTS)},
    "custom_snippets": {},
    "settings_sync_enabled": False,
    "github_client_id": "",
    "github_gist_id": "",
    "last_modified": None,
    "workspace": "",
    "recent_files": [],
    "recent_workspaces": [],
    "recent_urls": [],
}

PROFILE_KEYS = (
    "theme",
    "custom_accent",
    "language",
    "editor_font_size",
    "tab_width",
    "word_wrap",
    "auto_save_before_run",
    "show_status_bar",
    "layout_density",
    "snippets_enabled",
)

def settings_path():
    return Path.home() / ".netralang_studio.json"


def _validate_profile(settings):
    if not isinstance(settings, dict):
        raise ValueError("A settings profile must be a JSON object")

    merged = dict(PROFILE_DEFAULTS)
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
    for key in (
        "word_wrap",
        "auto_save_before_run",
        "show_status_bar",
        "snippets_enabled",
    ):
        if not isinstance(merged[key], bool):
            raise ValueError(f"{key} must be a boolean")
    if merged["layout_density"] not in ("Compact", "Comfortable", "Spacious"):
        raise ValueError("Layout density must be Compact, Comfortable, or Spacious")
    accent = merged["custom_accent"]
    if accent is not None and (
        not isinstance(accent, str)
        or len(accent) != 7
        or accent[0] != "#"
        or any(character not in "0123456789abcdefABCDEF" for character in accent[1:])
    ):
        raise ValueError("Custom accent must be a hex color such as #2454df")
    return merged


def _validate_settings(settings):
    if not isinstance(settings, dict):
        raise ValueError("Studio settings must be a JSON object")

    merged = deepcopy(DEFAULT_SETTINGS)
    merged.update(settings)
    profile_values = merged["profiles"]
    if not isinstance(profile_values, dict):
        raise ValueError("Saved profiles must be a JSON object")
    profiles = {}
    for name, profile in profile_values.items():
        if not isinstance(name, str) or not name.strip() or len(name) > 48:
            raise ValueError("Profile names must contain 1 to 48 characters")
        profiles[name] = _validate_profile(profile)
    if not profiles:
        profiles["Default"] = dict(PROFILE_DEFAULTS)
    active_profile = merged["active_profile"]
    if not isinstance(active_profile, str) or active_profile not in profiles:
        raise ValueError("The active profile must refer to a saved profile")
    profile_values = _validate_profile(merged)
    for key in PROFILE_KEYS:
        merged[key] = profile_values[key]

    snippets = merged["custom_snippets"]
    if not isinstance(snippets, dict) or len(snippets) > 100:
        raise ValueError("Custom snippets must be an object with at most 100 entries")
    for name, source in snippets.items():
        if (
            not isinstance(name, str)
            or not name.strip()
            or len(name) > 64
            or not isinstance(source, str)
            or len(source) > 10000
        ):
            raise ValueError("Each custom snippet needs a short name and source text")

    if not isinstance(merged["settings_sync_enabled"], bool):
        raise ValueError("settings_sync_enabled must be a boolean")
    for key in ("github_client_id", "github_gist_id"):
        if not isinstance(merged[key], str) or len(merged[key]) > 256:
            raise ValueError(f"{key} must be a string of at most 256 characters")
        if any(character in merged[key] for character in "\r\n"):
            raise ValueError(f"{key} cannot contain line breaks")
    if merged["github_gist_id"] and not re.fullmatch(
        r"[A-Za-z0-9_-]{1,64}",
        merged["github_gist_id"],
    ):
        raise ValueError("GitHub Gist ID contains unsupported characters")
    if merged["last_modified"] is not None and not isinstance(merged["last_modified"], str):
        raise ValueError("last_modified must be a timestamp string or null")
    if not isinstance(merged["workspace"], str) or len(merged["workspace"]) > 4096:
        raise ValueError("workspace must be a path string of at most 4096 characters")
    for key in ("recent_files", "recent_workspaces", "recent_urls"):
        entries = merged[key]
        if not isinstance(entries, list) or len(entries) > 20:
            raise ValueError(f"{key} must be a list with at most 20 entries")
        for entry in entries:
            if not isinstance(entry, str) or not entry or len(entry) > 4096:
                raise ValueError(f"{key} entries must be non-empty strings")
            if key == "recent_urls":
                parsed = urlsplit(entry)
                if parsed.scheme not in ("http", "https", "file"):
                    raise ValueError("Recent URLs must use http, https, or file")
                if parsed.scheme in ("http", "https") and (
                    not parsed.netloc or parsed.username or parsed.password
                ):
                    raise ValueError("Recent web URLs must have a host and no credentials")
    return merged


def load_settings(path=None):
    path = Path(path) if path is not None else settings_path()
    if not path.exists():
        return deepcopy(DEFAULT_SETTINGS)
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


def mark_settings_modified(settings):
    updated = deepcopy(settings)
    updated["last_modified"] = datetime.now(timezone.utc).isoformat()
    return _validate_settings(updated)


def save_profile(settings, name):
    if not isinstance(name, str) or not name.strip() or len(name) > 48:
        raise ValueError("Profile names must contain 1 to 48 characters")
    profile = {key: settings[key] for key in PROFILE_KEYS}
    updated = deepcopy(settings)
    updated["profiles"][name.strip()] = _validate_profile(profile)
    updated["active_profile"] = name.strip()
    return _validate_settings(updated)


def activate_profile(settings, name):
    if name not in settings["profiles"]:
        raise ValueError(f"Unknown settings profile: {name}")
    updated = deepcopy(settings)
    updated.update(settings["profiles"][name])
    updated["active_profile"] = name
    return _validate_settings(updated)


def merge_synced_settings(local_settings, synced_settings):
    if not isinstance(synced_settings, dict):
        raise ValueError("Synced settings must be a JSON object")
    merged = deepcopy(local_settings)
    for key in PROFILE_KEYS:
        if key in synced_settings:
            merged[key] = synced_settings[key]
    for key in ("profiles", "active_profile", "custom_snippets"):
        if key in synced_settings:
            merged[key] = synced_settings[key]
    return _validate_settings(merged)
