import json
import re
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

_PACKAGE_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?\Z")


def install_package(package_name, project_dir=None):
    if not isinstance(package_name, str) or not _PACKAGE_NAME.fullmatch(package_name):
        raise ValueError("Package name must contain only letters, numbers, '.', '_' or '-'.")

    project_dir = Path.cwd() if project_dir is None else Path(project_dir)
    manifest_path = project_dir / "package.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Cannot read package manifest {manifest_path}: {exc}") from exc
        if not isinstance(manifest, dict):
            raise ValueError(f"Package manifest must be a JSON object: {manifest_path}")
    else:
        manifest = {
            "name": project_dir.name,
            "version": "0.1.0",
        }

    dependencies = manifest.get("dependencies", {})
    if not isinstance(dependencies, dict) or any(
        not isinstance(name, str) or not isinstance(version, str)
        for name, version in dependencies.items()
    ):
        raise ValueError(f"'dependencies' must be an object of package names and versions: {manifest_path}")

    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", package_name],
        check=False,
    )
    if result.returncode:
        return result.returncode

    normalized_name = re.sub(r"[-_.]+", "-", package_name).lower()
    try:
        installed_version = version(package_name)
    except PackageNotFoundError as exc:
        raise RuntimeError(
            f"Package {package_name!r} was installed, but its installed version could not be read."
        ) from exc
    dependencies[normalized_name] = installed_version
    manifest["dependencies"] = dependencies
    try:
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise OSError(
            f"Package {package_name!r} was installed, but {manifest_path} could not be updated: {exc}"
        ) from exc

    print(f"Installed {package_name} and recorded it in {manifest_path}.")
    return 0
