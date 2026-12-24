# Queue first reads for N172, N163, N171 and N167 · 2026-12-23

All finished Colab results were already scored. Queued three jobs (priority 3, L4 fallback, existing compute
units, $0 API spend; references stay local):

| Job | Pack | Reader | Pages | Rank |
| --- | --- | --- | --- | --- |
| `…192023964-…-4420fe` | `n172-paddle-r100-20261223` | PaddleOCR-VL-1.6 | 11 | 100 |
| `…192024021-…-ba21ea` | `n163-n171-qari-r200-20261223` | Qari v0.3 (`max_side` 2800) | 23 | 200 |
| `…192024078-…-a93bf7` | `n167-indic-r200-20261223` | indic-ocr-0.9b | 30 | 200 |

Staged packs are under `ArchiveSuiteRehearsal/W52.bench-lang-script-expand-<pack>/`; keep them until scored.

## Ready leads screened, none frozen

- `oceania-samoan-pratt-1893`: still blocked (the keyed TEI drops macrons).
- `bikol-mintz-1971-microfiche`, `oceania-palauan-josephs-1990`: the references are publisher EPUBs converted
  from scans, with no documented proofreading. Do not freeze until the owner answers the N170 question in the
  Daemon Report, which concerns the same kind of source.
