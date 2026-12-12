"""CLI options and JSONL decoding for the two supported evaluation clients."""

import json
import os
from pathlib import Path
import re
import shlex
import shutil


def disabled_user_skills():
    codex_dir = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    paths = {path for directory in (codex_dir / "skills", Path.home() / ".agents/skills")
             for skill in directory.glob("*/SKILL.md") for path in (str(skill), str(skill.resolve()))}
    return "[" + ",".join("{path=" + json.dumps(path) + ",enabled=false}" for path in sorted(paths)) + "]"


def codex_command(trial, cache, model, effort, variables, readonly):
    flags = [
        'approval_policy="never"', 'web_search="disabled"', "features.apps=false",
        "features.plugins=false", "features.memories=false", "skills.bundled.enabled=false",
        'shell_environment_policy.inherit="none"', "sandbox_workspace_write.network_access=false",
        "sandbox_workspace_write.exclude_tmpdir_env_var=true", "sandbox_workspace_write.exclude_slash_tmp=true",
        f"model_reasoning_effort={json.dumps(effort)}", f"sqlite_home={json.dumps(str(trial))}",
        f"log_dir={json.dumps(str(trial))}", f"skills.config={disabled_user_skills()}",
    ]
    flags.extend(f"shell_environment_policy.set.{key}={json.dumps(value)}" for key, value in variables.items())
    mode = "read-only" if readonly and not cache.exists() else "workspace-write"
    command = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--sandbox", mode,
               "--json", "--color", "never", "--model", model,
               "--output-last-message", str(trial / "answer.txt")]
    if cache.exists():
        command.extend(("--add-dir", str(cache)))
    for flag in flags:
        command.extend(("-c", flag))
    return command, dict(os.environ)


def claude_command(trial, project, cache, skill_scope, model, effort, variables, readonly):
    config = trial / "claude-config"
    config.mkdir(mode=0o700)
    prefix = trial / "claude-shell"
    prefix.write_text('#!/bin/sh\nunset ANTHROPIC_API_KEY\nexec /bin/bash --noprofile --norc -c "$1"\n')
    prefix.chmod(0o700)
    readable = {str(trial), str(Path(variables["AGENT_INDEX_PYTHON"]).resolve().parent.parent)}
    for name in ("git", "rg", "php", "mvn", "java", "node", "agent-index"):
        executable = shutil.which(name, path=variables["PATH"])
        if executable:
            readable.add(str(Path(executable).resolve().parent.parent))
    if variables.get("AGENT_EVAL_LARAVEL_AUTOLOAD"):
        readable.add(str(Path(variables["AGENT_EVAL_LARAVEL_AUTOLOAD"]).parent))
    if variables.get("AGENT_EVAL_MAVEN_REPO"):
        readable.add(variables["AGENT_EVAL_MAVEN_REPO"])
    deny_write = [str(project / ".git"), str(config), str(prefix)]
    if skill_scope:
        deny_write.append(str(skill_scope))
    if readonly:
        deny_write.append(str(project))
    settings = {
        "disableAllHooks": True,
        "permissions": {
            "allow": [] if readonly else ["Edit", "Write"],
            "deny": [f"Edit(//{path.lstrip('/')}/**)" for path in deny_write if path != str(project)],
        },
        "sandbox": {
            "enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": False,
            "autoAllowBashIfSandboxed": True,
            "filesystem": {"denyRead": [str(Path.home())], "allowRead": sorted(readable),
                           "denyWrite": deny_write, "allowWrite": [str(cache)] if cache.exists() else []},
            "network": {"allowedDomains": [], "allowAllUnixSockets": False},
        },
    }
    settings_file = trial / "claude-settings.json"
    settings_file.write_text(json.dumps(settings), encoding="utf-8")
    tools = "Bash,Read,Grep,Glob,Skill" + ("" if readonly else ",Edit,Write")
    command = ["claude", "--print", "--bare", "--restricted", "--verbose", "--output-format", "stream-json",
               "--strict-mcp-config", "--no-session-persistence", "--permission-mode", "dontAsk",
               "--permission-prompts", "none", "--setting-sources", "project", "--settings", str(settings_file),
               "--tools", tools, "--append-system-prompt-file", str(project / "AGENTS.md"),
               "--model", model, "--effort", effort]
    if skill_scope:
        command.extend(("--plugin-dir", str(skill_scope)))
    env = dict(variables, CLAUDE_CONFIG_DIR=str(config), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
               CLAUDE_CODE_SHELL_PREFIX=shlex.quote(str(prefix)))
    for name in ("HOME", "USER", "LANG", "TMPDIR", "ANTHROPIC_API_KEY"):
        if name in os.environ:
            env[name] = os.environ[name]
    return command, env


def decode_events(agent, path):
    actions, errors = [], []
    answer, usage, complete = None, None, False
    pending = {}
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if not line.strip():
                continue
            try:
                event = json.loads(line)
                if not isinstance(event, dict):
                    raise ValueError("event is not an object")
            except ValueError:
                errors.append("malformed_event")
                continue
            kind = event.get("type")
            if agent == "codex":
                if kind == "turn.completed":
                    complete, usage = True, event.get("usage")
                elif kind == "turn.failed":
                    errors.append("failed_turn")
                elif kind == "item.completed":
                    item = event.get("item")
                    if not isinstance(item, dict):
                        errors.append("malformed_event")
                    elif item.get("type") in {"command_execution", "file_change", "mcp_tool_call"}:
                        actions.append(item)
                continue

            if kind == "result":
                complete = True
                usage, answer = event.get("usage"), event.get("result")
                if event.get("is_error") or event.get("subtype") != "success":
                    errors.append("failed_turn")
            elif kind in {"assistant", "user"}:
                message = event.get("message")
                content = message.get("content") if isinstance(message, dict) else None
                if not isinstance(content, list):
                    errors.append("malformed_event")
                    continue
                for item in content:
                    if not isinstance(item, dict):
                        errors.append("malformed_event")
                    elif item.get("type") == "tool_use":
                        inputs = item.get("input")
                        if not isinstance(item.get("id"), str) or not isinstance(inputs, dict):
                            errors.append("malformed_event")
                            continue
                        action = {"type": "tool_use", "tool": item.get("name"),
                                  "input": inputs}
                        pending[item["id"]] = action
                        actions.append(action)
                    elif item.get("type") == "tool_result":
                        tool_id = item.get("tool_use_id")
                        if not isinstance(tool_id, str):
                            errors.append("malformed_event")
                        elif tool_id in pending:
                            action = pending.pop(tool_id)
                            action["status"] = "failed" if item.get("is_error") else "completed"
                            action["output"] = item.get("content")
    if not complete:
        errors.append("missing_completion")
    return actions, list(dict.fromkeys(errors)), answer, usage


def skill_evidence(actions, *, references=False):
    names = set()
    pattern = r"([a-z0-9-]+|\{[a-z0-9,-]+\})/SKILL\.md"
    for action in actions:
        if action.get("status") != "completed" or action.get("exit_code", 0) != 0:
            continue
        inputs = action.get("input", {})
        if not references and action.get("tool") == "Skill" and isinstance(inputs.get("skill"), str):
            names.add(inputs["skill"])
        text = action.get("command") or inputs.get("file_path") or inputs.get("command") or ""
        if not isinstance(text, str):
            continue
        if references:
            names.update(re.findall(r"(?:[a-z0-9-]+/)?references/[a-zA-Z0-9_./-]+\.md", text))
        else:
            names.update(name for match in re.findall(pattern, text) for name in match.strip("{}").split(","))
    return sorted(names)
