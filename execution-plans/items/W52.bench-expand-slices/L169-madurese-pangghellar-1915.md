# L169 — Madurese (`mad`): *Pangghellăr Bhoeddhi* (c. 1915–1922, 15 pages, Tier 3)

- **Worker:** `W52.bench-expand-acquire-5` (slot 5 of 5, Tier 3 Southeast Asia, lease `a961d5e039e9`)
- **Language / Script:** Madurese (`mad`) / Latin (`Latn`, colonial orthography with retroflex `ḍ`/`ṭ` and vowel diacritics `ă`, `è`, `í`, `„…“`) — new language (0 prior Madurese strata)
- **Source:** W. Keizer (author), M. Wirjo-Wijoto (Madurese adaptation), W. K. de Bruin (illustrations), *Pangghellăr Bhoeddhi: Kètab bătja'an sè aghoena ḍă' para morèd è sakola'an Madhoeră*, Djilid I–II (Rijswijk Z.-H.: Blankwaardt & Schoonhoven; KB/Delpher `MMKB31:037617000`, Universitaire Bibliotheken Leiden `Br P 97-1823/1824`, accession stamp `23. 3. '22`; Wikimedia Commons `File:Pangghellar_Bhoeddhi.pdf`, SHA-1 `b0b866e962a364566091379ae46072557b458e43`, SHA-256 `fed072d32200c73930c0ee7912a8273f97670813f8e8ed7273482e3a5743992e`).
- **Date note:** `mad.wikisource.org` Index lists `Year=1915`, while KB PDF metadata lists `1922` (matching the accession stamp `23. 3. '22`); title pages print no year.
- **Draw:** 15 ProofreadPage level-4 validated pages (22,479 chars, 200 DPI PNG; `draw_sha256`: `97990e5e0e8f10ad213700fc5075b47ac08edbd83fcf92b50e1b08312fc06af1`).
  - Djilid I: PDF p. 122 (book p. 114, rev 4145)
  - Djilid II: PDF pp. 160 (p. 8, rev 2091), 161 (p. 9, rev 2095), 162 (p. 10, rev 2099), 165 (p. 13, rev 2111), 166 (p. 14, rev 2115), 167 (p. 15, rev 2119), 168 (p. 16, rev 2123), 174 (p. 20, rev 2152), 176 (p. 22, rev 2163), 180 (p. 26, rev 2190), 181 (p. 27, rev 2195), 183 (p. 29, rev 3763), 205 (p. 51, rev 4101), 256 (p. 98, rev 4167).
  - Pure prose on 11 pages; captionless inline drawings on pp. 160 & 162; illustrated drop-cap initials on pp. 176 (`Ḍ`) & 180 (`K`).
- **Staging script:** `ArchiveProcessor/scripts/segbench/corpus/l169_madurese_pangghellar_1915.py` (`script_sha256`: `cba8fbe2e25710e71e72714973a696a5e8d3481cec26d58c8a9b7f2169b29bbe`).
- **GT tier:** Tier 1 (`external-human-verified`, `mad.wikisource.org` ProofreadPage level 4). `publish_image=false`. Unscored ($0, 0 CU).
- **CHURRO-DS audit:** `ArchiveProcessor/segbench-results/bench-corpus/L169-churro-audit.json` (release `cbeaba69`, 107 shards / 99,491 rows, fast index, 148.27 MB RSS): 0 Madurese records, 0/99,491 exact image SHA-256 hits, 0/870 passage hits, 0/35,100 heldout dev/test perceptual matches (0 borderline), 0/105 intra-draw matches (0 borderline), 0 metadata hits, 0 manifest duplicates, 6 unrelated text hits (VOC/Dutch archival mentions).
- **Mirrors:** Dual-mirror verified (31 files, 29,317,096 bytes each) at `~/Models/archive-suite/bench-corpus/extension-v1/kept/L169` and `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/L169`.
- **Validations passed:** `test_gt_integrity`, `test_extension_manifest`, `build_validate` (under `uv run --with regex --with pillow --with rapidfuzz --with sacrebleu==2.5.1`).
- **Collision note:** Re-reserved from `L168` → `L169` after parallel `W52.bench-expand-acquire-4` landed Kunza `L168` (`aaec1358d`). Earlier Madurese `kept/L168` mirror was moved out to scratch before freezing `L169`.
