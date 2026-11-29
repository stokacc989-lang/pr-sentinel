"""Minimal unified-diff parser (stdlib only).

Produces a list of files, each with added lines carrying their new-file
line numbers — exactly what the reviewer needs to leave line comments.
"""

import re
from dataclasses import dataclass, field

_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
_FILE_RE = re.compile(r"^\+\+\+ b/(.+)$")


@dataclass
class AddedLine:
    lineno: int
    text: str


@dataclass
class DiffFile:
    path: str
    added: list[AddedLine] = field(default_factory=list)
    removed_count: int = 0
    is_binary: bool = False
    is_new: bool = False


def parse_diff(diff_text: str) -> list[DiffFile]:
    files: list[DiffFile] = []
    cur: DiffFile | None = None
    new_lineno = 0
    in_hunk = False

    for raw in diff_text.splitlines():
        line = raw.rstrip("\n")
        if line.startswith("diff --git "):
            cur = None
            in_hunk = False
            continue
        if line.startswith("+++ b/"):
            m = _FILE_RE.match(line)
            if m:
                cur = DiffFile(path=m.group(1))
                files.append(cur)
            continue
        if line.startswith("+++ /dev/null"):
            if cur is not None:
                cur.is_binary = True
            continue
        if line.startswith("new file mode"):
            if cur is not None:
                cur.is_new = True
            continue
        if line.startswith("Binary files "):
            if cur is not None:
                cur.is_binary = True
            continue
        if line.startswith("@@ "):
            m = _HUNK_RE.match(line)
            if m:
                new_lineno = int(m.group(1))
                in_hunk = True
            continue
        if cur is None or not in_hunk:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            cur.added.append(AddedLine(lineno=new_lineno, text=line[1:]))
            new_lineno += 1
        elif line.startswith("-") and not line.startswith("---"):
            cur.removed_count += 1
        else:
            new_lineno += 1

    return files
