# Gemini 4 Hydrogen Low on 1904 French Printed novel (E4)

20261219 · E4 · French (`Latn`) · 1904 · Printed novel (35 pages)

Gemini 4 Hydrogen Low returned parseable text on **34/35** frozen E4 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **95.97% strict NES** (95% CI 90.12%–99.05%, median **99.08%**, range 0.00%–99.77%), **92.22% strict word F1** (95% CI 85.93%–96.06%), **94.92% chrF**, and **4.04% CER**. [Aggregate data](ext-e4-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 34/35 | **95.97%** (90.12%–99.05%) | **92.22%** (85.93%–96.06%) | 94.92% | 4.04% |

## Measurement card

- **Truth and selection:** All 35 frozen E4 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 4e1490ac5af49b38086d4cde045d3eb7c5baa1ff4081863deaf4c703b195ae0a`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 35 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 35 OCR requests (0 cached reused, 35 new, 0 transport retries, 0 image-read retries, median 14.90s/page, 41,319 output tokens; quota checks: 2, delta: weekly -0.3%, 5h -1.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
