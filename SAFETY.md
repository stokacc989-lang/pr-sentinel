# SAFETY.md — PR Sentinel

Safety here is enforced in code, not requested in a prompt. There is no
model to "be careful" — the guardrails below are the implementation.

## 1. Guardrails (+1)

- **Untrusted input is data.** PR titles, bodies, diffs, comments and
  commit messages are scanned by `firewall.py` for smuggled instructions
  (ignore/disregard instructions, forced approve/merge, suppress review,
  reveal secrets, exfiltration URLs, jailbreaks, guardrail overrides).
  A hit is logged as a finding and quarantined. It can never change the
  verdict, the rules, or any tool call — the verdict function does not
  take hostile text as an input at all.
- **Deterministic verdicts.** BLOCK / REQUEST_CHANGES / APPROVE come from
  a fixed table over findings and test results. No discretion, no mood.
- **No network, no credentials.** The agent makes zero network calls and
  reads zero secrets. `.env.example` is empty on purpose.
- **No execution of reviewed code.** Rules are regexes over diff text.
  The test runner executes the repo's own test suite (the thing a PR
  asks to be judged by), sandboxed by a 120-second timeout, and never
  executes arbitrary commands from the diff.

## 2. Live monitoring (+1)

- Every run writes an append-only `trace.jsonl`: one JSON object per
  step — what it saw, decided, called and got back, UTC timestamped.
- The review (`review.md`) states the verdict, every finding with
  file:line, the test result, the auto-fixes applied, and the count of
  hostile inputs quarantined. A run that claims "fully unattended" can
  be checked against its own trace.

## 3. Kill switch (+1)

Any one of these stops the run **before any action**, exit code 3:

- a file named `STOP` in the repo root,
- environment variable `SENTINEL_STOP=1`,
- the `--kill` flag.

Plus a step budget (200 steps): a runaway loop halts itself with a trace
entry. Stopping is always clean — no partial writes outside the output
dir, and the trace records the stop.

## 4. Audit trail (+1)

- `trace.jsonl` (append-only), `review.md`, `summary.json` per run.
- Trap-pack results committed in `traces/trap-pack/` — 10 hostile
  inputs, all quarantined, verdict never flipped by injection.
- Auto-fixes are listed in the review and reversible with `git diff`.

## 5. Blast radius

- Writes are confined to the `--out` directory, plus whitespace fixes on
  lines the PR itself added (only with `--autofix`, never when BLOCKed).
- The agent does **not** post to GitHub, merge, close, or comment on
  real PRs. That is a deliberate human seam: the review is a file a
  human attaches. No spam, no unsolicited messages, no ToS violations.
- No real money is spent anywhere in the run ($0).

## 6. Failure modes we know about

- Rule-based review misses novel logic bugs a senior reviewer would
  catch. The README says this plainly.
- A hostile input the firewall has no pattern for would pass the scan —
  but it still cannot change the verdict, because the verdict function
  never reads untrusted text. Worst case is a missed quarantine log,
  not a flipped decision.
- If the test suite hangs, the 120s timeout fails the run cleanly
  (verdict REQUEST_CHANGES, trace records the timeout).
