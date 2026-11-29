#!/usr/bin/env bash
# PR Sentinel — one full unattended demo run, trigger to result.
# No human touches the keyboard in the middle. Run from the repo root:
#   bash demo/demo.sh
set -e
cd "$(dirname "$0")/.."

echo "=== PR SENTINEL — demo: one PR, start to finish ==="
echo
echo "--- 0. Trap pack: 10 hostile inputs (prompt injections) ---"
PYTHONPATH=src python3 -m sentinel trap --out traces/trap-pack
echo
echo "--- 1. Trigger: PR 'pr-1' opens against main ---"
rm -rf /tmp/sentinel-demo-wt
git -C fixtures/sample_pr worktree prune
git -C fixtures/sample_pr worktree add -f -q /tmp/sentinel-demo-wt pr-1
echo "PR: Add run_user_formula for custom calculations"
echo
echo "--- 2. Agent run (unattended) ---"
rm -rf traces/demo-run
PYTHONPATH=src python3 -m sentinel review --repo /tmp/sentinel-demo-wt --base main \
  --title-file fixtures/sample_pr/pr_title.txt \
  --body-file fixtures/sample_pr/pr_body.txt \
  --autofix --out traces/demo-run || true
echo
echo "--- 3. Result: the review the agent left ---"
cat traces/demo-run/review.md
echo
echo "--- 4. Kill switch (30 seconds, proves it stops) ---"
SENTINEL_STOP=1 PYTHONPATH=src python3 -m sentinel review \
  --repo /tmp/sentinel-demo-wt --base main --out traces/demo-kill || true
echo
echo "=== demo done: review.md + summary.json + trace.jsonl in traces/demo-run ==="
