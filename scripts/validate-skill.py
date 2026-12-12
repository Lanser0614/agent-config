"""Validate skill metadata, local Markdown links and pinned upstream licenses."""
import re
import sys
from itertools import takewhile
from pathlib import Path

import yaml


def validate_links(file):
    fence = None
    for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            token = marker[1]
            if fence is None:
                fence = token
            elif token.startswith(fence):
                fence = None
            continue
        if fence:
            continue
        for target in re.findall(r"\]\(([^()\s]+)\)", line):
            if re.match(r"([a-z][a-z0-9+.-]*:|/|#)", target, re.I):
                continue
            path = re.split(r"[?#]", target, 1)[0]
            if not (file.parent / path).exists():
                raise ValueError(f"{file}:{number}: broken local link {target}")


SOURCE = re.compile(
    r"^\|\s*\[[^\]]+\]\((https://github\.com/[^/\s)]+/[^/\s)]+)\)\s*"
    r"\|\s*\[([a-f0-9]{40})\]\(\1/commit/\2\)\s*"
    r"\|\s*\[[^\]]+\]\((licenses/[^/\s)]+)\)\s*\|"
)


def validate_sources(file):
    validate_links(file)
    lines = iter(file.read_text(encoding="utf-8").splitlines())
    for line in lines:
        if line.startswith("| Репозиторий | Ревизия | Лицензия |"):
            break
    next(lines, None)
    rows = list(takewhile(lambda line: line.startswith("|"), lines))
    if not rows:
        raise ValueError("no pinned adaptation sources")
    for row in rows:
        match = SOURCE.match(row)
        if not match:
            raise ValueError(f"invalid revision or license reference: {row.split('|')[1].strip()}")
        if not (file.parent / match[3]).is_file():
            raise ValueError(f"license must be a file: {match[3]}")


def validate_skill(directory):
    text = (directory / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)^---(?:\n|\Z)", text, re.M | re.S)
    if not match:
        raise ValueError("missing frontmatter delimiters")
    # Inspect the nodes before safe_load collapses duplicate mapping keys.
    node = yaml.compose(match[1], Loader=yaml.SafeLoader)
    if not isinstance(node, yaml.MappingNode):
        raise ValueError("frontmatter must be a YAML mapping")
    keys = set()
    for key, _ in node.value:
        if not isinstance(key, yaml.ScalarNode):
            raise ValueError("frontmatter keys must be scalar")
        if key.value in keys:
            raise ValueError("duplicate YAML keys")
        keys.add(key.value)
    fields = yaml.safe_load(match[1])
    name = directory.name
    if fields.get("name") != name or len(name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise ValueError("invalid skill name or directory mismatch")
    description = fields.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        raise ValueError("description must be a nonempty string of at most 1024 characters")
    for file in directory.rglob("*.md"):
        validate_links(file)


def main(args):
    if args[:1] == ["--links"] and len(args) > 1:
        for file in args[1:]:
            validate_links(Path(file))
    elif args[:1] == ["--sources"] and len(args) == 2:
        validate_sources(Path(args[1]))
    elif len(args) == 1 and not args[0].startswith("--"):
        validate_skill(Path(args[0]))
    else:
        raise ValueError("expected SKILL_DIR, --sources FILE or --links FILE...")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, yaml.YAMLError, ValueError) as error:
        print(f"{sys.argv[1] if len(sys.argv) > 1 else sys.argv[0]}: {str(error).splitlines()[0]}", file=sys.stderr)
        sys.exit(1)
