#!/usr/bin/env bash
# Reconcile managed skill and CLI links, refresh copies, then run doctor. Never pulls from git.
set -euo pipefail
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"

ARGS=()
for arg in "$@"; do
  case "$arg" in
    --dry-run|-n) DRY_RUN=1; ARGS+=(--dry-run) ;;
    -h|--help) echo "Usage: $(basename "$0") [--dry-run]"; exit 0 ;;
    *) die "unknown argument: $arg" ;;
  esac
done
export DRY_RUN

if git -C "$REPO_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if [ -n "$(git -C "$REPO_DIR" status --porcelain)" ]; then
    info "note: agent-config has uncommitted changes (not touched by update)"
  fi
fi

section "Reconcile stale managed links"
stale=0
if [ -f "$MANIFEST" ]; then
  while IFS="$(printf '\t')" read -r kind path extra; do
    [ "$kind" = "link" ] || continue
    case "$extra" in "$REPO_DIR"/*) ;; *) continue ;; esac
    if [ ! -e "$extra" ] && [ -L "$path" ] && [ "$(readlink "$path")" = "$extra" ]; then
      run rm "$path"; manifest_del "$path"; ok "removed stale link $path (source $extra is gone)"; stale=$((stale + 1))
    fi
  done < "$MANIFEST"
fi
if [ "$stale" = 0 ]; then ok "no stale links"; fi

"$REPO_DIR/scripts/install.sh" ${ARGS[@]+"${ARGS[@]}"}
if [ "$DRY_RUN" = "1" ]; then exit 0; fi
"$REPO_DIR/scripts/doctor.sh"
