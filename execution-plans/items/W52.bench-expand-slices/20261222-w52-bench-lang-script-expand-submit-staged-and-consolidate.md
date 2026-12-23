# Submit staged extension packs and consolidate rank-100 PaddleOCR batch

Following the 2026-12-22 walkthrough confirmation that `W52.bench-lang-script-expand` Colab uploads are covered by the standing 2026-10-25/11-29/12-13 authorizations, verified that none of the four staged packs overlapped running or queued jobs and queued all four at priority 3 under the primary checkout (`cwd: /Users/cp1/Claude/Archive Suite`).

| Pack | Pages | GPU / Shape | Priority / Rank | Job ID | Status |
| --- | ---: | --- | --- | --- | --- |
| `l73-n106-paddle-r100-20261222` | 74 | T4 Standard | p3 r100 | `20261222-193759557-W52.bench-lang-script-expand-a6e66f` | replaced by `mc75` |
| `l74-n113-ovis-r100-20261222` | 74 | T4 High-RAM | p3 r100 | `20261222-193759638-W52.bench-lang-script-expand-612248` | queued |
| `n109-paddle-r100-20261222` | 25 | T4 Standard | p3 r100 | `20261222-193759716-W52.bench-lang-script-expand-be8f8c` | replaced by `mc75` |
| `l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222` | 182 | T4 High-RAM | p3 r300 | `20261222-193759780-W52.bench-lang-script-expand-4dcc4f` | queued |

## Consolidation

Ran `ext_colab_batch.py consolidate --apply`, which atomically replaced the three compatible `p3 r100 T4:standard` PaddleOCR-VL-1.6 queued jobs (`e60e77` `n108-n111-l76`, `a6e66f` `l73-n106`, `be8f8c` `n109`) with a single consolidated pack:

- Pack: `mc75-paddle-r100-20261222` (219 pages, 444,008,175 image bytes, 6 strata: N108 40, N111 40, L76 40, L73 34, N106 40, N109 25)
- Job ID: `20261222-193815731-W52.bench-lang-script-expand-16172a` (p3 r100, T4 Standard)
- Candidates SHA-256: `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`
- Manifest SHA-256: `78caaf4d85bc275dc76c9387f97fc7a2955680578f058e95e0afabc9f5bde9ed`
- Pilots: `sks-codex-aitolahti__f89r`, `imp-sl-glavar__p039`, `real-biblioteca-ii-2923__ii-2923-f20r`

Queue moved from 1 running / 59 queued to 1 running / 61 queued. Staging/submission used zero Colab CU and $0 API spend.

Remaining small rank-100 gaps in `ext_colab_batch.py plan --batches`: `N114` (OvisOCR3, T4 High-RAM, 20p) and `L78` (PaddleOCR-VL-1.6, T4 Standard, 22p).
