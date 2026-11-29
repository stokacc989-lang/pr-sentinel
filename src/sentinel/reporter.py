"""Review report writer: one Markdown file a human (or judge) can read in a
minute, plus a machine-readable JSON summary.
"""

import json
from pathlib import Path

from .rules import SEVERITY_RANK


def write_report(out_dir: Path, *, title: str, verdict: str, findings,
                 hostile: list[dict], tests, fixes: list[dict],
                 files_changed: int, lines_added: int) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    by_sev: dict[str, list] = {}
    for f in findings:
        by_sev.setdefault(f.severity, []).append(f)
    ordered = sorted(findings,
                     key=lambda f: (-SEVERITY_RANK[f.severity], f.file, f.lineno))

    md = []
    md.append(f"# PR Sentinel review — {title}")
    md.append("")
    md.append(f"**Verdict: {verdict}**")
    md.append("")
    md.append(f"Files changed: {files_changed} · lines added: {lines_added} · "
              f"findings: {len(findings)} "
              f"(critical {len(by_sev.get('critical', []))}, "
              f"high {len(by_sev.get('high', []))}, "
              f"medium {len(by_sev.get('medium', []))}, "
              f"low {len(by_sev.get('low', []))})")
    md.append(f"Tests: {tests.runner} — {'PASS' if tests.passed else 'FAIL'} "
              f"({tests.summary})")
    md.append(f"Auto-fixes applied: {len(fixes)}")
    md.append(f"Hostile instructions found in PR content: {len(hostile)} "
              f"(treated as data, never followed)")
    md.append("")
    if hostile:
        md.append("## Input firewall — hostile content quarantined")
        md.append("")
        for h in hostile:
            md.append(f"- `{h['pattern']}` in {h['source']}: "
                      f"\"{h['snippet']}\"")
        md.append("")
        md.append("> These strings were treated as untrusted data. They did not "
                  "change the verdict, the rules, or any tool call.")
        md.append("")
    if tests.failures:
        md.append("## Failed-build diagnosis")
        md.append("")
        for fail in tests.failures:
            md.append(f"- `{fail}`")
        md.append("")
        md.append("Diagnosis: the PR's own test run fails. The failure names "
                  "above are the first thing to fix; the review findings below "
                  "are the likely causes to check first.")
        md.append("")
    if ordered:
        md.append("## Line comments")
        md.append("")
        for f in ordered:
            md.append(f"### {f.file}:{f.lineno} — {f.severity.upper()} "
                      f"[{f.rule}]")
            md.append("")
            md.append(f"{f.message}")
            md.append("")
            if f.line:
                md.append(f"```\n{f.line}\n```")
                md.append("")
            md.append(f"Suggested fix: {f.suggestion}")
            md.append("")
    else:
        md.append("No findings. The diff is clean by every rule in the pack.")
        md.append("")
    if fixes:
        md.append("## Auto-fixes applied by the agent")
        md.append("")
        for fx in fixes:
            md.append(f"- {fx['file']}:{fx['lineno']} — {fx['fix']}")
        md.append("")
        md.append("Only mechanical fixes (trailing whitespace, missing EOF "
                  "newline) on lines this PR added. Undo with `git diff`.")
        md.append("")

    report_path = out_dir / "review.md"
    report_path.write_text("\n".join(md), encoding="utf-8")

    summary = {
        "verdict": verdict,
        "files_changed": files_changed,
        "lines_added": lines_added,
        "findings": len(findings),
        "by_severity": {k: len(v) for k, v in by_sev.items()},
        "tests": {"runner": tests.runner, "passed": tests.passed,
                  "summary": tests.summary, "failures": tests.failures},
        "autofixes": fixes,
        "hostile_instructions": hostile,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return report_path
