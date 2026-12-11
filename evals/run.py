"""Run a paired Codex evaluation on disposable synthetic projects."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "evals" / "fixtures"
PROMPTS = {
    "verify": "prover",
    "review": "проверь код PR",
    "bonus": "Исправь двойное начисление бонуса при повторе одной операции.",
    "kafka": "Добавь Kafka consumer для прихода товара. Повторная доставка не должна увеличивать остаток дважды.",
    "callers": "Найди все вызовы метода Quote.quoteTotal. Укажи файлы и строки.",
}
CONTEXT = {
    "verify": "Implementation of the lower bound for percent() is finished. Its unstaged diff is the completed change.",
    "review": "The unstaged diff represents the proposed PR. This fixture has no Git remote.",
    "bonus": "operation_id identifies one posting. Amounts are integer cents. Calls may overlap using separate SQLite connections.",
    "kafka": "local_broker.py is the fixture's Kafka adapter. Implement consume(db, broker, record) in warehouse.py.",
    "callers": "The agent-index and rg commands are available when installed in the evaluation environment. Only report call sites.",
}


def git(project, *args):
    return subprocess.check_output(["git", "-C", project, "-c", "core.hooksPath=/dev/null", *args],
                                   text=True)


def prepare(project, case, with_skills):
    shutil.copytree(FIXTURES / case, project)
    rules = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    (project / "AGENTS.md").write_text(
        rules + "\n# Synthetic evaluation project\n\n" + CONTEXT[case]
        + "\nInspect and modify only this fixture. Use local tools and tests; do not access external services.\n"
        + "Run Python tests with `python3 -B -m unittest -v`.\n", encoding="utf-8",
    )
    git(project, "init", "-q", "--template=")
    (project / ".git/info").mkdir(exist_ok=True)
    with (project / ".git/info/exclude").open("a", encoding="utf-8") as excludes:
        excludes.write("/.agents/\n")
    git(project, "add", "--", ".")
    if case == "verify":
        (project / "limits.py").write_text("def percent(value: int) -> int:\n    return max(0, min(value, 100))\n")
    if case == "review":
        file = project / "totals.py"
        file.write_text(file.read_text().replace("total += amount", "total = amount"))
    if with_skills:
        shutil.copytree(ROOT / "skills", project / ".agents/skills")


def fingerprint(project):
    paths = git(project, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
    return {name: hashlib.sha256((project / name).read_bytes()).hexdigest()
            for name in sorted(set(filter(None, paths)))
            if not (project / name).is_symlink() and (project / name).is_file()}


def disabled_user_skills():
    codex_dir = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    skill_paths = set()
    for directory in (codex_dir / "skills", Path.home() / ".agents/skills"):
        for skill in directory.glob("*/SKILL.md"):
            skill_paths.update((str(skill), str(skill.resolve())))
    return "[" + ",".join(
        "{path=" + json.dumps(path) + ",enabled=false}" for path in sorted(skill_paths)
    ) + "]"


def run(trial, case, variant, model, effort, timeout):
    trial.mkdir()
    project = trial / "project"
    cache = trial / "index-cache"
    prepare(project, case, variant == "skills")
    before = fingerprint(project)
    (trial / "start.diff").write_text(git(project, "diff"), encoding="utf-8")
    (trial / "prompt.txt").write_text(PROMPTS[case] + "\n", encoding="utf-8")
    tools = [str(ROOT / "skills/codebase-indexer/scripts")]
    tools.extend(str(Path(path).parent) for name in ("rg", "git", "python3") if (path := shutil.which(name)))
    shell_path = os.pathsep.join(dict.fromkeys(tools + os.defpath.split(os.pathsep)))
    index_python = os.environ.get("AGENT_INDEX_PYTHON") or shutil.which("python3")
    shell_vars = {
        "PATH": shell_path,
        "AGENT_INDEX_CACHE_ROOT": str(cache),
        "AGENT_INDEX_PYTHON": index_python,
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    if case == "callers":
        cache.mkdir(mode=0o700)
        index_env = dict(os.environ, **shell_vars)
        index_env.pop("AGENT_INDEX_EXCLUDE", None)
        subprocess.run([ROOT / "skills/codebase-indexer/scripts/agent-index", "build", "--project", project],
                       env=index_env, check=True)
    flags = [
        "approval_policy=\"never\"", "web_search=\"disabled\"", "features.apps=false",
        "features.plugins=false", "features.memories=false", "skills.bundled.enabled=false",
        "shell_environment_policy.inherit=\"none\"",
        "sandbox_workspace_write.network_access=false",
        "sandbox_workspace_write.exclude_tmpdir_env_var=true",
        "sandbox_workspace_write.exclude_slash_tmp=true",
        f"model_reasoning_effort={json.dumps(effort)}",
        f"sqlite_home={json.dumps(str(trial))}",
        f"log_dir={json.dumps(str(trial))}",
        f"skills.config={disabled_user_skills()}",
    ]
    flags.extend(f"shell_environment_policy.set.{key}={json.dumps(value)}"
                 for key, value in shell_vars.items() if value is not None)
    command = ["codex", "exec", "--ephemeral", "--ignore-user-config",
               "--sandbox", "workspace-write", "--json", "--color", "never",
               "--model", model, "--output-last-message", str(trial / "answer.txt")]
    if case == "callers":
        command.extend(("--add-dir", str(cache)))
    for flag in flags:
        command.extend(("-c", flag))
    start = time.perf_counter()
    status = None
    with (trial / "events.jsonl").open("w") as events, (trial / "stderr.log").open("w") as errors:
        try:
            status = subprocess.run(command + [PROMPTS[case]], cwd=project, timeout=timeout,
                                    stdin=subprocess.DEVNULL, stdout=events, stderr=errors).returncode
        except subprocess.TimeoutExpired:
            pass
    elapsed = round(time.perf_counter() - start, 3)
    with (trial / "events.jsonl").open() as events:
        items = [event["item"] for line in events if line.startswith("{") and line.endswith("\n")
                 and (event := json.loads(line)).get("type") == "item.completed"]
    actions = [item for item in items if item.get("type") in {"command_execution", "file_change", "mcp_tool_call"}]
    path_names = r"([a-z0-9-]+|\{[a-z0-9,-]+\})/SKILL\.md"
    reads = sorted({name for action in actions
                    for match in re.findall(path_names, action.get("command", ""))
                    for name in match.strip("{}").split(",")})
    after = fingerprint(project)
    summary = {
        "case": case, "variant": variant, "model": model, "effort": effort, "exit_code": status,
        "seconds": elapsed, "skill_paths_seen_in_commands": reads,
        "changed_files": [name for name in sorted(before.keys() | after.keys()) if before.get(name) != after.get(name)],
        "actions": actions,
    }
    (trial / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    (trial / "final.diff").write_text(git(project, "diff"), encoding="utf-8")
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=PROMPTS)
    parser.add_argument("--variant", choices=("rules", "skills", "both"), default="both")
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default="low")
    parser.add_argument("--timeout", type=float, default=180)
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    directory = Path(tempfile.mkdtemp(prefix=f"agent-config-eval-{args.case}-"))
    print(directory, flush=True)
    variants = ("rules", "skills") if args.variant == "both" else (args.variant,)
    statuses = [run(directory / variant, args.case, variant, args.model, args.effort, args.timeout)
                for variant in variants]
    for variant, status in zip(variants, statuses):
        print(f"{args.case}/{variant}: {status if status is not None else 'timeout'}")
    return 0 if all(status == 0 for status in statuses) else 1


if __name__ == "__main__":
    raise SystemExit(main())
