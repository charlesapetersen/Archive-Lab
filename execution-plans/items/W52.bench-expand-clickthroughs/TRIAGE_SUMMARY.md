# Click-Through Download Triage Summary

Generated: `2026-12-23` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 0 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 11 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 4 | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 0 | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **15** | |

## Already Frozen (Status Synced) (0)

_None._

## Ready for Immediate Extraction (11)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `americas-ailla-ocr` | Chuj (cac, Latin) & Sharanahua (mcd, Latin) — also Mam (mam), Tzeltal (tzh), Zoque (zoh), Miskito (miq), Quechua (quh/quch) | TBD | Scans/plates and target-script text present: 8 files (97.3 MB), 2600 PDF pp. (127 pp. w/ 127 imgs), 0 img files, 2,087,677 text chars [Latin 100% (1,655,073), Greek 0% (10)]. |
| `central-asia-chaghatay-schluessel` | Chaghatay (Arabic / Central Asian Nasta'liq script) | unassigned | Scans/plates and target-script text present: 1 files (20.7 MB), 287 PDF pp. (51 pp. w/ 270 imgs), 0 img files, 397,190 text chars [Latin 83% (278,901), Arabic 17% (58,477), Modifier 0% (604)]. |
| `oceania-nukuoro-stories-1980` | Nukuoro (Latin) | Oceania Tier 3 (ID assigned after verification) | Scans/plates and target-script text present: 1 files (15.0 MB), 260 PDF pp. (260 pp. w/ 532 imgs), 0 img files, 1,040,613 text chars [Latin 100% (941,541)]. |
| `oceania-samoan-pratt-1893` | Samoan (Latin) | L22 | Scans/plates and target-script text present: 4 files (23.1 MB), 433 PDF pp. (433 pp. w/ 1306 imgs), 0 img files, 1,944,771 text chars [Latin 98% (1,674,937), Modifier 2% (37,806)]. |
| `oceania-tongan-collocott-jps-1925` | Tongan and English (Latin) | Oceania Tier 3 (ID assigned after verification) | Scans/plates and target-script text present: 4 files (4.6 MB), 47 PDF pp. (47 pp. w/ 49 imgs), 0 img files, 211,067 text chars [Latin 100% (190,807)]. |
| `oceania-yasawa-raven-hart-jps-1953` | Yasawa (Western Fijian), Bau Fijian and English (Latin) | Oceania Tier 3 (ID assigned after verification) | Scans/plates and target-script text present: 2 files (1.9 MB), 25 PDF pp. (25 pp. w/ 26 imgs), 0 img files, 64,661 text chars [Latin 100% (58,084)]. |
| `sk-skriptor-sspt1` | Slovak, Czech, Upper Sorbian, German, Latin and Hungarian (Latin, including blackletter) | Slovak, Czech and Upper Sorbian historical print (open ground truth) | Scans/plates and target-script text present: 3 files (830.3 MB), 484 PDF pp. (483 pp. w/ 483 imgs), 0 img files, 1,208,188 text chars [Latin 100% (1,087,021)]. |
| `tenek-conversacion-hurch-melendez` | Eastern Tének (Huastec) / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 1 files (14.9 MB), 292 PDF pp. (64 pp. w/ 65 imgs), 0 img files, 385,976 text chars [Latin 100% (350,358), Greek 0% (3), Modifier 0% (2)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |
| `yiddish-arnheim-turniansky` | Yiddish (Hebrew) | yi-hw-early-modern (open Tier 1 slot: 16c-18c Western Yiddish cursive letters) | Scans/plates and target-script text present: 3 files (6.9 MB), 100 PDF pp. (42 pp. w/ 44 imgs), 0 img files, 126,285 text chars [Hebrew 74% (73,440), Latin 26% (26,277)]. |
| `yucatec-xiu-bolles` | Yucatec Maya (Latin) | unassigned | Scans/plates and target-script text present: 1 files (1.2 MB), 183 PDF pp. (21 pp. w/ 22 imgs), 0 img files, 381,045 text chars [Latin 100% (339,403)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (4)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `oceania-kusaiean-lee-1976` | Kosraean (Latin) with English definitions | unassigned | Has target-script text (689,839 chars) but <10 photographic plate/scan pages (0 PDF img pp., 0 img files); needs paired scans: 1 files (20.7 MB), 340 PDF pp. (0 pp. w/ 0 imgs), 0 img files, 781,603 text chars [Latin 100% (689,839)]. |
| `syriac-hatch-dated-mss-1946` | Syriac (Estrangela, Serto / West Syriac, East Syriac / Nestorian, Melkite) | unassigned | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (631.2 MB), 500 PDF pp. (500 pp. w/ 1363 imgs), 0 img files, 368,106 text chars [Latin 97% (299,906), Halfwidth 2% (4,759), Fullwidth 1% (3,732)]. |
| `western-nahuatl-yanez-rosales` | Colonial Nahuatl (Latin) | unassigned | Has target-script text (322,006 chars) but <10 photographic plate/scan pages (3 PDF img pp., 0 img files); needs paired scans: 1 files (4.3 MB), 332 PDF pp. (3 pp. w/ 12 imgs), 0 img files, 344,268 text chars [Latin 100% (322,006), Greek 0% (10)]. |
| `xinka-zeeje-rogers` | Xinka and Spanish (Latin) | Tier 3 Americas colonial bilingual handwriting | Scan-only or minimal text layer (0 target chars); needs paired digital transcript: 1 files (20.6 MB), 16 PDF pp. (16 pp. w/ 16 imgs), 0 img files, 0 text chars [none]. |

## Drop Candidates (<10 Pages or Unsuitable) (0)

_None._
