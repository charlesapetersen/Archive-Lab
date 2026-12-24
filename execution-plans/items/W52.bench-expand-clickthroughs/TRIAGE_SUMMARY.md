# Click-Through Download Triage Summary

Generated: `2026-12-23` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 0 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 11 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 2 | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 0 | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **13** | |

## Already Frozen (Status Synced) (0)

_None._

## Ready for Immediate Extraction (11)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `americas-ailla-ocr` | Chuj (cac, Latin) & Sharanahua (mcd, Latin) — also Mam (mam), Tzeltal (tzh), Zoque (zoh), Miskito (miq), Quechua (quh/quch) | TBD | Scans/plates and target-script text present: 8 files (97.3 MB), 2600 PDF pp. (127 pp. w/ 127 imgs), 0 img files, 2,087,677 text chars [Latin 100% (1,655,073), Greek 0% (10)]. |
| `bikol-mintz-1971-microfiche` | Bikol and English (Latin) | Philippines, 20th-century typescript on microfiche; candidate for the Index category Degraded & Microfilm Sources | Scans/plates and target-script text present: 2 files (87.0 MB), 1018 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 1,437,083 text chars [Latin 100% (1,310,424)]. |
| `cebuano-bunye-yap-1971-microfiche` | Cebuano and English (Latin) | Philippines, 20th-century typescript on microfiche; candidate for the Index category Degraded & Microfilm Sources | Scans/plates and target-script text present: 2 files (84.1 MB), 836 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 1,271,017 text chars [Latin 100% (1,095,029)]. |
| `hiligaynon-motus-lessons-1971-microfiche` | Hiligaynon and English (Latin) | Philippines, 20th-century typescript on microfiche; candidate for the Index category Degraded & Microfilm Sources | Scans/plates and target-script text present: 2 files (36.1 MB), 449 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 623,748 text chars [Latin 100% (560,891)]. |
| `l9-sheffield-bln600` | 19th c. English newspaper (Latin) | 19th-century newspaper excerpts from microfilm (separate from frozen L9, which holds NewsBench only) | Bundled archive ready for extraction (1 zip, 1 nested zip, 68.1 MB). |
| `oceania-nukuoro-stories-1980` | Nukuoro (Latin) | Oceania Tier 3 (ID assigned after verification) | Scans/plates and target-script text present: 1 files (15.0 MB), 260 PDF pp. (260 pp. w/ 532 imgs), 0 img files, 1,040,613 text chars [Latin 100% (941,541)]. |
| `oceania-palauan-josephs-1990` | Palauan (Latin) | Oceania Tier 3 (ID assigned after verification) | Scans/plates and target-script text present: 2 files (26.0 MB), 560 PDF pp. (560 pp. w/ 562 imgs), 0 img files, 1,519,014 text chars [Latin 100% (1,327,129), Greek 0% (905), Modifier 0% (153)]. |
| `oceania-samoan-pratt-1893` | Samoan (Latin) | L22 | Scans/plates and target-script text present: 4 files (23.1 MB), 433 PDF pp. (433 pp. w/ 1306 imgs), 0 img files, 1,944,771 text chars [Latin 98% (1,674,937), Modifier 2% (37,806)]. |
| `sk-skriptor-sspt1` | Slovak, Czech, Upper Sorbian, German, Latin and Hungarian (Latin, including blackletter) | Slovak, Czech and Upper Sorbian historical print (open ground truth) | Scans/plates and target-script text present: 3 files (830.3 MB), 484 PDF pp. (483 pp. w/ 483 imgs), 0 img files, 1,208,188 text chars [Latin 100% (1,087,021)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |
| `yucatec-xiu-bolles` | Yucatec Maya (Latin) | unassigned | Scans/plates and target-script text present: 1 files (1.2 MB), 183 PDF pp. (21 pp. w/ 22 imgs), 0 img files, 381,045 text chars [Latin 100% (339,403)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (2)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `western-nahuatl-yanez-rosales` | Colonial Nahuatl (Latin) | unassigned | Has target-script text (322,006 chars) but <10 photographic plate/scan pages (3 PDF img pp., 0 img files); needs paired scans: 1 files (4.3 MB), 332 PDF pp. (3 pp. w/ 12 imgs), 0 img files, 344,268 text chars [Latin 100% (322,006), Greek 0% (10)]. |
| `xinka-zeeje-rogers` | Xinka and Spanish (Latin) | Tier 3 Americas colonial bilingual handwriting | Scan-only or minimal text layer (0 target chars); needs paired digital transcript: 1 files (20.6 MB), 16 PDF pp. (16 pp. w/ 16 imgs), 0 img files, 0 text chars [none]. |

## Drop Candidates (<10 Pages or Unsuitable) (0)

_None._
