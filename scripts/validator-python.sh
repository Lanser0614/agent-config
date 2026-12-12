#!/usr/bin/env bash
# Resolve once per invocation, before the per-skill validation loop.
set -eu
version=6.0.3
env_dir="${XDG_CACHE_HOME:-$HOME/.cache}/agent-config/validator-$version"
ready() {
  "$1" -I -c 'import sys, yaml; sys.exit(sys.version_info < (3, 9) or yaml.__version__ != sys.argv[1])' "$version" 2>/dev/null
}

if ready "$env_dir/bin/python"; then
  echo "$env_dir/bin/python"
elif ready python3; then
  echo python3
elif [ "${DRY_RUN:-0}" = 1 ]; then
  echo "PyYAML $version missing. Run make validate first to prepare the validator." >&2
  exit 1
else
  python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 9))' || {
    echo "Python 3.9+ required" >&2
    exit 1
  }
  # The indexer requires a private agent-config cache even when venv creates it first.
  umask 077
  python3 -I -m venv "$env_dir" >&2 || {
    echo "Python venv required (python3-venv on Ubuntu/Debian)" >&2
    exit 1
  }
  "$env_dir/bin/python" -I -m pip install --disable-pip-version-check "PyYAML==$version" >&2
  ready "$env_dir/bin/python"
  echo "$env_dir/bin/python"
fi
