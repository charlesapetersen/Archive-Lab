#!/usr/bin/env bash
# upkeep hook: between sessions, never while a session of this project runs. What the daemon does between
# cycles: ops/autonomous/compact-plan.sh keeps the plan within its context budget (it takes the coordinator and
# plan locks itself through worker-state.py idle, so it cannot race a plan edit), then the tracker and plan checks
# the gate also runs warn-only. Exit nonzero only when the compactor truly aborted a pass (its own contract: a
# legitimate no-op is 0); the tracker checks never fail upkeep. Then cluster-reach.py's once-a-day login request
# (W46.engine-cluster), which never fails it either, the weekly token pass (W40.token-pass, token-audit.py), the
# measurement review cadence (W46.measure-review, measure-review.py) and
# the bench cache's size report (W40.cache-budget, cache-budget.py).
# Writes: the plan and its archives, $STATE/token-audit/, $STATE/measure-review/, $STATE/cache-budget.txt and, through
# the two Colab steps, the lane's queue, its staged packs and $STATE/colab-autoqueue/.
set -u
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
rc=0
if [ -x "$SCRIPTS/compact-plan.sh" ]; then
  "$SCRIPTS/compact-plan.sh" "$REPO" || { rc=$?; echo "upkeep: compact-plan ABORTED a pass (rc=$rc); the plan is not being kept within its budget"; }
fi
echo "--- tracker sync (warn-only)"
bash "$SCRIPTS/check-tracker-sync.sh" || true
echo "--- todo stubs (warn-only)"
bash "$SCRIPTS/check-todo-stubs.sh" || true
echo "--- plan sync (warn-only)"
AUTONOMOUS_REPO="$REPO" bash "$SCRIPTS/check-plan-sync.sh" || true
# W50.beta-freeze-guard: keep the commit-msg hook that enforces the Closed Beta's app-source rule installed.
echo "--- beta freeze hook (warn-only)"
(cd "$REPO" && bash "$SCRIPTS/beta-freeze.sh" --install) || echo "upkeep: the beta freeze hook was not installed"
# W46.engine-cluster: at most once a day, ask the owner to log in when cluster items wait on the login. Never fails upkeep.
echo "--- cluster login request (warn-only)"
/usr/bin/python3 "$SCRIPTS/cluster-reach.py" ask || echo "upkeep: the cluster login request was not written"
# W40.token-pass: at most weekly, after 20+ engine sessions, the token-efficiency pass; it opens W40.token-fix when a
# budget is passed or a figure is 10% worse. Its report goes to $STATE/token-audit/. Never fails upkeep.
echo "--- token pass (warn-only)"
AGENT_REPO="$REPO" AGENT_STATE="$STATE" AUTONOMOUS_PLAN="$PLAN" /usr/bin/python3 "$AGENT_DIR/token-audit.py" upkeep \
  || echo "upkeep: the token pass failed; it runs again at the next upkeep"
# W46.measure-review: the cadence helper ticks W46.measure-review-due when new results warrant a pass.
echo "--- measurement review cadence (warn-only)"
AGENT_REPO="$REPO" AGENT_STATE="$STATE" AUTONOMOUS_PLAN="$PLAN" /usr/bin/python3 "$AGENT_DIR/measure-review.py" upkeep \
  || echo "upkeep: the measurement review cadence failed; it runs again at the next upkeep"
# W49.proc-arch-review & W46.eval-new-models: tick recurring gates automatically on commit/time cadence (owner, 2026-12-02).
echo "--- architecture review & eval-new-models cadence (warn-only)"
AGENT_REPO="$REPO" AGENT_STATE="$STATE" AUTONOMOUS_PLAN="$PLAN" /usr/bin/python3 "$AGENT_DIR/arch-review.py" upkeep \
  || echo "upkeep: the arch-review/eval cadence failed; it runs again at the next upkeep"
# W40.cache-budget: at most every 6 hours, the bench cache's size per folder against its budget, into
# $STATE/cache-budget.txt. It measures and reports only; it never deletes. Never fails upkeep.
if [ -f "$SCRIPTS/cache-budget.py" ]; then
  echo "--- bench cache budget (warn-only)"
  AGENT_STATE="$STATE" /usr/bin/python3 "$SCRIPTS/cache-budget.py" || echo "upkeep: the cache report failed"
fi
# W52.bench-lang-script-expand: automatically merge >=2 small compatible queued Colab packs into ~160-220p batches
# so L4/T4 slots avoid redundant vLLM startups and cold allocation retries. Bounded to 1 batch per upkeep pass so it
# stays well within the upkeep hook deadline, and restricted to the live autonomous state dir so tests never touch the
# real manager queue. Warn-only; never fails upkeep.
if [ "${ARCHIVE_UPKEEP_NO_CONSOLIDATE:-0}" != "1" ] \
   && [ "$STATE" = "$HOME/.local/state/archive-autonomous" ] \
   && [ -f "$REPO/ArchiveProcessor/scripts/segbench/corpus/ext_colab_batch.py" ] \
   && [ -f "$REPO/ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl" ]; then
  echo "--- colab pack consolidation (warn-only)"
  /usr/bin/python3 "$REPO/ArchiveProcessor/scripts/segbench/corpus/ext_colab_batch.py" consolidate --apply --max-batches 1 \
    || echo "upkeep: colab pack consolidation skipped/failed"
fi
# W52.bench-lang-script-expand (owner, 2026-12-23): queue the PaddleOCR reads of frozen strata by script (OvisOCR3
# and LightOnOCR-3 wait for the Sherlock bundle), so no session has to plan, pack and submit them. At most one images-only pack per pass, which keeps the hook within its
# deadline; same guard as the consolidation above. What it submitted is in $STATE/colab-autoqueue/submitted.jsonl.
if [ "${ARCHIVE_UPKEEP_NO_AUTOQUEUE:-0}" != "1" ] \
   && [ "$STATE" = "$HOME/.local/state/archive-autonomous" ] \
   && [ -f "$REPO/ArchiveProcessor/scripts/segbench/corpus/ext_colab_batch.py" ] \
   && [ -f "$REPO/ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl" ]; then
  echo "--- colab first-read autoqueue (warn-only)"
  /usr/bin/python3 "$REPO/ArchiveProcessor/scripts/segbench/corpus/ext_colab_batch.py" autoqueue --apply --max-packs 1 \
    || echo "upkeep: colab autoqueue failed; it runs again at the next upkeep"
fi
exit "$rc"
