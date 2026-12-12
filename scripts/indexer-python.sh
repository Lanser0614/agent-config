#!/usr/bin/env bash
# Print only the interpreter path on stdout so tests can use it with temporary caches.
set -euo pipefail
index="$(cd "$(dirname "$0")/../skills/codebase-indexer" && pwd -P)"
cache="${AGENT_INDEX_CACHE_ROOT:-${AGENT_HOME:-$HOME}/.cache/agent-config}"
env_dir="$cache/venv"
python="${AGENT_INDEX_PYTHON:-$env_dir/bin/python}"

check() {
  AGENT_INDEX_CACHE_ROOT="$cache" AGENT_INDEX_PYTHON="$python" \
    "$index/scripts/agent-index" doctor --require-parsers >/dev/null
}

if [ -n "${AGENT_INDEX_PYTHON:-}" ]; then
  check
elif [ "${DRY_RUN:-0}" != 1 ]; then
  umask 077
  # Apply the indexer's ownership and symlink checks before using a cached interpreter.
  python3 -B - "$index/scripts" "$cache" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from agent_index import private_directory, existing_private

root = Path(sys.argv[2])
try:
    private_directory(root)
    existing_private(root / "projects")
    existing_private(root / "venv")
except (OSError, ValueError) as exc:
    sys.exit(str(exc))
PY
  if [ ! -x "$python" ] || ! check 2>/dev/null; then
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || {
      echo "Tree-sitter requires Python 3.10+ with venv" >&2
      exit 1
    }
    python3 -I -m venv "$env_dir" >&2
    "$python" -I -m pip install --disable-pip-version-check -r "$index/requirements.txt" >&2
    check
  fi
else
  echo "Dry run: skipping Tree-sitter setup" >&2
  exit 0
fi
printf '%s\n' "$python"
