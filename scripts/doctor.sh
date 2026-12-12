#!/usr/bin/env bash
# Diagnose agent-config. Exit 1 on failures, 0 otherwise (warnings allowed).
set -euo pipefail
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"

REPO_ONLY=0; RUNTIME=0
usage() {
  cat <<EOF
Usage: $(basename "$0") [--repo-only] [--runtime] [-h]
  --repo-only  validate only the repository (files, script syntax, skills, Makefile)
  --runtime    also ask installed agents to render their context locally (Codex: 'codex debug prompt-input',
               no model call) to confirm global rules and skills are really discovered
Labels: [static] = file/link inspection only, [runtime] = confirmed by the agent itself.
EOF
}
for arg in "$@"; do
  case "$arg" in
    --repo-only) REPO_ONLY=1 ;;
    --runtime) RUNTIME=1 ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $arg" ;;
  esac
done

section "Repository"
for f in AGENTS.md README.md CHANGELOG.md .gitignore Makefile \
         scripts/lib.sh scripts/install.sh scripts/uninstall.sh scripts/doctor.sh scripts/update.sh \
         scripts/init-project.sh scripts/smoke-test.sh \
         templates/AGENTS.md templates/CLAUDE.md templates/SKILL.md \
         docs/architecture.md docs/configuration.md docs/skills.md docs/migration.md docs/troubleshooting.md \
         docs/upstream-sources.md docs/licenses/larchanka-skills-MIT.txt scripts/validate-skill.py scripts/validator-python.sh scripts/indexer-python.sh codex-includes.txt; do
  if [ -f "$REPO_DIR/$f" ]; then :; else fail "missing $f"; fi
done
if [ "$N_FAIL" = 0 ]; then ok "required files present"; fi

