import json

import pytest

from src.ide.plugin_manager import PluginManager


def test_discovers_hello_extension_manifest():
    extensions = PluginManager().discover()

    assert len(extensions) == 1
    assert extensions[0].name == "hello_ext"
    assert extensions[0].version == "0.1.0"


def test_rejects_malformed_extension_manifest(tmp_path):
    extension = tmp_path / "broken"
    extension.mkdir()
    (extension / "manifest.json").write_text(json.dumps({"name": "broken"}))

    with pytest.raises(ValueError, match="requires non-empty"):
        PluginManager(tmp_path).discover()
