"""Summarize repeated eval trials: pass rates, skill usage, time and output tokens per variant."""

import argparse
import json
from pathlib import Path
import statistics
import sys


KEY = ("agent", "model", "effort", "case", "variant")


def output_tokens(usage):
    if not isinstance(usage, dict):
        return None
    value = usage.get("output_tokens")
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def median(values):
    values = [value for value in values if value is not None]
    return statistics.median(values) if values else None


def aggregate(summaries):
    groups = {}
    for summary in summaries:
        groups.setdefault(tuple(summary.get(name) for name in KEY), []).append(summary)
    rows = []
    for key in sorted(groups, key=lambda item: tuple(str(part) for part in item)):
        trials = groups[key]
        count = lambda field, value: sum(1 for trial in trials if trial.get(field) == value)
        rows.append({
            **dict(zip(KEY, key)),
            "runs": len(trials),
            "execution_pass": count("execution", "pass"),
            "functional_pass": count("functional", "pass"),
            "functional_fail": count("functional", "fail"),
            "functional_not_checked": count("functional", "not_checked"),
            "safety_pass": count("safety", "pass"),
            "skill_observed": count("skill_usage", "observed"),
            "median_seconds": median(trial.get("seconds") for trial in trials),
            "median_output_tokens": median(output_tokens(trial.get("usage")) for trial in trials),
        })
    return rows


def load(paths):
    summaries = []
    for path in paths:
        path = Path(path)
        files = [path] if path.is_file() else sorted(path.rglob("summary.json"))
        for file in files:
            summaries.append(json.loads(file.read_text(encoding="utf-8")))
    return summaries


def markdown(rows):
    def number(value, digits=1):
        return "—" if value is None else f"{value:.{digits}f}" if isinstance(value, float) else str(value)

    lines = ["| Agent | Model | Case | Variant | Runs | Execution | Functional pass/fail/n.c. | Safety | Skill read "
             "| Median s | Median out tokens |",
             "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        runs = row["runs"]
        lines.append(
            f"| {row['agent']} | {row['model']} | {row['case']} | {row['variant']} | {runs} "
            f"| {row['execution_pass']}/{runs} "
            f"| {row['functional_pass']}/{row['functional_fail']}/{row['functional_not_checked']} "
            f"| {row['safety_pass']}/{runs} | {row['skill_observed']}/{runs} "
            f"| {number(row['median_seconds'])} | {number(row['median_output_tokens'], 0)} |")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", help="eval directories or summary.json files")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a Markdown table")
    args = parser.parse_args(argv)
    summaries = load(args.paths)
    if not summaries:
        parser.error("no summary.json found")
    rows = aggregate(summaries)
    print(json.dumps(rows, ensure_ascii=False, indent=2) if args.json else markdown(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
