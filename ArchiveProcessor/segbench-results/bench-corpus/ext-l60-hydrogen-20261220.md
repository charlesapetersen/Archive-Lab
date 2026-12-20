# Gemini 4 Hydrogen Low on Early Modern Brazil / Lisbon imprint (1699) Kariri (Kipeá / Quiriri) / Portuguese Printed bilingual Indigenous grammar (L60)

20261220 · L60 · Kariri (Kipeá / Quiriri) / Portuguese (`Latn`) · Early Modern Brazil / Lisbon imprint (1699) · Printed bilingual Indigenous grammar (28 pages)

Gemini 4 Hydrogen Low returned parseable text on **28/28** frozen L60 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **92.36% strict NES** (95% CI 91.28%–93.36%, median **92.31%**, range 83.72%–97.99%), **78.15% strict word F1** (95% CI 74.91%–81.37%), **87.70% chrF**, and **8.11% CER**. [Aggregate data](ext-l60-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 28/28 | **92.36%** (91.28%–93.36%) | **78.15%** (74.91%–81.37%) | 87.70% | 8.11% |

## Measurement card

- **Truth and selection:** All 28 frozen L60 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: a466d8af8d2849a940de9c8fd780b8bf2bb1d49f7c916a48392f106e6bddb753`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 28 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 28 OCR requests (0 cached reused, 28 new, 0 transport retries, 0 image-read retries, median 16.86s/page, 27,226 output tokens; quota checks: 2, delta: weekly +0.1%, 5h -0.7%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
