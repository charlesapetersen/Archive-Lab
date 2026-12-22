# Gemini 4 Hydrogen Low on 1721 (18th-century Early Modern French printed book) French Printed 18c Early Modern French letterpress book with authentic long-s (ſ) and pre-reform orthography (L66)

20261221 · L66 · French (`Latn`) · 1721 (18th-century Early Modern French printed book) · Printed 18c Early Modern French letterpress book with authentic long-s (ſ) and pre-reform orthography (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L66 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **95.08% strict NES** (95% CI 94.61%–95.51%, median **95.01%**, range 89.75%–97.90%), **83.02% strict word F1** (95% CI 81.16%–85.00%), **89.05% chrF**, and **5.07% CER**. [Aggregate data](ext-l66-hydrogen-20261221.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **95.08%** (94.61%–95.51%) | **83.02%** (81.16%–85.00%) | 89.05% | 5.07% |

## Measurement card

- **Truth and selection:** All 40 frozen L66 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: d25d778519b66d375c4c98ca5c6fd36289b0b25c37e7bf1764ae26d89d9d94e1`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 17.79s/page, 45,024 output tokens; quota checks: 2, delta: weekly -1.1%, 5h -4.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
