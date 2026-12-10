import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
GCC = shutil.which("gcc")


@pytest.fixture(scope="module")
def native_compiler(tmp_path_factory):
    if GCC is None:
        pytest.skip("GCC is required for native compiler tests")
    output = tmp_path_factory.mktemp("native compiler") / "netra.exe"
    sources = [
        ROOT / "netra_c" / "main.c",
        ROOT / "netra_c" / "compiler.c",
        ROOT / "netra_c" / "lexer.c",
    ]
    result = subprocess.run(
        [
            GCC,
            "-std=c99",
            "-Wall",
            "-Wextra",
            "-Werror",
            *(str(source) for source in sources),
            "-o",
            str(output),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return output


def test_native_compiler_builds_and_runs_supported_language_subset(
    native_compiler, tmp_path
):
    source = tmp_path / "program.nt"
    source.write_text(
        """
        let text = "Netra" + "Lang";
        let answer = 20 + 22;
        if answer >= 42 {
          print(text);
          print(answer);
        } else {
          print(false);
        }
        print(!false);
        """,
        encoding="utf-8",
    )

    build = subprocess.run(
        [str(native_compiler), str(source)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert build.returncode == 0, build.stderr

    executable = tmp_path / "program.exe"
    result = subprocess.run(
        [str(executable)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "NetraLang\n42\ntrue\n"


def test_native_compiler_reports_unsupported_functions(native_compiler, tmp_path):
    source = tmp_path / "function.nt"
    source.write_text("fn add(a, b) { return a + b; }", encoding="utf-8")

    result = subprocess.run(
        [str(native_compiler), str(source)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "not supported" in result.stderr
