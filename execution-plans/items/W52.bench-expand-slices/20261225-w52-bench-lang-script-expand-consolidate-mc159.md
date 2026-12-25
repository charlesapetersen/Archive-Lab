# 2026-12-25 — Consolidate `N297`+`N307` `indic-ocr-09b` (`mc159`, `fb46a4`) & rebuild `ArchiveOCRBench` (`f6d367783`)

- Ran `ext_colab_batch.py consolidate --apply` to merge the two queued 12-page `indic-ocr-09b` `r200` packs (`c84b97` `N297` Awadhi Deva + `5e398e` `N307` Rajasthani Dhundhari Deva) into a single pack:
  - `mc159-indic-ocr-09b-r200-20261225` (`20261225-043758827-W52.bench-lang-script-expand-fb46a4`, `p3 r200`, `T4` fb `L4`, `--max-wall-s 7200`, `24p`, `8,843,300` image bytes, `candidates_sha256=acb3502a...`, `manifest_sha256=4cc6629a...`).
  - Pilots: `hi-wikisource-jayasi-1924__p119`, `macalister-1898-jeypore__p25`, `hi-wikisource-jayasi-1924__p109`.
  - Replaced queued jobs `20261225-030037308-W52.bench-lang-script-expand-c84b97` and `20261225-043502627-W52.bench-lang-script-expand-5e398e` (`rc=consolidated`).
- Verified `colab-job show` for `fb46a4` confirms clean `argv` (no misplaced flags) and `fallback_gpu: "L4"`.
- Checked running Colab jobs:
  - `14fcdd` (`n298-qari-r200-20261225c`, `warm-t4-high-mem-ba3c54`): `init engine` completed in `174.24 s` (`5.4 GiB` KV cache), actively running inference.
  - `326a8b` (`urdu-nastaliq-qwen3vl-2b` on `N10` 40p, `warm-l4-cfc9b2`): retrying L4 allocation (attempt 5, `120 s` backoff; balance `2187.22 CU`).
- Verified `ext_colab_batch.py plan`: only `N229 bandit-ocr` (23p, Sherlock bundle `20261224b`) remains unqueued at `r200`. `autoqueue` dry-run shows 2 ready `r100` `paddle-vl16` packs (`107p` and `117p`, left for `upkeep.sh` per 2026-12-23 rule).
- Published refreshed generated `ArchiveOCRBench` outputs via `rebuild_generated.py` in commit `f6d367783` (from `origin/main` `a4993330d`, picking up newly frozen `L188` Waray-Waray 11p).
- Verified `L188` has `review_evidence` in `ArchiveProcessor/scripts/segbench/corpus/gt_review.json` (`strata.L188`) and exact dual-mirror `kept/` parity (`23/23` files each on `~/Models/archive-suite/bench-corpus/extension-v1/kept/L188` and `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/L188`).
- Rebased onto `f6d367783` and verified `build.py --check` (`up to date`), `build_strata_index_meta.py --check` (`rc=0`), and **`63/63 OK`** (`18.139 s`) across `test_public_site.py`, `test_gt_publication.py`, `test_strata_index_meta.py`, and `test_ext_colab_batch_plan.py`.
- Live Colab queue after consolidation: `2 running` (`326a8b`, `14fcdd`), `6 queued` (`r200`: `330f96`, `c1d1d0`, `70364a`, `668c61`, `8da4f6`, `fb46a4`).
