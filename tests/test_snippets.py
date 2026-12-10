from src.gui import filter_snippets


def test_snippet_filter_matches_names_and_source_case_insensitively():
    snippets = {
        "Function": "fn greet(name) {\n  return name;\n}",
        "Print": 'print("Hello, NetraLang!");',
        "Custom loop": "while condition {\n  print(condition);\n}",
    }

    assert filter_snippets(snippets, {"Custom loop"}, "HELLO") == ["Print"]
    assert filter_snippets(snippets, {"Custom loop"}, "condition") == [
        "Custom loop"
    ]


def test_snippet_filter_separates_built_in_and_custom_entries():
    snippets = {
        "Function": "fn greet() {}",
        "Custom loop": "while condition {}",
        "Print": 'print("hello");',
    }
    custom_names = {"Custom loop"}

    assert filter_snippets(snippets, custom_names, category="Built-in") == [
        "Function",
        "Print",
    ]
    assert filter_snippets(snippets, custom_names, category="Custom") == [
        "Custom loop"
    ]
