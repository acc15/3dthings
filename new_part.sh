#!/usr/bin/env bash
# new_part.sh - create a build123d model directory inside the 3dthings project.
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

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd "$root"

mkdir -p "$name"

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
