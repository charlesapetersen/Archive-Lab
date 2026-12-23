# ArchiveOCR-Index v1.0 — Dev Parity Read (`W52.bench-index-dev-parity`)

Date: 2026-12-22 | Route: Stanford AI API Gateway (December PTA) | Cap: `$5.00` (`$50.00` shared hard stop)
Total billed: **`$2.235341`** charged (`$2.235341` token estimate; gateway header `0.921803` across 151/151 calls).
Shared spend ledger: [`spend-ledger.json`](spend-ledger.json).

## Hand-checked `convention_flags` (verified against GT `.txt` files)

| Cluster | Pages | Key flags `True` | Evidence |
|---|---:|---|---|
| `N8:yek-kalameh` | 18 | `include_folios` | 18/18 GT files begin with parenthesized Persian folio number, e.g. (۲)–(۲۸). |
| `N8:vaqaye` | 15 | `include_running_heads` | 14/15 GT files begin with issue header line نمرهٔ ۱۱–نمرهٔ ۲۹. |
| `N8:sharaf` | 3 | *(none)* | 3/3 GT files are continuous body text without running heads, folios, or marginalia. |
| `N8:firman` | 1 | *(none)* | 1/1 single-sheet manuscript decree beginning العزةلله without folio or running head. |
| `N10:duti` (6 books) | 40 | *(none)* | 40/40 DUTI pages explicitly omit running heads, folios, and marginal notes (single-line main text). |

## Arm Summary (Unicode grapheme NES, strict)

| Arm | Pages | Answered | Refused | Micro NES (95% CI) | Macro Cluster NES | Word F1 | CER | NES ≥0.90 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `n8_s55_legacy` | 37 | 37 | 0 | 0.6944 ([0.5882, 0.8006]) | 0.5168 | 0.5954 | 0.4236 | 0.432 |
| `n8_s55_canonical` | 37 | 37 | 0 | 0.8059 ([0.7338, 0.8780]) | 0.6208 | 0.6281 | 0.2329 | 0.351 |
| `n8_gemini37_canonical` | 37 | 36 | 0 | 0.8644 ([0.7973, 0.9316]) | 0.7522 | 0.7617 | 0.1842 | 0.595 |
| `n10_gemini37_canonical` | 40 | 38 | 0 | 0.8858 ([0.8213, 0.9503]) | 0.8858 | 0.7595 | 0.1291 | 0.775 |
| `sub_n8_s55_legacy` | 37 | 37 | 0 | 0.8124 ([0.7360, 0.8889]) | 0.6413 | 0.6797 | 0.2354 | 0.486 |
| `sub_n8_hydrogen_legacy` | 37 | 37 | 0 | 0.9191 ([0.8686, 0.9695]) | 0.7101 | 0.8190 | 0.0840 | 0.919 |
| `sub_n10_hydrogen_legacy` | 40 | 40 | 0 | 0.9409 ([0.9346, 0.9472]) | 0.9409 | 0.8037 | 0.0603 | 0.975 |

## Paired Comparisons

| Pair (`A - B`) | n | Mean Δ NES (95% CI) | Median Δ | A / B / Tie | Max |Δ| |
|---|---:|---:|---:|---:|---:|
| `n8_s55_legacy - sub_n8_s55_legacy` | 37 | -0.1180 ([-0.1979, -0.0382]) | -0.0043 | 15 / 22 / 0 | 0.8424 |
| `n8_s55_canonical - n8_s55_legacy` | 37 | +0.1115 ([+0.0292, +0.1937]) | +0.0027 | 21 / 14 / 2 | 0.7962 |
| `n8_s55_canonical - sub_n8_s55_legacy` | 37 | -0.0066 ([-0.0577, +0.0446]) | +0.0033 | 20 / 17 / 0 | 0.6010 |
| `n8_gemini37_canonical - sub_n8_hydrogen_legacy` | 37 | -0.0547 ([-0.1167, +0.0073]) | -0.0230 | 6 / 31 / 0 | 0.9267 |
| `n10_gemini37_canonical - sub_n10_hydrogen_legacy` | 40 | -0.0551 ([-0.1179, +0.0076]) | -0.0089 | 13 / 26 / 1 | 0.9281 |

