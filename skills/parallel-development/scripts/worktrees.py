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


ARTIFACTS = ("vendor", "node_modules", ".gradle", "build", "target")
PROTECTED = re.compile(
    r"^(?:\.env.*|\.git|\.ssh|\.npmrc|\.netrc|auth\.json|gradle\.properties|id_rsa|id_ed25519|"
    r".*(?:secret|credential).*|.*\.(?:key|pem|p12|pfx|jks|keystore|sqlite|db))$", re.I)


def check_artifacts(root, allowed):
    # Git collapses ignored directories. Only accept entire, explicitly named roots.
    ignored = git(root, "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory")
    for item in filter(None, ignored.split("\0")):
        name = item.rstrip("/")
        path = root / name
        require(name in allowed and path.is_dir() and not path.is_symlink(),
                f"{root}: ignored path blocks cleanup: {item}")
        stack = [path]
        while stack:
            directory = stack.pop()
            require(not directory.is_mount(), f"Mounted directory: {directory}")
            for child in directory.iterdir():
                require(not PROTECTED.match(child.name), f"Protected path: {child}")
                if child.is_symlink():
                    require(not os.path.isabs(os.readlink(child)) and child.resolve().is_relative_to(path),
                            f"External symlink: {child}")
                elif child.is_dir():
                    stack.append(child)
                else:
                    require(child.is_file(), f"Special file: {child}")


def clean(root, allowed=None):
    # Git status can hide local edits to assume-unchanged or sparse files.
    entries = git(root, "ls-files", "-v", "-z").split("\0")
    require(not any(row and (row[0].islower() or row[0] == "S") for row in entries),
            f"{root}: hidden index flags prevent a reliable cleanliness check")
    status = git(root, "status", "--porcelain", "--untracked-files=all",
                 "--ignore-submodules=none")
    require(not status, f"{root}: local files or changes, inspect git status --ignored")
    if allowed is not None:
        check_artifacts(root, allowed)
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


def inspect(root, data, merged=False, allowed=None):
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
        require(str(clean(path, allowed)) == worker.get("admin")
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


def snapshot(root, heads):
    return {"target": git(root, "rev-parse", "HEAD"),
            "workers": {w["branch"]: head for w, head in heads}}


def status(root, data):
    print("Target:", data["target"], "verified:", data.get("verified", {}).get("target", "none"))
    for worker in data["workers"]:
        path = Path(worker["path"])
        print(worker["branch"], path, end=": ")
        if worker.get("removed"):
            print("removed")
        elif not (path / ".git").is_file():
            print("missing")
        else:
            print(git(path, "status", "--short", "--branch", "--ignored=matching"))


def process(root, file, args):
    data = json.loads(file.read_text())
    action = args.action
    if action == "status":
        return status(root, data)
    removing = action in ("finish", "cleanup")
    allowed = args.allow_artifact if removing else None
    heads = inspect(root, data, action in ("verify", "cleanup"), allowed)
    if not heads and action == "cleanup":
        print("Already cleaned")
        return
    require(heads, "Session already finished")
    for worker, head in heads:
        print(f"{action}: {worker['branch']} ({head[:12]}) -> {data['target']} {worker['path']}", flush=True)
    if action == "cleanup":
        require(data.get("verified") == snapshot(root, heads), "Run verify on the current commits first")
    if not args.apply:
        return
    if action in ("verify", "finish"):
        require(args.check, "Supply --check COMMAND [ARGS...] for combined verification")
    if action != "cleanup":
        data.pop("verified", None)
        save(file, data)
    if action in ("integrate", "finish"):
        for worker, head in heads:
            subprocess.run(["git", "merge", "--no-edit", "--ff", "--no-autostash",
                            "--no-overwrite-ignore", head], cwd=root, check=True)
        if action == "integrate":
            return
    if action in ("verify", "finish"):
        before = snapshot(root, heads)
        subprocess.run(args.check, cwd=root, check=True)
        require(snapshot(root, inspect(root, data, True)) == before, "Checkouts changed during verification")
        data["verified"] = before
        save(file, data)
    if removing:
        for worker, head in heads:
            current = inspect(root, data, True, allowed)
            require(snapshot(root, current) == data["verified"], "Checkout changed before removal")
            git(root, "worktree", "remove", worker["path"])
            worker["removed"] = True
            del data["verified"]["workers"][worker["branch"]]
            save(file, data)
            print("Removed", worker["path"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("start", "status", "integrate", "verify", "cleanup", "finish"):
        cmd = commands.add_parser(action)
        cmd.add_argument("session")
        if action == "start":
            cmd.add_argument("branches", nargs="+")
        elif action != "status":
            cmd.add_argument("--apply", action="store_true", help="Execute after stopping workers")
        if action in ("finish", "cleanup"):
            cmd.add_argument("--allow-artifact", choices=ARTIFACTS, action="append", default=[])
        if action in ("verify", "finish"):
            cmd.add_argument("--check", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    require(re.fullmatch(r"[A-Za-z0-9_-]+", args.session), "Invalid session name")
    require(not any(os.getenv(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")),
            "Unset Git checkout overrides first")
    root = Path(git(".", "rev-parse", "--show-toplevel")).resolve()
    admin = Path(git(root, "rev-parse", "--absolute-git-dir"))
    sessions = admin / "agent-config-sessions"
    if args.action == "start":
        clean(root)
        sessions.mkdir(mode=0o700, exist_ok=True)
    file = sessions / (args.session + ".json")
    with (sessions / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "start":
            start(root, file, args.branches)
        else:
            process(root, file, args)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Stopped: {error}")
