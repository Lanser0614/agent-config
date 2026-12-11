"""Read Git working-tree source and publish private, immutable index snapshots."""

import argparse
from collections import defaultdict
from contextlib import contextmanager
import errno
import fcntl
from fnmatch import fnmatchcase
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

from parsers import GRAMMARS, available_parsers

SCHEMA = 2
MAX_BYTES = 2 * 1024 * 1024
FILES = ("metadata.json", "ast_manifest.json", "dependency_graph.json", "symbol_graph.json", "signatures.md")
BLOCKED = set("""
.git .hg .svn vendor node_modules build dist target coverage .coverage .nyc_output
.cache .context_cache .gradle .venv venv __pycache__ generated logs cache caches
.idea .vscode .agents .claude .codex .opencode storage fixtures dumps backups secrets credentials
""".split())
SENSITIVE_NAME = re.compile(
    r"(?:^|[._-])(?:env|credentials?|secrets?|passwords?|id_rsa|id_ed25519|private[-_]?key|dump|generated)(?:[._-]|$)",
    re.I,
)
SENSITIVE_CONTENT = re.compile(
    rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|@generated\b|\b(?:DO NOT EDIT|Code generated)\b|"
    rb"""\b(?:api[_-]?key|password|secret|token)\s*[:=]\s*["'][^"'\r\n]{8}""",
    re.I,
)


def git(project, *args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(project), *args],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
    )
    if result.returncode:
        raise ValueError("Git could not read the selected working tree")
    return result.stdout


def cache_root():
    return Path(os.environ.get("AGENT_INDEX_CACHE_ROOT", Path.home() / ".cache/agent-config")).expanduser().absolute()


def permitted(path, suffixes, excludes):
    return (path.suffix in suffixes
            and all(part.lower() not in BLOCKED and not SENSITIVE_NAME.search(part) for part in path.parts)
            and not any(fnmatchcase(path.as_posix(), glob) for glob in excludes))


@contextmanager
def open_source(root, relative):
    # Open all components without following symlinks, including after a concurrent rename.
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in relative.parts[:-1]:
            directory = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = directory
        src = os.open(relative.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(src, "rb") as stream:
            yield stream
    finally:
        os.close(fd)


def scan(root, parsers, excludes, previous, refresh):
    records = {}
    parsed = reused = 0
    # List tracked files and unignored working files. Also honor ignores added for tracked paths.
    entries = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    ignored = git(root, "ls-files", "-z", "--cached", "--ignored", "--exclude-standard")
    for encoded in sorted(set(entries.split(b"\0")) - set(ignored.split(b"\0")) - {b""}):
        path = Path(os.fsdecode(encoded))
        if (path.is_absolute() or ".." in path.parts or not permitted(path, parsers, excludes)
                or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in str(path))):
            continue
        try:
            with open_source(root, path) as stream:
                file_stat = os.fstat(stream.fileno())
                if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_size > MAX_BYTES:
                    continue
                data = stream.read(MAX_BYTES + 1)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as error:
            if error.errno == errno.ELOOP:
                continue
            raise
        if len(data) > MAX_BYTES or b"\0" in data or SENSITIVE_CONTENT.search(data):
            continue
        digest = hashlib.sha256(data).hexdigest()
        key = path.as_posix()
        old = previous.get(key)
        if old and old["hash"] == digest:
            records[key] = old
            reused += 1
        else:
            records[key] = {"hash": digest}
            if refresh:
                records[key].update(parsers[path.suffix](data))
                parsed += 1
    return records, parsed, reused


