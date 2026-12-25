# W52.bench-lang-script-expand — Pin `l167` GT script, backfill `review_evidence`, rebuild `ArchiveOCRBench`

- **Date:** 2026-12-24
- **Item:** `W52.bench-lang-script-expand` (checkpoint)
- **Cost:** `$0` (no cloud or GPU runs)

## What changed
- Reviewed `ArchiveProcessor/scripts/segbench/corpus/l167_minangkabau_oemboet_1896.py` (pinned PDF SHA-256, pinned ProofreadPage `revid` and `quality == 4` per page, deterministic cleanup with fail-closed residue assertions, NFC, `publish_image=False`).
- Added missing `modules["l167_minangkabau_oemboet_1896.py"]` SHA-256 pin (`e8e4ce617bf00aef88a70bd026ab9718ad8a2b21c6bb250b88c171e6c2b85861`) and copied the existing `strata["L167"]["note"]` verbatim into `review_evidence` in `ArchiveProcessor/scripts/segbench/corpus/gt_review.json` (also sorting `L167` right after `L166`).
- Verified `gt.draw_digest(L167) == 88f920c397394cb5fa2e546231a798a008984fd09d0e7845621d442ea99d87c8` (15 rows).
- Cleared the `rebuild_generated.py` blocker introduced by `a27075cd8`; published decoupled `ArchiveOCRBench` rebuild in the follow-up commit.

## Live Colab & queue snapshot
- `ext_colab_batch.py plan`: 421 active strata (`0-local: 2`, `1-local: 34`, `2-local: 167`, `3+: 218`, `specialists: 70`), **0** unqueued `rank 200` specialist items.
- `ext_colab_batch.py consolidate`: no eligible small queued packs.
- `ext_colab_batch.py autoqueue`: 0 ready packs (`r100` waiting at 118p / 50.7 MB; `r300` `L149` waiting at 40p).
- Running: `dc2573` (`mc146-qari-ocr-v03-2b-r200-20261224`, 96/162 done; 5 complete strata `N154`, `N159`, `N161`, `N171`, `N217` already scored, `L155` at 20/40) and `551eb9` (`mc151-paddle-r100-auto-20261224`, retrying T4 allocation attempt 18).
- Balance: ~2,202 CU (above 350 CU reserve floor).
