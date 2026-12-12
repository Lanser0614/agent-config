#!/usr/bin/env bash
# End-to-end test of install/doctor/update/init-project/uninstall in an isolated fake HOME.
# Never touches the real ~/.claude, ~/.codex, ~/.agents or ~/.config.
set -euo pipefail
SCRIPTS="$(cd "$(dirname "$0")" && pwd -P)"
REPO="$(cd "$SCRIPTS/.." && pwd -P)"

T="$(mktemp -d "${TMPDIR:-/tmp}/agent-config-smoke.XXXXXX")"
trap 'rm -rf "$T"' EXIT
H="$T/home with space"
export AGENT_HOME="$H" AGENT_CONFIG_AGENTS="claude codex opencode" NO_COLOR=1
unset INDEXER AGENT_INDEX_PYTHON AGENT_INDEX_CACHE_ROOT
unset CODEX_HOME AGENT_CONFIG_STATE_DIR || true
PASS=0; FAILS=0
check() { if eval "$2"; then PASS=$((PASS + 1)); echo "PASS  $1"; else FAILS=$((FAILS + 1)); echo "FAIL  $1"; fi; }
q() { "$@" >"$T/last.log" 2>&1; }
file_mode() { stat -c %a "$1" 2>/dev/null || stat -f %Lp "$1"; }   # GNU (Linux) first, BSD (macOS) fallback
skills="$(cd "$REPO/skills" && ls -d -- */ | tr -d /)"

# --- pre-existing user configuration ---
mkdir -p "$H/.claude/skills/foreign" "$H/.codex" "$H/.agents/skills" "$H/.config/opencode" "$H/.claude/skills"
printf '@RTK.md\n' > "$H/.claude/CLAUDE.md"
printf '# my codex rules\nkeep me\n' > "$H/.codex/AGENTS.md"
printf 'user opencode rules\n' > "$H/.config/opencode/AGENTS.md"
printf -- '---\nname: foreign\ndescription: x\n---\n' > "$H/.claude/skills/foreign/SKILL.md"
mkdir -p "$T/elsewhere/testing"; ln -s "$T/elsewhere/testing" "$H/.agents/skills/testing"   # conflicting foreign link
chmod 600 "$H/.codex/AGENTS.md"
printf '<!-- rtk-owned: written by rtk -->\n\n# Command output\nRTK RULE ONE\n' > "$H/.codex/RTK.md"
printf '@%s\n' "$H/.codex/RTK.md" >> "$H/.codex/AGENTS.md"
snap() { (cd "$H" && find . -print0 | sort -z | xargs -0 ls -ld 2>/dev/null | awk '{print $1, $NF}'; \
          cat .claude/CLAUDE.md .codex/AGENTS.md .config/opencode/AGENTS.md) | shasum | cut -c1-12; }
orig_claude="$(cat "$H/.claude/CLAUDE.md")"; orig_codex="$(cat "$H/.codex/AGENTS.md")"; orig_oc="$(cat "$H/.config/opencode/AGENTS.md")"

echo "== repo validation"
VALIDATOR_PYTHON="$(bash "$SCRIPTS/validator-python.sh")"
check "doctor --repo-only passes" 'q "$SCRIPTS/doctor.sh" --repo-only'
for required in implementation debugging engineering-review project-discovery \
  project-change-intelligence codebase-indexer browser-testing testing verification \
  php-laravel-engineering jvm-spring-engineering typescript-engineering data-store-engineering \
  messaging-integrations backend-domain-engineering service-runtime-engineering parallel-development; do
  check "ships $required" '[ -f "$REPO/skills/$required/SKILL.md" ]'
