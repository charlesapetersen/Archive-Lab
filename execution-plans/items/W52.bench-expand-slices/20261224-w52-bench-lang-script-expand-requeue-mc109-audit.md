# 2026-12-24: Audit Colab queue & Dec 24 results, requeue `mc109` BDRC Tibetan (`dbb53b`)

Offline, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Audited Dec 24 Colab results against `ArchiveProcessor/segbench-results/bench-corpus/`:** confirmed `mc130`, `mc131`, `mc128`, `mc129`, `mc127`, `mc126`, `mc74`, `n209`, `n182`, and `n180` are all scored. No newly completed packs await scoring.
2. **Checked running `mc106` (`9fb68f`, `qari-ocr-v03-2b` on `T4:high-mem`):** mid-run snapshot remains at `163/226` (`N15`, `N8`, `N49`, `N48` already scored; `N52` `24/40`, `N118` `0/24`, `N120` `0/23`).
3. **Detected and requeued dropped `mc109` BDRC Tibetan pack:** job `925dc5` (`mc109-bdrc-tibetan-ocr-r200-20261223`, `N103` + `N123`, 41p `bdrc-tibetan-ocr` on `L4`) exited `rc=1` after 22 L4 allocation refusals with 0 results saved. Verified `pack-type.json` is correctly `peft-vlm-ocr-ext` (`adapter: "transformers"`) and requeued as **`20261224-114923285-W52.bench-lang-script-expand-dbb53b`** (`p3 r200`, `L4`, `--cwd "/Users/cp1/Claude/Archive Suite"`).
4. **Checked `ext_colab_batch.py plan --limit 500` and `autoqueue` dry run across newly frozen strata (`N225`–`N232`):**
   - `bandit-ocr` (`N229`, 23p Hangul brush letters) is Sherlock-lane (`ovis` group, requires `configuration_dots.py` patch); kept off Colab per 2026-12-22 walkthrough.
   - `honkoku-ocr` (`N175`, `N178`, `N196`, `N198`, `N200`) remains gated behind `4ca912` (`mc112r`).
   - `urdu-nastaliq-qwen3vl-2b` (`N222`) remains gated behind `326a8b` (`b205d` on `N10`).
   - `autoqueue` dry run shows 2 `paddle-vl16` packs pending (`L153,N209,N211,N212,N213,N214,N217,N208` 173p; `N218,N220,N221,N222,N223,N224,N225,N227` 160p) — left for scripted upkeep per owner 2026-12-23 rule.
   - Queue now holds **2 running** (`9fb68f` `mc106`, `44dc04` `n223-n224-indic` retrying T4 alloc) and **9 queued** (`107845`, `b7797b`, `98a93f`, `ba5cbb`, `326a8b`, `7da84d`, `4ca912`, `683795`, `dbb53b`).

## Next steps

- Score remaining `mc106` strata (`N52`, `N118`, `N120`) as `9fb68f` snapshots/completes.
- Collect and score `44dc04` (Indic Tamil), `dbb53b` (`mc109` BDRC), `7da84d` (`N145` BDRC), `4ca912` (`mc112r` Honkoku), `326a8b` (`b205d` Urdu), and queued QARI packs (`107845`, `b7797b`, `98a93f`, `ba5cbb`, `683795`).
