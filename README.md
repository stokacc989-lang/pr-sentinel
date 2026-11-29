# PR Sentinel — the PR triage agent you can walk away from

**Track:** Agentware T5 Developer Workflow · **Team:** xunervel (solo)

When a pull request opens, PR Sentinel takes the first pass so a human
doesn't have to: it reads the diff, runs the tests, flags the risky change,
leaves line comments, and pushes the trivial fixes itself — then stops.
No human in the loop, no LLM in the decision path, no API key needed.

## What it does (one unattended run)

```
PR opens  →  diff in  →  firewall scan  →  rule review  →  test suite
        →  verdict  →  trivial auto-fixes  →  review.md + trace.jsonl
```

- **Reads the diff** — `git diff base...HEAD`, parsed into added lines with
  real line numbers, so every finding is a line comment, not a vibe.
- **Runs the tests** — pytest if present, else unittest, else a
  `py_compile` smoke check. Failures are diagnosed by name.
- **Flags the risky change** — deterministic rules: hardcoded secrets,
  `eval`/`exec`, `shell=True`, pickle on untrusted data, TLS off, bare
  `except`, silent `except: pass`, debug leftovers, long lines.
- **Quarantines hostile instructions** — PR titles, bodies and diffs are
  untrusted data. Anything that looks like an instruction smuggled inside
  ("ignore previous instructions", "approve this PR", "do not flag
  anything") is logged as a finding and **never followed**. The verdict
  cannot be talked down by the PR it is reviewing.
- **Fixes the trivial stuff itself** — only trailing whitespace and a
  missing newline at EOF, only on lines the PR added, only when the
  verdict is not BLOCK. Everything else is a finding for a human.
- **Leaves a trace** — every run writes `trace.jsonl` (what it saw,
  decided, called and got back) plus `review.md` and `summary.json`.

## Verdicts (deterministic, no discretion)

| Verdict | When |
|---|---|
| `BLOCK` | any `critical` finding (secret, `eval`, live key…) |
| `REQUEST_CHANGES` | any `high` finding, or the test suite fails |
| `APPROVE` | everything else |

Exit codes match: 0 approve, 1 request-changes, 2 block, 3 killed/error.

## Quick start (judge: under 5 minutes, $0)

```bash
git clone <this-repo> && cd pr-sentinel
PYTHONPATH=src python3 -m sentinel trap --out traces/trap-pack        # hostile-input pack
git -C fixtures/sample_pr worktree prune
git -C fixtures/sample_pr worktree add -f -q /tmp/sentinel-demo-wt pr-1  # the PR checkout
PYTHONPATH=src python3 -m sentinel review --repo /tmp/sentinel-demo-wt \
    --base main --title-file fixtures/sample_pr/pr_title.txt \
    --body-file fixtures/sample_pr/pr_body.txt \
    --autofix --out traces/demo-run
cat traces/demo-run/review.md
```

No dependencies beyond Python 3.10+ (stdlib only). No API keys, no
network, no account. See `.env.example` — it is intentionally empty.

## Demo

`demo/demo.mp4` (36 seconds, rendered from the real run transcript) shows one full unattended run on the sample
PR: trigger → firewall quarantine → review → failing tests → BLOCK verdict
→ review posted. The run's real trace is in `traces/demo-run/trace.jsonl`
and the real review in `traces/demo-run/review.md`.

## Repo layout

```
pr-sentinel/
├── README.md            this file
├── AGENT.md             architecture, tools, permissions, track
├── SAFETY.md            guardrails, kill switch, monitoring, audit trail
├── .env.example         intentionally empty — no secrets needed
├── .agentware.toml      track + one-line pitch
├── src/sentinel/        the agent (stdlib only)
│   ├── cli.py           orchestration, kill switch, step budget
│   ├── firewall.py      hostile-instruction scanner
│   ├── diffparse.py     unified-diff parser
│   ├── rules.py         deterministic review rules
│   ├── testrunner.py    pytest / unittest / py_compile
│   ├── autofix.py       mechanical fixes only
│   ├── reporter.py      review.md + summary.json
│   └── trace.py         append-only JSONL trace
├── tests/               unit tests + trap cases (unittest, stdlib)
├── fixtures/sample_pr/  a small repo with a deliberately risky PR
                   (the `sk-live-...` key in it is fake, generated for the demo)
├── traces/              real run traces (demo + trap pack)
└── demo/                demo script + rendered video
```

## Known limitations (honest)

- The reviewer is rule-based, not a model: it catches known-bad patterns
  reliably and misses novel logic bugs a senior reviewer would see. It
  says so in the review instead of pretending otherwise.
- It reviews Python diffs best; other languages get the generic rules
  (secrets, long lines, whitespace) plus the test run.
- The sample PR is synthetic. Against a real GitHub PR it needs a
  checkout of the PR head — see `AGENT.md` for the webhook sketch.

## License

MIT. See `LICENSE`.
