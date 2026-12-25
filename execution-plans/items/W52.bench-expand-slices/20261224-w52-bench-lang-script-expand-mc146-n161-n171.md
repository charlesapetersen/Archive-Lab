# 2026-12-24 — Score two more completed `mc146` QARI-OCR v0.3 2B strata (`N161`, `N171`)

| Pack | Stratum | OCR replies | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | Output caps | GT tier |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `mc146` QARI-OCR v0.3 2B | `N161` | 16/16 | **23.93%** (18.45%–28.67%) | **2.77%** (1.94%–3.60%) | 28.66% | 3 | Tier 1 |
| `mc146` QARI-OCR v0.3 2B | `N171` | 13/13 | **21.72%** (18.76%–25.43%) | **36.69%** (28.03%–44.62%) | 22.31% | 2 | Tier 1 |

- **Collection & verification:** While `mc146` (`dc2573`) remained running on Colab T4 high-mem (`64/162`), its mid-run snapshot already contained complete terminal replies (`ok` + `cap`) for `N161` (`ajami-htr-elit-wan-00130`, 16/16: 13 ok, 3 cap) and `N171` (`ar-al-balagh-al-usbui-1927`, 13/13: 11 ok, 2 cap). Scored offline via `ext_colab_score.py` against frozen `manifest-ext-v1.jsonl` (`input_manifest_sha256: ca7773c3fd7b2eab3a361a254982bb657068adf1c5a0a804c5fc5835547d8dbb`), verifying all 29 image, truth, manifest, and result SHA-256 hashes. [QARI N161/N171 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc146-qari-ocr-v03-2b-r200-20261224-n161-n171.md).
- **Live Colab status snapshot:** 3 running (`dc2573` `mc146` qari, `8415ec` `mc148` paddle retrying L4, `551eb9` `mc149`/`150` paddle retrying T4), 10 queued (`e35a19`/`1ceb90` r100 paddle; `326a8b`, `330f96`, `5f4b41`, `95dd8f`, `c1d1d0`, `8c8169`, `a6cbf3`/`mc155`, `2708eb`/`mc156` r200 specialists). `ext_colab_batch.py consolidate` found no eligible merges.
- **Remaining in `mc146`:** 6 strata (`ar-wikisource-egypt-monetary-1915` at 8/20, plus 5 unstarted). `N154` and `N159` were scored in `c74d9767a`.
- **No ground truth, app code, or Colab queue modified.** Real API spend `$0`. Generated `ArchiveOCRBench` site refresh remains pending on the 8 pre-existing missing `review_evidence` entries in `gt_review.json` noted in `c74d9767a`.

## Paired follow-up on N171

Replayed a limit-triggered fallback on the 13 frozen pages using cached PaddleOCR and QARI replies. Both reader aggregates reproduced exactly. The fallback used five complete QARI replies where PaddleOCR hit the limit and left one capped reply. It added 8.71 percentage points of word F1 and 1.52 points of strict NES over PaddleOCR. The paired NES interval includes zero. This was a single retrospective draw, with no new inference or queue changes. [Measurement and paired intervals](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc146-qari-ocr-v03-2b-r200-20261224-n161-n171.md#n171-paired-replay-of-an-output-limit-fallback)
