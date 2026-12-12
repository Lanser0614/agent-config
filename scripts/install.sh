#!/usr/bin/env bash
# Connect agent-config (global AGENTS.md + skills) to installed agents. Idempotent.
set -euo pipefail
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"

usage() {
  cat <<EOF
Usage: $(basename "$0") [--dry-run] [-h]

Links skills and global instructions for installed agents:
  Claude Code  ~/.claude/skills/<skill> (symlink), ~/.claude/CLAUDE.md (managed @import block)
  Codex        ~/.agents/skills/<skill> (symlink), ~/.codex/AGENTS.md (managed copy block)
  OpenCode     skills via ~/.agents/skills + ~/.claude/skills, ~/.config/opencode/AGENTS.md
Existing files are never replaced; modified files are backed up to $BACKUP_ROOT.
EOF
}

for arg in "$@"; do
  case "$arg" in
    --dry-run|-n) DRY_RUN=1 ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $arg" ;;
  esac
done

[ "$DRY_RUN" = "1" ] && printf '%sDRY RUN: no changes will be made%s\n' "$C_Y" "$C_0"
info "repo:  $REPO_DIR"
info "home:  $AGENT_HOME"
info "state: $STATE_DIR"

section "Validate source"
[ -f "$GLOBAL_AGENTS" ] || die "missing $GLOBAL_AGENTS"
VALIDATOR_PYTHON="$(DRY_RUN="$DRY_RUN" bash "$REPO_DIR/scripts/validator-python.sh")" || exit 1
bad=0
while IFS= read -r s; do
  if msg="$(validate_skill "$SKILLS_SRC/$s")"; then ok "skill $s"; else fail "$msg"; bad=1; fi
done < <(skill_names)
[ "$bad" = 0 ] || die "fix invalid skills before installing"

section "Detect agents"
has_claude=0; has_codex=0; has_opencode=0
agent_installed claude   && has_claude=1
agent_installed codex    && has_codex=1
agent_installed opencode && has_opencode=1
for a in claude codex opencode; do
  if agent_installed "$a"; then ok "$a: $(agent_version "$a")"; else info "$a: not installed (skipped)"; fi
done

if [ "$DRY_RUN" != 1 ] && { [ "$has_codex" = 1 ] || [ "$has_claude" = 1 ] || [ "$has_opencode" = 1 ]; }; then
  section "Tree-sitter parsers"
  AGENT_HOME="$AGENT_HOME" "$REPO_DIR/scripts/indexer-python.sh" >/dev/null || die "indexer setup failed"
fi

if [ "$DRY_RUN" != "1" ]; then
  mkdir -p "$STATE_DIR"
  [ -w "$STATE_DIR" ] || die "managed state directory is not writable: $STATE_DIR"
fi

section "Skills"
while IFS= read -r s; do
  if [ "$has_codex" = 1 ] || [ "$has_opencode" = 1 ]; then
    ensure_link "$SKILLS_SRC/$s" "$SHARED_SKILLS/$s" "skill $s (codex/opencode)" || true
  fi
  if [ "$has_claude" = 1 ]; then
    ensure_link "$SKILLS_SRC/$s" "$CLAUDE_SKILLS/$s" "skill $s (claude)" || true
  fi
  for other in "$CODEX_DIR/skills/$s" "$OPENCODE_DIR/skills/$s"; do
    if [ -e "$other" ] || [ -L "$other" ]; then
      warn "duplicate skill name '$s' also present at $other"
    fi
  done
done < <(skill_names)

section "Indexer CLI"
if [ "$has_codex" = 1 ] || [ "$has_claude" = 1 ] || [ "$has_opencode" = 1 ]; then
  [ -x "$INDEX_SRC" ] || die "indexer CLI is missing or not executable"
  ensure_link "$INDEX_SRC" "$INDEX_BIN" "indexer CLI" || true
fi

section "Global instructions"
tmpdir="$(mktemp -d "${TMPDIR:-/tmp}/agent-config.XXXXXX")"
trap 'rm -rf "$tmpdir"' EXIT

if [ "$has_claude" = 1 ]; then
  claude_import_line > "$tmpdir/claude"
  ensure_block "$CLAUDE_DIR/CLAUDE.md" "$tmpdir/claude" "claude" || true
fi

if [ "$has_codex" = 1 ]; then
  if [ -s "$CODEX_DIR/AGENTS.override.md" ]; then
    warn "codex: $CODEX_DIR/AGENTS.override.md exists and shadows AGENTS.md; global rules will not load until it is removed or merged"
  fi
  # Codex does not resolve @imports: embed RTK.md, listed includes and global rules in one managed block.
  while IFS= read -r inc; do
    case "$inc" in /*) ;; *) continue ;; esac
    if [ -s "$inc" ]; then info "codex: embedding $inc"; else info "codex: no file at $inc (skipped)"; fi
  done < <(codex_includes)
  while IFS= read -r problem; do warn "codex include: $problem"; done < <(codex_include_problems)
  codex_block_content > "$tmpdir/codex"
  ensure_block "$CODEX_DIR/AGENTS.md" "$tmpdir/codex" "codex" || true
fi

if [ "$has_opencode" = 1 ]; then
  oc="$OPENCODE_DIR/AGENTS.md"
  if [ -e "$oc" ] && [ ! -L "$oc" ]; then
    { printf '<!-- Copy of %s; refreshed by make update. -->\n' "$GLOBAL_AGENTS"; cat "$GLOBAL_AGENTS"; } > "$tmpdir/opencode"
    ensure_block "$oc" "$tmpdir/opencode" "opencode" || true
  else
    ensure_link "$GLOBAL_AGENTS" "$oc" "opencode" || true
  fi
fi

summary
[ "$DRY_RUN" = "1" ] || info "manifest: $MANIFEST"
[ "$N_FAIL" = 0 ]
