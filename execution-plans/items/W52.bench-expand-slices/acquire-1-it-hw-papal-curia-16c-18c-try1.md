# W52.bench-expand-acquire-1 — `it-hw-papal-curia-16c-18c` (try 1/3)

- **Date:** 2026-12-25
- **Slot:** `it-hw-papal-curia-16c-18c` (Italian, `Latn`, `handwriting`, 16c–18c Papal State / Roman Curia administrative & diplomatic Italian MSS)
- **Lead:** `AAV / ASRm / Vatican DigiVatLib`
- **Outcome:** Empty pass — try 1/3 recorded (`bench_coverage_plan.json`).

## Sources checked

1. **Zenodo API** (4 targeted queries covering Vatican/Papal/Curia/Nunziatura/Avvisi/ASRm/AAV + Italian 16c–18c HTR/Transkribus/PAGE XML):
   - `14559525` *Cosimo Bartoli's Correspondence and Newsletters (1562–1572)* — automatic Transkribus transcriptions (not human GT) and Florentine/Venetian Medici provenance.
   - `23071693` Cardinal Farnese to nuncio Giovanni Poggio (7 Aug 1542, AAV) — single cipher letter (below 10p floor).
   - `24276847` Nuncio Filippo Sega cipher dispatch (9 Jan 1591) — single cipher dispatch (below 10p floor).
   - `18220238` PRIMA HTR — `.mlmodel` weights only, no open ground-truth dataset attached.
   - `16886728` LiDi 1.0 (Pirro Ligorio's *Enciclopedia delle Antichità*) — scholarly treatise, not Curia administrative/diplomatic.
2. **Hugging Face Datasets API** (`vatican`, `papal`, `avvisi`, `curia`, `italian manuscript`, `transkribus italian`, `htr italian`, `nunziatura`): no matching historical Italian Papal/Curia HTR dataset.
3. **GitHub / HTR-United**: no matching 16c–18c Italian Papal/Curia PAGE/ALTO XML ground-truth repo (`HTR-United/htr-united.github.io/contents/catalog` returned 404).
4. **Figshare API**: no matching open HTR dataset (only theses/chapters).
5. **Harvard Dataverse API**: HTTP 403 Forbidden.
6. **Newberry Italian Paleography (`CenterForDigitalHumanities/Newberry-Italian-paleography`)**: scanned all 103 `_transcriptions` files (excluding `055, 057, 058, 065, 072` already used in `L120`). Keyword matches (`034`, `064`, `067`, `311`) are short/non-Curia (`064` poetry, `067` Pisa 1695 funeral payments, `311` 1390–1410 chronicle, `034` c. 1560 life of Cardinal Polo & Marin de Cavalli Senate report).
7. **DigiVatLib IIIF + Internet Archive `documentisulbaro00orbauoft` (J.A.F. Orbaan, *Documenti sul Barocco in Roma*, 1920)**:
   - Confirmed **live IIIF manifests** on DigiVatLib: `MSS_Urb.lat.1057` (1584 canvases), `1067` (783), `1068` (861), `1069` (788), `1073` (1425), `1077` (1171), `1081` (1088), `1082` (1294), `1083` (1376), `1084` (1030), `1086` (556), and `MSS_Barb.lat.4315` (427).
   - 404 on DigiVatLib: `MSS_Vat.lat.8810`, `MSS_Urb.lat.813/818/1059/1060/1064/1065/1071/1072/1074/1075/1076/1078/1079/1080/1085/1087-1090`, `MSS_Barb.lat.2353/2733`.
   - Visually inspected `Urb.lat.1073` ff. `227r` and `458r` against Orbaan's printed text: **excerpt-only with expanded abbreviations** (e.g. `f. 458r` skips the entire top half of the folio and the bottom 4 lines, and expands `S. B.ne` → `Sua Beatitudine`, `28. m scudi` → `28 mila scudi`). Not usable as full-folio diplomatic GT.

## Notes for try 2/3

- Look for a **full-folio** diplomatic edition (no ellipses) or human-verified HTR GT (PAGE/ALTO XML) of ≥10 complete pages from `MSS_Urb.lat.1057/1067/1068/1069/1073/1077/1081-1084/1086`, `MSS_Barb.lat.4315`, or AAV/ASRm institutional HTR projects (e.g. Transkribus public collections, *Società Romana di Storia Patria* full-document appendices, Medici Archive Project / BIA, or Roma Tre).
- Temporary scratch files in `~/Library/Caches/ArchiveSuiteRehearsal/it_papal_curia/` were deleted after inspection.
