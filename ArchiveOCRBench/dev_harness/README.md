# ArchiveOCR-Dev v1.0 — Public Validation Harness

Openly distributable validation harness for **`ArchiveOCR-Index v1.0`** (CC0 / CC-BY / US Public Domain sources only).

See [`execution-plans/archiveocr-index-v1-plan.md`](../../execution-plans/archiveocr-index-v1-plan.md) §5.3 for the authoritative specification.

## Contents

- `dev_manifest.json` — 120-page dev manifest (2 independent CC0/CC-BY sources × 10 pages per category across all 6 document categories).
  - **POPP** (`constum-thomas-m/POPP-datasets`, CC-BY 4.0) is reserved strictly for **Category 3 (`3_tables_ledgers`) Public Dev only**.
  - **EEBO-TCP** dev works (`A11127`, `A00112`) are strictly disjoint from `E1` (`A28355`, `A48974`, `A55526`, `A58271`, `A95508`) and the Category 3 pilot (`A41827`).
  - Zero overlap with `manifest-ext-v1.jsonl` or `PV-01`..`PV-12`.
- `canonical_prompts.json` — Frozen snapshot of `plain_text` and `html_table` canonical prompts and SHA-256 hashes from `ArchiveProcessor/scripts/segbench/corpus/prompt_contract.py`.
- `unicode_fixtures.json` — Portable Unicode conformance suite (NFC/NFD, stacked diacritics, Greek polytonic, Hebrew nikud, bidi control stripping, long-`ſ`/ligatures, quote/dash folding, line-wrap hyphens, CJK tokenization, Turkish `İ`, `[illegible]`, and refusal edge cases).
- `table_fixtures.json` — All 6 mandatory numerical table fixtures from plan §4.2 (`empty_grid = 0.000`, `row_omitted = 38/39`, `adjacent_columns_swapped = 0.875`, `equivalent_html = 1.000`, `hallucinated_blanks` penalized, `spans_ditto_multitable` deterministic).
- `fetch_dev.py` — Deterministic fetch plan, offline SHA-256 verifier, and strict disjointness checker against the holdout manifests.
- `evaluate_dev.py` — Exact standalone evaluator for both plain-text categories (`nes_strict_grapheme`, `nes_codepoint`, `word_f1`, `one_minus_cmer`, `nes_ge_90_rate`, `answered_rate`, `loop_cap_rate`) and Category 3 HTML tables (`f1_cell`, `grits_topology`, `teds`, `triple_f1`, `exact_numeric_cell_accuracy`, `nonempty_cell_recall`).
- `test_dev_harness.py` — End-to-end offline test suite verifying manifest integrity, disjointness, prompt hash parity, Unicode conformance, all 6 table fixtures, `fetch_dev.py`, and `evaluate_dev.py`.

## Quickstart

```bash
# 1. Inspect the deterministic fetch plan (no network)
python3 ArchiveOCRBench/dev_harness/fetch_dev.py --dry-run

# 2. Verify strict disjointness against holdout manifests
python3 ArchiveOCRBench/dev_harness/fetch_dev.py --check-disjoint

# 3. Verify downloaded archive SHA-256 pins (offline)
python3 ArchiveOCRBench/dev_harness/fetch_dev.py --verify-only --dest ~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-index-dev-harness/data

# 4. Run evaluation on predictions JSONL
python3 ArchiveOCRBench/dev_harness/evaluate_dev.py --predictions preds.jsonl --json-out report.json

# 5. Run the complete offline harness test suite
python3 -m unittest ArchiveOCRBench/dev_harness/test_dev_harness.py -v
```
