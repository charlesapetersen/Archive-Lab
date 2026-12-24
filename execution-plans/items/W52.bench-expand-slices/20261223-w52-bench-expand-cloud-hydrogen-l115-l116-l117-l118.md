# W52.bench-expand-cloud-hydrogen — L115, L116, L117, L118 (2026-12-23)

Scored four unscored frozen extension strata (70 pages total) via `ext_cloud_hydrogen.py --strata L115,L116,L117,L118,L119 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock). The run exited gracefully with code 75 when `$AGENT_STATE/drain-request.json` ("a doc-fix is pending") appeared during L119; the 4 completed strata were scored offline with `--score-only`:
- **L115** (1939–1940 Spanish letters by Spanish republican refugees in France, `paris8-carexil-fr`, 27 pp., Tier 1) — routed to `gemini-helium-low`
- **L116** (19th c. Italian autograph private correspondence, `cnr-bellini-correspondence`, 10 pp., Tier 1) — routed to `gemini-helium-low`
- **L117** (Early Modern Italian Venetian printed dance rules and etiquette, `lindahl-caroso-nobilta`, 20 pp., Tier 1) — routed to `gemini-helium-low`
- **L118** (1977 Javanese printed language instruction, `negesi-wacan-1977`, 13 pp., Tier 1) — routed to `gemini-helium-low`

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L115 (1939–1940 ES refugee letters) | `gemini-helium-low` | 27/27 | 94.98% (93.21%–96.44%) | 96.93% | 91.57% | 94.30% | 5.09% | `ext-l115-helium-20261223.{json,md}` |
| L116 (19th c. IT private letters) | `gemini-helium-low` | 10/10 | 90.96% (86.32%–94.74%) | 92.74% | 90.67% | 85.69% | 9.07% | `ext-l116-helium-20261223.{json,md}` |
| L117 (Early Modern IT dance print) | `gemini-helium-low` | 20/20 | 97.78% (96.96%–98.40%) | 98.26% | 89.94% | 93.34% | 2.24% | `ext-l117-helium-20261223.{json,md}` |
| L118 (1977 Javanese print) | `gemini-helium-low` | 13/13 | 95.48% (94.67%–96.18%) | 95.88% | 92.71% | 91.62% | 4.69% | `ext-l118-helium-20261223.{json,md}` |

## Notes

- **Drain pause (L119 partial cache):** `ext_cloud_hydrogen.py` stopped with exit 75 on `drain-request.json` ("a doc-fix is pending") after caching **6/13** L119 (`asfi-statuti-del-podesta`, 14th c. Florentine documentary cursive) replies on attempt 1 (`statuti-19-27r`, `73r`, `35v`, `36v`, `34v`, `34r`) under `~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-cloud-hydrogen-cache/L119/`. Resume next session with `--strata L119,L120,L121,L122,L123 --routing auto --workers 5`.
- **Reliability:** Zero transport retries, zero image-read retries, and zero copyright refusals across all 70 scored pages (`image_reads == 1` on all 70 receipts) plus the 6 cached L119 pages.
- **Starting quota:** Weekly `96.0%`, five-hour `95.7%` (no post-batch quota check because scoring ran offline via `--score-only`).
- **Recovered worktree check:** The 2026-12-19 retired worktree (`e2a1bd2d`) is already an ancestor of `origin/main`.
- **External-volume paths:** `L72` and `L84` remain unavailable in default search dirs.
- Standing item stays `[ ]`.
