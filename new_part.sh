#!/usr/bin/env bash
# new_part.sh - create a build123d project inside the 3dthings uv workspace.
#
# Usage:
#   ./new_part.sh <project-name>
#   bash new_part.sh <project-name>      # Windows / Git Bash
set -euo pipefail

usage() {
  echo "usage: ${0##*/} <project-name>" >&2
  exit 2
}

[[ $# -eq 1 ]] || usage
name=$1

if [[ ! $name =~ ^[A-Za-z0-9][A-Za-z0-9_-]*$ ]]; then
  echo "error: invalid project name '$name' (letters, digits, '_' and '-' only)" >&2
  exit 2
fi

command -v uv >/dev/null 2>&1 || {
  echo "error: uv not found in PATH" >&2
  exit 1
}

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd "$root"

if [[ -e $name/pyproject.toml ]]; then
  echo "error: '$name' is already initialized (pyproject.toml exists)" >&2
  exit 1
fi

# --bare: only pyproject.toml. uv itself registers the directory as a
# workspace member and inherits requires-python from the workspace root.
uv init --bare "$name"

(
  cd "$name"
  uv add build123d
)

script="$name/${name//-/_}.py"
if [[ -e $script ]]; then
  echo "kept existing $script"
else
  cat > "$script" <<'PY'
from build123d import *
from ocp_vscode import show

show(Circle(10))
PY
fi

echo
echo "created $name"
echo "run: uv run $script"
