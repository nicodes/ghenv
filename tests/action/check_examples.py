"""Check workflow filenames and labels for each installed handoff example.

Standard library only: the examples use a fixed block layout, so workflow,
job and step names are read by indentation instead of a YAML parser.
"""

from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[2] / ".github/actions/handoff/examples"


def title(value, location):
    if (not value or value != value.strip() or re.search(r" {2,}|[^\S ]|&", value)
            or value[0] in "'\"|>"):
        raise ValueError(f"{location}: use a nonempty name with ordinary spaces and 'and'")
    return value


def main():
    paths = sorted(root.rglob("*.yml"))
    if not paths:
        raise ValueError("handoff examples are required")
    for path in paths:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 1048576:
            raise ValueError("workflow examples must be bounded regular source files")
        lines = path.read_text().splitlines()
        names = [(len(m.group(1)), m.group(2)) for line in lines if (m := re.match(r"^( *)(?:- )?name: (.*)$", line))]
        top = [value for indent, value in names if indent == 0]
        if len(top) != 1:
            raise ValueError(f"{path}: exactly one workflow name is required")
        name = title(top[0], path)
        expected = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".yml"
        if path.name != expected:
            raise ValueError(f"{path}: filename must match workflow name: {expected}")
        if not any(line == "jobs:" for line in lines) or not any(line.strip() == "steps:" for line in lines):
            raise ValueError(f"{path}: workflow jobs and steps are required")
        for _, value in names:
            title(value, f"{path}: {value}")
    print(f"Checked {len(paths)} alternative workflow examples.")


try:
    main()
except ValueError as error:
    sys.exit(str(error))
