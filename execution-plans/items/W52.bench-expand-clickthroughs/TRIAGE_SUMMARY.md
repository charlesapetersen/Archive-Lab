# Click-Through Download Triage Summary

Generated: `2026-12-23` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 3 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 22 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 5 | Missing either ≥20 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 1 | Unsuitable (<20-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **31** | |

## Already Frozen (Status Synced) (3)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `l14-nzetc-legal-maori` | Māori (Latin) | L80 | Already frozen as L80 (40 pp. in manifest); lead notes cite frozen stratum L80 (verified in manifest). |
| `l22-rarotonga-jps-1919` | Cook Islands Māori and English (Latin) | L85 | Already frozen as L85 (21 pp. in manifest); lead notes cite frozen stratum L85 (verified in manifest). |
| `yucatec-caste-war-bolles` | Yucatec Maya (Latin) | L81 | Already frozen as L81 (20 pp. in manifest); manifest L81 shares exact URL (www.davidsbooks.org/tratados.pdf). |

## Ready for Immediate Extraction (22)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `africa-north-arabic-medieval-nubia-khan` | Arabic (Arabic) | new (Nubia / Qasr Ibrim medieval Arabic documentary manuscripts) | Scans/plates and target-script text present: 1 files (50.9 MB), 856 PDF pp. (154 pp. w/ 228 imgs), 0 img files, 679,022 text chars [Latin 89% (512,195), Arabic 11% (61,020), Modifier 0% (2,109)]. |
| `africa-north-coptic-ghazali` | Sahidic Coptic (Coptic) | new (Sudan / medieval Coptic funerary epigraphy) | Scans/plates and target-script text present: 1 files (9.9 MB), 340 PDF pp. (190 pp. w/ 436 imgs), 0 img files, 855,422 text chars [Latin 90% (642,897), Coptic 5% (36,286), Greek 4% (27,347)]. |
| `africa-north-coptic-leipzig` | Sahidic Coptic (Coptic) | new (Upper Egypt / late antique documentary Coptic ostraca) | Scans/plates and target-script text present: 1 files (29.8 MB), 792 PDF pp. (73 pp. w/ 123 imgs), 0 img files, 1,209,356 text chars [Latin 91% (913,263), Coptic 8% (77,582), Greek 1% (13,035)]. |
| `americas-ailla-ocr` | Chuj (cac, Latin) & Sharanahua (mcd, Latin) — also Mam (mam), Tzeltal (tzh), Zoque (zoh), Miskito (miq), Quechua (quh/quch) | TBD | Scans/plates and target-script text present: 8 files (97.3 MB), 2600 PDF pp. (127 pp. w/ 127 imgs), 0 img files, 2,087,677 text chars [Latin 100% (1,655,073), Greek 0% (10)]. |
| `ancient-aramaic-idumea-porten-yardeni-v4` | Imperial Aramaic (Aramaic script) | unassigned | Scans/plates and target-script text present: 1 files (116.9 MB), 571 PDF pp. (394 pp. w/ 874 imgs), 0 img files, 642,404 text chars [Latin 95% (446,213), Hebrew 5% (21,581), Modifier 0% (71)]. |
| `ancient-bgu20-berlin-papyri-reiter` | Ancient Greek (Greek) | unassigned | Scans/plates and target-script text present: 1 files (9.2 MB), 352 PDF pp. (42 pp. w/ 61 imgs), 0 img files, 635,945 text chars [Latin 87% (470,191), Greek 13% (70,237), Modifier 0% (9)]. |
| `en-hamilton-anson-1925` | English (Latin, roundhand) | unassigned | Scans/plates and target-script text present: 1 files (12.2 MB), 389 PDF pp. (389 pp. w/ 1182 imgs), 0 img files, 472,230 text chars [Latin 100% (440,045), Greek 0% (38), Arabic 0% (8)]. |
| `kiche-berlin-y2997` | K’iche’ / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 89 files (29.1 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 44 img files, 2,005,499 text chars [Latin 100% (1,177,761), Cyrillic 0% (105), Modifier 0% (3)]. |
| `l14-avakonohiki-lca-book2` | Hawaiian (Latin, manuscript) | Oceania Tier 3 (ID assigned after verification) | Scans/plates and target-script text present: 7 files (190.8 MB), 3784 PDF pp. (3784 pp. w/ 3880 imgs), 0 img files, 1,427,344 text chars [Latin 100% (985,146)]. |
| `l25-smithsonian-naa` | North America Indigenous languages (manuscript) | L25 | Scans/plates and target-script text present: 3 files (19.3 MB), 408 PDF pp. (204 pp. w/ 204 imgs), 0 img files, 236,954 text chars [Latin 100% (169,594), Modifier 0% (634), Superscript 0% (107)]. |
| `l9-sheffield-bln600` | 19th c. English newspaper (Latin) | L9 | Bundled archive ready for extraction (1 zip, 1 nested zip, 68.1 MB). |
| `lt-milkus-kudikiu-prietelius` | Lithuanian (Latin) | Lithuanian Tier 2 national-language gap, early print | Scans/plates and target-script text present: 35 files (14.5 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 34 img files, 1,608,065 text chars [Latin 100% (563,400)]. |
| `n21-dtab-tibetan` | Tibetan (Tibetan script) | N21 | Scans/plates and target-script text present: 61 files (11.8 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 32 img files, 137,248 text chars [Latin 79% (61,399), Tibetan 21% (16,280)]. |
| `nahuatl-codex-sierra-terraciano` | Nahuatl (Latin) | unassigned | Scans/plates and target-script text present: 1 files (10.4 MB), 270 PDF pp. (82 pp. w/ 677 imgs), 0 img files, 454,426 text chars [Latin 100% (413,116)]. |
| `oceania-dawes-notebook-b` | Dharug and English (Latin) | new (Sydney / Dharug historical handwriting) | Scans/plates and target-script text present: 81 files (9.9 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 135,507 text chars [Latin 100% (109,041)]. |
| `oceania-moopono-g11` | Hawaiian and English (Latin) | new (Hawaiian manuscript verse, pending overlap review) | Scans/plates and target-script text present: 2 files (491.4 MB), 81 PDF pp. (81 pp. w/ 81 imgs), 0 img files, 75,981 text chars [Latin 100% (70,271), Modifier 0% (102)]. |
| `oceania-nukuoro-stories-1980` | Nukuoro (Latin) | Oceania Tier 3 (ID assigned after verification) | Scans/plates and target-script text present: 1 files (15.0 MB), 260 PDF pp. (260 pp. w/ 532 imgs), 0 img files, 1,040,613 text chars [Latin 100% (941,541)]. |
| `oceania-samoan-pratt-1893` | Samoan (Latin) | L22 | Scans/plates and target-script text present: 4 files (23.1 MB), 433 PDF pp. (433 pp. w/ 1306 imgs), 0 img files, 1,944,771 text chars [Latin 98% (1,674,937), Modifier 2% (37,806)]. |
| `oceania-woleaian-dictionary-1976` | Woleaian (Latin) | Oceania Tier 3 (ID assigned after verification) | Scans/plates and target-script text present: 3 files (31.8 MB), 1345 PDF pp. (390 pp. w/ 393 imgs), 0 img files, 1,931,531 text chars [Latin 100% (1,696,447)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |
| `yucatec-vienna-acuna` | Yucatec Maya / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 1 files (47.1 MB), 534 PDF pp. (534 pp. w/ 919 imgs), 0 img files, 1,345,667 text chars [Latin 100% (1,148,072)]. |
| `yucatec-xiu-bolles` | Yucatec Maya (Latin) | unassigned | Scans/plates and target-script text present: 1 files (1.2 MB), 183 PDF pp. (21 pp. w/ 22 imgs), 0 img files, 381,045 text chars [Latin 100% (339,403)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (5)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `africa-north-coptic-kellis-vii` | Coptic (Coptic) | new (Dakhleh Oasis / fourth-century Coptic documentary papyrus) | Has >=20 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (25.9 MB), 391 PDF pp. (20 pp. w/ 20 imgs), 0 img files, 524,968 text chars [Latin 100% (398,658), Modifier 0% (1)]. |
| `africa-north-coptic-tt29` | Sahidic Coptic (Coptic) | new (Egypt / late antique documentary Coptic ostraca) | Has >=20 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (32.8 MB), 225 PDF pp. (133 pp. w/ 921 imgs), 0 img files, 145,212 text chars [Latin 100% (75,393), Greek 0% (10)]. |
| `africa-north-old-nubian-ibrim-iii-browne` | Old Nubian (Nubian alphabet) | unassigned | Has >=20 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (7.7 MB), 184 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 143,041 text chars [Latin 100% (110,502)]. |
| `ancient-aramaic-idumea-ephal-naveh` | Imperial Aramaic (Aramaic script) | unassigned | Has >=20 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (12.3 MB), 104 PDF pp. (104 pp. w/ 312 imgs), 0 img files, 75,540 text chars [Latin 100% (54,103)]. |
| `western-nahuatl-yanez-rosales` | Colonial Nahuatl (Latin) | unassigned | Has target-script text (322,006 chars) but <20 photographic plate/scan pages (3 PDF img pp., 0 img files); needs paired scans: 1 files (4.3 MB), 332 PDF pp. (3 pp. w/ 12 imgs), 0 img files, 344,268 text chars [Latin 100% (322,006), Greek 0% (10)]. |

## Drop Candidates (<20 Pages or Unsuitable) (1)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `nepalica-e2730-0028` | Nepali (Devanagari) | Nepali Devanagari archival handwriting, proposed | Below 20-page floor (max capacity 14): 15 files (11.7 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 14 img files, 96,599 text chars [Latin 78% (54,547), Devanagari 22% (15,376), Han 0% (10)]. |
