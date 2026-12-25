# 2026-12-24 — Queue `mc158` (`paddle-vl16` `r100`, 118p)

- Cost: `$0` (no paid API calls; no new local GPU run).
- Verified all 118 pages (472/472 image + truth SHA-256 checks across both `~/Models/archive-suite/bench-corpus/extension-v1/kept` and `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept`, 0 bad) for `L165`, `L166`, `N279`, `N281`, `N280`, `L167`, `L168`, `L169`.
- `ext_colab_batch.py scan` confirmed all 11 pending `r100` strata ready (`L165..L170`, `N271`, `N279..N282`).
- Submitted `mc158-paddle-r100-auto-20261224` (`20261224-221426544-W52.bench-lang-script-expand-f72f9f`, `p3 r100`, T4-std fallback L4, 118p, 85.6 MB) via `ext_colab_batch.py autoqueue --apply --max-packs 1`.
  - `manifest_sha256`: `bd709df74ec55d03e0567c9394b7356ce650a779c2c1799166b4c22b8ef87592`
  - `candidates_sha256`: `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`
  - Pilot: `pessoa-bnp-e3-20c-hw__bnp-e3-20-66r`, `bsb-cgm102-dietsche-catoen__cgm102-f1v`, `bn-serampore-1833-marshman__p450`
- Checked remaining queues and snapshots:
  - `ext_colab_batch.py consolidate`: no small queued packs eligible for consolidation.
  - `ext_colab_batch.py autoqueue` (after submit): `L170,N271,N282` (54p, 11.0 MB `r100`) and `L149` (40p, 40.8 MB `r300`) waiting for more pages or age; `lightonocr3-4b`, `ovisocr3` left for Sherlock bundle.
  - `ext_colab_batch.py plan`: 425 active strata (`0-local: 6, 1-local: 33, 2-local: 109, 3+: 277, specialists: 70`), `0` unqueued `r200` specialists.
  - Running snapshots: `mc146` (`dc2573`, `qari-ocr-v03-2b` `r200`) at 99/162 pages (`L155` 10/40 in progress); `mc148` (`8415ec`, `paddle-vl16` `r100`) retrying L4 allocation.
  - Live Colab queue after submission: `2 running`, `12 queued`.
- Model: Gemini Helium (Medium).
