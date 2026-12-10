from src.interpreter import interpret


def test_arithmetic_and_assignment():
    code = """
    let x = 10;
    let y = x + 5;
    y;
    """
    assert interpret(code) == 15


def test_function_call():
    code = """
    fn add(a, b) {
      return a + b;
    }
    add(3, 4);
    """
    assert interpret(code) == 7


def test_if_else():
    code = """
    let x = 2;
    if x < 5 {
      99;
    } else {
      0;
    }
    """
    assert interpret(code) == 99


def test_translated_keywords_and_unicode_identifiers(capsys):
    keywords = {
        "let": "اجعل",
        "fn": "دالة",
        "return": "أرجع",
        "if": "إذا",
        "else": "وإلا",
        "print": "اطبع",
    }
    code = """
    اجعل العدد = 40;
    دالة جمع(أ, ب) {
      أرجع أ + ب;
    }
    إذا العدد < 41 {
      اطبع(جمع(العدد, 2));
    } وإلا {
      اطبع(0);
    }
    """
    assert interpret(code, keywords=keywords) == 42
    assert capsys.readouterr().out == "42\n"


def test_unicode_identifiers_normalize_to_nfc():
    assert interpret("let cafe\u0301 = 7; café;") == 7


def test_duplicate_keyword_translations_are_rejected():
    import pytest

    from src.lexer import tokenize

    with pytest.raises(ValueError, match="ambiguous"):
        tokenize("", keywords={"let": "كلمة", "fn": "كلمة"})


def test_keyword_translation_must_be_an_identifier():
    import pytest

    from src.lexer import tokenize

    with pytest.raises(ValueError, match="valid identifier"):
        tokenize("", keywords={"let": "two words"})


def test_boolean_literals_and_inclusive_comparisons():
    assert interpret("true;") is True
    assert interpret("false;") is False
    assert interpret("3 <= 3;") is True
    assert interpret("4 >= 5;") is False


def test_function_return_stops_the_body():
    code = """
    fn first() {
      1;
      return 2;
      3;
    }
    first();
    """
    assert interpret(code) == 2


def test_blocks_have_local_scope():
    code = """
    let value = 10;
    if true {
      let value = 20;
      value;
    }
    value;
    """
    assert interpret(code) == 10


def test_returned_function_keeps_its_lexical_scope():
    code = """
    fn makeAdder(x) {
      fn add(y) {
        return x + y;
      }
      return add;
    }
    let addFive = makeAdder(5);
    addFive(3);
    """
    assert interpret(code) == 8


def test_escaped_string_literals_are_decoded():
    assert interpret(r'"line one\nline two";') == "line one\nline two"


def test_return_outside_function_is_rejected():
    import pytest

    with pytest.raises(SyntaxError, match="return outside a function"):
        interpret("return 1;")


def test_language_profiles_match_translatable_keywords():
    from src.language_config import get_keyword_profile

    assert interpret(
        "creer value = true; afficher(value);",
        keywords=get_keyword_profile("fr"),
    ) is True


def test_cli_prints_builtin_output_only_once(tmp_path, capsys):
    from src.main import main

    source = tmp_path / "print.nt"
    source.write_text('print("hello");', encoding="utf-8")

    assert main([str(source)]) == 0
    assert capsys.readouterr().out == "hello\n"


def test_cli_run_subcommand_runs_source_file(tmp_path, capsys):
    from src.main import main

    source = tmp_path / "print.nt"
    source.write_text('print("hello");', encoding="utf-8")

    assert main(["run", str(source)]) == 0
    assert capsys.readouterr().out == "hello\n"


def test_cli_help_lists_available_commands(capsys):
    import pytest

    from src.main import main

    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])

    assert exc_info.value.code == 0
    output = capsys.readouterr().out
    assert "install" in output
    assert "studio" in output
    assert "pay" in output


def test_pay_command_explains_provider_is_required(capsys):
    from src.main import main

    assert main(["pay"]) == 2
    assert "Payment is not configured" in capsys.readouterr().err


def test_gui_runner_displays_print_or_expression_result_once():
    from src.gui import run_source

    assert run_source('print("hello");') == "hello\n"
    assert run_source("6 * 7;") == "42\n"


def test_gui_app_icon_path_supports_source_and_bundled_app(tmp_path, monkeypatch):
    import src.gui

    icon = src.gui.app_icon_path()
    assert icon.name == "netraforge.ico"
    assert icon.is_file()

    monkeypatch.setattr(src.gui.sys, "_MEIPASS", tmp_path, raising=False)
    assert src.gui.app_icon_path() == tmp_path / "assets" / "netraforge.ico"


def test_gui_formatter_indents_blocks_without_counting_braces_in_strings():
    from src.gui import format_source

    source = 'fn f(){\nreturn 1;\n}\nprint("{");\n'
    assert format_source(source) == 'fn f(){\n  return 1;\n}\nprint("{");\n'


def test_browser_preview_escapes_program_output():
    from src.gui import build_preview_html

    page = build_preview_html("<script>alert(1)</script>")
    assert "&lt;script&gt;" in page
    assert "<script>alert(1)</script>" not in page
