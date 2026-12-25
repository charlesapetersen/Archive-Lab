# 2026-12-24: Score mc134 & mc143 (3 complete strata), queue mc151/mc152b, note mc145 teardown timeout

Offline scoring, `$0`. Standing item stays open.

- **Scored `mc134-paddle-r100-auto-20261224`** (`a62ecf`, `rc=0`, T4, 160p, 0.53 CU / 0.471 h, load `154.2` s, wall `1184.9` s):
  - `N218` 32.88% (10 cap), `N220` 9.26% (5 cap), `N221` 12.53% (3 cap), `N222` 26.86% (8 cap, Tier 2), `N223` 92.46% (0 cap, Tier 2), `N224` 51.62% (6 cap), `N225` 45.81% (0 cap, Tier 2), `N227` 47.57% (2 cap). Card: `ext-mc134-paddle-r100-auto-20261224.md`.
- **Scored `mc143-paddle-r100-auto-20261224` (3 complete strata from snapshot)** (`6d6ab5`, `rc=1` connection lost, T4, 1.30 CU / 0.828 h, load `155.6` s, wall `303.0` s):
  - `N238` 60.88% (16/16, 0 cap, Tier 1), `N254` 0.23% (19/25 text, 6 cap, Tier 1), `N256` 34.76% (11/11, 3 cap, Tier 1). Card: `ext-mc143-paddle-r100-auto-20261224.md`.
  - Snapshot also held `N240` `15/19` (unscored); `N237`, `N241`, `N242`, `N243` had `0` pages snapshotted.
- **Queued:**
  - `mc151-paddle-r100-auto-20261224` (`autoqueue --apply`, `p3 r100`, T4-std): 162p (`N264,N265,N266,N267,N268,N269,N270`, 36.5 MB).
  - `mc152-paddle-r100-requeue-20261224b` (`e35a19`, `p3 r100`, T4-std, fb L4): 113p (`N237,N240,N241,N242,N243`, 113.7 MB — requeue of dropped `mc143` remainder).
- **`mc145-honkoku-ocr-r200-20261224` (`df5eb9`, `rc=0`, T4, 0.31 CU / 0.179 h):** remote log reports `[honkoku-ocr] done: {'ok': 40, 'cap': 0, 'error': 0, 'pilot_passed': 3}` and `COMPLETED`, but `download before teardown` timed out after 180 s on warm session `warm-t4-high-mem-99a214`, which immediately began running `mc146-qari-ocr-v03-2b-r200-20261224` (`dc2573`). Not yet in local `results/` — left un-requeued until `dc2573` finishes so the remote results can be recovered or safely requeued.
- **Autoqueue note:** `N273` (18p) and `L149` (40p `r300`) are waiting for batch size/age; `N271`/`N272` pages are not yet on disk.
