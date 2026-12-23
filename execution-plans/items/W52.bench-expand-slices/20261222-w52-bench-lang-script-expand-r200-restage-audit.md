# Audit and submit restaged r200 Urdu, Ethiopic, and Japanese specialist packs

Checked `colab-job status --item W52.bench-lang-script-expand` (started at `1 running / 70 queued`; `695550` requeued during the check), `colab_cli_run.py check` (`2280.37 CU`, `1` active assignment at `2.17 CU/hr`), `ext_colab_batch.py consolidate` (no eligible small queued packs), and `ext_colab_batch.py plan --batches` (0 `r100`/`r300`/`r400` gaps across all **188** active extension strata; 6 `r200` specialist batches).

Confirmed recovered worktree manifest `20261221-144252-wt_w52-spec-20261220-115715-fpgfkfi0/info.json` (`wt/w52-spec-20261220-115715`, `2cede79ef`) has empty `status.txt` and `staged.patch` (0 bytes).

## Submitted restaged `r200` specialist packs (243 pages)

Verified that the three restaged packs (`b205b`, `b206b`, `b208b`) have:
- **Runner parity with `origin/main`:** `diff -u` against `ArchiveProcessor/scripts/segbench/colab/{peft_vlm,surya,honkoku}_ocr_ext_run.py` returned empty (all include the fixed `slug_for_row` that reads `row['id']` / `row['slug']` before falling back to `row['page_id']`).
- **Image integrity:** internal SHA-256 verification passed with `0` mismatches across all `243` images (`40 + 100 + 103`).
- **No duplicates:** zero matching entries in `colab/queue/` or `colab/running/` prior to submission.

Submitted from the primary checkout (`cwd: /Users/cp1/Claude/Archive Suite`) at priority 3, rank 200 on `L4` with `--fallback-gpu T4:high-mem` (`--max-wall-s 5400` outer / `3600` inner):

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Fallback | Priority / Rank | Job ID | Manifest SHA-256 | Candidates SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| `b205b-urdu-n10-20261221` | `urdu-nastaliq-qwen3vl-2b` | N10 (40) | 40 | 33,199,171 | L4 / `T4:high-mem` | p3 r200 | `20261222-201507350-W52.bench-lang-script-expand-a335e7` | `ab03e61c2d440cfe5c3fc98da9d9ff9d0209c3ef75ec1809147c3e0c955dfb1a` | `fc541933078c6d5b72194c0241a464d6c8399a8a8f70b91cef826f834d2f83df` |
| `b206b-surya-ethi-20261221` | `surya-fidel-hhd-ethiopic` | N14, N41, N67 (100) | 100 | 140,947,314 | L4 / `T4:high-mem` | p3 r200 | `20261222-201507412-W52.bench-lang-script-expand-43db4d` | `e67285022a0c0b08a0cf93c404e4693a47c42ee053ef18d566b8bc8565d7c556` | `ba115389ec08f0bfcfd4f94d6214a1236936ae35d86a397a087c9cf05cf20263` |
| `b208b-honkoku-20261221` | `honkoku-ocr` | E13, E18, N7 (103) | 103 | 64,582,711 | L4 / `T4:high-mem` | p3 r200 | `20261222-201507485-W52.bench-lang-script-expand-1f4fcf` | `b9174d4962c0395df80ba8099e4c81b15b2cb5b554fa6130e5f120397d7e6bd9` | `9fee9f611a4f6a549f184284e2c00c88bddf61d80f438cbe6fb8a9ee32a985f8` |

Pilot pages:
- `b205b-urdu-n10-20261221`: `duti-urdu-print__duti-b175-p004`, `duti-urdu-print__duti-b165-p082`, `duti-urdu-print__duti-b106-p010`.
- `b206b-surya-ethi-20261221`: `bl-or718__040v`, `emufi-bl-geez__or_719_f011v`, `bnf-ethiopien-616__079v`.
- `b208b-honkoku-20261221`: `utokyo-earthquake-l000455__l000455-032`, `ndl-yosano-paris-dispatches__p141`, `jawikisource-kokkaron-1905__leaf081`.

Queue moved to **0 running / 74 queued** for `W52.bench-lang-script-expand` (note: two p2 jobs were running on the shared Colab lane during this check).

## Audit of remaining `r200` specialists (not resubmitted unchanged)

- `b203b-spec-sinhala-n38-20261220` (`pathnirvana/sinhala-pali-ocr-lightonocr-1b`, `N38` 40p): pilot failed `0/3` (`repetition_penalty=1.05`, `max_tokens=6144`) — sampled reply `1981_1_45.json` looped `"locklocklock..."` (model targets Sinhala-script Pali Buddhist editions, not modern Sinhala legal acts). Do not resubmit unchanged.
- `qari-ocr-v03-2b` (`N59,N69,N40,N53,N8,N49,N52` 200p; `N54,N77,N74,N15,N48` 161p): partial local results exist (`mc03-qari-r200-20261219`: 35/304 JSON files; `mc04-qari-r200-20261219`: 3/57; `mc20c-qari-n81-n87-20261220`: 35/61; `status.json` says `full` from earlier stop before scoring). `mc23`/`mc23b` (`N40`) failed pilot `0/3` even with `repetition_penalty=1.05`, and `mc65` (`N45`/`N102`) hit `VLLMValidationError: decoder prompt length 16396 > 16384`. Needs targeted resume/parameter adjustment before resubmitting.

Zero Colab CU spent during this audit/submission; $0 API spend; 0 subscription OCR calls; 0 heavy-lock use. Standing item stays open.
