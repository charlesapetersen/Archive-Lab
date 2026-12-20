# Gemini Helium Low on 1790–1820 English Letterpress ephemera (E2)

20261219 · E2 · English (`Latn`) · 1790–1820 · Letterpress ephemera (39 pages)

Gemini Helium Low returned parseable text on **39/39** frozen E2 pages using `n7_sol.E2_PROMPT` (`19a7245a…`), scoring **98.29% strict NES** (95% CI 97.49%–98.94%, median **99.06%**, range 88.47%–100.00%), **99.17% strict word F1** (95% CI 98.75%–99.52%), **98.25% chrF**, and **1.75% CER**. [Aggregate data](ext-e2-helium-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini Helium (Low, Antigravity subscription)** | E2 prompt (matched to GPT-6.2 Sol), low effort | 39/39 | **98.29%** (97.49%–98.94%) | **99.17%** (98.75%–99.52%) | 98.25% | 1.75% |

## Measurement card

- **Truth and selection:** All 39 frozen E2 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 4e4390ce5f7dc7b6f0778be59241c4706e792e4d96b43ba664f5ff54730b9084`).
- **Reader and prompt:** Exact `gemini-helium-low` via `agy-subscription` (`image_reads == 1` verified on all 39 receipts), using `n7_sol.E2_PROMPT` (`prompt_sha256: 19a7245a73e3db591bec9b94f8425538ccb4bc24d62ec8cc93910ba92ffb4792`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 39 OCR requests (0 cached reused, 39 new, 0 transport retries, 0 image-read retries, median 19.41s/page, 80,430 output tokens; quota checks: 2, delta: weekly -0.7%, 5h -1.9%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
