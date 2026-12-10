import re
import unicodedata
from collections.abc import Mapping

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


def tokenize(source: str, keywords=None):
    if not isinstance(source, str):
        raise TypeError("source must be a string")

    aliases = _keyword_aliases(keywords)
    tokens = []
    pos = 0
    while pos < len(source):
        if _identifier_start(source[pos]):
            end = pos + 1
            while end < len(source) and _identifier_continue(source[end]):
                end += 1
            value = unicodedata.normalize("NFC", source[pos:end])
            canonical = aliases.get(value)
            if canonical == "print":
                tokens.append(("IDENT", canonical))
            elif canonical is not None:
                tokens.append(("KEYWORD", canonical))
            else:
                tokens.append(("IDENT", value))
            pos = end
            continue

        match = TOKEN_RE.match(source, pos)
        if not match:
            raise ValueError(f"Unable to tokenize at position {pos}")

        kind = match.lastgroup
        value = match.group(kind)
        pos = match.end()

        if kind == "WHITESPACE":
            continue
        if kind == "UNKNOWN":
            raise ValueError(f"Unexpected character: {value}")

        tokens.append((kind, value))

    tokens.append(("EOF", ""))
    return tokens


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
