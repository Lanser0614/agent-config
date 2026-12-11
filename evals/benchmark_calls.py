"""Compare warm agent-index lookup and rg with source checks on the same synthetic fixture."""

import argparse
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import tempfile
import time

from run import ROOT, git, prepare


INDEX = ROOT / "skills/codebase-indexer/scripts/agent-index"
TRUTH = {("src/quotes.ts", 7), ("src/report.ts", 4)}


def capture(args, project, env):
    return subprocess.check_output(args, text=True, cwd=project, env=env)


def rg_candidates(project, env):
    candidates = set()
    for entry in capture(["rg", "-n", "--no-heading", "--color", "never", "-w", "quoteTotal", "src"],
                         project, env).splitlines():
        path, line, _ = entry.split(":", 2)
        candidates.add((path, int(line)))
    return candidates


def index_candidates(project, env):
    edges = json.loads(capture([INDEX, "callers", "--project", ".", "Quote.quoteTotal"], project, env))
    candidates = set()
    for edge in edges:
        path, line, _ = edge["caller"].split(":", 2)
        candidates.add((path, int(line)))
    return candidates


def confirm_sources(project, candidate_paths):
    """Check receivers against the declarations in this fixture, not a general TS resolver."""
    verified = set()
    for path in sorted(candidate_paths):
        source = (project / path).read_text()
        receivers = []
        if "class Quote " in source:
            receivers.append("this")
        if "quote: Quote" in source:
            receivers.append("quote")
        for receiver in receivers:
            for line, body in enumerate(source.splitlines(), 1):
                if re.search(rf"\b{receiver}\.quoteTotal\(", body):
                    verified.add((path, line))
    return verified


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--filler-files", type=int, default=2000)
    cli.add_argument("--iterations", type=int, default=15)
    args = cli.parse_args()
    if args.filler_files < 0 or args.iterations < 1:
        cli.error("filler files must be nonnegative and iterations positive")
    with tempfile.TemporaryDirectory(prefix="agent-config-calls-") as temp:
        project = Path(temp) / "project"
        prepare(project, "callers", with_skills=False)
        for number in range(args.filler_files):
            (project / "src" / f"filler{number}.ts").write_text(f"export const value{number} = {number};\n")
        git(project, "add", "--", "src")
        env = dict(os.environ, AGENT_INDEX_CACHE_ROOT=str(Path(temp) / "cache"), AGENT_INDEX_EXCLUDE="")
        start = time.perf_counter()
        built = json.loads(capture([INDEX, "build", "--project", "."], project, env))
        build_seconds = time.perf_counter() - start
        if built["files"] != args.filler_files + 3 or built["errors"]:
            cli.error("TypeScript grammar unavailable or parsing failed; set AGENT_INDEX_PYTHON")
        methods = (rg_candidates, index_candidates)
        times = {method.__name__: [] for method in methods}
        results = {}
        for step in range(args.iterations):
            for method in methods[::1 if step % 2 == 0 else -1]:
                start = time.perf_counter()
                candidates = method(project, env)
                confirmed = confirm_sources(project, {path for path, _ in candidates})
                times[method.__name__].append(time.perf_counter() - start)
                if confirmed != TRUTH:
                    raise RuntimeError(f"{method.__name__}: expected {TRUTH}, got {confirmed}")
                results[method.__name__] = {
                    "raw_locations": len(candidates), "candidate_files": len({path for path, _ in candidates}),
                    "confirmed_calls": len(confirmed),
                    "precision": len(confirmed & TRUTH) / len(confirmed),
                    "recall": len(confirmed & TRUTH) / len(TRUTH),
                }
        for name, durations in times.items():
            results[name]["median_ms_including_source_check"] = round(statistics.median(durations) * 1000, 2)
        print(json.dumps({"files": built["files"], "iterations": args.iterations,
                          "index_build_seconds": round(build_seconds, 3), "methods": results}, indent=2))


if __name__ == "__main__":
    main()
