import re
import unicodedata
from collections.abc import Mapping

from src.errors import SourceLocationError

TOKEN_SPEC = [
    ("WHITESPACE", r"\s+"),
    ("NUMBER", r"\d+"),
    ("STRING", r'"(?:\\.|[^"\\])*"'),
    ("OPERATOR", r"==|!=|<=|>=|[()+\-*/=<>;{}.,]"),
    ("UNKNOWN", r"."),
]

TOKEN_RE = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPEC))

KEYWORDS = {"let", "fn", "return", "if", "else", "true", "false"}
TRANSLATABLE_WORDS = KEYWORDS | {"print"}


def _identifier_start(char):
    return char == "_" or char.isidentifier()


def _identifier_continue(char):
    return ("_" + char).isidentifier()


def _keyword_aliases(keywords):
    aliases = {word: word for word in TRANSLATABLE_WORDS}
    if keywords is None:
        return aliases
    if not isinstance(keywords, Mapping):
        raise TypeError("keywords must be a mapping of English keywords to translated words")

    for canonical, translated in keywords.items():
        if canonical not in TRANSLATABLE_WORDS:
            raise ValueError(f"Unknown language keyword: {canonical}")
        if not isinstance(translated, str):
            raise TypeError(f"Translation for {canonical!r} must be a string")
        translated = unicodedata.normalize("NFC", translated)
        if not translated or not translated.isidentifier():
            raise ValueError(f"Translation for {canonical!r} must be one valid identifier")
        existing = aliases.get(translated)
        if existing is not None and existing != canonical:
            raise ValueError(f"Keyword translation {translated!r} is ambiguous")
        aliases[translated] = canonical
    return aliases


def _advance_location(text, line, column):
    for character in text:
        if character == "\n":
            line += 1
            column = 1
        else:
            column += 1
    return line, column


def _tokenize(source: str, keywords=None, include_locations=False):
    if not isinstance(source, str):
        raise TypeError("source must be a string")

    aliases = _keyword_aliases(keywords)
    tokens = []
    pos = 0
    line = 1
    column = 1

    def append_token(kind, value, token_line, token_column):
        if include_locations:
            tokens.append((kind, value, token_line, token_column))
        else:
            tokens.append((kind, value))

    while pos < len(source):
        token_line = line
        token_column = column
        if _identifier_start(source[pos]):
            end = pos + 1
            while end < len(source) and _identifier_continue(source[end]):
                end += 1
            original = source[pos:end]
            value = unicodedata.normalize("NFC", source[pos:end])
            canonical = aliases.get(value)
            if canonical == "print":
                append_token("IDENT", canonical, token_line, token_column)
            elif canonical is not None:
                append_token("KEYWORD", canonical, token_line, token_column)
            else:
                append_token("IDENT", value, token_line, token_column)
            line, column = _advance_location(original, line, column)
            pos = end
            continue

        match = TOKEN_RE.match(source, pos)
        if not match:
            raise SourceLocationError(
                f"Unable to tokenize at position {pos}",
                token_line,
                token_column,
            )

        kind = match.lastgroup
        value = match.group(kind)
        pos = match.end()

        if kind == "WHITESPACE":
            line, column = _advance_location(value, line, column)
            continue
        if kind == "UNKNOWN":
            raise SourceLocationError(
                f"Unexpected character: {value}",
                token_line,
                token_column,
            )

        append_token(kind, value, token_line, token_column)
        line, column = _advance_location(value, line, column)

    append_token("EOF", "", line, column)
    return tokens


def tokenize(source: str, keywords=None):
    return _tokenize(source, keywords=keywords)


def tokenize_with_locations(source: str, keywords=None):
    return _tokenize(source, keywords=keywords, include_locations=True)


def translate_keywords(source: str, source_keywords=None, target_keywords=None):
    source_aliases = _keyword_aliases(source_keywords)
    target_aliases = _keyword_aliases(target_keywords)
    tokenize(source, keywords=source_keywords)

    target_spellings = {word: word for word in TRANSLATABLE_WORDS}
    if target_keywords is not None:
        target_spellings.update(
            {
                canonical: unicodedata.normalize("NFC", translated)
                for canonical, translated in target_keywords.items()
            }
        )
    target_reserved = {
        spelling
        for spelling, canonical in target_aliases.items()
        if canonical in KEYWORDS
    }

    translated_source = []
    pos = 0
    while pos < len(source):
        if source[pos] == '"':
            match = TOKEN_RE.match(source, pos)
            if match is None or match.lastgroup != "STRING":
                raise ValueError(f"Unexpected character: {source[pos]}")
            translated_source.append(match.group())
            pos = match.end()
            continue

        if _identifier_start(source[pos]):
            end = pos + 1
            while end < len(source) and _identifier_continue(source[end]):
                end += 1
            original = source[pos:end]
            normalized = unicodedata.normalize("NFC", original)
            canonical = source_aliases.get(normalized)
            if canonical is None and normalized in target_reserved:
                raise ValueError(
                    f"Cannot translate identifier {original!r}: it is a keyword "
                    "in the target language"
                )
            translated_source.append(
                target_spellings[canonical] if canonical is not None else original
            )
            pos = end
            continue

        translated_source.append(source[pos])
        pos += 1

    return "".join(translated_source)