## Per-Arm Billing

| Arm | Calls | Estimate USD | Gateway Header USD | Charged USD | Truncated (`length`) |
|---|---:|---:|---:|---:|---:|
| `n8_s55_legacy` | 37 | $0.933540 | $0.311180 | $0.933540 | 0 |
| `n8_s55_canonical` | 37 | $1.036767 | $0.345589 | $1.036767 | 0 |
| `n8_gemini37_canonical` | 37 | $0.126424 | $0.126424 | $0.126424 | 0 |
| `n10_gemini37_canonical` | 40 | $0.138610 | $0.138610 | $0.138610 | 0 |

## Key Findings for `W52.bench-index-eval-final`

1. **Canonical prompt (`prompt_contract.py` + hand-checked `convention_flags`) strongly outperforms legacy `ocr_panel.PROMPT` on `claude-sonnet-5-5` Gateway (`+0.1115` NES, 95% CI `[+0.0292, +0.1937]`):** Under `ocr_panel.PROMPT`, `claude-sonnet-5-5` stopped early (`finish=stop` at 23–69% of GT length, or literal `[illegible]` on `vaqaye-088`) on 11/19 dense Persian pages (`vaqaye-*`, `sharaf04-002`). Under the canonical prompt, 8 of those 10 dense pages recovered to `0.93–0.98×` GT length (`0.8059` vs `0.6944`), close to the cached legacy-prompt subscription mean (`0.8124`). This comparison changes both prompt and service (Δ = `-0.0066`, 95% CI `[-0.0577, +0.0446]`). With the legacy prompt on both services, the gateway mean was 0.1180 lower.
2. **`gemini-3.7-flash` Gateway returned `finish_reason="content_filter"` (empty output, scored `0`) on 3/77 pages (3.9%):** `N8/vaqaye-075` (1/37 = 2.7%), `N10/duti-b116-p025` and `N10/duti-b165-p082` (2/40 = 5.0%). The strict paired median differences from Hydrogen subscription were −0.0230 across all 37 N8 pages and −0.0089 across all 40 N10 pages, including filtered pages. The services used different models and prompts. Keep content-filter replies scored `0` under the canonical refusal/empty policy, and track content-filter rate explicitly in `W52.bench-index-eval-final`.
3. **`claude-sonnet-5-5` returned literal `[illegible]` (11 chars, `finish=stop`) on `N8/farman-001` (both legacy and canonical).** Single-sheet Qajar Shikasta Nastaliq manuscript (`1440` GT chars).
4. **Gateway billing calibration (151/151 calls returned `x-litellm-response-cost`):**
   - `gemini-3.7-flash`: gateway header matched `$0.75/$3.75` estimate **1.0000×** (`$0.00344/page` avg across 77 pages).
   - `claude-sonnet-5-5`: gateway header was **0.3333×** of `$3/$15` list rate (`$1/$5` per M tokens; `$0.00888/page` avg across 74 calls).
   - Shared ledger conservatively counts `max(token_estimate, gateway_cost)` = **`$2.235341`** (`$0.921803` actual gateway header), leaving **`$47.764659`** under the `$50.00` shared hard stop.
5. **No `ext-*.json` files created:** All outputs live under `ArchiveProcessor/segbench-results/archiveocr-index/`. Raw replies and `calls.jsonl` remain local in `~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-index-dev-parity/`.

## Measurement card

The development read used the 37 frozen N8 pages and 40 frozen N10 pages with their external references. The Claude prompt comparison holds the gateway and pages fixed. Comparisons to cached subscription results change the service, and the canonical-to-legacy comparisons also change the prompt. The Gemini comparison additionally changes the model. Strict scores include empty or filtered pages. The reported intervals use page-level variation from one run per arm. The six N10 books share one cluster key in this scorer. These observations support prompt development and the recorded billing estimates. Keep service-specific final results separate until a matched comparison establishes equivalence within a stated margin.
