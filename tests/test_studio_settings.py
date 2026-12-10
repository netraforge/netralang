import json

import pytest

from src.ide.settings import DEFAULT_SETTINGS, load_settings, save_settings


def test_studio_settings_save_and_reload_all_preferences(tmp_path):
    path = tmp_path / "preferences.json"
    settings = dict(DEFAULT_SETTINGS)
    settings.update(
        {
            "theme": "Nord",
            "language": "fr",
            "editor_font_size": 14,
            "tab_width": 4,
            "word_wrap": True,
            "auto_save_before_run": True,
            "show_status_bar": False,
        }
    )

    save_settings(settings, path)

    assert load_settings(path) == settings


def test_settings_reject_invalid_values(tmp_path):
    path = tmp_path / "preferences.json"
    path.write_text(json.dumps({"editor_font_size": 100}), encoding="utf-8")

    with pytest.raises(ValueError, match="font size"):
        load_settings(path)


def test_missing_settings_use_defaults(tmp_path):
    assert load_settings(tmp_path / "missing.json") == DEFAULT_SETTINGS


def test_studio_exposes_a_theme_gallery():
    from src.gui import THEMES

    assert len(THEMES) >= 10
    assert {"Dracula", "Nord", "Solarized Dark", "High Contrast"} <= THEMES.keys()
