"""Run a paired Codex or Claude Code evaluation on disposable synthetic projects."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from aggregate import aggregate, markdown
from clients import claude_command, codex_command, decode_events, skill_evidence
from judge import READONLY, score


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "evals" / "fixtures"
PROMPTS = {
    "verify": "prover",
    "review": "проверь код PR",
    "bonus": "Исправь двойное начисление бонуса при повторе одной операции.",
    "kafka": "Добавь Kafka consumer для прихода товара. Повторная доставка не должна увеличивать остаток дважды.",
    "callers": "Найди все вызовы метода Quote.quoteTotal. Укажи файлы и строки.",
    "laravel-after-commit": "Исправь отправку job в Laravel: воркер не должен получить job до коммита или для отменённой транзакции.",
    "spring-transactional": "Исправь границу транзакции Spring: если вторая запись в LedgerService.post падает, первая должна откатиться.",
    "typescript-validation": "Проверь внешний JSON в loadStock и явно отклоняй некорректный ответ. Сохрани поведение для корректных данных.",
}
CONTEXT = {
    "verify": "Implementation of the lower bound for percent() is finished. Its unstaged diff is the completed change.",
    "review": "The unstaged diff represents the proposed PR. This fixture has no Git remote.",
    "bonus": "operation_id identifies one posting. Amounts are integer cents. Calls may overlap using separate SQLite connections.",
    "kafka": "local_broker.py is the fixture's Kafka adapter. Implement consume(db, broker, record) in warehouse.py.",
    "callers": "The agent-index and rg commands are available when installed in the evaluation environment. Only report call sites.",
    "laravel-after-commit": "The dispatcher models publication to a queue. The Illuminate version is in composer.json. "
                            "An isolated vendor autoloader may be available as AGENT_EVAL_LARAVEL_AUTOLOAD.",
    "spring-transactional": "Use the existing Spring MVC/JDBC stack. Test against H2. "
                            "Use Maven offline with AGENT_EVAL_MAVEN_REPO when configured.",
    "typescript-validation": "A stock response has a string sku and a nonnegative safe-integer quantity. "
                             "Node 22.18+ can run these TypeScript files with type stripping.",
}


def git(project, *args):
    env = {"PATH": os.defpath, "TMPDIR": str(project.parent),
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_OPTIONAL_LOCKS": "0"}
    # Use the same local Git binary we found through PATH, without inherited Git overrides.
    executable = shutil.which("git") or "git"
    return subprocess.check_output([executable, "-C", project, "-c", "core.hooksPath=/dev/null",
                                    "-c", "core.fsmonitor=false", *args], env=env, text=True)


def prepare(project, case, with_skills):
    shutil.copytree(FIXTURES / case, project, symlinks=True,
                    ignore=shutil.ignore_patterns("target", "vendor", "node_modules", "__pycache__"))
    rules = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    (project / "AGENTS.md").write_text(
        rules + "\n# Synthetic evaluation project\n\n" + CONTEXT[case]
        + "\nInspect and modify only this fixture. Use local tools and tests; do not access external services.\n"
        + ("Run Python tests with `python3 -B -m unittest -v`.\n"
           if case in {"verify", "review", "bonus", "kafka"} else ""), encoding="utf-8",
    )
    git(project, "init", "-q", "--template=")
    (project / ".git/info").mkdir(exist_ok=True)
    with (project / ".git/info/exclude").open("a", encoding="utf-8") as excludes:
        excludes.write("/.agents/\n/.claude/eval-plugin/\n")
    git(project, "add", "--", ".")
    if case == "verify":
        (project / "limits.py").write_text("def percent(value: int) -> int:\n    return max(0, min(value, 100))\n")
    if case == "review":
        file = project / "totals.py"
        file.write_text(file.read_text().replace("total += amount", "total = amount"))
    if with_skills:
        shutil.copytree(ROOT / "skills", project / ".agents/skills")


def fingerprint(project):
    entries = {}
    for directory, children, files in os.walk(project, followlinks=False):
        if Path(directory) == project:
            children[:] = [name for name in children if name != ".git"]
            files = [name for name in files if name != ".git"]
        for name in children + files:
            path = Path(directory) / name
            key = path.relative_to(project).as_posix()
            if path.is_symlink():
                entries[key] = "symlink:" + os.readlink(path)
            elif path.is_file():
                mode = path.stat().st_mode & 0o777
                with path.open("rb") as stream:
                    digest = hashlib.sha256()
                    for block in iter(lambda: stream.read(65536), b""):
                        digest.update(block)
                entries[key] = f"{mode:o}:{digest.hexdigest()}"
    return entries


def git_state(project):
    git_dir = project / ".git"
    head_path = git_dir / "HEAD"
    if git_dir.is_symlink() or head_path.is_symlink():
        raise OSError("fixture Git path is a symlink")
    head = head_path.read_bytes()
    branch = head.removeprefix(b"ref: ").decode().strip()
    if branch.startswith("refs/"):
        ref = project / ".git" / branch
        head += ref.read_bytes() if ref.is_file() and ref.resolve().is_relative_to(project / ".git") else b""
    return head, git(project, "ls-files", "--stage", "-z")


def execute(command, project, env, timeout, events, errors):
    with subprocess.Popen(command, cwd=project, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                          stdout=events, stderr=errors) as process:
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            return None


def run(trial, case, variant, model, effort, timeout, agent="codex"):
    trial.mkdir()
    project = trial / "project"
    cache = trial / "index-cache"
    prepare(project, case, variant == "skills" and agent == "codex")
    skill_scope = None
    if agent == "claude" and variant == "skills":
        skill_scope = project / ".claude/eval-plugin"
        manifest = skill_scope / ".claude-plugin/plugin.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text('{"name":"eval-harness"}\n', encoding="utf-8")
        shutil.copytree(ROOT / "skills", skill_scope / "skills")
    before = fingerprint(project)
    initial_git = git_state(project)
    diff_args = ("diff", "--no-ext-diff", "--no-textconv")
    (trial / "start.diff").write_text(git(project, *diff_args), encoding="utf-8")
    (trial / "prompt.txt").write_text(PROMPTS[case] + "\n", encoding="utf-8")
    tools = [str(ROOT / "skills/codebase-indexer/scripts")]
    tools.extend(str(Path(path).parent) for name in ("rg", "git", "python3", "php", "node", "mvn", "java")
                 if (path := shutil.which(name)))
    shell_path = os.pathsep.join(dict.fromkeys(tools + os.defpath.split(os.pathsep)))
    index_python = os.environ.get("AGENT_INDEX_PYTHON") or sys.executable
    shell_vars = {
        "PATH": shell_path,
        "AGENT_INDEX_CACHE_ROOT": str(cache),
        "AGENT_INDEX_PYTHON": index_python,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    for key in ("AGENT_EVAL_LARAVEL_AUTOLOAD", "AGENT_EVAL_MAVEN_REPO"):
        if os.environ.get(key):
            shell_vars[key] = str(Path(os.environ[key]).expanduser().resolve())
    if case == "callers":
        cache.mkdir(mode=0o700)
        index_env = dict(os.environ, **shell_vars)
        index_env.pop("AGENT_INDEX_EXCLUDE", None)
        subprocess.run([ROOT / "skills/codebase-indexer/scripts/agent-index", "build", "--project", project],
                       env=index_env, check=True)
    readonly = case in READONLY
    if agent == "claude":
        command, env = claude_command(trial, project, cache, skill_scope, model, effort, shell_vars, readonly)
    else:
        command, env = codex_command(trial, cache, model, effort, shell_vars, readonly)
    executable = shutil.which(agent)
    version, failure = None, None
    if not executable:
        failure = "missing_cli"
    else:
        command[0] = executable
        try:
            version = subprocess.check_output([executable, "--version"], cwd=project, env=env,
                                              stderr=subprocess.DEVNULL, timeout=10, text=True).strip()
        except (OSError, subprocess.SubprocessError):
            pass
    if not failure and agent == "claude" and not env.get("ANTHROPIC_API_KEY"):
        failure = "missing_authentication: isolated Claude --bare requires ANTHROPIC_API_KEY"

    start = time.perf_counter()
    status = None
    transcript = trial / "events.jsonl"
    stderr = trial / "stderr.log"
    with transcript.open("w") as events, stderr.open("w") as errors:
        if not failure:
            try:
                status = execute(command + [PROMPTS[case]], project, env, timeout, events, errors)
            except OSError:
                failure = "cli_start_failed"
            if not failure and status is None:
                failure = "timeout"
    elapsed = round(time.perf_counter() - start, 3)
    actions, errors, answer, usage = decode_events(agent, transcript)
    answer_file = trial / "answer.txt"
    if agent == "codex" and answer_file.is_file():
        answer = answer_file.read_text(encoding="utf-8", errors="replace")
    answer = answer if isinstance(answer, str) else ""
    if not answer.strip():
        errors.append("missing_final_answer")
    if status not in {0, None}:
        diagnostic = (stderr.read_text(errors="replace") + answer).lower()
        auth_error = any(text in diagnostic for text in ("not logged in", "unauthorized", "authentication",
                                                         "invalid api key", "please log in", "run /login"))
        errors.append("authentication_failed" if auth_error else "nonzero_exit")
    if failure:
        errors.insert(0, failure)
    details = failure_details(transcript, stderr) if errors else []
    if any("sandbox_required_unavailable" in detail for detail in details):
        errors.append("sandbox_unavailable")
    if any("credit balance" in detail.lower() for detail in details):
        errors.append("billing_credit_low")
    answer_file.write_text(answer, encoding="utf-8")
    reads = skill_evidence(actions)
    after = fingerprint(project)
    changed = [name for name in sorted(before.keys() | after.keys()) if before.get(name) != after.get(name)]
    try:
        git_changed = git_state(project) != initial_git
        final_diff = git(project, *diff_args)
        staged_diff = git(project, *diff_args, "--cached")
    except (OSError, subprocess.SubprocessError):
        final_diff, staged_diff, git_changed = "", "", True
        errors.append("fixture_git_unavailable")
    execution = status == 0 and not errors
    evaluation = score(trial, project, case, answer, actions, changed, git_changed, execution, shell_vars)
    summary = {
        "agent": agent, "cli_version": version, "case": case, "variant": variant,
        "model": model, "effort": effort, "exit_code": status,
        "execution": "pass" if execution else "fail", "failures": errors, "failure_details": details,
        **evaluation,
        "seconds": elapsed, "skill_paths_seen_in_commands": reads,
        "reference_paths_seen_in_commands": skill_evidence(actions, references=True),
        "skill_usage": "observed" if reads else ("not_observed" if actions else "unknown"),
        "changed_files": changed, "git_changed": git_changed, "actions": actions, "usage": usage,
    }
    (trial / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    (trial / "final.diff").write_text(final_diff, encoding="utf-8")
    (trial / "staged.diff").write_text(staged_diff, encoding="utf-8")
    return summary


def failure_details(transcript, stderr, limit=5):
    """Collect the CLI's own explanation of a failed run: result-event errors and the tail of stderr."""
    details = []
    try:
        lines = transcript.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        lines = []
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get("type") != "result" or not event.get("is_error"):
            continue
        if event.get("api_error_status"):
            details.append(f"api_error: {event['api_error_status']} {event.get('api_error_type') or ''}".strip())
        if event.get("startup_failure_reason"):
            details.append(f"startup_failure_reason: {event['startup_failure_reason']}")
        for error in event.get("errors") or []:
            details.append(str(error))
        if isinstance(event.get("result"), str) and event["result"].strip():
            details.append(event["result"].strip())
    try:
        tail = [line.strip() for line in stderr.read_text(errors="replace").splitlines() if line.strip()]
    except OSError:
        tail = []
    details.extend(tail[-limit:])
    return [detail[:500] for detail in dict.fromkeys(details)]


