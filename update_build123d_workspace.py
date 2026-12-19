#!/usr/bin/env python3
"""Regenerate build123d.code-workspace.

Hides top-level folders that contain no Python files, while keeping the
project root (and its config files) visible. Run after adding SCAD-only
folders.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKSPACE_FILE = ROOT / "build123d.code-workspace"

# Third-party SCAD libraries under lib/; lib itself stays visible for blib.
LIB_EXCLUDES = [
    "lib/BOSL2",
    "lib/NopSCADlib",
    "lib/bendlib",
    "lib/threads-scad",
]


def has_python(directory: Path) -> bool:
    return any(directory.rglob("*.py"))


def main() -> None:
    excludes = {
        path.name: True
        for path in ROOT.iterdir()
        if path.is_dir() and not path.name.startswith(".") and not has_python(path)
    }
    excludes.update({path: True for path in LIB_EXCLUDES if (ROOT / path).exists()})
    excludes = dict(sorted(excludes.items()))

    workspace = {
        "folders": [{"path": "."}],
        "settings": {
            "explorer.excludeGitIgnore": True,
            "python.defaultInterpreterPath": "${workspaceFolder}/.venv/bin/python",
            "files.exclude": excludes,
        },
    }
    WORKSPACE_FILE.write_text(
        json.dumps(workspace, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"updated {WORKSPACE_FILE.name} ({len(excludes)} excluded folders)")


if __name__ == "__main__":
    main()