done
mkdir -p "$T/invalid-yaml"
printf -- '---\nname: invalid-yaml\ndescription: [unclosed\n---\n' > "$T/invalid-yaml/SKILL.md"
check "malformed skill YAML rejected" '! q "$VALIDATOR_PYTHON" -I "$SCRIPTS/validate-skill.py" "$T/invalid-yaml"'
printf -- '---\nname: invalid-yaml\nname: invalid-yaml\ndescription: ok\n---\n' > "$T/invalid-yaml/SKILL.md"
check "duplicate keys rejected" '! q "$VALIDATOR_PYTHON" -I "$SCRIPTS/validate-skill.py" "$T/invalid-yaml" && grep -q "duplicate YAML keys" "$T/last.log"'
printf -- '---\r\nname: invalid-yaml\r\ndescription: >\r\n  multiline\r\n  description\r\n---\r\n' > "$T/invalid-yaml/SKILL.md"
check "multiline YAML with CRLF accepted" 'q "$VALIDATOR_PYTHON" -I "$SCRIPTS/validate-skill.py" "$T/invalid-yaml"'
mkdir -p "$T/invalid-skill"
printf -- '---\nname: testing\ndescription: duplicate name\n---\n' > "$T/invalid-skill/SKILL.md"
check "name mismatch prevents duplicate name" '! q "$VALIDATOR_PYTHON" -I "$SCRIPTS/validate-skill.py" "$T/invalid-skill"'
printf -- '---\nname: invalid-skill\ndescription: checks references\n---\n\n[missing](references/absent.md)\n' > "$T/invalid-skill/SKILL.md"
check "broken skill reference rejected" '! q "$VALIDATOR_PYTHON" -I "$SCRIPTS/validate-skill.py" "$T/invalid-skill"'
printf '%s\n' '| Репозиторий | Ревизия | Лицензия |' '|---|---|---|' \
  '| [org/fake](https://github.com/org/fake) | [main](https://github.com/org/fake/commit/main) | [MIT](licenses/fake.txt) |' > "$T/sources.md"
check "missing upstream license rejected" '! q "$VALIDATOR_PYTHON" -I "$SCRIPTS/validate-skill.py" --sources "$T/sources.md" && grep -q "broken local link licenses/fake.txt" "$T/last.log"'
mkdir -p "$T/licenses"
printf 'license fixture\n' > "$T/licenses/fake.txt"
check "unpinned upstream revision rejected" '! q "$VALIDATOR_PYTHON" -I "$SCRIPTS/validate-skill.py" --sources "$T/sources.md" && grep -q "invalid revision or license reference" "$T/last.log"'


echo "== dry-run install"
before="$(snap)"
check "install --dry-run exits 0" 'q "$SCRIPTS/install.sh" --dry-run'
check "dry-run changed nothing" '[ "$(snap)" = "$before" ]'
check "dry-run wrote no manifest" '[ ! -e "$H/.local/state/agent-config/manifest.tsv" ]'

echo "== install"
check "core install without indexer" 'q "$SCRIPTS/install.sh" && [ ! -e "$H/.cache/agent-config/venv" ] && [ ! -L "$H/.agents/skills/codebase-indexer" ] && [ ! -L "$H/.local/bin/agent-index" ]'
check "opt in to indexer" 'INDEXER=1 q "$SCRIPTS/install.sh"'
check "install exits 0" 'q "$SCRIPTS/install.sh"'
for s in $skills; do
  check "claude link $s" '[ "$(readlink "$H/.claude/skills/$s")" = "$REPO/skills/$s" ]'
  [ "$s" = testing ] && continue
  check "shared link $s" '[ "$(readlink "$H/.agents/skills/$s")" = "$REPO/skills/$s" ]'
done
check "private indexer cache" '[ "$(file_mode "$H/.cache/agent-config")" = 700 ]'
check "all grammars installed in isolated venv" 'AGENT_INDEX_CACHE_ROOT="$H/.cache/agent-config" AGENT_INDEX_PYTHON="$H/.cache/agent-config/venv/bin/python" "$H/.local/bin/agent-index" doctor --require-parsers >/dev/null'
check "managed CLI linked" '[ "$(readlink "$H/.local/bin/agent-index")" = "$REPO/skills/codebase-indexer/scripts/agent-index" ]'
check "CLI manifest entry" 'grep -qF "$H/.local/bin/agent-index" "$H/.local/state/agent-config/manifest.tsv"'
check "foreign conflicting link untouched" '[ "$(readlink "$H/.agents/skills/testing")" = "$T/elsewhere/testing" ]'
check "conflict reported" 'grep -q "foreign symlink" "$T/last.log"'
check "foreign skill untouched" '[ -f "$H/.claude/skills/foreign/SKILL.md" ]'
check "claude original line kept" 'head -n1 "$H/.claude/CLAUDE.md" | grep -qx "@RTK.md"'
check "claude import added" 'grep -q "^@.*/AGENTS.md$" "$H/.claude/CLAUDE.md"'
check "codex original kept" 'head -n2 "$H/.codex/AGENTS.md" | tail -n1 | grep -qx "keep me"'
check "codex copy present" 'grep -q "^# Global Agent Instructions" "$H/.codex/AGENTS.md"'
check "RTK.md embedded in codex block" 'grep -qx "RTK RULE ONE" "$H/.codex/AGENTS.md"'
check "rtk-owned marker not copied" '[ "$(grep -c "rtk-owned" "$H/.codex/AGENTS.md")" = 0 ]'
check "user @RTK line preserved" 'grep -qx "@$H/.codex/RTK.md" "$H/.codex/AGENTS.md"'
check "codex permissions preserved (600)" '[ "$(file_mode "$H/.codex/AGENTS.md")" = 600 ]'
check "opencode existing file got block" 'grep -q "^# Global Agent Instructions" "$H/.config/opencode/AGENTS.md" && head -n1 "$H/.config/opencode/AGENTS.md" | grep -qx "user opencode rules"'
check "backups created" '[ -n "$(find "$H/.local/state/agent-config/backups" -type f | head -n1)" ]'