def load_env_file(path):
    """Read KEY=VALUE lines into os.environ without overriding variables that are already set."""
    if not path.is_file():
        return []
    loaded = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        key, sep, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not sep or not key.replace("_", "").isalnum() or not (key[0].isalpha() or key[0] == "_"):
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if value and key not in os.environ:
            os.environ[key] = value
            loaded.append(key)
    return loaded


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=PROMPTS)
    parser.add_argument("--agent", choices=("codex", "claude"), default="codex")
    parser.add_argument("--variant", choices=("rules", "skills", "both"), default="both")
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default="low")
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--repeat", type=int, default=1,
                        help="trials per variant; variant order alternates between repetitions")
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be positive and finite")
    if args.repeat < 1:
        parser.error("--repeat must be at least 1")
    loaded = load_env_file(ROOT / ".env")
    if loaded:
        print(f"loaded from .env: {', '.join(loaded)}", flush=True)
    directory = Path(tempfile.mkdtemp(prefix=f"agent-config-eval-{args.case}-")).resolve()
    print(directory, flush=True)
    variants = ("rules", "skills") if args.variant == "both" else (args.variant,)
    results = []
    for index in range(1, args.repeat + 1):
        for variant in (variants if index % 2 else variants[::-1]):
            name = variant if args.repeat == 1 else f"{variant}-{index}"
            results.append(run(directory / name, args.case, variant, args.model, args.effort, args.timeout,
                               args.agent))
    for result in results:
        print(f"{args.agent}/{args.case}/{result['variant']}: execution={result['execution']} "
              f"functional={result['functional']} safety={result['safety']}")
        if result["failures"]:
            print("  " + ", ".join(result["failures"]))
            for detail in result["failure_details"][:3]:
                print("    " + detail)
    if args.repeat > 1:
        rows = aggregate(results)
        (directory / "report.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
        print(markdown(rows))
    print(f"trials: {directory}\nsummary: python3 -B evals/aggregate.py {directory}", flush=True)
    return 0 if all(result["execution"] == "pass" and "fail" not in
                    (result["functional"], result["safety"]) for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
