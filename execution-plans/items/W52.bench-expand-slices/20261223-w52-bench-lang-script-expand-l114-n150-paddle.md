# Prepare PaddleOCR reads for L114, N146, L118 and N150

The planner selected four frozen strata without a PaddleOCR-VL-1.6 measurement or pending job for that reader. The 67-page pack covers Spanish peninsular cursive (L114, 20 pages), Ottoman Turkish nesih (N146, 11), Javanese Latin-script print (L118, 13) and Breton print (N150, 23). N146's separate Qari run is already queued.

Use one T4 Standard run with L4 fallback at priority 3, rank 100. The pack contains 118,989,989 image bytes and reuses the existing PaddleOCR-VL-1.6 configuration pinned at `c5630abae1d940eafe0697512a0325494b02ab42`. The consolidation preview found no compatible waiting packs. This pack incurs $0 in API charges and uses the standing Colab compute-unit reserve.

Verified all 67 image and reference pairs against the frozen extension manifest in both the private Models store and its Archive Test mirror. Verified every staged image hash and page identifier, three distinct pilot pages and the pinned candidate configuration. The payload contains the page images and runner files; all reference transcriptions stay local. Frozen selection SHA-256 is `11240f77ed9c3e59c403e3f04077db682f1bf6cba5cf1772692492561fae2e68`.

Agent Manager accepted `l114-n150-paddle-r100-20261223` as job `20261223-075523178-W52.bench-lang-script-expand-78bcd7`. Checked the actual manifests in the running, queued and recently completed PaddleOCR packs for duplicate reader/stratum pairs just before submission. The batch and selected manifest are retained in the local benchmark cache for scoring. Scores are pending.

## 2026-12-23 — Consolidated

Agent Manager moved these pages into [mc124](20261223-w52-bench-lang-script-expand-mc124-paddle.md).
Collect scores from the replacement job ending `36d410`.
