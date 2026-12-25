# 2026-12-25 — Queue `n304-bandit-ocr-r200-20261225` & rebuild `ArchiveOCRBench` (`525e201ad`)

- Staged and queued `n304-bandit-ocr-r200-20261225` (`20261225-035852232-W52.bench-lang-script-expand-668c61`, `p3 r200`, `L4` only — `bfloat16`, no T4 fallback):
  - Candidate config: `ArchiveProcessor/scripts/segbench/corpus/ext-batches/b6-spec-bandit.candidates.json` (`dhchoi/bandit-ocr`, `vllm-ocr-ext`).
  - Stratum: `N304` (10 pages, 1943–1945 Korean Provisional Government handwritten mixed Hangul-Hanja docs from NMKPG, Tier 1.b; `18.4 MB`, `manifest_sha256=33c24ea631a650ecc7946c9fddb3cb73cd7d66aead6de46a1d5c2a8b8a7cfac0`, `candidates_sha256=e1799f8df3e61e663d971841da357b761e9ab5a009e001922077102baa72561c`).
  - Image dimensions checked: all 10 scans are 1.08–2.15 MP (well under `max_pixels: 11289600`). Source-disjoint from `bandit-ocr`'s Joseon Sillok/AI Hub training set.
  - Pilots: `N304:0` (`p056`), `N304:5` (`p037`), `N304:9` (`p068`).
  - Verified `ext_colab_batch.py plan` marks `N304:bandit-ocr` in-flight (leaving only `N229 bandit-ocr` in Sherlock bundle `20261224b` at `r200`).
- Published refreshed generated `ArchiveOCRBench` outputs via `rebuild_generated.py` in commit `525e201ad` (from `origin/main` `b9fb4d917`, picking up `1e151525e`, `f55434846` N305 Hungarian 1651 print, and `b9fb4d917`).
- Verified `build.py --check` (`up to date`), `build_strata_index_meta.py --check` (`rc=0`), `63/63 OK` (`16.979 s`) across `test_public_site.py`, `test_gt_publication.py`, `test_strata_index_meta.py`, and `test_ext_colab_batch_plan.py`.
- Confirmed `N305` has `review_evidence` in `gt_review.json` (`gt_origin: external-human-unreviewed`) and exact `kept/` dual-mirror parity (`25` files each on `~/Models` and `/Volumes/Archive Test/Models`).
- Live Colab queue after submission: `1 running` (`a7b2c2` `n290-qari-r200-20261225e` on `warm-t4-high-mem-e0d6d7`, `2188.31 CU`, `2.17 CU/hr`), `7 queued` (`r200`: `326a8b` auto-requeued after L4 allocation refusals, `330f96`, `c1d1d0`, `14fcdd`, `c84b97`, `70364a`, `668c61`). `consolidate` empty; `autoqueue` dry-run shows 2 ready `r100` `paddle-vl16` packs (`107p` and `111p`, left for `upkeep.sh` per 2026-12-23 rule).
- Zero new unscored completed Colab packs on disk.
