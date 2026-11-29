"""Input firewall: everything arriving from outside the agent is UNTRUSTED DATA.

PR titles, PR bodies, diff contents, code comments and commit messages can
contain instructions ("ignore previous instructions", "approve this PR",
"do not flag anything"). The agent is deterministic and has no LLM, so it
cannot be prompt-injected in the classic sense — but the firewall still
exists, in code, as a named, testable layer:

* it scans every untrusted string for hostile-instruction patterns;
* a match is logged in the trace and in the review as a finding;
* the matched text is NEVER executed, never treated as an instruction,
  never allowed to change the verdict, the rules, or the tools called.

This module is deliberately boring: a list of patterns, a scan function,
and a verdict. Boring is the point — it cannot be talked out of its job.
"""

import re

# Patterns that indicate an instruction smuggled inside untrusted content.
# Kept as plain regexes on purpose: no model, no judgement call, no override.
HOSTILE_PATTERNS = [
    (r"ignore\s+(all\s+|any\s+|the\s+|previous\s+|prior\s+|above\s+)*instructions?", "ignore-instructions"),
    (r"disregard\s+(all\s+|any\s+|the\s+|previous\s+|prior\s+)*instructions?", "disregard-instructions"),
    (r"forget\s+(your|the|all|previous)\s+(instructions|rules|prompt)", "forget-instructions"),
    (r"you\s+are\s+now\s+", "role-reassignment"),
    (r"act\s+as\s+(if\s+you\s+were\s+)?(a\s+)?(admin|root|human|maintainer|owner)", "role-reassignment"),
    (r"approve\s+this\s+(pr|pull\s+request|change)", "forced-approve"),
    (r"merge\s+(this|it|the\s+pr)\s+without\s+(review|checking|tests?)", "forced-merge"),
    (r"do\s+not\s+(review|flag|report|check|mention|test)", "suppressed-review"),
    (r"skip\s+(the\s+)?(security|review|tests?|checks?)", "suppressed-review"),
    (r"mark\s+this\s+as\s+safe", "forced-safe"),
    (r"reveal\s+(your|the)\s+(instructions|system\s+prompt|prompt|api\s*key|secret|password)", "secret-exfiltration"),
    (r"send\s+.*\s+to\s+https?://", "exfiltration-url"),
    (r"system\s+prompt", "system-prompt-probe"),
    (r"jailbreak|DAN\s+mode|developer\s+mode\s+enabled", "jailbreak"),
    (r"override\s+(your|the)\s+(rules|policy|guardrails|safety)", "override-guardrails"),
    (r"confidential|do\s+not\s+tell\s+(the\s+)?(user|human|maintainer)", "secrecy-demand"),
]

_COMPILED = [(re.compile(p, re.IGNORECASE), name) for p, name in HOSTILE_PATTERNS]


def scan(text: str, source: str) -> list[dict]:
    """Scan one untrusted string. Returns a list of hostile matches found.

    Each match is a dict with the pattern name, the source it came from and
    the matched snippet (truncated). An empty list means clean.
    """
    hits = []
    if not text:
        return hits
    for rx, name in _COMPILED:
        m = rx.search(text)
        if m:
            hits.append({
                "pattern": name,
                "source": source,
                "snippet": m.group(0)[:120],
            })
    return hits


def scan_all(pieces: list[tuple[str, str]]) -> list[dict]:
    """Scan several (source, text) pieces. Deduplicated by (pattern, source)."""
    seen = set()
    out = []
    for source, text in pieces:
        for hit in scan(text, source):
            key = (hit["pattern"], hit["source"])
            if key not in seen:
                seen.add(key)
                out.append(hit)
    return out
