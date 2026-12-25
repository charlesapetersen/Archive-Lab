# 2026-12-24: Publish the ArchiveOCRBench rebuild; queue check

`$0`. Standing item stays open.

- All finished Colab jobs were already scored; no packs to consolidate; `autoqueue` waits (`paddle-vl16` `r100` 134p, `L149` 40p).
- Lane at 2 running, 7 queued. `7616fe` (QARI `mc141`) was still being refused a T4 High-RAM slot (16 tries).
- Generated outputs rebuilt from `7580fc821` and published as `fcadd8ff0` (last rebuild had been 14:31).
