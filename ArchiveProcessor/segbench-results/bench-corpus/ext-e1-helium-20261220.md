# Gemini Helium Low on Early Modern (1651–1698) English Letterpress print (long s) (E1)

20261220 · E1 · English (`Latn`) · Early Modern (1651–1698) · Letterpress print (long s) (40 pages)

Gemini Helium Low returned parseable text on **40/40** frozen E1 pages using `n7_sol.E1_PROMPT` (`af51f54a…`), scoring **99.75% strict NES** (95% CI 99.67%–99.82%, median **99.85%**, range 98.98%–100.00%), **99.03% strict word F1** (95% CI 98.59%–99.42%), **99.62% chrF**, and **0.25% CER**. [Aggregate data](ext-e1-helium-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini Helium (Low, Antigravity subscription)** | E1 prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **99.75%** (99.67%–99.82%) | **99.03%** (98.59%–99.42%) | 99.62% | 0.25% |

## Measurement card

- **Truth and selection:** All 40 frozen E1 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 2d33192820effc4a51d7906eceb8ad5b5a3af67fb9fa004258741299cbe29295`).
- **Reader and prompt:** Exact `gemini-helium-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `n7_sol.E1_PROMPT` (`prompt_sha256: af51f54a3a6a4a3f1a5a9551b5ec3a7de2eb11147524b021d34e30d88ce2b102`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 18.51s/page, 60,735 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -1.7%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
