# Stage and queue r200 Calamari and IndicOCR specialist packs

Checked `colab-job status --item W52.bench-lang-script-expand` (`1 running`: `695550`, `68 queued`), `ext_colab_batch.py consolidate` (no eligible small queued packs), and `ext_colab_batch.py plan --batches` (0 `r100`/`r300`/`r400` gaps; 8 `r200` specialist batches).

Confirmed recovered worktree ref `2cede79ef` (`wt/w52-spec-20261220-115715`) remains superseded on `origin/main` (already reconciled in `df03db68b`).

## Newly staged and submitted `r200` specialist packs (67 pages)

Built via `ext_colab_batch.py build` with SHA-256 verification against `manifest-ext-v1.jsonl` and queued at priority 3, rank 200 under the primary checkout (`cwd: /Users/cp1/Claude/Archive Suite`). Reused the fixed `coptic-all-calamari` spec from `b209e-calamari-fix-20261221` (which includes the `--data.pred_extension` fix and passed pilots on `N26`/`N50`) and the pinned `indic-ocr-09b` spec from `mc21-indic-n20-n89-20261220`.

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Manifest SHA-256 | Candidates SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| `n109-n112-calamari-r200-20261222b` | `coptic-all-calamari` | N109 (25), N112 (21) | 46 | 9,061,232 | T4 Standard | p3 r200 | `20261222-195515066-W52.bench-lang-script-expand-1b973e` | `2e2a737654e4d19d762da9f63276f4796d394504ebecf6680c5f84e3890a42e6` | `f66d571f63e6565228163663976ed8af254a5bdae76513364f7d0788dc379918` |
| `n110-indic-r200-20261222b` | `indic-ocr-09b` | N110 (21) | 21 | 12,836,380 | T4 Standard | p3 r200 | `20261222-195515128-W52.bench-lang-script-expand-df28ba` | `fc049c554e98d6fb7686a76406832b1659c549d6b851e0c15b99b701741e3b8e` | `acb3502ade40ae8f1ae1580f66c64b8cbaa925e717d2760caf27b6590dbf8336` |

Pilot pages:
- `n109-n112-calamari-r200-20261222b`: `boudhors-gurna-gorecki-letters-2017__co-040`, `boudhors-gurna-gorecki-letters-2017__co-255`, `clackson-bawit-documentary-papyri__tm118082`.
- `n110-indic-r200-20261222b`: `dna_0013_0071__dna_0013_0071-1r`, `dna_0002_0005__dna_0002_0005-1r`, `dna_0002_0109__dna_0002_0109-1r`.

Queue moved from **1 running / 68 queued** to **1 running / 70 queued**. `ext_colab_batch.py consolidate` reports no eligible small queued packs to merge. Zero Colab CU spent during staging/submission; $0 API spend.

## Remaining `r200` gaps in `ext_colab_batch.py plan --batches` (6 batches)

Previously staged packs exist in `~/Library/Caches/ArchiveSuiteRehearsal/` but are not currently queued; left for Drive/result audit before resubmitting so we do not repeat failed settings or overwrite partial replies:

- `qari-ocr-v03-2b` (`N59,N69,N40,N53,N8,N49,N52` 200p; `N54,N77,N74,N15,N48` 161p) — note `mc23b` (`N40` with `rep_penalty=1.05`) failed pilot 0/3; do not resubmit those settings.
- `honkoku-ocr` (`E13,E18,N7` 103p) — `b208b-honkoku-20261221` staged locally.
- `surya-fidel-hhd-ethiopic` (`N14,N67,N41` 100p) — `b206b-surya-ethi-20261221` staged locally.
- `urdu-nastaliq-qwen3vl-2b` (`N10` 40p) — `b205b-urdu-n10-20261221` staged locally.
- `sinhala-pali-lightonocr-1b` (`N38` 40p) — `b203b-spec-sinhala-n38-20261220` staged locally.
