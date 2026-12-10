import json
from pathlib import Path

from src.errors import format_diagnostic

SUPPORTED_LANGUAGE_CODES = ["en", "rw", "fr"]

LANGUAGE_PROFILES = {
    "en": {
        "let": "let",
        "fn": "fn",
        "return": "return",
        "if": "if",
        "else": "else",
        "print": "print",
        "true": "true",
        "false": "false",
    },
    "rw": {
        "let": "kora",
        "fn": "fn",
        "return": "return",
        "if": "niba",
        "else": "niba_ntakibaye",
        "print": "erekana",
        "true": "yego",
        "false": "oya",
    },
    "fr": {
        "let": "creer",
        "fn": "fn",
        "return": "return",
        "if": "si",
        "else": "sinon",
        "print": "afficher",
        "true": "true",
        "false": "false",
    },
}


def get_keyword_profile(language_code):
    if language_code not in LANGUAGE_PROFILES:
        raise ValueError(f"Unsupported language: {language_code}")
    return dict(LANGUAGE_PROFILES[language_code])


def localize_error(exc, language="en"):
    message = format_diagnostic(exc)
    if language == "rw":
        return f"Ikosa: {message}"
    if language == "fr":
        return f"Erreur: {message}"
    return f"Error: {message}"


def _config_path():
    return Path.home() / ".netralang_config.json"


def get_preferred_language():
    path = _config_path()
    if not path.exists():
        return "en"

    with path.open(encoding="utf-8") as config_file:
        config = json.load(config_file)
    language = config.get("language") if isinstance(config, dict) else None
    if language not in SUPPORTED_LANGUAGE_CODES:
        raise ValueError(f"Invalid saved NetraLang language: {language!r}")
    return language


def save_preferred_language(language):
    if language not in SUPPORTED_LANGUAGE_CODES:
        raise ValueError(f"Unsupported language: {language}")
    path = _config_path()
    path.write_text(json.dumps({"language": language}), encoding="utf-8")
