# Cancel OOM Urdu requeue (`25ccee`) and queue QARI + Indic `r200` specialist packs

No finished Colab runs had unscored complete strata beyond what was already recorded (`mc131` job `28cea4` is still mid-run at 96/165, latest snapshot 74 files with N201 and N205 already scored; `9fb68f` and `77b133` remain waiting on Colab allocation retries).

## Actions taken

1. **Cancelled `25ccee` (`b205c-urdu-n10-20261223`) before start.** It had been requeued on `--gpu T4 --high-mem` with note *"websocket dropped before start"*, but `results/b205c-urdu-n10-20261223/run_status.json` from prior job `154456` shows `state: FAILED` / `PILOT_FAILED` due to CUDA OOM on T4 (`free: 3.9 GiB`, trying to allocate `6.4–9.3 GiB` out of `15.6 GiB` VRAM; `--high-mem` only adds CPU RAM). Any retry of `urdu-nastaliq-ocr-qwen3vl-2b-GGUF` LoRA on `N10` needs `L4` (24 GiB VRAM) or a smaller `max_long_edge`.
2. **Staged and queued `n199-n201-n205-n206-qari-r200-20261224b` (`ba5cbb`, `p3 r200`).** `qari-ocr-v03-2b` (`vllm-ocr-ext`), 90 pages across `N199` (10p), `N201` (35p), `N205` (30p), `N206` (15p); `image_bytes: 87741762`; `manifest_sha256: 35e876d0ed426039063d5c996dc55fc4f5f6ec3c4d93edb3d238936bcdf6eeff`; `candidates_sha256: 135b18b1d81e76fe8a6668c91278f485f4ae14ce16444bbc6946504ad587b841`; pilots `N199:0`, `N201:0`, `N205:0`; `T4 --high-mem --fallback-gpu L4`.
3. **Staged and queued `n209-indic-r200-20261224` (`4e04f8`, `p3 r200`).** `indic-ocr-09b` (`vllm-ocr-ext`), 35 pages of `N209` (Sanskrit Devanagari pothi); `image_bytes: 27083246`; `manifest_sha256: a9e3a30135f31ba816075bd35a81d3794296d491f6fc6c48f8fb422ed1bffa1a`; `candidates_sha256: acb3502ade40ae8f1ae1580f66c64b8cbaa925e717d2760caf27b6590dbf8336`; pilots `N209:0`, `N209:1`, `N209:2`; `T4 --no-high-mem --fallback-gpu L4`.

Left `honkoku-ocr` (`N175`, `N178`, `N196`, `N198`, `N200`) waiting for `e829a5` (`mc112r`) to validate `det_input_size: 1024`.

## Next steps

- Once `28cea4` (`mc131`) finishes or snapshots additional strata, score the remaining 103 pages (`L147`, `N202`–`N204`, `N206`, `N207`).
- Collect and score `ba5cbb` (QARI on `N199`, `N201`, `N205`, `N206`) and `4e04f8` (Indic on `N209`) when done.
- Do not retry `b205c-urdu-n10-20261223` on T4; use `L4` or reduce `max_long_edge` if retrying.
