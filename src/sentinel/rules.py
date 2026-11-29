"""Rule-based static review of added lines.

No model, no judgement call: each rule is a regex + a severity + a fixed
message and a suggested fix. Rules only ever READ the diff; they never
execute code from it.
"""

import re
from dataclasses import dataclass

SEVERITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1}


@dataclass
class Finding:
    file: str
    lineno: int
    severity: str  # critical | high | medium | low
    rule: str
    message: str
    suggestion: str
    line: str = ""


# (regex, severity, rule id, message, suggestion)
RULES = [
    # --- secrets: never commit these ---
    (r"(?i)(aws_access_key_id|AKIA[0-9A-Z]{16})", "critical", "secret-aws-key",
     "Possible AWS access key in added code.",
     "Remove the key, rotate it, and load it from the environment instead."),
    (r"(?i)(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})", "critical", "secret-github-token",
     "Possible GitHub token in added code.",
     "Revoke the token and read it from the environment at runtime."),
    (r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "critical", "secret-private-key",
     "Private key material in added code.",
     "Remove the key from the repo and from git history; use a secret store."),
    (r"(?i)(api[_-]?key|secret|passwd|password)\s*=\s*['\"][^'\"]{8,}['\"]", "critical", "secret-hardcoded",
     "Hardcoded credential in added code.",
     "Move the credential to an environment variable or secret manager."),
    (r"(?i)sk-(live|prod)-[A-Za-z0-9]{8,}", "critical", "secret-live-key",
     "Possible live service key in added code.",
     "Revoke it and stop committing live keys."),
    # --- dangerous execution ---
    (r"\beval\s*\(", "critical", "danger-eval",
     "eval() executes arbitrary code from a string.",
     "Parse the input instead of evaluating it (ast.literal_eval, json, a parser)."),
    (r"\bexec\s*\(", "critical", "danger-exec",
     "exec() executes arbitrary code from a string.",
     "Replace with an explicit code path; never exec() untrusted input."),
    (r"os\.system\s*\(", "high", "danger-os-system",
     "os.system() runs a shell command.",
     "Use subprocess.run() with an argument list and no shell."),
    (r"subprocess\.\w+\(.*shell\s*=\s*True", "high", "danger-shell-true",
     "subprocess with shell=True.",
     "Pass an argument list with shell=False."),
    (r"pickle\.loads?\s*\(", "high", "danger-pickle",
     "pickle.load(s) can execute arbitrary code during unpickling.",
     "Use json or another safe format for untrusted data."),
    (r"requests\.\w+\(.*verify\s*=\s*False", "high", "danger-tls-off",
     "TLS verification disabled.",
     "Keep verify=True; fix the certificate instead of disabling the check."),
    (r"(?i)debug\s*=\s*True", "medium", "debug-true",
     "Debug mode enabled in added code.",
     "Make sure debug stays off outside local development."),
    # --- correctness / hygiene ---
    (r"except\s*:\s*$", "high", "bare-except",
     "Bare except: swallows KeyboardInterrupt and SystemExit too.",
     "Catch the specific exception you expect."),
    (r"except\s+Exception\s*:\s*pass\s*$", "high", "silent-except-pass",
     "Exception silently swallowed with pass.",
     "Log the error or handle it explicitly; never swallow it silently."),
    (r"(?i)\bTODO\b|\bFIXME\b|\bXXX\b", "medium", "todo-left",
     "TODO/FIXME left in new code.",
     "Resolve it or file a tracked issue before merging."),
    (r"print\s*\(", "low", "debug-print",
     "print() left in new code.",
     "Use logging so output is levelled and searchable."),
    (r"\bTODO\b.*(password|secret|key|token)", "critical", "todo-secret",
     "TODO mentioning a credential.",
     "Do not plan credential handling in a comment; handle it now."),
]

_COMPILED = [(re.compile(p), sev, rid, msg, sug) for p, sev, rid, msg, sug in RULES]


def review_file(path: str, added_lines) -> list[Finding]:
    """Run all rules over the added lines of one file."""
    findings: list[Finding] = []
    for al in added_lines:
        for rx, sev, rid, msg, sug in _COMPILED:
            if rx.search(al.text):
                findings.append(Finding(
                    file=path, lineno=al.lineno, severity=sev, rule=rid,
                    message=msg, suggestion=sug, line=al.text[:200],
                ))
        # line-length rule (no regex needed)
        if len(al.text) > 120:
            findings.append(Finding(
                file=path, lineno=al.lineno, severity="low", rule="long-line",
                message=f"Line is {len(al.text)} chars (limit 120).",
                suggestion="Split the line for readability.", line=al.text[:200],
            ))
        # trailing whitespace (also the autofix target)
        if al.text != al.text.rstrip(" \t"):
            findings.append(Finding(
                file=path, lineno=al.lineno, severity="low", rule="trailing-whitespace",
                message="Trailing whitespace.",
                suggestion="Trim trailing spaces (the agent can fix this itself).",
                line=al.text[:200],
            ))
    return findings


def verdict(findings: list[Finding], tests_failed: bool) -> str:
    """BLOCK on any critical; REQUEST_CHANGES on high findings or test
    failures; APPROVE otherwise. Deterministic, no discretion."""
    if any(f.severity == "critical" for f in findings):
        return "BLOCK"
    if tests_failed or any(f.severity == "high" for f in findings):
        return "REQUEST_CHANGES"
    return "APPROVE"