echo "== doctor"
q "$SCRIPTS/doctor.sh" || true
check "doctor: no failures except the planted testing conflict" '! grep "^\[FAIL\]" "$T/last.log" | grep -vq "testing"'
check "doctor flags foreign testing link" 'grep -q "testing" "$T/last.log"'

echo "== idempotency"
s1="$(snap)"; m1="$(shasum < "$H/.local/state/agent-config/manifest.tsv")"
check "second install exits 0" 'q "$SCRIPTS/install.sh"'
check "second install changed nothing" '[ "$(snap)" = "$s1" ]'
check "indexer retained on reinstall" '[ -L "$H/.agents/skills/codebase-indexer" ] && [ -L "$H/.local/bin/agent-index" ]'
check "manifest stable" '[ "$(shasum < "$H/.local/state/agent-config/manifest.tsv")" = "$m1" ]'
check "single managed block in codex" '[ "$(grep -c "agent-config:begin" "$H/.codex/AGENTS.md")" = 1 ]'
check "RTK content not duplicated" '[ "$(grep -c "RTK RULE ONE" "$H/.codex/AGENTS.md")" = 1 ]'

echo "== scoped Context Mode rules"
ctx="$H/.local/state/agent-config/context-mode"
mkdir -p "$ctx"
printf '{"codex":{"path":"%s/.codex/config.toml"}}\n' "$H" > "$ctx/clients.json"
check "Codex receives managed context guidance" 'q "$SCRIPTS/install.sh" && grep -q ctx_batch "$H/.codex/AGENTS.md"'
check "other profiles keep core instructions" '! grep -q ctx_batch "$H/.claude/CLAUDE.md" "$H/.config/opencode/AGENTS.md"'
rm "$ctx/clients.json"
check "Codex returns to core rules" 'q "$SCRIPTS/install.sh" && ! grep -q ctx_batch "$H/.codex/AGENTS.md"'

echo "== RTK freshness"
printf 'RTK RULE TWO\n' >> "$H/.codex/RTK.md"
q "$SCRIPTS/doctor.sh" || true
check "doctor detects stale RTK copy" 'grep -q "managed block .* is stale" "$T/last.log"'
check "update exits 0 with the planted foreign link" 'q "$SCRIPTS/update.sh"'
check "update refreshes RTK copy" 'grep -qx "RTK RULE TWO" "$H/.codex/AGENTS.md" && [ "$(grep -c "RTK RULE ONE" "$H/.codex/AGENTS.md")" = 1 ]'

