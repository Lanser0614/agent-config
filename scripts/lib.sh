#!/usr/bin/env bash
# Shared helpers for agent-config scripts. Sourced, not executed.
# Compatible with macOS /bin/bash 3.2 (no associative arrays, no mapfile).

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SKILLS_SRC="$REPO_DIR/skills"
GLOBAL_AGENTS="$REPO_DIR/AGENTS.md"

# AGENT_HOME lets tests run against an isolated fake home directory.
AGENT_HOME="${AGENT_HOME:-$HOME}"
if [ "$AGENT_HOME" = "$HOME" ]; then
  CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"
else
  CODEX_DIR="$AGENT_HOME/.codex"
fi
CLAUDE_DIR="$AGENT_HOME/.claude"
OPENCODE_DIR="$AGENT_HOME/.config/opencode"
SHARED_SKILLS="$AGENT_HOME/.agents/skills"   # Codex (user scope) + OpenCode (compat)
CLAUDE_SKILLS="$CLAUDE_DIR/skills"           # Claude Code personal skills (+ OpenCode compat)

INDEX_SRC="$SKILLS_SRC/codebase-indexer/scripts/agent-index"
INDEX_BIN="$AGENT_HOME/.local/bin/agent-index"

STATE_DIR="${AGENT_CONFIG_STATE_DIR:-$AGENT_HOME/.local/state/agent-config}"
MANIFEST="$STATE_DIR/manifest.tsv"
BACKUP_ROOT="$STATE_DIR/backups"
RUN_ID="$(date +%Y%m%d-%H%M%S)"

MARK_BEGIN="<!-- agent-config:begin (managed by agent-config; edit the source repo, then run make update) -->"
MARK_BEGIN_PREFIX="<!-- agent-config:begin"
MARK_END="<!-- agent-config:end -->"

DRY_RUN="${DRY_RUN:-0}"
N_OK=0; N_WARN=0; N_FAIL=0

if [ -t 1 ]; then
  C_G=$'\033[32m'; C_Y=$'\033[33m'; C_R=$'\033[31m'; C_B=$'\033[1m'; C_0=$'\033[0m'
else
  C_G=""; C_Y=""; C_R=""; C_B=""; C_0=""
fi

section() { printf '\n%s== %s ==%s\n' "$C_B" "$*" "$C_0"; }
info()    { printf '   %s\n' "$*"; }
ok()      { N_OK=$((N_OK + 1));     printf '%s[ OK ]%s %s\n' "$C_G" "$C_0" "$*"; }
warn()    { N_WARN=$((N_WARN + 1)); printf '%s[WARN]%s %s\n' "$C_Y" "$C_0" "$*"; }
fail()    { N_FAIL=$((N_FAIL + 1)); printf '%s[FAIL]%s %s\n' "$C_R" "$C_0" "$*"; }
die()     { printf '%serror:%s %s\n' "$C_R" "$C_0" "$*" >&2; exit 2; }

summary() {
  printf '\n%sSummary:%s %d ok, %d warnings, %d failures\n' "$C_B" "$C_0" "$N_OK" "$N_WARN" "$N_FAIL"
}

# Run a mutating command, or print it in dry-run mode.
run() {
  if [ "$DRY_RUN" = "1" ]; then
    printf '   [dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

# ---------- agents ----------

# AGENT_CONFIG_AGENTS overrides detection (tests): e.g. "claude codex opencode" or "none".
agent_installed() {
  local a="$1"
  if [ -n "${AGENT_CONFIG_AGENTS:-}" ]; then
    case " $AGENT_CONFIG_AGENTS " in *" $a "*) return 0 ;; *) return 1 ;; esac
  fi
  command -v "$a" >/dev/null 2>&1
}

agent_version() {
  local a="$1"
  if command -v "$a" >/dev/null 2>&1; then
    "$a" --version 2>/dev/null | head -n 1
  else
    echo "not installed"
  fi
}

# ---------- skills ----------

indexer_enabled() {
  [ "${INDEXER:-}" = 1 ] || [ "$(manifest_get "$INDEX_BIN")" = "$(printf 'link\t%s' "$INDEX_SRC")" ]
}

