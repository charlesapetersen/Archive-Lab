# Queue mc129 while upkeep is still refused

- **Found:** the 04:13 upkeep pass on 2026-12-24 failed `colab first-read autoqueue` with the same `PermissionError` as before. No finished job was waiting to be scored (3 running, 11 queued).
- **Queued from the session** (`ext_colab_batch.py autoqueue --apply`): `mc129-paddle-r100-auto-20261224`, job `4a1dd7`, `PaddleOCR-VL-1.6`, 161 pages, `L140, L143, L144, L145, N174, N176, N182`. $0 API. Unscored.
- **Open:** until macOS lets the background job read the results folder, first reads queue only when a session runs the script.
