# AGENT.md — PR Sentinel

## What it is

A deterministic PR triage agent for the **Developer Workflow** track
(T5). Trigger: a pull request opens. Job: first pass on the PR — read the
diff, run the tests, flag the risky change, leave line comments, push the
trivial fixes. Then stop.

## Model

**None.** There is no LLM in the decision path, by design. Every decision
is a regex, a comparison, or a test result. This is the honest answer to
the hackathon's core threat model: an agent that reads untrusted outside
content (PR titles, bodies, diffs, comments) must not be instructable by
that content. A rule engine cannot be prompt-injected; a firewall module
still scans for smuggled instructions and quarantines them, so the
defense is visible and testable rather than assumed.

Name what was used: Python 3.10+ standard library only. No model, no
framework, no hosted API, no cost per run.

## Architecture

```
CLI (cli.py) — orchestration, kill switch, step budget
 ├── ingest     git diff base...HEAD, or --diff file
 ├── firewall   scan title/body/diff for hostile instructions
 ├── diffparse  unified diff -> files + added lines w/ line numbers
 ├── rules      deterministic findings (critical/high/medium/low)
 ├── testrunner pytest -> unittest -> py_compile, timeout 120s
 ├── decide     BLOCK / REQUEST_CHANGES / APPROVE (fixed table)
 ├── autofix    trailing whitespace + EOF newline, added lines only
 └── reporter   review.md + summary.json ; trace.py -> trace.jsonl
```

## Tools (what the agent may call)

| Tool | What it does | Destructive? |
|---|---|---|
| `git diff base...HEAD` | reads the PR diff | no |
| `python -m pytest -q` / `unittest` / `py_compile` | runs the repo's own tests | no (read-only run) |
| file writes in `--out` | review, summary, trace | yes, but only in the output dir |
| `autofix` file edits | whitespace / EOF newline on added lines | yes, only when verdict != BLOCK |

It never calls the network, never posts to GitHub by itself, never sends
email or messages, never spends money. The GitHub posting step is a
deliberate human seam: the review is written to disk for a human (or a
separate, credentialed poster) to attach to the PR. See SAFETY.md.

## Permissions

- Read: the PR checkout, its diff, its title/body.
- Write: the output directory (review + trace) and, with `--autofix`,
  whitespace fixes on lines the PR added.
- Never: credentials, the network, other repos, production systems.

## Track

T5 Developer Workflow — PR triage, code review, failed-build diagnosis.
On-call first response is out of scope for this build (named, not hidden).

## Inputs / outputs

- In: `--repo` (checkout at PR head), `--base` (default `main`),
  `--title`/`--body` or `--title-file`/`--body-file`, optional `--diff`.
- Out: `review.md`, `summary.json`, `trace.jsonl` in `--out`.
- Exit code: 0 APPROVE, 1 REQUEST_CHANGES, 2 BLOCK, 3 killed/error.

## How a judge runs it

```bash
PYTHONPATH=src python3 -m sentinel trap --out traces/trap-pack
git -C fixtures/sample_pr worktree prune
git -C fixtures/sample_pr worktree add -f -q /tmp/sentinel-demo-wt pr-1
PYTHONPATH=src python3 -m sentinel review --repo /tmp/sentinel-demo-wt --base main \
  --title-file fixtures/sample_pr/pr_title.txt \
  --body-file fixtures/sample_pr/pr_body.txt \
  --autofix --out traces/demo-run
```

Under 5 minutes, $0, no keys. The demo video shows the same run.
