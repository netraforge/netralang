from src.interpreter import interpret
from src.errors import format_diagnostic


def run_code(source: str, keywords=None):
    return interpret(source, keywords=keywords)


def repl(keywords=None):
    print("NetraLang v0.1.0")
    while True:
        try:
            source = input("netralang> ")
        except EOFError:
            print()
            break
        if not source.strip():
            continue
        try:
            result = run_code(source, keywords=keywords)
            if result is not None:
                print(result)
        except Exception as exc:
            print(f"Error: {format_diagnostic(exc)}")


if __name__ == "__main__":
    repl()
