# Click-Through Download Triage Summary

Generated: `2026-12-25` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 0 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 4 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 5 | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 1 | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **10** | |

## Already Frozen (Status Synced) (0)

_None._

## Ready for Immediate Extraction (4)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `dakh-historical-arabic-hw-ocr` | Arabic (Arabic) | new (Arabic historical handwritten pages, 8 distinct books) | Scans/plates and target-script text present: 245 files (10.4 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 38,205 text chars [Arabic 81% (23,300), Latin 19% (5,614)]. |
| `el-patmos-byzantine-charters` | Byzantine Greek (Grek, manuscript chancery and legal hands) | el-hw-byz-documentary-charters (Tier 1.a) | Scans/plates and target-script text present: 2 files (88.3 MB), 940 PDF pp. (940 pp. w/ 940 imgs), 0 img files, 2,138,994 text chars [Greek 96% (1,726,077), Latin 4% (80,726)]. |
| `uk-javorskyj-sermons-2025` | Ukrainian / Ruthenian (Cyrl — 17c Ruthenian manuscripts) | uk-hw-cossack-skoropys (Tier 1.b) | Scans/plates and target-script text present: 1 files (14.9 MB), 489 PDF pp. (42 pp. w/ 42 imgs), 0 img files, 870,736 text chars [Cyrillic 50% (407,070), Latin 50% (400,155), Greek 0% (22)]. |
| `vi-brill-vernacular-han-nom-2024` | Vietnamese (Hani — 18c–19c Chữ Nôm semi-cursive manuscripts) | vi-hw-nom-cursive (Tier 1.b) | Scans/plates and target-script text present: 1 files (20.2 MB), 354 PDF pp. (65 pp. w/ 2376 imgs), 0 img files, 647,633 text chars [Latin 99% (582,240), Han 1% (7,790), Kana 0% (106)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (5)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `africa-isixit-isigidimi-sama-xosa` | isiXhosa (Latin) | new (Southern Africa / 1870s isiXhosa Lovedale newspaper print) | Scan-only or minimal text layer (0 target chars); needs paired digital transcript: 41 files (21.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 0 text chars [none]. |
| `oceania-kusaiean-lee-1976` | Kosraean (Latin) with English definitions | unassigned | Text layer is machine OCR; needs a human-checked reference text: 1 files (20.7 MB), 340 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 781,603 text chars [Latin 100% (689,839)]. |
| `syc-ibn-akfani-garshuni-2026` | Garshuni / Syriac (Syrc) | syc-hw-garshuni-archival (Tier 1.b) | Has target-script text (14,861 chars) but <10 photographic plate/scan pages (3 PDF img pp., 0 img files); needs paired scans: 1 files (2.4 MB), 305 PDF pp. (3 pp. w/ 6 imgs), 0 img files, 439,086 text chars [Latin 60% (225,508), Arabic 23% (84,775), Hebrew 11% (42,898)]. |
| `syriac-hatch-dated-mss-1946` | Syriac (Estrangela, Serto / West Syriac, East Syriac / Nestorian, Melkite) | unassigned | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (631.2 MB), 500 PDF pp. (500 pp. w/ 1363 imgs), 0 img files, 368,106 text chars [Latin 97% (299,906), Halfwidth 2% (4,759), Fullwidth 1% (3,732)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Text layer is machine OCR; needs a human-checked reference text: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |

## Drop Candidates (<10 Pages or Unsuitable) (1)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `ta-desideri-tamil-papers-muse` | Tamil (Taml — historical paper manuscript) | ta-hw-paper-19c-20c (Tier 1.b, exhausted 3/3) | Transliteration-only and <10 plate pages: 1 files (2.0 MB), 21 PDF pp. (7 pp. w/ 9 imgs), 0 img files, 35,305 text chars [Latin 100% (31,408)]. |
