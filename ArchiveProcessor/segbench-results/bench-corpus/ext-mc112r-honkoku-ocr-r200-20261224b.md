# yuta1984/honkoku-ocr on extension pack `mc112r-honkoku-ocr-r200-20261224b` (E13, E18, L103, N7)

Reader: `Honkoku-OCR (Colab T4)` · Runtime: `Google Colab T4, vLLM None, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc112r-honkoku-ocr-r200-20261224b.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E13 | 40 | 40/40 | 0 | 0 | **86.04%** (82.55%–88.98%) | **91.70%** (89.97%–93.10%) | 86.04% | Tier 1 |
| E18 | 40 | 40/40 | 0 | 0 | **51.38%** (49.93%–52.77%) | **69.38%** (68.29%–70.49%) | 51.38% | Tier 1 |
| L103 | 36 | 36/36 | 0 | 0 | **81.43%** (80.37%–82.39%) | **88.38%** (87.62%–89.09%) | 81.43% | Tier 1 |
| N7 | 23 | 23/23 | 0 | 0 | **77.34%** (73.31%–80.88%) | **87.77%** (85.73%–89.62%) | 77.34% | Tier 2 |

## Measurement card

- **Truth and selection:** 139 frozen pages across 4 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: c3e47f9d6b49d5a196bd3affdf2a16d0d3ddc95ce39e181836bf14f7b2053cf7`).
- **Reader and settings:** `yuta1984/honkoku-ocr` (revision `b0bc83884980826b884a2cfde5ca4275b7d911db`), adapter `honkoku`, greedy `False`, `max_new_tokens=0`, `max_model_len=2048`, `reduce=honkoku-rtmdet-lines`, `prompt_sha256: 9a6a9e4d52b7e05c341a31eb888f33d944096bdc5601857950c4aa45d778a608`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM None, torch 2.13.0, transformers 5.17.0; load `30.07` s, wall `825.78` s; real API spend `$0`.
- **Overlap note:** `E13` (`utokyo-earthquake-l000455`) uses Minna de Honkoku collaborative transcriptions (`yuta1984/honkoku-data`); audit `E13`/`E18`/`L103`/`N7` work IDs against `yuta1984/honkoku-ocr` training data before treating these scores as strictly disjoint.
- **Tier-2 GT disclosure:** N7 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** E13, E18, L103 (`external-human-verified`).
