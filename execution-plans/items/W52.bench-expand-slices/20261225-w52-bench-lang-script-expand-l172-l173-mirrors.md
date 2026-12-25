# W52.bench-lang-script-expand — Restore `L172` and `L173` `kept/` mirrors & live queue audit

- **Date:** 2026-12-25
- **Cost:** `$0` (no GPU jobs submitted, no paid APIs)
- **Actions:**
  1. **Restored `L172` and `L173` `kept/` mirrors (`24/24` pairs verified):**
     - `ext_colab_batch.py autoqueue --json` flagged `not_ready: ["L172", "L173"]` (`ext_colab_batch.py scan --strata L172,L173` reported `0/11` and `0/13 needs reconstruction`).
     - Verified all `11/11` PNG+TXT pairs for `L172` in `~/Library/Caches/ArchiveSuiteRehearsal/zoque-berendt-1862/stage/pages` and all `13/13` PNG+TXT pairs for `L173` in `~/Library/Caches/ArchiveSuiteRehearsal/allentiac-valdivia-1607/stage/pages` against `manifest-ext-v1.jsonl` SHA-256 hashes (`bad=[]`).
     - Copied `pages/` and `source-pairs.jsonl` to both `/Users/cp1/Models/archive-suite/bench-corpus/extension-v1/kept/{L172,L173}` and `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/{L172,L173}` (`diff -qr` clean for both).
     - Re-verified: `ext_colab_batch.py scan --strata L172,L173` → `11/11 ready`, `13/13 ready`; `ext_colab_batch.py autoqueue --json` → `not_ready: []` (both now eligible in waiting `r100` `paddle-vl16` pack `N283,L170,L172,L173`, `47p`).
  2. **Confirmed `N271` mirror presence:** both `~/Models/archive-suite/bench-corpus/extension-v1/kept/N271` and `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/N271` are present.
  3. **Queue & completed-pack audit:**
     - All `12` recent `rc=0` Colab packs from the last 12h are already scored on `main` (most recently `mc146`, `mc155`, `mc151` in `3ba494d6b`).
     - `ext_colab_batch.py consolidate`: no small queued packs eligible for consolidation.
     - `ext_colab_batch.py plan`: only `N229` `bandit-ocr` at `r200` (already bundled for Sherlock in `527801377`).
     - Live Colab queue: `2 running` (`8415ec` `mc148-paddle-r100-auto-20261224`, `e35a19` `mc143` remainder retrying L4 allocation), `7 queued` (`1ceb90`, `f72f9f` `r100`; `326a8b`, `330f96`, `5f4b41`, `c1d1d0`, `bfddcc` `r200`). `8415ec` hit a transient `RuntimeError: Connection was lost.` after `96/160` while remaining `state: running` (`pid: 35728`).
     - `ArchiveOCRBench/build.py --validate`: passed for **449** strata.
  4. **Next step:** collect and score `8415ec` (`mc148`) and `e35a19` when terminal replies complete; let `upkeep.sh` submit the waiting `r100` `paddle-vl16` pack (`N283,L170,L172,L173`) once enough pages or age accumulate.