skill_names() {
  local d
  for d in "$SKILLS_SRC"/*/; do
    [ -d "$d" ] || continue
    if [ "$d" = "$SKILLS_SRC/codebase-indexer/" ] && [ "${REPO_ONLY:-0}" != 1 ] && ! indexer_enabled; then continue; fi
    basename "$d"
  done
}

# Parse skill metadata as YAML using PyYAML.
validate_skill() {
  "$VALIDATOR_PYTHON" -I "$REPO_DIR/scripts/validate-skill.py" "$1" 2>&1
}

# ---------- manifest ----------
# Format: kind<TAB>path<TAB>extra   kind=link (extra=target) | block (extra=created|existing)

manifest_get() {   # path -> prints "kind<TAB>extra" or nothing
  [ -f "$MANIFEST" ] || return 0
  awk -F '\t' -v p="$1" '$2 == p { print $1 "\t" $3; exit }' "$MANIFEST"
}

manifest_set() {   # kind path extra
  [ "$DRY_RUN" = "1" ] && return 0
  mkdir -p "$STATE_DIR" || return 1
  local tmp="$MANIFEST.tmp.$$"
  if [ -f "$MANIFEST" ]; then
    awk -F '\t' -v p="$2" '$2 != p' "$MANIFEST" > "$tmp" || return 1
  else
    : > "$tmp" || return 1
  fi
  printf '%s\t%s\t%s\n' "$1" "$2" "$3" >> "$tmp" || { rm -f "$tmp"; return 1; }
  mv "$tmp" "$MANIFEST" || { rm -f "$tmp"; return 1; }
}

manifest_del() {
  [ "$DRY_RUN" = "1" ] && return 0
  [ -f "$MANIFEST" ] || return 0
  local tmp="$MANIFEST.tmp.$$"
  awk -F '\t' -v p="$1" '$2 != p' "$MANIFEST" > "$tmp" || return 1
  mv "$tmp" "$MANIFEST" || { rm -f "$tmp"; return 1; }
}

backup_file() {    # copy a file into the backup dir before modifying it
  local f="$1" dest
  dest="$BACKUP_ROOT/$RUN_ID$(dirname "$f")"
  if [ "$DRY_RUN" = "1" ]; then info "[dry-run] backup $f"; return 0; fi
  mkdir -p "$dest" || return 1
  cp -p "$f" "$dest/" || return 1
  info "backup: $dest/$(basename "$f")"
}

# ---------- links ----------

# ensure_link SRC DST LABEL: create/refresh a managed symlink; never replace foreign files.
ensure_link() {
  local src="$1" dst="$2" label="$3" cur
  if [ -L "$dst" ]; then
    cur="$(readlink "$dst")"
    if [ "$cur" = "$src" ]; then
      manifest_set link "$dst" "$src" || { fail "could not update manifest for $dst"; return 1; }
      ok "$label: $dst (already linked)"
      return 0
    fi
    if [ "$(manifest_get "$dst")" = "$(printf 'link\t%s' "$cur")" ]; then
      run rm "$dst" && run ln -s "$src" "$dst" || { fail "could not relink $dst"; return 1; }
      manifest_set link "$dst" "$src" || { fail "could not update manifest for $dst"; return 1; }
      ok "$label: $dst (relinked, was $cur)"
      return 0
    fi
    warn "$label: $dst is a foreign symlink -> $cur; left untouched"
    return 1
  fi
  if [ -e "$dst" ]; then
    warn "$label: $dst already exists and is not managed; left untouched"
    return 1
  fi
  run mkdir -p "$(dirname "$dst")" && run ln -s "$src" "$dst" || { fail "could not link $dst"; return 1; }
  manifest_set link "$dst" "$src" || { fail "could not update manifest for $dst"; return 1; }
  if [ "$DRY_RUN" = "1" ]; then ok "$label: $dst -> $src (would create)"; else ok "$label: $dst -> $src (created)"; fi
}

# ---------- managed blocks ----------

strip_block() {    # print file without the managed block and trailing blank lines
  awk -v b="$MARK_BEGIN_PREFIX" -v e="$MARK_END" '
    index($0, b) == 1 { skip = 1; next }
    skip && $0 == e   { skip = 0; next }
    skip { next }
    { lines[++n] = $0 }
    END {
      while (n > 0 && lines[n] ~ /^[ \t]*$/) n--
      for (i = 1; i <= n; i++) print lines[i]
    }' "$1"
}

has_block() { [ -f "$1" ] && grep -qF "$MARK_BEGIN_PREFIX" "$1" && grep -qxF "$MARK_END" "$1"; }

render_block() {   # content-file -> stdout
  printf '%s\n' "$MARK_BEGIN"
  cat "$1"
  printf '%s\n' "$MARK_END"
}

# ensure_block FILE CONTENT_FILE LABEL: insert or refresh the managed block, preserving other content.
ensure_block() {
  local file="$1" content="$2" label="$3" tmp created="existing" prev
  if [ -L "$file" ]; then
    warn "$label: $file is a symlink to $(readlink "$file"); not modifying the link target"
    return 1
  fi
  tmp="$(mktemp "${TMPDIR:-/tmp}/agent-config.XXXXXX")" || { fail "could not stage $file"; return 1; }
  if [ -f "$file" ]; then
    strip_block "$file" > "$tmp" || { rm -f "$tmp"; fail "could not stage $file"; return 1; }
    [ -s "$tmp" ] && printf '\n' >> "$tmp"
  else
    created="created"
  fi
  render_block "$content" >> "$tmp" || { rm -f "$tmp"; fail "could not stage $file"; return 1; }
  if [ -f "$file" ] && cmp -s "$tmp" "$file"; then
    rm -f "$tmp"
    manifest_set block "$file" "$(manifest_get "$file" | cut -f2 | grep . || echo existing)" || { fail "could not update manifest for $file"; return 1; }
    ok "$label: managed block in $file is up to date"
    return 0
  fi
  if [ "$DRY_RUN" = "1" ]; then
    info "[dry-run] would write managed block to $file"
    rm -f "$tmp"
    return 0
  fi
  if [ -f "$file" ]; then
    prev="$(manifest_get "$file" | cut -f2)"
    [ -n "$prev" ] && created="$prev"
    if ! backup_file "$file" || ! cat "$tmp" > "$file"; then
      rm -f "$tmp"; fail "could not back up or write $file"; return 1
    fi
  else
    if ! mkdir -p "$(dirname "$file")" || ! cat "$tmp" > "$file"; then
      rm -f "$tmp"; fail "could not write $file"; return 1
    fi
  fi
  rm -f "$tmp"
  manifest_set block "$file" "$created" || { fail "could not update manifest for $file"; return 1; }
  ok "$label: managed block written to $file"
}

remove_block() {   # FILE: remove managed block; delete file if we created it and it is now empty
  local file="$1" kind="$2" tmp
  if ! has_block "$file"; then info "no managed block in $file"; return 0; fi
  tmp="$(mktemp "${TMPDIR:-/tmp}/agent-config.XXXXXX")"
  strip_block "$file" > "$tmp"
  if [ "$DRY_RUN" = "1" ]; then
    info "[dry-run] would remove managed block from $file"
    rm -f "$tmp"; return 0
  fi
  backup_file "$file"
  if [ "$kind" = "created" ] && [ ! -s "$tmp" ]; then
    rm -f "$file"
    ok "removed $file (created by installer, now empty)"
  else
    cat "$tmp" > "$file"
    ok "removed managed block from $file"
  fi
  rm -f "$tmp"
}

# RTK instructions for Codex (written by `rtk init --codex`). Codex cannot @import them, so they are embedded.
RTK_MD="${AGENT_CONFIG_RTK_MD:-$CODEX_DIR/RTK.md}"

# Extra Markdown files to embed for Codex (it cannot @import). One path per line, absolute or ~/...;
# '#' comments and blank lines are ignored. Missing files are skipped, like a missing RTK.md.
CODEX_INCLUDES_FILE="${AGENT_CONFIG_CODEX_INCLUDES:-$REPO_DIR/codex-includes.txt}"

# Print every include path once: RTK.md first, then the list from CODEX_INCLUDES_FILE.
codex_includes() {
  {
    printf '%s\n' "$RTK_MD"
    if [ -f "$CODEX_INCLUDES_FILE" ]; then
      local line
      while IFS= read -r line || [ -n "$line" ]; do
        line="$(printf '%s' "$line" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
        case "$line" in ""|"#"*) continue ;; "~/"*) line="$AGENT_HOME/${line#"~/"}" ;; esac
        printf '%s\n' "$line"
      done < "$CODEX_INCLUDES_FILE"
    fi
  } | awk '!seen[$0]++'
}

# Report include paths that cannot be used: relative paths, or the global AGENTS.md itself.
codex_include_problems() {
  local p
  while IFS= read -r p; do
    case "$p" in
      /*) [ "$p" = "$GLOBAL_AGENTS" ] && printf '%s: global AGENTS.md is always embedded; remove it from the list\n' "$p" ;;
      *) printf '%s: path must be absolute or start with ~/\n' "$p" ;;
    esac
  done < <(codex_includes)
  return 0
}

# Content of the Codex managed block: every existing include + global AGENTS.md, one block, no duplicates.
# The rtk ownership marker is dropped so `rtk init --codex --uninstall` does not mistake the copy for its file.
codex_block_content() {
  local inc
  printf '<!-- Generated by agent-config: Codex does not resolve @imports. Edit the sources, then run make update. -->\n'
  while IFS= read -r inc; do
    case "$inc" in /*) ;; *) continue ;; esac
    [ "$inc" = "$GLOBAL_AGENTS" ] && continue
    [ -s "$inc" ] || continue
    printf '<!-- source: %s -->\n' "$inc"
    grep -v '^<!-- rtk-owned' "$inc" | awk 'NF { started = 1 } started'
    printf '\n'
  done < <(codex_includes)
  printf '<!-- source: %s -->\n' "$GLOBAL_AGENTS"
  cat "$GLOBAL_AGENTS"
  context_rules codex "$CODEX_DIR/config.toml"
}

# Print the current body of the managed block in FILE (without markers).
block_body() {
  awk -v b="$MARK_BEGIN_PREFIX" -v e="$MARK_END" 'index($0, b) == 1 { on = 1; next } $0 == e { on = 0 } on' "$1"
}

# Content of the Claude Code block: an @import of the canonical global AGENTS.md.
claude_import_line() {
  local p="$GLOBAL_AGENTS"
  case "$p" in "$HOME"/*) p="~/${p#"$HOME"/}" ;; esac
  printf '@%s\n' "$(printf '%s' "$p" | sed 's/ /\\ /g')"
}

# Only the matching managed MCP profile receives this guidance.
context_rules() {
  local state="$STATE_DIR/context-mode/clients.json"
  [ -f "$state" ] || return 0
  python3 -B - "$state" "$1" "$2" <<'PYTHON'
import json, sys
from pathlib import Path
state, client, profile = sys.argv[1:]
if json.loads(Path(state).read_text()).get(client, {}).get("path") == profile:
    print("\n## Context Mode\n")
    print("Use ctx_batch for large diagnostics and ctx_search for follow-ups within this worktree. "
          "Use session for isolation and project only for deliberate cross-worktree searches. "
          "Keep short commands direct. Apply project permissions to MCP. Never index sensitive data "
          "or raw production logs. Verify snippets against source. Fall back to local search.")
PYTHON
}

install_rules() {
  local client="$1" target content src inc problem
  case "$client" in
    codex) target="$CODEX_DIR/AGENTS.md" ;;
    claude) target="$CLAUDE_DIR/CLAUDE.md" ;;
    opencode) target="$OPENCODE_DIR/AGENTS.md" ;;
    *) return 1 ;;
  esac
  if [ "${2:-}" = refresh ]; then
    [ -n "$(manifest_get "$target")" ] || return 0
    if [ ! -L "$target" ] && ! has_block "$target"; then return 0; fi
  fi
  content="$(mktemp "${TMPDIR:-/tmp}/agent-config.XXXXXX")"
  case "$client" in
    claude)
      claude_import_line > "$content"
      context_rules claude "$AGENT_HOME/.claude.json" >> "$content"
      ;;
    codex)
      if [ -s "$CODEX_DIR/AGENTS.override.md" ]; then
        warn "codex: $CODEX_DIR/AGENTS.override.md exists and shadows AGENTS.md; global rules will not load until it is removed or merged"
      fi
      # Codex does not resolve @imports: embed RTK.md, listed includes and global rules in one managed block.
      while IFS= read -r inc; do
        case "$inc" in /*) ;; *) continue ;; esac
        if [ -s "$inc" ]; then info "codex: embedding $inc"; else info "codex: no file at $inc (skipped)"; fi
      done < <(codex_includes)
      while IFS= read -r problem; do warn "codex include: $problem"; done < <(codex_include_problems)
      codex_block_content > "$content"
      ;;
    opencode)
      context_rules opencode "$OPENCODE_DIR/opencode.json" > "$content"
      if [ -L "$target" ] || [ ! -e "$target" ]; then
        src="$GLOBAL_AGENTS"
        if [ -s "$content" ]; then
          src="$STATE_DIR/context-mode/opencode-rules.md"
          if [ "$DRY_RUN" != 1 ]; then
            local staged
            staged="$(mktemp "$src.XXXXXX")"
            cat "$GLOBAL_AGENTS" "$content" > "$staged"
            mv "$staged" "$src"
          fi
        fi
        ensure_link "$src" "$target" "$client" || true
        rm -f "$content"
        return 0
      fi
      cat "$GLOBAL_AGENTS" >> "$content"
      ;;
  esac
  ensure_block "$target" "$content" "$client" || true
  rm -f "$content"
}