for f in "$REPO_DIR"/scripts/*.sh; do
  if bash -n "$f" 2>/dev/null; then :; else fail "syntax error: scripts/$(basename "$f")"; fi
  case "$(basename "$f")" in
    lib.sh) ;;
    *) if [ ! -x "$f" ]; then fail "not executable: scripts/$(basename "$f")"; fi ;;
  esac
done
ok "script syntax checked (bash -n)"
if command -v shellcheck >/dev/null 2>&1; then
  if shellcheck -x "$REPO_DIR"/scripts/*.sh >/dev/null 2>&1; then ok "shellcheck clean"; else warn "shellcheck reported issues (run: shellcheck -x scripts/*.sh)"; fi
fi

for t in help install doctor update uninstall validate init-project test test-full; do
  if ! grep -Eq "^$t:" "$REPO_DIR/Makefile"; then fail "Makefile target missing: $t"; fi
done
ok "Makefile targets present"

VALIDATOR_PYTHON="$(bash "$REPO_DIR/scripts/validator-python.sh")" || exit 1
count=0
while IFS= read -r s; do
  count=$((count + 1))
  if msg="$(validate_skill "$SKILLS_SRC/$s")"; then ok "skill $s: frontmatter and local links valid"; else fail "$msg"; fi
done < <(skill_names)
info "$count skills in $SKILLS_SRC"

if msg="$("$VALIDATOR_PYTHON" -I "$REPO_DIR/scripts/validate-skill.py" --sources "$REPO_DIR/docs/upstream-sources.md" 2>&1)"; then
  ok "upstream revisions and license links valid"
else
  fail "$msg"
fi
if msg="$("$VALIDATOR_PYTHON" -I "$REPO_DIR/scripts/validate-skill.py" --links "$REPO_DIR/README.md" "$REPO_DIR"/docs/*.md "$REPO_DIR"/evals/*.md 2>&1)"; then
  ok "documentation links valid"
else
  fail "$msg"
fi

if grep -rIlE '(api[_-]?key|secret|token|password)[[:space:]]*[:=][[:space:]]*[A-Za-z0-9/+_-]{16,}' \
     --exclude-dir=.git "$REPO_DIR" >/dev/null 2>&1; then
  warn "possible secret-like assignment found in repo (grep -rIE 'api_key|secret|token|password' to inspect)"
fi

section "Indexer"
if [ "$REPO_ONLY" != 1 ] && ! indexer_enabled; then
  info "optional indexer disabled (make update INDEXER=1)"
elif [ ! -x "$INDEX_SRC" ]; then
  fail "indexer CLI is missing or not executable"
elif command -v python3 >/dev/null 2>&1; then
  strict=()
  if [ "$REPO_ONLY" != 1 ]; then strict+=(--require-parsers); fi
  if status="$(AGENT_INDEX_CACHE_ROOT="${AGENT_INDEX_CACHE_ROOT:-$AGENT_HOME/.cache/agent-config}" "$INDEX_SRC" doctor ${strict[@]+"${strict[@]}"})"; then
    ok "indexer cache permissions and parsers: $status"
  else
    fail "indexer diagnostics failed; run make update to install missing parsers"
  fi
else
  warn "indexer requires Python 3.9+; skill installation remains available"
fi

if [ "$REPO_ONLY" = 1 ]; then summary; [ "$N_FAIL" = 0 ]; exit; fi

section "Agents"
for a in claude codex opencode; do
  if agent_installed "$a"; then ok "$a: $(agent_version "$a")"; else info "$a: not installed"; fi
done

section "Skill links [static]"
check_link() {  # dst src label
  local dst="$1" src="$2" label="$3"
  if [ -L "$dst" ]; then
    if [ ! -e "$dst" ]; then fail "$label: broken link $dst"
    elif [ "$(readlink "$dst")" = "$src" ]; then ok "$label: $dst"
    else warn "$label: $dst points to $(readlink "$dst"), not $src"; fi
  elif [ -e "$dst" ]; then warn "$label: $dst exists but is not a managed link"
  else fail "$label: $dst missing (run make install)"; fi
}
while IFS= read -r s; do
  if agent_installed codex || agent_installed opencode; then check_link "$SHARED_SKILLS/$s" "$SKILLS_SRC/$s" "codex/opencode $s"; fi
  if agent_installed claude; then check_link "$CLAUDE_SKILLS/$s" "$SKILLS_SRC/$s" "claude $s"; fi
done < <(skill_names)

for dir in "$SHARED_SKILLS" "$CLAUDE_SKILLS" "$OPENCODE_DIR/skills"; do
  [ -d "$dir" ] || continue
  for l in "$dir"/*; do
    if [ -L "$l" ] && [ ! -e "$l" ]; then fail "broken symlink: $l"; fi
  done
done

# Duplicate names: same skill name in a discovery dir, resolving to a different source.
while IFS= read -r s; do
  for other in "$CODEX_DIR/skills/$s" "$OPENCODE_DIR/skills/$s"; do
    if [ -e "$other" ]; then warn "duplicate skill '$s' at $other"; fi
  done
done < <(skill_names)
ok "duplicate scan done"

# Skill-name conflicts with agent built-ins (Claude Code bundled skills/commands, Codex system skills).
# Source: code.claude.com/docs/en/commands (2026-12). A personal skill silently replaces a bundled one.
CLAUDE_RESERVED=" artifact-capabilities artifact-diagramming batch claude-api claude-approvals claude-in-chrome code-review review dataviz debug design design-sync doctor checkup fewer-permission-prompts loop proactive motion plugin-authoring run run-skill-generator ship ship-local steward simplify slides update-config verify whiteboard workflow-authoring init security-review memory skill-doctor help config clear compact model "
while IFS= read -r s; do
  case "$CLAUDE_RESERVED" in
    *" $s "*) fail "name conflict: skill '$s' collides with a Claude Code built-in /$s" ;;
  esac
  for sys in "$CODEX_DIR"/skills/.system/*/; do
    [ -d "$sys" ] || continue
    if [ "$(basename "$sys")" = "$s" ]; then fail "name conflict: skill '$s' collides with Codex system skill $sys"; fi
  done
done < <(skill_names)
ok "built-in name conflict scan done"

if indexer_enabled && { agent_installed codex || agent_installed claude || agent_installed opencode; }; then
  check_link "$INDEX_BIN" "$INDEX_SRC" "indexer CLI"
  if [ "$(manifest_get "$INDEX_BIN")" != "$(printf 'link\t%s' "$INDEX_SRC")" ]; then
    warn "indexer CLI not tracked by manifest; run make update"
  fi
fi

section "Browser tooling [static]"
for browser_tool in playwright chrome-devtools-mcp chromium google-chrome; do
  if command -v "$browser_tool" >/dev/null 2>&1; then
    ok "browser tool on PATH: $browser_tool"
  fi
done
if [ -d "/Applications/Google Chrome.app" ]; then ok "Google Chrome installed"; fi
info "Browser tools exposed by an agent session are checked inside that session"

