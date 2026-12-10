import json

import pytest

from src import package_manager


def test_install_records_pypi_dependency_after_success(tmp_path, monkeypatch, capsys):
    calls = []

    def fake_run(command, check):
        calls.append((command, check))
        return type("Result", (), {"returncode": 0})()

    monkeypatch.setattr(package_manager.subprocess, "run", fake_run)
    monkeypatch.setattr(package_manager, "version", lambda _name: "1.2.3")

    assert package_manager.install_package("some_pkg", tmp_path) == 0

    manifest = json.loads((tmp_path / "package.json").read_text(encoding="utf-8"))
    assert manifest["dependencies"] == {"some-pkg": "1.2.3"}
    assert calls == [
        ([package_manager.sys.executable, "-m", "pip", "install", "some_pkg"], False)
    ]
    assert "recorded it in" in capsys.readouterr().out


def test_failed_pip_install_does_not_change_manifest(tmp_path, monkeypatch):
    manifest_path = tmp_path / "package.json"
    original = '{"name": "sample", "dependencies": {}}\n'
    manifest_path.write_text(original, encoding="utf-8")
    monkeypatch.setattr(
        package_manager.subprocess,
        "run",
        lambda *_args, **_kwargs: type("Result", (), {"returncode": 1})(),
    )

    assert package_manager.install_package("missing-package", tmp_path) == 1
    assert manifest_path.read_text(encoding="utf-8") == original


def test_install_preserves_existing_manifest_fields_and_dependencies(
    tmp_path, monkeypatch
):
    manifest_path = tmp_path / "package.json"
    manifest_path.write_text(
        json.dumps(
            {
                "name": "sample",
                "version": "2.0.0",
                "description": "Keep this metadata",
                "dependencies": {"existing": "3.4.5"},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        package_manager.subprocess,
        "run",
        lambda *_args, **_kwargs: type("Result", (), {"returncode": 0})(),
    )
    monkeypatch.setattr(package_manager, "version", lambda _name: "1.2.3")

    assert package_manager.install_package("some_pkg", tmp_path) == 0

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["description"] == "Keep this metadata"
    assert manifest["dependencies"] == {
        "existing": "3.4.5",
        "some-pkg": "1.2.3",
    }


@pytest.mark.parametrize("name", ["-option", "two words", "pkg;command", ""])
def test_rejects_invalid_package_names_before_running_pip(name, tmp_path, monkeypatch):
    def unexpected_run(*_args, **_kwargs):
        pytest.fail("pip must not run for invalid package names")

    monkeypatch.setattr(package_manager.subprocess, "run", unexpected_run)

    with pytest.raises(ValueError, match="Package name"):
        package_manager.install_package(name, tmp_path)
