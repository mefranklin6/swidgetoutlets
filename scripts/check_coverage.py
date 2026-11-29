"""Enforce separate branch and config-flow coverage gates from coverage.xml."""

import xml.etree.ElementTree as ET
from pathlib import Path


def main() -> None:
    """Fail CI when line, branch, or configuration-flow coverage misses its target."""
    root = ET.fromstring(Path("coverage.xml").read_text(encoding="utf-8"))
    for metric in ("line-rate", "branch-rate"):
        if float(root.attrib[metric]) < 0.95:
            raise SystemExit(f"Overall {metric} must be at least 95%")
    flows = [
        item
        for item in root.iter("class")
        if item.attrib["filename"].endswith("config_flow.py")
    ]
    if len(flows) != 1 or any(
        float(flows[0].attrib[metric]) != 1 for metric in ("line-rate", "branch-rate")
    ):
        raise SystemExit("Configuration flow must have 100% line and branch coverage")


if __name__ == "__main__":
    main()
