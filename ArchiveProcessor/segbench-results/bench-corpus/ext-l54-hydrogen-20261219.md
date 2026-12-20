# Gemini 4 Hydrogen Low on Mid-20th century (1945, Bucharest printed historical monograph, pre-1953 orthography) Romanian Historical/political monograph (1945 Romanian printed book, pre-1953 orthography) (L54)

20261219 · L54 · Romanian (`Latn`) · Mid-20th century (1945, Bucharest printed historical monograph, pre-1953 orthography) · Historical/political monograph (1945 Romanian printed book, pre-1953 orthography) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **39/40** frozen L54 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **95.23% strict NES** (95% CI 90.08%–97.92%, median **97.42%**, range 0.00%–99.41%), **86.00% strict word F1** (95% CI 80.21%–89.69%), **91.20% chrF**, and **4.79% CER**. [Aggregate data](ext-l54-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 39/40 | **95.23%** (90.08%–97.92%) | **86.00%** (80.21%–89.69%) | 91.20% | 4.79% |

## Measurement card

- **Truth and selection:** All 40 frozen L54 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 44c82fdb1acd82642d6d14bae3abb77ee767ec662e5563804cd1cc10e69f3e3c`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 17.18s/page, 56,678 output tokens; quota checks: 2, delta: weekly +0.0%, 5h -1.1%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
