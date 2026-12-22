# Paired Owner-96 `agy` App-Request Latency Re-check (`W52.proc-gemini-helium-no-default-routing`)

2026-12-20 · Re-verifies the anomalous `29.71 s/p` median latency recorded for `gemini-helium-low` in the 2026-12-19 Owner-96 app-request parity run (`helium-app-request-96.md`) against `gemini-4-hydrogen-low` (`11.47 s/p` on 2026-12-12 in `hydrogen-app-request-96.md`).

## Verdict

**The `29.71 s/p` vs. `11.47 s/p` gap was a cross-date / transient `agy` server-latency artifact, not an intrinsic Helium slowdown.** On a stratified 12-page subset of Owner 96 (6 typewritten, 3 printed, 2 handwritten, 1 mixed) run **interleaved AB/BA at `workers=1`** with the exact frozen 2,048 px q=0.85 JPEGs and `OCRPrompt.build` prompt (`$0.0000` paid API spend, `image_reads == 1` on all 24 calls):

- **`gemini-helium-low` (`workers=1`):** median **`17.11 s/p`** (mean `17.70 s/p`, range `12.80–26.49 s/p`)
- **`gemini-4-hydrogen-low` (`workers=1`):** median **`17.17 s/p`** (mean `18.14 s/p`, range `13.31–29.06 s/p`)
- **Paired ratio (Helium / Hydrogen median):** **`0.997×`** (Helium faster on 8/12 pages)
- **5-worker Helium burst check (5 typewritten pages):** median **`17.09 s/p`** (total wall `18.02 s` for all 5 pages), confirming neither `workers=5` nor Helium itself caused the `29.71 s/p` reading (`27.93 s/p` on these same 12 pages on 2026-12-19).

At `17.11 s/p`, `gemini-helium-app` fits comfortably inside the Setup Wizard's default 1,000-page / 8-hour batch (~`5.3 h` including overhead), restoring per-material / per-stratum Helium vs. Hydrogen routing without collapsing to a single fixed Gemini default. **Pass 26 caveat (2026-12-21):** `settings_routes.py` updated only `gemini-helium-app` to this Dec 20 reading (`17.11 s/p`) while leaving `gemini4-hydrogen-app` at its Dec 12 reading (`11.47 s/p`), baking a spurious `1.49×` speed penalty against Helium into `settings-routes-app.json` and `figures.json`; reconciling matched latency is queued in `W46.p26-gemini-routing-latency-and-effort`.

## Per-page paired timing (`workers=1`, interleaved AB/BA)

| Page | Kind | Order | Helium Low (s) | Hydrogen Low (s) | Orig Dec 19 Helium w5 (s) | Orig Dec 12 Hydrogen w3 (s) |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `p001-original` | typewritten | He→Hy | 26.49 | 29.06 | 15.95 | 10.89 |
| `p017-original` | typewritten | Hy→He | 20.45 | 21.82 | 22.98 | 10.13 |
| `p032-original` | typewritten | He→Hy | 24.08 | 16.09 | 31.61 | 11.14 |
| `p064-original` | typewritten | Hy→He | 15.81 | 14.54 | 26.46 | 11.30 |
| `p088-original` | typewritten | He→Hy | 12.80 | 13.31 | 27.04 | 10.52 |
| `p100-original` | typewritten | Hy→He | 15.22 | 17.71 | 36.80 | 10.94 |
| `p003-original` | printed | He→Hy | 17.53 | 21.20 | 25.84 | 13.28 |
| `p063-original` | printed | Hy→He | 18.36 | 17.79 | 25.80 | 11.82 |
| `p085-original` | printed | He→Hy | 16.95 | 14.16 | 32.42 | 9.64 |
| `p007-original` | handwritten | Hy→He | 13.33 | 14.27 | 28.81 | 10.35 |
| `p056-original` | handwritten | He→Hy | 17.28 | 21.12 | 29.67 | 10.75 |
| `p009-original` | mixed | Hy→He | 14.15 | 16.63 | 30.16 | 10.90 |
| **Median** | | | **17.11** | **17.17** | **27.93** | **10.89** |

*(Historical columns reconciled to `helium-owner96-latency-recheck.json` verbatim in Pass 26, 2026-12-21.)*

## Measurement card

- **Truth.** None needed; this measures wall-clock latency (`wall_s`, plus `duration_s` in JSON) and `image_reads == 1`, not OCR accuracy.
- **Selection.** Stratified 12-page subset of Owner 96 (6 typewritten, 3 printed, 2 handwritten, 1 mixed), chosen by document kind before the run.
- **Comparison.** Interleaved AB/BA at `workers=1` on the exact frozen 2,048 px q=0.85 JPEGs and `OCRPrompt.build` app prompt through `agy` (`$0` subscription), plus a 5-worker Helium burst on 5 typewritten pages. Historical columns come from different dates (Dec 12 Hydrogen w3 vs Dec 19 Helium w5) and reflect cross-date server-latency drift.
- **Noise.** Single run per page on `n = 12` pages (no bootstrap CI); `duration_s` medians (`11.49 s` Helium vs `12.98 s` Hydrogen) sit below `wall_s` (`17.11` vs `17.17 s`) due to CLI startup overhead.
- **Scope.** Measures `agy` subscription wall time in one 2026-12-20 window; proves Helium and Hydrogen share matched speed in the same window, not that `17.11 s/p` should be compared directly against Dec 12's `11.47 s/p` (`W46.p26-gemini-routing-latency-and-effort`).

Machine-readable record: [`helium-owner96-latency-recheck.json`](helium-owner96-latency-recheck.json).
