# Upkeep's first-read autoqueue was refused by macOS

- **Found:** `colab-autoqueue/submitted.jsonl` did not exist, while a dry run offered two packs. `last-upkeep.log`
  (04:13 pass) shows `PermissionError: [Errno 1] Operation not permitted` listing
  `~/Library/Application Support/Archive Suite/ArchiveSuite-Colab/results`, a symlink to
  `/Volumes/Archive Test/AgentManager-offload/...`, under `/usr/bin/python3` (Xcode Python 3.9).
- **Measured:** the same interpreter's dry run succeeds from an engine session.
- **Reasoned, not tested:** macOS grants removable-volume access per launching program, and the background hook's
  has none. Permissions were not changed.
- **Queued from the session:** `mc126-paddle-r100-auto-20261224` (128p, `f41e42`),
  `mc127-paddle-r100-auto-20261224` (207p, `46f6ad`), `mc128-paddle-r100-auto-20261224` (145p, `df3fea`). $0 API.
  Waiting for more pages or age: `L144, L145, N174, N176, N182` (110p).
- **Also checked:** the finished jobs `colab-job status` lists were already scored or diagnosed. `honkoku-ocr` for
  `N175`/`N178` still waits for `e829a5` to validate the 1024 detector input.