section "Global instructions [static]"
if agent_installed claude; then
  f="$CLAUDE_DIR/CLAUDE.md"
  if has_block "$f" && grep -qF "$(claude_import_line)" "$f"; then ok "claude: $f imports $(claude_import_line)"
  else fail "claude: managed @import missing in $f"; fi
fi
if agent_installed codex; then
  f="$CODEX_DIR/AGENTS.md"
  if [ -s "$CODEX_DIR/AGENTS.override.md" ]; then fail "codex: AGENTS.override.md shadows AGENTS.md"; fi
  if has_block "$f"; then
    exp="$(mktemp "${TMPDIR:-/tmp}/agent-config.XXXXXX")"
    act="$(mktemp "${TMPDIR:-/tmp}/agent-config.XXXXXX")"
    codex_block_content > "$exp"
    block_body "$f" > "$act"
    if cmp -s "$exp" "$act"; then ok "codex: managed block in $f is in sync with AGENTS.md and includes"
    else fail "codex: managed block in $f is stale (AGENTS.md or an include changed; run make update)"; fi
    rm -f "$exp" "$act"
    if [ "$(grep -c "^$MARK_BEGIN_PREFIX" "$f")" != 1 ]; then fail "codex: more than one managed block in $f"; fi
  else
    fail "codex: managed block missing in $f"
  fi
  while IFS= read -r inc; do
    case "$inc" in /*) ;; *) continue ;; esac
    if [ -s "$inc" ]; then
      if block_body "$f" 2>/dev/null | grep -F "source: $inc" >/dev/null; then ok "codex: include embedded ($inc)"
      else fail "codex: $inc exists but is not embedded (run make update)"; fi
    else
      info "codex: no file at $inc (include skipped)"
    fi
  done < <(codex_includes)
  while IFS= read -r problem; do fail "codex include: $problem"; done < <(codex_include_problems)
  # '@path' lines outside the block are user content; Codex passes them as plain text.
  while IFS= read -r line; do
    p="${line#@}"
    case "$p" in "~/"*) p="$AGENT_HOME/${p#"~/"}" ;; esac
    if [ -s "$p" ] && codex_includes | grep -qxF "$p"; then info "codex: '$line' is literal text for Codex; its content is embedded by the managed block"
    else warn "codex: '$line' is not resolved by Codex (no @import support); add the path to $CODEX_INCLUDES_FILE to embed it"; fi
  done < <(strip_block "$f" | grep -E '^@' || true)
fi
if agent_installed opencode; then
  f="$OPENCODE_DIR/AGENTS.md"
  if [ -L "$f" ] && [ -f "$f" ] && [ "$(manifest_get "$f")" = "$(printf 'link\t%s' "$(readlink "$f")")" ]; then ok "opencode: managed link $f"
  elif has_block "$f"; then ok "opencode: managed block in $f"
  else fail "opencode: global AGENTS.md not connected"; fi
fi

section "Permissions"
for d in "$REPO_DIR" "$STATE_DIR"; do
  if [ -d "$d" ] && [ -w "$d" ]; then ok "writable: $d"; elif [ -d "$d" ]; then fail "not writable: $d"; else warn "missing: $d (created on install)"; fi
done
if [ -f "$MANIFEST" ]; then ok "manifest: $(wc -l < "$MANIFEST" | tr -d ' ') managed resources"; else warn "no manifest (not installed yet)"; fi

if [ "$RUNTIME" = 1 ]; then
  section "Runtime discovery"
  if agent_installed codex && [ "$AGENT_HOME" = "$HOME" ]; then
    out="$(mktemp "${TMPDIR:-/tmp}/agent-config.XXXXXX")"
    if (cd "$AGENT_HOME" && codex debug prompt-input "doctor" > "$out" 2>/dev/null); then
      if grep -qF "# Global Agent Instructions" "$out"; then ok "codex [runtime]: global AGENTS.md present in rendered context"
      else fail "codex [runtime]: global AGENTS.md not found in rendered context"; fi
      while IFS= read -r s; do
        if grep -qF -- "- $s: " "$out"; then ok "codex [runtime]: skill $s discovered"
        else fail "codex [runtime]: skill $s not discovered"; fi
      done < <(skill_names)
    else
      warn "codex [runtime]: 'codex debug prompt-input' failed; runtime check skipped"
    fi
    rm -f "$out"
  fi
  if agent_installed claude; then
    info "claude: file/link checks complete; check session discovery with /skills and /memory"
  fi
fi

summary
[ "$N_FAIL" = 0 ]
