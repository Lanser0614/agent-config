"""Opt-in user-level MCP registration, independent of the core installer."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import tempfile
import time

VERSION = "2.2.15"
NAME = "context-mode"
HOME = Path.home()
STATE = Path(os.getenv("AGENT_CONFIG_STATE_DIR", HOME / ".local/state/agent-config")).absolute() / NAME
MANIFEST = STATE / "clients.json"
CONFIG = {
    "codex": Path(os.getenv("CODEX_HOME", HOME / ".codex")) / "config.toml",
    "claude": Path(os.getenv("CLAUDE_CONFIG_DIR", HOME)) / ".claude.json",
    "opencode": Path(os.getenv("OPENCODE_CONFIG_DIR", Path(os.getenv("XDG_CONFIG_HOME", HOME / ".config")) / "opencode")) / "opencode.json",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else {}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8") as tmp:
        json.dump(data, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    os.replace(tmp.name, path)


def entry(client, cmd):
    if client == "opencode":
        return {"type": "local", "command": cmd, "enabled": True}
    return {"type": "stdio", "command": cmd[0], "args": cmd[1:]}


def current(client):
    path = CONFIG[client]
    require(not path.is_symlink(), f"Refusing symlink: {path}")
    if client == "claude":
        require(not os.getenv("CLAUDE_CONFIG_DIR"), "Use the default Claude profile for MCP setup")
    if client == "codex":
        result = subprocess.check_output(["codex", "mcp", "list", "--json"], text=True)
        for item in json.loads(result):
            if item["name"] == NAME:
                require(item.get("enabled") and not item.get("disabled_tools") and not item.get("enabled_tools"),
                        "Codex registration disabled or customized")
                return {k: v for k, v in item["transport"].items() if v is not None and v != []}
        return None
    if client == "opencode":
        require(not path.with_suffix(".jsonc").exists() and not os.getenv("OPENCODE_CONFIG"),
                "Custom OpenCode JSONC or OPENCODE_CONFIG detected, refusing ambiguous edits")
    return read(path).get("mcp" if client == "opencode" else "mcpServers", {}).get(NAME)


def change(client, previous, cmd):
    path = CONFIG[client]
    require(current(client) == previous, f"{client}: config changed, retry")
    if path.exists():
        backup = STATE / "backups" / str(time.time_ns()) / path.name
        backup.parent.mkdir(parents=True)
        shutil.copyfile(path, backup)
    if client == "codex":
        args = ["add", NAME, "--", *cmd] if cmd else ["remove", NAME]
        subprocess.run(["codex", "mcp", *args], check=True)
    else:
        data = read(path)
        servers = data.setdefault("mcp" if client == "opencode" else "mcpServers", {})
        if cmd:
            servers[NAME] = entry(client, cmd)
        else:
            del servers[NAME]
        write(path, data)


def probe(cmd):
    messages = [
        {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18",
         "capabilities": {}, "clientInfo": {"name": "agent-config", "version": "1"}}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list", "params": {}},
    ]
    payload = "".join(json.dumps(dict(m, jsonrpc="2.0")) + "\n" for m in messages)
    reply = subprocess.run(cmd, text=True, input=payload, stdout=subprocess.PIPE, timeout=20)
    # Context Mode 2.2.15 self-terminates on stdio EOF after flushing responses.
    require(reply.returncode in (0, -signal.SIGTERM), "MCP probe failed")
    responses = {m.get("id"): m for m in map(json.loads, reply.stdout.splitlines())}
    require(responses[1]["result"]["serverInfo"]["name"] == NAME, "Unexpected MCP server")
    tools = {t["name"] for t in responses[2]["result"]["tools"]}
    require({"ctx_batch", "ctx_execute", "ctx_index", "ctx_search", "ctx_stats", "ctx_resume",
             "ctx_doctor", "ctx_upgrade", "ctx_purge"} <= tools, "Incomplete MCP tool list")
    print(f"{cmd[-1]}: MCP OK ({len(tools)} tools)")


def run(action, dry):
    managed = read(MANIFEST)
    selected = os.getenv("CONTEXT_AGENTS", "").replace(",", " ").split()
    clients = selected or ([c for c in CONFIG if shutil.which(c)] if action == "install" else list(managed))
    require(clients and set(clients) <= CONFIG.keys(), "Select CONTEXT_AGENTS=codex,claude,opencode or install a client")
    prefix = STATE / "packages" / VERSION
    server = prefix / "node_modules" / NAME / "server.mjs"
    commands = {}
    if not dry and action != "uninstall":
        node = subprocess.check_output(["node", "-p", "process.execPath"], text=True).strip()
        version = subprocess.check_output([node, "-p", "process.versions.node"], text=True)
        require(tuple(map(int, version.strip().split("."))) >= (24, 15, 0), "Use Node >=24.15.0 (mise exec node@24 -- make context-install)")
    for client in dict.fromkeys(clients):
        old = managed.get(client)
        path = str(CONFIG[client].absolute())
        require(action == "install" or old, f"{client}: no managed registration")
        require(not old or old["path"] == path, f"{client}: profile path changed")
        print(f"{action} {client}: {path} ({NAME}@{VERSION})", flush=True)
        if dry:
            continue
        actual = current(client)
        require(actual == (old["entry"] if old else None),
                f"{client}: existing or modified registration, refusing to overwrite")
        if action == "uninstall":
            commands[client] = None
        else:
            cmd = [node, str(server), "--agent", "claude-code" if client == "claude" else client]
            if action == "doctor":
                require(actual == entry(client, cmd), f"{client}: run make context-update")
            commands[client] = cmd
    if dry:
        return
    if action in ("install", "update") and not server.is_file():
        subprocess.run(["npm", "install", "--prefix", str(prefix), "--ignore-scripts", "--no-audit",
                        "--no-fund", "--no-save", f"{NAME}@{VERSION}"], check=True)
    if action != "uninstall":
        require(read(server.parent / "package.json").get("version") == VERSION, "Wrong package version")
        for cmd in commands.values():
            probe(cmd)
    for client, cmd in commands.items():
        previous = managed.get(client, {}).get("entry")
        wanted = entry(client, cmd) if cmd else None
        if previous == wanted:
            continue
        change(client, previous, cmd)
        if cmd:
            managed[client] = {"path": str(CONFIG[client].absolute()), "entry": wanted}
        else:
            del managed[client]
        write(MANIFEST, managed)
        require(current(client) == wanted, f"{client}: registration failed")
    if action != "doctor" and (STATE.parent / "manifest.tsv").is_file():
        # Refresh only existing managed instructions, never install skills or parsers here.
        subprocess.run(["bash", "-eu", "-c",
                        'source "$1"; shift; for client in "$@"; do install_rules "$client" refresh; done; [ "$N_FAIL" = 0 ]',
                        "context-rules", str(Path(__file__).with_name("lib.sh")), *commands], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "update", "doctor", "uninstall"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.dry_run:
            run(args.action, True)
        else:
            STATE.mkdir(parents=True, exist_ok=True)
            with (STATE / "lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                run(args.action, False)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"context-mode: {error}")
