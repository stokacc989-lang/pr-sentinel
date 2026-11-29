"""Trivial auto-fixes only. The agent may fix exactly two mechanical issues,
and only on lines the PR itself added:

* trailing whitespace
* missing newline at end of file

Anything else is reported as a finding for a human. Every fix is logged in
the trace and listed in the review, so a judge can see precisely what the
agent changed — and undo it with `git diff`.
"""

from pathlib import Path


def apply_autofix(repo: Path, added_by_file: dict[str, list[int]]) -> list[dict]:
    """Apply mechanical fixes to added lines. Returns a list of fix records."""
    fixes: list[dict] = []
    for rel, linenos in added_by_file.items():
        path = Path(repo) / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = text.splitlines(keepends=True)
        changed = False
        for ln in linenos:
            idx = ln - 1
            if 0 <= idx < len(lines):
                orig = lines[idx]
                body = orig.rstrip("\r\n")
                stripped = body.rstrip(" \t")
                had_trailing_ws = stripped != body
                is_last = idx == len(lines) - 1
                has_nl = orig.endswith("\n")
                new = stripped + ("\n" if (has_nl or is_last) else "")
                if new != orig:
                    lines[idx] = new
                    changed = True
                    if had_trailing_ws:
                        fixes.append({"file": rel, "lineno": ln,
                                      "fix": "trailing-whitespace"})
                    if is_last and not has_nl:
                        fixes.append({"file": rel, "lineno": ln,
                                      "fix": "missing-newline-eof"})
        if changed:
            path.write_text("".join(lines), encoding="utf-8")
    return fixes
