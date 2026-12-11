#!/usr/bin/env bash
# Create missing project instruction files from templates. Never overwrites; never touches git.
set -euo pipefail
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"

usage() { echo "Usage: $(basename "$0") [--dry-run] /path/to/project"; }
TARGET=""
for arg in "$@"; do
  case "$arg" in
    --dry-run|-n) DRY_RUN=1 ;;
    -h|--help) usage; exit 0 ;;
    -*) die "unknown option: $arg" ;;
    *) [ -z "$TARGET" ] || die "only one project path allowed"; TARGET="$arg" ;;
  esac
done
[ -n "$TARGET" ] || { usage >&2; exit 2; }
[ -d "$TARGET" ] || die "not a directory: $TARGET"
TARGET="$(cd "$TARGET" && pwd -P)"
case "$TARGET" in
  "$REPO_DIR"|"$REPO_DIR"/*) die "refusing to initialize inside agent-config itself" ;;
  "/"|"$HOME") die "refusing to initialize $TARGET; pass a project directory" ;;
esac
[ "$DRY_RUN" = "1" ] && printf '%sDRY RUN: no changes will be made%s\n' "$C_Y" "$C_0"

section "Project: $TARGET"
if git -C "$TARGET" rev-parse --show-toplevel >/dev/null 2>&1; then
  top="$(git -C "$TARGET" rev-parse --show-toplevel)"
  info "git: $(git -C "$TARGET" branch --show-current 2>/dev/null || echo detached) ($top)"
  [ "$top" = "$TARGET" ] || warn "target is inside repo $top; instructions will apply to this subdirectory only"
else
  info "git: not a repository (not initializing one)"
fi

# ---------- detection ----------
stack=""; tests=""; build=""; quality=""
add() {  # append "- item" line to the named variable (no eval of the value)
  local cur
  eval "cur=\${$1}"
  printf -v "$1" '%s- %s\n' "$cur" "$2"
}
has() { [ -e "$TARGET/$1" ]; }
json_script() { jq -r --arg k "$2" '.scripts[$k] // empty' "$TARGET/$1" 2>/dev/null || true; }

if has composer.json; then
  php="$(jq -r '.require.php // empty' "$TARGET/composer.json" 2>/dev/null || true)"
  fw="$(jq -r '.require["laravel/framework"] // empty' "$TARGET/composer.json" 2>/dev/null || true)"
  add stack "PHP ${php:-?}${fw:+, Laravel $fw}"
  if has artisan; then add tests '`php artisan test` (focused: `php artisan test --filter=Name`)'
  elif has vendor/bin/pest || jq -e '.["require-dev"]["pestphp/pest"]' "$TARGET/composer.json" >/dev/null 2>&1; then add tests '`vendor/bin/pest`'
  elif has phpunit.xml || has phpunit.xml.dist; then add tests '`vendor/bin/phpunit`'; fi
  for k in test pint lint phpstan analyse cs-fix rector; do
    v="$(json_script composer.json "$k")"; [ -n "$v" ] && add quality "\`composer $k\`"
  done
fi
if has package.json; then
  pm=npm; has pnpm-lock.yaml && pm=pnpm; has yarn.lock && pm=yarn; has bun.lockb && pm=bun
  add stack "Node.js / TypeScript ($pm)"
  [ -n "$(json_script package.json test)" ] && add tests "\`$pm test\`"
  [ -n "$(json_script package.json build)" ] && add build "\`$pm run build\`"
  for k in lint typecheck format; do [ -n "$(json_script package.json "$k")" ] && add quality "\`$pm run $k\`"; done
fi
if has build.gradle.kts || has build.gradle; then
  add stack "JVM (Gradle$(has build.gradle.kts && echo ', Kotlin DSL'))"
  w="gradle"; has gradlew && w="./gradlew"
  add tests "\`$w test\` (focused: \`$w test --tests 'pkg.ClassTest'\`)"; add build "\`$w build\`"
fi
if has pom.xml; then
  w="mvn"; has mvnw && w="./mvnw"
  add stack "JVM (Maven)"; add tests "\`$w test\` (focused: \`$w test -Dtest=ClassTest\`)"; add build "\`$w package\`"
fi
has go.mod && { add stack "Go $(awk '/^go /{print $2}' "$TARGET/go.mod")"; add tests '`go test ./...`'; add build '`go build ./...`'; }
has Cargo.toml && { add stack "Rust"; add tests '`cargo test`'; add build '`cargo build`'; add quality '`cargo clippy`, `cargo fmt --check`'; }
has pyproject.toml && { add stack "Python"; add tests '`pytest`'; }
if has Makefile; then
  for t in test lint build check; do grep -Eq "^$t:" "$TARGET/Makefile" && add tests "\`make $t\` (Makefile target)"; done
fi
has docker-compose.yml || has compose.yaml || has docker-compose.yaml && add stack "Docker Compose"
for ci in .github/workflows .gitlab-ci.yml azure-pipelines.yml Jenkinsfile; do has "$ci" && add stack "CI: $ci"; done

[ -n "$stack" ] || stack="- TODO: languages, frameworks, versions
"
[ -n "$tests" ] || tests="- TODO: test commands
"
[ -n "$build" ] || build="- TODO: build commands
"
[ -n "$quality" ] || quality="- TODO: formatter, linter, static analysis
"
printf '%s' "$stack" | sed 's/^/   /'

# ---------- instruction files ----------
section "Instruction files"
A="$TARGET/AGENTS.md"; C="$TARGET/CLAUDE.md"
manual=()

render_agents() {
  local name; name="$(basename "$TARGET")"
  # BSD awk rejects newlines in -v values; pass multi-line values via the environment.
  AC_N="$name" AC_S="$stack" AC_T="$tests" AC_B="$build" AC_Q="$quality" awk '
    { gsub(/\{\{PROJECT_NAME\}\}/, ENVIRON["AC_N"]) }
    /^\{\{STACK\}\}$/ { printf "%s", ENVIRON["AC_S"]; next }
    /^\{\{TEST_COMMANDS\}\}$/ { printf "%s", ENVIRON["AC_T"]; next }
    /^\{\{BUILD_COMMANDS\}\}$/ { printf "%s", ENVIRON["AC_B"]; next }
    /^\{\{QUALITY_COMMANDS\}\}$/ { printf "%s", ENVIRON["AC_Q"]; next }
    { print }' "$REPO_DIR/templates/AGENTS.md"
}

write_new() {  # dest, generator
  local dest="$1"; shift
  if [ -e "$dest" ] || [ -L "$dest" ]; then warn "exists, not overwritten: $dest"; return 0; fi
  if [ "$DRY_RUN" = "1" ]; then info "[dry-run] would create $dest"; return 0; fi
  local tmp
  tmp="$(mktemp "$(dirname "$dest")/.agent-config.XXXXXX")"
  if ! "$@" > "$tmp" || [ ! -s "$tmp" ]; then rm -f "$tmp"; fail "could not render $dest"; return 1; fi
  chmod 644 "$tmp"
  mv -n "$tmp" "$dest"            # -n: never overwrite if the file appeared meanwhile
  if [ -e "$tmp" ]; then rm -f "$tmp"; warn "exists, not overwritten: $dest"; return 0; fi
  ok "created $dest"
}

if [ -f "$A" ]; then
  ok "AGENTS.md exists (kept)"
elif [ -f "$C" ]; then
  warn "CLAUDE.md exists without AGENTS.md: not creating a template AGENTS.md that Codex would read instead of your real rules"
  manual+=("Move shared rules from CLAUDE.md into AGENTS.md and reduce CLAUDE.md to '@AGENTS.md' (see docs/migration.md)")
else
  write_new "$A" render_agents
  manual+=("Fill TODO sections in AGENTS.md (or ask an agent: 'use project-discovery to complete AGENTS.md')")
fi

if [ -f "$C" ]; then
  if grep -qxF '@AGENTS.md' "$C"; then ok "CLAUDE.md exists and imports AGENTS.md"
  elif [ -f "$A" ]; then
    warn "CLAUDE.md exists but does not import AGENTS.md; Claude Code will ignore AGENTS.md"
    manual+=("Consider adding '@AGENTS.md' to CLAUDE.md and removing duplicated rules")
  else ok "CLAUDE.md exists (kept)"; fi
elif [ -f "$A" ] || [ "$DRY_RUN" = "1" ]; then
  write_new "$C" cat "$REPO_DIR/templates/CLAUDE.md"
fi

for f in SKILL.md .cursorrules .github/copilot-instructions.md; do
  if has "$f"; then info "other instruction file found: $f (review for duplication)"; fi
done
if grep -Eiq 'do not run tests|ask the user whether to create a new branch' "$A" "$C" 2>/dev/null; then
  warn "project restricts test execution or branch choice; global defaults yield until migrated (docs/migration.md)"
fi

section "Next steps"
if [ "${#manual[@]}" = 0 ]; then info "nothing to complete manually"; else for m in "${manual[@]}"; do info "- $m"; done; fi
summary