echo "== codex includes"
I="$T/includes.txt"
printf 'EXTRA RULE ONE\n' > "$H/extra rules.md"
# Ensure doctor consumes the entire block even when a match precedes a full pipe.
awk 'BEGIN { for (i = 0; i < 10000; i++) print "extra instruction" }' >> "$H/extra rules.md"
printf '# comment\n\n  ~/extra rules.md  \n%s\n' "$H/.codex/RTK.md" > "$I"
check "update with includes exits 0" 'AGENT_CONFIG_CODEX_INCLUDES="$I" q "$SCRIPTS/update.sh"'
check "listed include embedded once" '[ "$(grep -c "^EXTRA RULE ONE$" "$H/.codex/AGENTS.md")" = 1 ]'
check "RTK listed twice is embedded once" '[ "$(grep -c "RTK RULE ONE" "$H/.codex/AGENTS.md")" = 1 ]'
check "RTK stays before extra include" '[ "$(grep -n "RTK RULE ONE" "$H/.codex/AGENTS.md" | cut -d: -f1)" -lt "$(grep -n "EXTRA RULE ONE" "$H/.codex/AGENTS.md" | cut -d: -f1)" ]'
printf 'EXTRA RULE TWO\n' >> "$H/extra rules.md"
AGENT_CONFIG_CODEX_INCLUDES="$I" q "$SCRIPTS/doctor.sh" || true
check "doctor detects stale include" 'grep -q "managed block .* is stale" "$T/last.log"'
printf 'relative/path.md\n' >> "$I"
AGENT_CONFIG_CODEX_INCLUDES="$I" q "$SCRIPTS/doctor.sh" || true
check "doctor rejects relative include path" 'grep -q "must be absolute" "$T/last.log"'
check "update without includes drops extra content" 'q "$SCRIPTS/update.sh" && ! grep -q "EXTRA RULE" "$H/.codex/AGENTS.md"'

echo "== name conflicts"
mkdir -p "$H/.codex/skills/.system/verification"
q "$SCRIPTS/doctor.sh" || true
check "doctor detects Codex system-skill name conflict" 'grep -q "name conflict: skill .verification." "$T/last.log"'
rmdir "$H/.codex/skills/.system/verification"
check "no Claude built-in name collisions" '! q "$SCRIPTS/doctor.sh" --repo-only || true; q "$SCRIPTS/doctor.sh"; ! grep -q "collides with a Claude Code built-in" "$T/last.log"'
check "code-review skill no longer shipped" '[ ! -e "$REPO/skills/code-review" ]'

echo "== update (stale link reconciliation)"
ln -s "$REPO/skills/renamed-away" "$H/.claude/skills/renamed-away"
printf 'link\t%s\t%s\n' "$H/.claude/skills/renamed-away" "$REPO/skills/renamed-away" >> "$H/.local/state/agent-config/manifest.tsv"
q "$SCRIPTS/update.sh" || true
check "stale managed link removed" '[ ! -L "$H/.claude/skills/renamed-away" ]'

echo "== init-project"
P="$T/proj new"; mkdir -p "$P"
printf '{"require":{"php":"^8.4","laravel/framework":"^13.0"},"scripts":{"pint":"pint","phpstan":"phpstan"}}\n' > "$P/composer.json"
touch "$P/artisan"
check "init --dry-run creates nothing" 'q "$SCRIPTS/init-project.sh" --dry-run "$P" && [ ! -e "$P/AGENTS.md" ] && [ ! -e "$P/CLAUDE.md" ]'
check "init creates files" 'q "$SCRIPTS/init-project.sh" "$P" && [ -f "$P/AGENTS.md" ] && [ -f "$P/CLAUDE.md" ]'
check "AGENTS.md has detected stack" 'grep -q "Laravel ^13.0" "$P/AGENTS.md" && grep -q "php artisan test" "$P/AGENTS.md" && grep -q "composer phpstan" "$P/AGENTS.md"'
check "CLAUDE.md imports AGENTS.md" 'head -n1 "$P/CLAUDE.md" | grep -qx "@AGENTS.md"'
check "no git repo created" '[ ! -e "$P/.git" ]'
E="$T/proj existing"; mkdir -p "$E"; printf 'MY RULES\n' > "$E/AGENTS.md"; printf 'MY CLAUDE\n' > "$E/CLAUDE.md"
check "existing files not overwritten" 'q "$SCRIPTS/init-project.sh" "$E" && [ "$(cat "$E/AGENTS.md")" = "MY RULES" ] && [ "$(cat "$E/CLAUDE.md")" = "MY CLAUDE" ]'
F="$T/proj claude-only"; mkdir -p "$F"; printf 'ONLY CLAUDE\n' > "$F/CLAUDE.md"
check "CLAUDE.md-only project gets no template AGENTS.md" 'q "$SCRIPTS/init-project.sh" "$F" && [ ! -e "$F/AGENTS.md" ]'
check "init refuses non-directory" '! q "$SCRIPTS/init-project.sh" "$T/missing"'