def private_directory(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError(f"Cache directory requires owner-only permissions: {path}")


def existing_private(path):
    if path.exists() or path.is_symlink():
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError(f"Cache directory requires owner-only permissions: {path}")


@contextmanager
def locked(directory, key):
    lock = directory / (key + ".lock")
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Cache lock requires a private regular file")
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def snapshot_path(directory, key):
    pointer = directory / key
    if not pointer.is_symlink():
        if pointer.exists():
            raise ValueError("Cache pointer is not an index symlink")
        return None
    target = os.readlink(pointer)
    if not re.fullmatch(re.escape(key) + r"\.[a-zA-Z0-9_]{8}", target):
        raise ValueError("Invalid index snapshot pointer")
    snapshot = directory / target
    existing_private(snapshot)
    return snapshot


def load_snapshot(path, key, versions, excludes):
    if path is None:
        return None
    try:
        meta = json.loads((path / FILES[0]).read_bytes())
        if meta["schema"] != SCHEMA or meta["repository_id"] != key or meta["parsers"] != versions or meta["excludes"] != excludes:
            return None
        payloads = {}
        for name in FILES[1:]:
            payload = (path / name).read_bytes()
            if hashlib.sha256(payload).hexdigest() != meta["checksums"][name]:
                return None
            payloads[name] = payload
        return tuple(json.loads(payloads[name]) for name in FILES[1:4])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def graphs(records):
    modules = defaultdict(set)
    symbols = []
    names = defaultdict(list)
    for path, record in records.items():
        stem = Path(path).with_suffix("")
        parts = stem.parts[:-1] if stem.name == "__init__" else stem.parts
        modules[".".join(parts)].add(path)
        if record["package"]:
            modules[record["package"].replace("\\", ".")].add(path)
        for symbol in record["symbols"]:
            symbol = dict(symbol, file=path, id=f"{path}:{symbol['line']}:{symbol['qualified']}")
            symbols.append(symbol)
            names[symbol["name"]].append(symbol["id"])
            modules[symbol["qualified"].replace("\\", ".")].add(path)

    dependencies = []
    for path, record in records.items():
        for source in sorted(set(record["imports"])):
            if source.startswith("./") or source.startswith("../"):
                module = os.path.normpath(str(Path(path).parent / source)).replace("/", ".")
            elif source.startswith("."):
                level = len(source) - len(source.lstrip("."))
                parts = Path(path).parts[:-level]
                module = ".".join([*parts, source.lstrip(".")]).rstrip(".")
            else:
                module = source.replace("\\", ".")
            dependencies.append({"file": path, "import": source,
                                 "candidates": sorted(modules[module] - {path})})
    edges = [{"caller": symbol["id"], "name": name, "candidates": names.get(name, [])}
             for symbol in symbols for name in sorted(set(symbol["calls"]))]
    entry_points = [symbol["id"] for symbol in symbols
                    if symbol["name"] == "main" and symbol["kind"] in {"function", "method"}]
    return dependencies, {"symbols": symbols, "calls": edges,
                          "entry_point_candidates": entry_points}


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=True, indent=2) + "\n").encode()


