# 2026-12-24 — Two overlap audits were named like score files

N196's and N198's CHURRO audits were committed as `ext-n196-audit.json` and `ext-n198-audit.json`. Every scorer
reads `bench-corpus/ext-*.json` as a score file, so `ext_colab_batch.py autoqueue` stopped with `KeyError: 'rows'`
(`ArchiveOCRBench/build.py` reads through the same function). Renamed to `N196-churro-audit.json` and
`N198-churro-audit.json`; contents unchanged. Name later audits `<ID>-churro-audit.json`, never `ext-…`.
Every finished Colab job was already scored; nothing was collected.
