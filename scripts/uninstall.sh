#!/usr/bin/env bash
# Remove only resources recorded in the manifest and still owned by agent-config.
set -euo pipefail
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"

for arg in "$@"; do
  case "$arg" in
    --dry-run|-n) DRY_RUN=1 ;;
    -h|--help) echo "Usage: $(basename "$0") [--dry-run]  (keeps the repo, skill sources, index cache, backups and foreign files)"; exit 0 ;;
    *) die "unknown argument: $arg" ;;
  esac
done

[ "$DRY_RUN" = "1" ] && printf '%sDRY RUN: no changes will be made%s\n' "$C_Y" "$C_0"
if [ ! -f "$MANIFEST" ]; then info "nothing to uninstall (no manifest at $MANIFEST)"; exit 0; fi

section "Uninstall"
entries="$(mktemp "${TMPDIR:-/tmp}/agent-config.XXXXXX")"
trap 'rm -f "$entries"' EXIT
cp "$MANIFEST" "$entries"

while IFS="$(printf '\t')" read -r kind path extra; do
  [ -n "$kind" ] || continue
  case "$kind" in
    link)
      if [ -L "$path" ] && [ "$(readlink "$path")" = "$extra" ]; then
        case "$extra" in
          "$REPO_DIR"/*) run rm "$path"; ok "removed link $path"; manifest_del "$path" ;;
          *) warn "skip $path: target outside repo ($extra)" ;;
        esac
      elif [ -L "$path" ] || [ -e "$path" ]; then
        warn "skip $path: changed since install (not owned anymore)"; manifest_del "$path"
      else
        info "already gone: $path"; manifest_del "$path"
      fi ;;
    block)
      if [ -L "$path" ]; then warn "skip $path: became a symlink"
      elif [ -f "$path" ]; then remove_block "$path" "$extra"; manifest_del "$path"
      else info "already gone: $path"; manifest_del "$path"; fi ;;
    *) warn "unknown manifest entry: $kind $path" ;;
  esac
done < "$entries"

if [ "$DRY_RUN" != "1" ] && [ -f "$MANIFEST" ] && [ ! -s "$MANIFEST" ]; then
  rm -f "$MANIFEST"
  info "manifest removed; backups kept in $BACKUP_ROOT"
fi
summary
[ "$N_FAIL" = 0 ]
