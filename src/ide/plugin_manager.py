import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExtensionManifest:
    name: str
    version: str
    description: str
    directory: Path


class PluginManager:
    """Discover extension metadata without importing or executing extension code."""

    def __init__(self, extensions_dir=None):
        if extensions_dir is None:
            extensions_dir = Path(__file__).resolve().parents[2] / "extensions"
        self.extensions_dir = Path(extensions_dir)

    def discover(self):
        if not self.extensions_dir.exists():
            return ()
        if not self.extensions_dir.is_dir():
            raise NotADirectoryError(str(self.extensions_dir))

        extensions = []
        seen_names = set()
        for manifest_path in sorted(self.extensions_dir.glob("*/manifest.json")):
            try:
                with manifest_path.open(encoding="utf-8") as manifest_file:
                    data = json.load(manifest_file)
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError(f"Invalid extension manifest {manifest_path}: {exc}") from exc

            if not isinstance(data, dict):
                raise ValueError(f"Extension manifest must be a JSON object: {manifest_path}")
            name = data.get("name")
            version = data.get("version")
            description = data.get("description")
            if not all(isinstance(value, str) and value.strip() for value in (name, version, description)):
                raise ValueError(
                    f"Extension manifest requires non-empty name, version, and description: "
                    f"{manifest_path}"
                )
            if name in seen_names:
                raise ValueError(f"Duplicate extension name {name!r}: {manifest_path}")
            seen_names.add(name)
            extensions.append(
                ExtensionManifest(
                    name=name,
                    version=version,
                    description=description,
                    directory=manifest_path.parent,
                )
            )
        return tuple(extensions)