echo "== parallel workflow (disposable Git fixture)"
fixture_git() (
  unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS
  GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null git -c user.name=Fixture -c user.email=fixture@example.invalid "$@"
)
parallel_primary="$T/parallel primary"
parallel_foreign="$T/parallel foreign"
parallel_one="$T/parallel orders"
parallel_two="$T/parallel messages"
fixture_git init -q --template= "$parallel_primary"
printf 'project branch policy\n' > "$parallel_primary/AGENTS.md"
printf '@AGENTS.md\n' > "$parallel_primary/CLAUDE.md"
printf 'selected base\n' > "$parallel_primary/source.txt"
fixture_git -C "$parallel_primary" add -- AGENTS.md CLAUDE.md source.txt
parallel_tree="$(fixture_git -C "$parallel_primary" write-tree)"
parallel_base="$(fixture_git -C "$parallel_primary" commit-tree "$parallel_tree" -m 'Fixture base')"
fixture_git -C "$parallel_primary" update-ref HEAD "$parallel_base"
printf 'primary tip\n' > "$parallel_primary/source.txt"
fixture_git -C "$parallel_primary" add -- source.txt
parallel_tree="$(fixture_git -C "$parallel_primary" write-tree)"
parallel_tip="$(fixture_git -C "$parallel_primary" commit-tree "$parallel_tree" -p "$parallel_base" -m 'Fixture primary tip')"
fixture_git -C "$parallel_primary" update-ref HEAD "$parallel_tip"
fixture_git -C "$parallel_primary" worktree add --quiet --detach "$parallel_foreign" "$parallel_tip"
printf 'local policy draft\n' >> "$parallel_primary/AGENTS.md"
fixture_git -C "$parallel_primary" add -- AGENTS.md
printf 'local source edit\n' >> "$parallel_primary/source.txt"
printf 'local scratch data\n' > "$parallel_primary/scratch.txt"
parallel_status="$(fixture_git -C "$parallel_primary" status --porcelain)"
parallel_diff="$(fixture_git -C "$parallel_primary" diff HEAD --)"
parallel_worktrees="$(fixture_git -C "$parallel_primary" worktree list --porcelain)"

check "dry-run preserves the primary checkout and existing worktrees" '
  (cd "$parallel_primary" && q "$SCRIPTS/update.sh" --dry-run) &&
  [ "$(fixture_git -C "$parallel_primary" worktree list --porcelain)" = "$parallel_worktrees" ] &&
  [ "$(fixture_git -C "$parallel_primary" status --porcelain)" = "$parallel_status" ] &&
  [ "$(fixture_git -C "$parallel_primary" diff HEAD --)" = "$parallel_diff" ]
'
check "independent worktrees use the explicit base rather than the dirty primary tip" '
  q fixture_git -C "$parallel_primary" worktree add -b fixture/orders "$parallel_one" "$parallel_base" &&
  q fixture_git -C "$parallel_primary" worktree add --detach "$parallel_two" "$parallel_base" &&
  [ "$(fixture_git -C "$parallel_one" rev-parse HEAD)" = "$parallel_base" ] &&
  [ "$(fixture_git -C "$parallel_two" rev-parse HEAD)" = "$parallel_base" ] &&
  [ "$(cat "$parallel_one/AGENTS.md")" = "project branch policy" ] &&
  [ "$(cat "$parallel_two/source.txt")" = "selected base" ] &&
  [ ! -e "$parallel_two/scratch.txt" ]
'
check "Git rejects path and checked-out branch collisions" '
  ! q fixture_git -C "$parallel_primary" worktree add --detach "$parallel_one" "$parallel_base" &&
  ! q fixture_git -C "$parallel_primary" worktree add "$T/parallel collision" fixture/orders &&
  [ ! -e "$T/parallel collision" ]
'
printf 'worker output\n' >> "$parallel_one/source.txt"
printf 'new worker file\n' > "$parallel_one/new.txt"
check "normal removal refuses a dirty worktree" '
  ! q fixture_git -C "$parallel_primary" worktree remove "$parallel_one" &&
  [ "$(cat "$parallel_one/new.txt")" = "new worker file" ] &&
  grep -qx "worker output" "$parallel_one/source.txt"
