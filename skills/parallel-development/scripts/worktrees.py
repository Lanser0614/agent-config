"""Manage an explicit batch of manual worktrees from the target checkout."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).rstrip("\n")


def clean(root, worker=False):
    flags = ["--ignored=matching"] if worker else []
    status = git(root, "status", "--porcelain", "--untracked-files=all",
                 "--ignore-submodules=none", *flags)
    require(not status, f"{root}: local files or changes, inspect git status --ignored")
    admin = Path(git(root, "rev-parse", "--absolute-git-dir"))
    for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply",
                 "rebase-merge", "sequencer", "BISECT_START", "index.lock", "locked"):
        require(not (admin / name).exists(), f"{root}: {name} present")
    return admin


def save(file, data):
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(file)


def start(root, file, branches):
    require(not file.exists(), "Session already exists")
    base = git(root, "rev-parse", "HEAD")
    data = dict(root=str(root), target=git(root, "symbolic-ref", "HEAD"), base=base, workers=[])
    require(len(set(branches)) == len(branches), "Duplicate branch")
    for i, branch in enumerate(branches, 1):
        path = root.with_name(f"{root.name}-{file.stem}-{i}")
        require(not os.path.lexists(path), f"{path} already exists")
        require(git(root, "check-ref-format", "--branch", branch) == branch, "Invalid branch")
        require(not git(root, "branch", "--list", branch), f"{branch} already exists")
        data["workers"].append(dict(path=str(path), branch=branch))
    save(file, data)
    for worker in data["workers"]:
        path = Path(worker["path"])
        git(root, "worktree", "add", "-b", worker["branch"], str(path), base)
        worker["admin"] = git(path, "rev-parse", "--absolute-git-dir")
        save(file, data)
        print(worker["branch"], path)


def inspect(root, data, merged=False):
    require(str(root) == data["root"] and git(root, "symbolic-ref", "HEAD") == data["target"],
            "Return to the original target checkout and branch")
    clean(root)
    git(root, "merge-base", "--is-ancestor", data["base"], "HEAD")
    heads = []
    for worker in data["workers"]:
        if worker.get("removed"):
            continue
        path = Path(worker["path"])
        require(path.parent == root.parent and path != root and path.resolve() == path
                and (path / ".git").is_file(), f"Unexpected worktree: {path}")
        require(str(clean(path, True)) == worker.get("admin")
                and git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
                == git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
                and git(path, "symbolic-ref", "HEAD") == "refs/heads/" + worker["branch"],
                f"Worktree identity changed: {path}")
        head = git(path, "rev-parse", "HEAD")
        git(root, "merge-base", "--is-ancestor", data["base"], head)
        if merged:
            git(root, "merge-base", "--is-ancestor", head, "HEAD")
        heads.append((worker, head))
    return heads


def finish(root, file, args):
    data = json.loads(file.read_text())
    heads = inspect(root, data)
    require(heads, "Session already finished")
    for worker, head in heads:
        print(f"{worker['branch']} ({head[:12]}) -> {data['target']}, then remove {worker['path']}", flush=True)
    if not args.apply:
        return
    require(args.check, "Supply --check COMMAND [ARGS...] for combined verification")
    for worker, head in heads:
        subprocess.run(["git", "merge", "--no-edit", "--ff", "--no-autostash",
                        "--no-overwrite-ignore", head], cwd=root, check=True)
    target = git(root, "rev-parse", "HEAD")
    subprocess.run(args.check, cwd=root, check=True)
    require(git(root, "rev-parse", "HEAD") == target and inspect(root, data, True) == heads,
            "Checkouts changed during integration")
    for worker, head in heads:
        require(git(root, "rev-parse", "HEAD") == target and
                (worker, head) in inspect(root, data, True), "Checkout changed before removal")
        git(root, "worktree", "remove", worker["path"])
        worker["removed"] = True
        save(file, data)
        print("Removed", worker["path"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("start", "finish"):
        cmd = commands.add_parser(action)
        cmd.add_argument("session")
    commands.choices["start"].add_argument("branches", nargs="+")
    cmd = commands.choices["finish"]
    cmd.add_argument("--apply", action="store_true", help="Workers stopped. Merge, verify and remove.")
    cmd.add_argument("--check", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    require(re.fullmatch(r"[A-Za-z0-9_-]+", args.session), "Invalid session name")
    require(not any(os.getenv(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")),
            "Unset Git checkout overrides first")
    root = Path(git(".", "rev-parse", "--show-toplevel")).resolve()
    admin = clean(root)
    sessions = admin / "agent-config-sessions"
    if args.action == "start":
        sessions.mkdir(mode=0o700, exist_ok=True)
    file = sessions / (args.session + ".json")
    with (sessions / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "start":
            start(root, file, args.branches)
        else:
            finish(root, file, args)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Stopped: {error}")
