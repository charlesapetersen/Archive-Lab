# Gemini 4 Hydrogen Low on 701 - 800 CE Arabic Handwritten papyrus (divorce document) (N87)

20261219 · N87 · Arabic (`Arab`) · 701 - 800 CE · Handwritten papyrus (divorce document) (21 pages)

Gemini 4 Hydrogen Low returned parseable text on **21/21** frozen N87 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **32.97% strict NES** (95% CI 24.77%–41.51%, median **31.73%**, range 2.29%–66.67%), **16.08% strict word F1** (95% CI 11.09%–21.33%), **20.26% chrF**, and **74.62% CER**. [Aggregate data](ext-n87-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 21/21 | **32.97%** (24.77%–41.51%) | **16.08%** (11.09%–21.33%) | 20.26% | 74.62% |

## Measurement card

- **Truth and selection:** All 21 frozen N87 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 18c1d4676b8b380a26f6256d55fc584a9ac00ddf65181c4ed7e9dff724e0bbce`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 21 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 21 OCR requests (0 cached reused, 21 new, 0 transport retries, 0 image-read retries, median 25.04s/page, 13,982 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -2.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