'
check "normal cleanup of a clean worker retains the foreign and dirty worktrees" '
  q fixture_git -C "$parallel_primary" worktree remove "$parallel_two" &&
  [ ! -e "$parallel_two" ] &&
  [ -e "$parallel_foreign/.git" ] &&
  [ -e "$parallel_one/.git" ]
'
check "primary HEAD, staged instructions and local edits are preserved" '
  [ "$(fixture_git -C "$parallel_primary" rev-parse HEAD)" = "$parallel_tip" ] &&
  [ "$(fixture_git -C "$parallel_primary" status --porcelain)" = "$parallel_status" ] &&
  [ "$(fixture_git -C "$parallel_primary" diff HEAD --)" = "$parallel_diff" ] &&
  [ "$(cat "$parallel_primary/scratch.txt")" = "local scratch data" ] &&
  [ "$(cat "$parallel_primary/CLAUDE.md")" = "@AGENTS.md" ] &&
  [ "$(cat "$parallel_foreign/source.txt")" = "primary tip" ]
'

echo "== uninstall"
mkdir -p "$H/.cache/agent-config/projects"
touch "$H/.cache/agent-config/projects/fixture-sentinel"
pre="$(snap)"
check "uninstall --dry-run exits 0" 'q "$SCRIPTS/uninstall.sh" --dry-run'
check "uninstall dry-run changed nothing" '[ "$(snap)" = "$pre" ]'
ln -sfn "$T/elsewhere" "$H/.claude/skills/debugging"   # user re-pointed one managed link
check "uninstall exits 0" 'q "$SCRIPTS/uninstall.sh"'
for s in $skills; do
  [ "$s" = debugging ] && continue
  check "claude link removed $s" '[ ! -e "$H/.claude/skills/$s" ] && [ ! -L "$H/.claude/skills/$s" ]'
done
check "re-pointed link preserved" '[ "$(readlink "$H/.claude/skills/debugging")" = "$T/elsewhere" ]'
check "foreign testing link preserved" '[ "$(readlink "$H/.agents/skills/testing")" = "$T/elsewhere/testing" ]'
check "foreign skill preserved" '[ -f "$H/.claude/skills/foreign/SKILL.md" ]'
check "claude CLAUDE.md restored byte-identical" '[ "$(cat "$H/.claude/CLAUDE.md")" = "$orig_claude" ]'
check "codex AGENTS.md restored byte-identical" '[ "$(cat "$H/.codex/AGENTS.md")" = "$orig_codex" ]'
check "opencode AGENTS.md restored" '[ "$(cat "$H/.config/opencode/AGENTS.md")" = "$orig_oc" ]'
check "repo untouched" '[ -f "$REPO/AGENTS.md" ] && [ -f "$REPO/skills/testing/SKILL.md" ]'
check "managed CLI removed" '[ ! -L "$H/.local/bin/agent-index" ]'
check "index cache survives uninstall" '[ -f "$H/.cache/agent-config/projects/fixture-sentinel" ]'
check "manifest cleared" '[ ! -e "$H/.local/state/agent-config/manifest.tsv" ]'

echo "== fresh home (no prior config)"
H2="$T/fresh"; mkdir -p "$H2"
check "install into empty home" 'AGENT_HOME="$H2" q "$SCRIPTS/install.sh"'
check "core doctor without parsers" 'AGENT_HOME="$H2" q "$SCRIPTS/doctor.sh" && [ ! -e "$H2/.cache/agent-config/venv" ]'
check "opencode global is a symlink" '[ "$(readlink "$H2/.config/opencode/AGENTS.md")" = "$REPO/AGENTS.md" ]'
check "created CLAUDE.md removed on uninstall" 'AGENT_HOME="$H2" q "$SCRIPTS/uninstall.sh" && [ ! -e "$H2/.claude/CLAUDE.md" ] && [ ! -e "$H2/.codex/AGENTS.md" ] && [ ! -L "$H2/.config/opencode/AGENTS.md" ]'

blocked="$T/blocked-state"
touch "$blocked"
check "installer reports unavailable state directory" '! AGENT_HOME="$H2" AGENT_CONFIG_STATE_DIR="$blocked" q "$SCRIPTS/install.sh"'
check "state failure did not recreate links" '[ ! -L "$H2/.local/bin/agent-index" ]'

echo
echo "smoke test: $PASS passed, $FAILS failed"
[ "$FAILS" = 0 ]
