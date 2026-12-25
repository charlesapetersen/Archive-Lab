# 2026-12-24: Queue `mc147` first reads; no results waiting

`$0` (Colab subscription units). Standing item stays open.

- Every finished Colab job was already scored; the running jobs (`a62ecf`, `7616fe`, `6d6ab5`) had no fetched snapshot; `consolidate` dry run found nothing to merge.
- Submitted `mc147-paddle-r100-auto-20261224` (`0fc718`, `p3 r100`, `T4-std` fallback `L4`): `N244`, `N245`, `N251`, `N255`, `N257`, `N259`, `L156`, `L157`, 144p, with `ext_colab_batch.py autoqueue --apply --max-packs 1`, per the 2026-12-24 Daemon Report entry on upkeep's drive access.
- `L149` (40p, `r300`) still waits. Next session: score what has finished.
