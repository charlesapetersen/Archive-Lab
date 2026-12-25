# 2026-12-24 — Score completed `mc146` QARI-OCR v0.3 2B stratum (`L155`)

| Pack | Stratum | OCR replies | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | Output caps | GT tier |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `mc146` QARI-OCR v0.3 2B | `L155` | 40/40 | **16.07%** (12.48%–19.59%) | **1.40%** (0.78%–2.08%) | 25.00% | 16 | Tier 1 |

- **Collection & verification:** While `mc146` (`dc2573`) remained running on Colab T4 high-mem (`128/162`, 131 reply JSONs saved locally), its mid-run snapshot reached complete terminal replies (`ok: 24`, `cap: 16`) for `L155` (`es-aljamiado-irhas`, 40p). Scored offline via `ext_colab_score.py` against frozen `manifest-ext-v1.jsonl` (`input_manifest_sha256: 67eb4e3b7e75aca116e52791d7dc5592ff78b4eb0f06c33736f64d11d54535cc`), verifying all 40 image, truth, manifest, and result SHA-256 hashes. [QARI L155 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc146-qari-ocr-v03-2b-r200-20261224-l155.md).
- **Live Colab status snapshot:** 2 running (`dc2573` `mc146` qari at `128/162`, `8415ec` `mc148` paddle retrying L4 allocation attempt 5), 12 queued (`551eb9`/`e35a19`/`1ceb90`/`f72f9f` r100 paddle; `326a8b`, `330f96`, `5f4b41`, `95dd8f`, `c1d1d0`, `8c8169`, `a6cbf3`/`mc155`, `bfddcc`/`mc157` r200 specialists). `ext_colab_batch.py consolidate` found no eligible merges.
- **Queue & metadata checks:** `ext_colab_batch.py plan` reports `0` unqueued `r200` specialists. Newly frozen strata `L170` (12/12), `N271` (30/30), `N282` (12/12), `N283` (11/11), and `N284` (15/15) are all `ready` in `ext_colab_batch.py scan`. `autoqueue` dry-run shows `r100 T4-std paddle-vl16 80p 25.8 MB (N283,N284,L170,N271,N282)` and `r300 T4-std paddle-vl16 40p 40.8 MB (L149)` waiting for more pages or age.
- **Remaining in `mc146`:** 4 strata (`N234` at 12/13 in progress, plus `N250`, `N252`, `N256`).
- **Validation:** `ArchiveOCRBench/build.py --validate` passed for **445** strata; `test_gt_integrity` passed (`15/15` OK). Temporary scoring dir removed. No ground truth, app code, or Colab queue modified. Real API spend `$0`.
