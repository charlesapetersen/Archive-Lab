# Stage and queue L80/L81 core-3 Colab packs and consolidate 5 batches

Checked `colab-job status --item W52.bench-lang-script-expand` (`1 running`: `695550`, `70 queued`), `ext_colab_batch.py consolidate` (no eligible small queued packs), and `ext_colab_batch.py plan --batches` (two new `r100` gaps from newly frozen `L80` Māori parliamentary print and `L81` Yucatec Maya Caste War letters, plus 6 existing `r200` specialist batches).

Confirmed recovered worktree ref `2cede79ef` (`wt/w52-spec-20261220-115715`) remains superseded on `origin/main` (`ArchiveProcessor/scripts/segbench/colab/peft_vlm_ocr_ext_run.py` is already present).

## Staged and submitted packs (L80 + L81, 180 model-pages)

Built via `ext_colab_batch.py build` with SHA-256 verification against `manifest-ext-v1.jsonl` (reusing the pinned `candidates.json` specs from `mc80` `paddle-vl16`, `mc81` `lightonocr3-4b`, and `mc82` `ovisocr3`). Queued at priority 3 under the primary checkout (`cwd: /Users/cp1/Claude/Archive Suite`):

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Status | Manifest SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| `l80-paddle-r100-20261222b` | `paddle-vl16` | L80 (40) | 40 | 2,244,443 | T4 Standard | p3 r100 | `20261222-200326350-W52.bench-lang-script-expand-bde3fa` | replaced by `mc87` | `d7da18807b2a0f3d5383f0b292a06a778a075ffcc4086a8ffbc72acb9b35cae6` |
| `l81-ovis-r100-20261222b` | `ovisocr3` | L81 (20) | 20 | 3,102,313 | T4 High-RAM | p3 r100 | `20261222-200326417-W52.bench-lang-script-expand-bf89e6` | replaced by `mc86` | `eadc7f04188677710697cccb395bd1bfad7571a0f5b8ca71a4eb81639a175553` |
| `l80-ovis-r300-20261222b` | `ovisocr3` | L80 (40) | 40 | 2,244,443 | T4 High-RAM | p3 r300 | `20261222-200326479-W52.bench-lang-script-expand-808634` | replaced by `mc89` | `d7da18807b2a0f3d5383f0b292a06a778a075ffcc4086a8ffbc72acb9b35cae6` |
| `l81-paddle-r300-20261222b` | `paddle-vl16` | L81 (20) | 20 | 3,102,313 | T4 Standard | p3 r300 | `20261222-200326548-W52.bench-lang-script-expand-9f5292` | replaced by `mc88` | `eadc7f04188677710697cccb395bd1bfad7571a0f5b8ca71a4eb81639a175553` |
| `l80-l81-lighton-r400-20261222b` | `lightonocr3-4b` | L80 (40), L81 (20) | 60 | 5,346,756 | L4 | p3 r400 | `20261222-200326613-W52.bench-lang-script-expand-71bf6b` | replaced by `mc90` | `0ae21ceb4b0f52155f30466254c5703eee949c926e1c902505f7ae84748256b6` |

## Consolidation (`ext_colab_batch.py consolidate --apply`)

Atomically replaced 10 compatible queued jobs with 5 consolidated packs, keeping the queue at **1 running / 70 queued** and saving 5 Colab cold-start/model-download cycles:

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Replaces | Manifest SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| `mc86-ov-r100-20261222` | `ovisocr3` | L74 (40), N113 (34), N114 (20), L81 (20) | 114 | 30,279,327 | T4 High-RAM | p3 r100 | `20261222-200333662-W52.bench-lang-script-expand-0e31b7` | `c918b5`, `bf89e6` | `a56eee40dc33f9658d1ac2e745eb0d693aabeeed4496c948e48ed01e19506740` |
| `mc87-paddle-r100-20261222` | `paddle-vl16` | L78 (22), L79 (20), L80 (40) | 82 | 47,471,825 | T4 Standard | p3 r100 | `20261222-200335018-W52.bench-lang-script-expand-376ce4` | `d3062b`, `bde3fa` | `ab2df1b4233be42d15f2543af0a79bde7a71ce6f893e005a6f14f330437788d8` |
| `mc88-paddle-r300-20261222` | `paddle-vl16` | N100 (40), N113 (34), L81 (20) | 94 | 18,140,972 | T4 Standard | p3 r300 | `20261222-200336114-W52.bench-lang-script-expand-7eb393` | `cce21c`, `9f5292` | `714ad6a8c80ae519c08f66dcdab1c0dda0c0b346caec6fda360f6ab4940b9f11` |
| `mc89-ov-r300-20261222` | `ovisocr3` | L79 (20), L80 (40) | 60 | 43,937,745 | T4 High-RAM | p3 r300 | `20261222-200337006-W52.bench-lang-script-expand-8053f2` | `059187`, `808634` | `4a1c4f144758b7a4cb63584461afae945fe041526cd9bc51a97a62329c674d4b` |
| `mc90-lo-r400-20261222` | `lightonocr3-4b` | N83 (23), L76 (40), L78 (22), L80 (40), L81 (20) | 145 | 455,242,492 | L4 | p3 r400 | `20261222-200340029-W52.bench-lang-script-expand-a58f70` | `a16563`, `71bf6b` | `5a45bba98bdbf0a3eee514edc5c5818db1450ec7d1ae6570802ee4ca1dd62ac2` |

## Remaining gaps in `ext_colab_batch.py plan --batches`

- `r100` / `r300` / `r400`: **none** across all **187** active extension strata (`0-local: 13`, `1-local: 51`, `2-local: 64`, `3+: 59`).
- `r200` specialists (6 batches, unchanged): `qari-ocr-v03-2b` (`N59,N69,N40,N53,N8,N49,N52` 200p; `N54,N77,N74,N15,N48` 161p), `honkoku-ocr` (`E13,E18,N7` 103p), `surya-fidel-hhd-ethiopic` (`N14,N67,N41` 100p), `urdu-nastaliq-qwen3vl-2b` (`N10` 40p), and `sinhala-pali-lightonocr-1b` (`N38` 40p) — previously staged locally; audit against Drive before resubmitting.

Zero Colab CU spent during staging/submission; $0 API spend; 0 subscription OCR calls; 0 heavy-lock use. Standing item stays open.
