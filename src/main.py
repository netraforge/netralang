import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
import sys

from src.interpreter import interpret
from src.package_manager import install_package
from src.language_config import (
    SUPPORTED_LANGUAGE_CODES,
    get_preferred_language,
    get_keyword_profile,
    localize_error,
    save_preferred_language,
)


def load_keywords(path):
    with open(path, encoding="utf-8") as f:
        keywords = json.load(f)
    if not isinstance(keywords, dict):
        raise ValueError("Keyword file must be JSON object")
    return keywords


def _run_source(source, keywords, language):
    output = StringIO()
    try:
        with redirect_stdout(output):
            result = interpret(source, keywords=keywords)
    except Exception as exc:
        print(localize_error(exc, language), file=sys.stderr)
        return 1

    emitted = output.getvalue()
    if emitted:
        print(emitted, end="")
    elif result is not None:
        print(result)
    return 0


def _command_parser():
    parser = argparse.ArgumentParser(
        prog="netra",
        description="NetraLang programming language and tools",
    )
    commands = parser.add_subparsers(dest="command")

    run_parser = commands.add_parser("run", help="Run a NetraLang source file or start the REPL")
    run_parser.add_argument("source", nargs="?", help="NetraLang source file")
    run_parser.add_argument("--keywords", help="JSON file mapping keywords")
    run_parser.add_argument("--language", choices=SUPPORTED_LANGUAGE_CODES, help="Language: en, rw, fr")
    run_parser.add_argument("--save-language", action="store_true")

    install_parser = commands.add_parser(
        "install",
        help="Install a Python package from PyPI and record it in package.json",
    )
    install_parser.add_argument("package", help="PyPI package name")
    commands.add_parser("studio", help="Launch the NetraForge desktop studio")
    commands.add_parser("pay", help="Unavailable until a payment provider is configured")
    return parser


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in {"run", "install", "studio", "pay"}:
        args = _command_parser().parse_args(argv)
        if args.command == "install":
            try:
                return install_package(args.package)
            except (OSError, RuntimeError, ValueError) as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
        if args.command == "pay":
            print(
                "Payment is not configured. Provide the payment provider and region "
                "before using this command.",
                file=sys.stderr,
            )
            return 2
        if args.command == "studio":
            from src.gui import main as launch_studio

            launch_studio()
            return 0
    elif argv in (["--help"], ["-h"]):
        _command_parser().parse_args(argv)
    else:
        parser = argparse.ArgumentParser(description="Run NetraLang")
        parser.add_argument("source", nargs="?", help="NetraLang source file")
        parser.add_argument("--keywords", help="JSON file mapping keywords")
        parser.add_argument("--language", choices=SUPPORTED_LANGUAGE_CODES, help="Language: en, rw, fr")
        parser.add_argument("--save-language", action="store_true")
        args = parser.parse_args(argv)

    if args.save_language and not args.language:
        parser.error("--save-language requires --language")

    try:
        language = args.language or get_preferred_language()
        keywords = (
            load_keywords(args.keywords)
            if args.keywords
            else get_keyword_profile(language)
        )
        if args.save_language:
            save_preferred_language(language)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(localize_error(exc, args.language or "en"), file=sys.stderr)
        return 1

    if args.source:
        try:
            with open(args.source, encoding="utf-8") as source_file:
                code = source_file.read()
        except OSError as exc:
            print(localize_error(exc, language), file=sys.stderr)
            return 1
        return _run_source(code, keywords, language)

    print(f"NetraLang v0.1.0 [{language}] - Andika code, 'sohoka' to exit")
    while True:
        try:
            source = input("netralang> ")
        except EOFError:
            print()
            break
        if source.strip() in ("", "sohoka", "exit"):
            if source.strip() == "sohoka":
                break
            continue
        _run_source(source, keywords, language)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())