def publish(directory, key, previous, records, dependencies, symbols, config):
    signatures = ["# Signatures", ""]
    for symbol in symbols["symbols"]:
        params = ", ".join(" ".join(filter(None, (p["name"], p["type"])))
                           for p in symbol["parameters"])
        signatures.append(f"- {symbol['qualified']}({params})"
                          + (f" → {symbol['returns']}" if symbol["returns"] else "")
                          + f" — {symbol['file']}:{symbol['line']}")
    payloads = dict(zip(FILES[1:], (
        json_bytes(records), json_bytes(dependencies), json_bytes(symbols),
        ("\n".join(signatures) + "\n").encode(),
    )))
    config["checksums"] = {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()}
    payloads[FILES[0]] = json_bytes(config)
    staging = Path(tempfile.mkdtemp(dir=directory, prefix=key + "."))
    link = staging.with_name(staging.name + ".link")
    try:
        for name, payload in payloads.items():
            with (staging / name).open("xb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
        link.symlink_to(staging.name)
        link.replace(directory / key)
    finally:
        link.unlink(missing_ok=True)
        if snapshot_path(directory, key) != staging:
            shutil.rmtree(staging)
    if previous and previous.exists():
        shutil.rmtree(previous)


def doctor(parsers, versions):
    root = cache_root()
    existing_private(root)
    existing_private(root / "projects")
    print(json.dumps({"schema": SCHEMA, "cache": str(root / "projects"),
                      "available_extensions": sorted(parsers), "parsers": versions,
                      "missing_optional_extensions": sorted(GRAMMARS.keys() - parsers.keys())}))


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for command in ("build", "update", "status", "find", "callers", "callees", "dependencies", "clear"):
        sub = commands.add_parser(command)
        sub.add_argument("--project", required=True, type=Path)
        if command != "clear":
            sub.add_argument("--exclude", action="append", default=[], metavar="GLOB")
        if command in {"find", "callers", "callees"}:
            sub.add_argument("query")
    diagnostics = commands.add_parser("doctor")
    diagnostics.add_argument("--require-parsers", action="store_true",
                             help="fail if any optional grammar cannot be loaded")
    args = cli.parse_args()
    parsers, versions = available_parsers()
    if args.command == "doctor":
        if args.require_parsers:
            missing = sorted({f"tree-sitter-{language}" for ext, (language, _) in GRAMMARS.items()
                              if ext not in parsers})
            if missing:
                raise ValueError("Parser dependencies missing or incompatible: tree-sitter and "
                                 + ", ".join(missing) + ". See requirements.txt.")
        doctor(parsers, versions)
        return 0

    # rev-parse prints a trailing newline, including when the path contains embedded newlines.
    root = Path(os.fsdecode(git(args.project.resolve(strict=True), "rev-parse", "--show-toplevel")[:-1])).resolve()
    base = cache_root()
    directory = base / "projects"
    for forbidden in (root, Path(__file__).resolve().parents[3]):
        if base.resolve().is_relative_to(forbidden):
            raise ValueError("Cache must be outside the indexed repository and agent-config")
    key = hashlib.sha256(os.fsencode(root)).hexdigest()
    command = args.command
    if command in {"build", "update"}:
        private_directory(base)
        private_directory(directory)
    else:
        existing_private(base)
        existing_private(directory)
        if not directory.exists():
            if command in {"status", "clear"}:
                print("missing")
                return 0
            raise ValueError("Index missing. Run update.")
    with locked(directory, key):
        snapshot = snapshot_path(directory, key)
        if command == "clear":
            if snapshot:
                (directory / key).unlink()
                if snapshot.exists():
                    shutil.rmtree(snapshot)
            print("cleared" if snapshot else "missing")
            return 0
        excludes = sorted(set(args.exclude) | set(filter(None, os.environ.get("AGENT_INDEX_EXCLUDE", "").splitlines())))
        cached = load_snapshot(snapshot, key, versions, excludes)
        previous = cached[0] if cached else {}
        if command in {"build", "update", "status"}:
            if command == "status" and not cached:
                print("missing" if not snapshot else "stale or corrupt")
                return 0
            records, parsed, reused = scan(root, parsers, excludes, previous if command != "build" else {},
                                           command != "status")
            if command == "status":
                print("current" if previous == records else "stale")
                return 0
            if previous != records or not cached or command == "build":
                dependencies, symbols = graphs(records)
                publish(directory, key, snapshot, records, dependencies, symbols,
                        dict(schema=SCHEMA, repository_id=key, parsers=versions, excludes=excludes))
            print(json.dumps(dict(files=len(records), parsed=parsed, reused=reused,
                                  errors=sum(record["error"] for record in records.values()))))
            return 0

        if not cached:
            raise ValueError("Index missing, stale configuration or corrupt. Run update.")
        _, dependencies, graph = cached
        if command == "dependencies":
            result = dependencies
        else:
            matches = [symbol for symbol in graph["symbols"]
                       if args.query.casefold() in symbol["qualified"].casefold()]
            ids = {symbol["id"] for symbol in matches}
            if command == "find":
                result = matches
            elif command == "callers":
                result = [edge for edge in graph["calls"] if ids.intersection(edge["candidates"])
                          or (not ids and edge["name"] == args.query)]
            else:
                result = [edge for edge in graph["calls"] if edge["caller"] in ids]
        print(json_bytes(result).decode(), end="")
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        sys.exit(f"agent-index: {exc}")
