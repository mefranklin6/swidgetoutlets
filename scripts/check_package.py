"""Validate the custom-repository package locally without a published remote."""

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """Check install layout, metadata, version consistency, and shipped English text."""
    package = ROOT / "custom_components" / "swidgetoutlets"
    integrations = [
        path.name
        for path in package.parent.iterdir()
        if path.is_dir() and not path.name.startswith((".", "__"))
    ]
    assert integrations == ["swidgetoutlets"], "Exactly one integration may be shipped"
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert manifest["domain"] == package.name
    assert project["project"]["license"] == "MIT"
    assert (ROOT / "LICENSE").is_file()
    assert (ROOT / "PROVENANCE.md").is_file()
    assert manifest["version"] == project["project"]["version"]
    assert manifest["iot_class"] == "local_push"
    assert hacs["homeassistant"] == "2026.11.3"
    assert manifest["documentation"] == "https://github.com/mefranklin6/swidgetoutlets"
    assert manifest["issue_tracker"] == manifest["documentation"] + "/issues"
    strings = json.loads((package / "strings.json").read_text(encoding="utf-8"))
    english = json.loads(
        (package / "translations" / "en.json").read_text(encoding="utf-8")
    )
    assert strings == english, "English translations must match source strings"
    assert (ROOT / "README.md").is_file()
    assert not (package / "services.yaml").exists(), (
        "Removed services must not be advertised"
    )
    print(f"Package valid: {manifest['domain']} {manifest['version']}")


if __name__ == "__main__":
    main()
