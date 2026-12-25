#!/usr/bin/env python3
"""Stage 12 Russian handwritten field-notebook pages (N334) from K. M. Rychkov (1912).

Source:
  - Konstantin M. Rychkov (1882-1923), *Materials on the Limpeya dialect of the Tungus
    of the Turukhansk Krai* (July 1912), Siberian ethnographic & linguistic expedition
    field notebook.
  - Scans: Institute of Oriental Manuscripts, Russian Academy of Sciences (IOM RAS / IVR),
    Collection 49, Inventory 1, Item 6v (`49_1_6v.pdf`, 163 opening spreads, 2100x1666
    embedded JPEG). URL:
    `http://www.orientalstudies.ru/rus/images/stories/archives/tungus/49_1_6%D0%B2.pdf`
    Pinned SHA-256: `b3532123ecb3ff546dd7be7301c7b283b8c0bba6aa76c5cae758d9b1dac37232`
  - Ground truth: INEL Evenki Corpus v2.1 (`CC BY-NC-SA 4.0`), Universität Hamburg,
    Research Data Repository record 22291 (`evenki-2.1-lite.zip`), tier `ltr`
    (diplomatic transcription of Rychkov's original pre-reform Russian handwritten
    parallel translations in the right-hand column of each recto folio).
    Handle: `https://hdl.handle.net/11022/0000-0008-034C-0`
    Pinned SHA-256: `3dc76ca2e2b82f0071685b27d0c9c309cd163c7893019f1b4024b5f218904747`

Selection (12 clean single-column pre-reform Russian handwritten pages, folios 286-300):
  Every page is cropped cleanly to Rychkov's right-hand Russian column (removing the
  adjacent Evenki column, blank left verso, top folio number, and inter-text provenance
  headers/footers where present). All 12 selected `ltr` slices have zero `[?]` and zero
  `((...))` editorial uncertainty markers.

Requires `Pillow` and `pdfimages`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

STRATUM = "N334"
SOURCE = "iom-ras-49-1-6v-rychkov-1912"
PDF_URL = "http://www.orientalstudies.ru/rus/images/stories/archives/tungus/49_1_6%D0%B2.pdf"
CORPUS_URL = "https://www.fdr.uni-hamburg.de/record/22291"
CORPUS_FILE_URL = "https://www.fdr.uni-hamburg.de/record/22291/files/evenki-2.1-lite.zip"
EXPECTED_PDF_SHA256 = "b3532123ecb3ff546dd7be7301c7b283b8c0bba6aa76c5cae758d9b1dac37232"
EXPECTED_ZIP_SHA256 = "3dc76ca2e2b82f0071685b27d0c9c309cd163c7893019f1b4024b5f218904747"

DEFAULT_SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/tmp-rychkov-inspect"
DEFAULT_OUT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/bench-corpus" / STRATUM

LICENCE = (
    "Ground truth: CC BY-NC-SA 4.0 — Däbritz, Gusev & Stoynova (2026), INEL Evenki Corpus v2.1 "
    "(Universität Hamburg FDR 22291, https://hdl.handle.net/11022/0000-0008-034C-0). "
    "Scans: Institute of Oriental Manuscripts, Russian Academy of Sciences (IOM RAS), Coll. 49, "
    "inv. 1, item 6v (49_1_6v.pdf, open institutional web archive). "
    "Non-commercial benchmark evaluation use only; publish_image=false."
)

CONVENTION = (
    "Right-hand Russian column cropped cleanly from a single recto page of K. M. Rychkov's "
    "1912 Siberian expedition field notebook (pre-reform Russian cursive Cyrillic, preserving "
    "yat/hard-sign/decimal-i orthography and Rychkov's phonetic spellings/footnote markers "
    "on Evenki proper names). Ground truth is extracted verbatim from the diplomatic `ltr` "
    "tier of the CC BY-NC-SA 4.0 INEL Evenki Corpus v2.1 (Universität Hamburg), joined in "
    "reading order with whitespace normalized (UTF-8 NFC; zero PUA or U+FFFD)."
)

CONTAMINATION = (
    "INEL Evenki Corpus v2.1 published 2026 (Universität Hamburg FDR 22291, hdl:11022/"
    "0000-0008-034C-0); IOM RAS 49_1_6v.pdf scanned 2019. Note: Achim Rabus's Transkribus "
    "model Russian generic handwriting 2 (model 45595) and achimrabus/crnn-ctc-russian "
    "acknowledge INEL project material in training — exclude those models from scoring "
    "on N334. Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py."
)

# (folio, pdf_page, exb_name, ev_start_1based, ev_end_1based_incl, crop_box_frac, date, description)
PAGE_SPECS = [
    (
        286, 10, "Ny_19120708_ThreeStrongMen_flk", 1, 15,
        (0.722, 0.068, 0.985, 0.935), "1912-07-08",
        "Three Strong Men folklore note (start; lines 1-15)",
    ),
    (
        287, 12, "Ny_19120708_ThreeStrongMen_flk", 16, 35,
        (0.725, 0.062, 0.985, 0.935), "1912-07-08",
        "Three Strong Men folklore note (continuation; lines 16-35)",
    ),
    (
        289, 14, "Ny_19120708_Bear_nar", 8, 24,
        (0.725, 0.062, 0.985, 0.935), "1912-07-08",
        "Bear encounter narrative (continuation; lines 8-24)",
    ),
    (
        292, 17, "Ku_19120709_BearHunting_nar", 5, 23,
        (0.725, 0.052, 0.985, 0.915), "1912-07-09",
        "Bear hunting narrative (Mirkivul & Enene; lines 5-23)",
    ),
    (
        293, 18, "Dy_19120709_OldManPano_nar", 1, 13,
        (0.725, 0.115, 0.985, 0.935), "1912-07-09",
        "Old Man Pano narrative (Chanogir administration, start; lines 1-13)",
    ),
    (
        294, 19, "Dy_19120709_OldManPano_nar", 14, 32,
        (0.725, 0.050, 0.985, 0.905), "1912-07-09",
        "Old Man Pano narrative (middle; lines 14-32)",
    ),
    (
        295, 20, "Dy_19120709_OldManPano_nar", 33, 47,
        (0.725, 0.052, 0.985, 0.805), "1912-07-09",
        "Old Man Pano narrative (conclusion; lines 33-47)",
    ),
    (
        296, 21, "Be_19120710_HirogirKundogir_flk", 1, 13,
        (0.725, 0.315, 0.985, 0.935), "1912-07-10",
        "Hirogir & Kundogir clan legend (start; lines 1-13)",
    ),
    (
        297, 22, "Be_19120710_HirogirKundogir_flk", 14, 34,
        (0.725, 0.062, 0.985, 0.875), "1912-07-10",
        "Hirogir & Kundogir clan legend (middle I; lines 14-34)",
    ),
    (
        298, 23, "Be_19120710_HirogirKundogir_flk", 36, 58,
        (0.725, 0.062, 0.985, 0.905), "1912-07-10",
        "Hirogir & Kundogir clan legend (middle II; lines 36-58)",
    ),
    (
        299, 24, "Be_19120710_HirogirKundogir_flk", 60, 79,
        (0.725, 0.062, 0.985, 0.935), "1912-07-10",
        "Hirogir & Kundogir clan legend (conclusion; lines 60-79)",
    ),
    (
        300, 25, "Xe_19120710_OriginEvenks_flk", 1, 18,
        (0.725, 0.125, 0.985, 0.935), "1912-07-10",
        "Origin of Evenk clans & Limty river note (complete; lines 1-18)",
    ),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_line(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"[ \t]+", " ", s).strip()
    return s


def load_ltr_events(zf: zipfile.ZipFile, exb_index: dict[str, str], exb_name: str) -> list[str]:
    key = f"{exb_name}.exb"
    if key not in exb_index:
        raise KeyError(f"Missing {key} in INEL Evenki zip")
    root = ET.fromstring(zf.read(exb_index[key]))
    for tier in root.findall(".//tier"):
        if tier.attrib.get("category") == "ltr":
            return [ev.text or "" for ev in tier.findall("event")]
    raise ValueError(f"No ltr tier in {key}")


def stage(pdf_path: Path, zip_path: Path, out_dir: Path, skip_hash: bool = False) -> list[dict]:
    if not skip_hash:
        p_sha = sha256_file(pdf_path)
        if p_sha != EXPECTED_PDF_SHA256:
            raise SystemExit(f"PDF SHA-256 mismatch: {p_sha} != {EXPECTED_PDF_SHA256}")
        z_sha = sha256_file(zip_path)
        if z_sha != EXPECTED_ZIP_SHA256:
            raise SystemExit(f"ZIP SHA-256 mismatch: {z_sha} != {EXPECTED_ZIP_SHA256}")

    out_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    with zipfile.ZipFile(zip_path) as zf, tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        exb_index = {Path(n).name: n for n in zf.namelist() if n.endswith(".exb")}

        for folio, pdf_pg, exb_name, s_idx, e_idx, (x0, y0, x1, y1), doc_date, desc in PAGE_SPECS:
            # Extract native JPEG for this single PDF page
            prefix = td_path / f"f{folio}"
            subprocess.run(
                ["pdfimages", "-j", "-f", str(pdf_pg), "-l", str(pdf_pg), str(pdf_path), str(prefix)],
                check=True,
            )
            extracted = sorted(td_path.glob(f"f{folio}-*.jpg"))
            if not extracted:
                raise RuntimeError(f"No JPEG extracted for PDF page {pdf_pg} (folio {folio})")
            im = Image.open(extracted[0]).convert("RGB")
            w, h = im.size
            crop = im.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))
            page_id = f"rychkov-49-1-6v-f{folio}"
            img_file = pages_dir / f"{page_id}.jpg"
            crop.save(img_file, quality=92, optimize=True)
            cw, ch = crop.size

            events = load_ltr_events(zf, exb_index, exb_name)
            lines = [clean_line(events[i - 1]) for i in range(s_idx, e_idx + 1)]
            lines = [ln for ln in lines if ln]
            text = "\n".join(lines) + "\n"
            assert "[?]" not in text and "((" not in text, f"Uncertainty marker in {page_id}"
            assert "\ufffd" not in text, f"U+FFFD in {page_id}"

            gt_file = pages_dir / f"{page_id}.txt"
            gt_file.write_text(text, encoding="utf-8")

            rows.append({
                "stratum": STRATUM,
                "track": "breadth",
                "page_id": page_id,
                "source_page_id": f"folio-{folio}",
                "source_pdf_sha256": EXPECTED_PDF_SHA256,
                "source_zip_sha256": EXPECTED_ZIP_SHA256,
                "source": SOURCE,
                "source_work": (
                    f"K. M. Rychkov (1912), Materials on the Limpeya dialect of the Tungus "
                    f"(IOM RAS 49-1-6v), f.{folio} — {exb_name}"
                ),
                "source_page": f"49_1_6v.pdf p.{pdf_pg} (folio {folio}, right column; {exb_name} ltr {s_idx}-{e_idx})",
                "source_filename": img_file.name,
                "language": "Russian",
                "iso_639_3": "rus",
                "script": "Cyrl",
                "doc_type": "handwriting",
                "kind": f"1912 Russian ethnographic field notebook ({desc})",
                "era": "Early 20th century (1912 Siberian expedition field notebook)",
                "document_date": doc_date,
                "publication_city": "Turukhansk Krai (field recording); St. Petersburg (archive)",
                "publication_country": "Russia",
                "collection": (
                    "Institute of Oriental Manuscripts, Russian Academy of Sciences (IOM RAS), "
                    "Coll. 49, inv. 1, item 6v; INEL Evenki Corpus v2.1 (Universität Hamburg FDR 22291)."
                ),
                "item_url": f"{PDF_URL}#page={pdf_pg}",
                "image_url": PDF_URL,
                "edition_url": CORPUS_URL,
                "reference_url": CORPUS_FILE_URL,
                "paper_url": "https://doi.org/10.5281/zenodo.8233695",
                "gt_origin": "external-human-unreviewed",
                "licence": LICENCE,
                "licence_permits_images": False,
                "publish_image": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": cw,
                "height": ch,
                "image_sha256": sha256_file(img_file),
                "truth_sha256": sha256_file(gt_file),
                "truth_chars": len(text.rstrip("\n")),
                "truth_lines": len(lines),
            })

    manifest_path = out_dir / "source-pairs.jsonl"
    with manifest_path.open("w", encoding="utf-8") as mf:
        for r in rows:
            mf.write(json.dumps(r, ensure_ascii=False) + "\n")

    draw_digest = hashlib.sha256(
        "\n".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in rows).encode("utf-8")
    ).hexdigest()
    print(f"Staged {len(rows)} pages into {out_dir}")
    print(f"draw_sha256: {draw_digest}")
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(f"Total chars: {total_chars}, total lines: {total_lines}")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", type=Path, default=DEFAULT_SCRATCH / "49_1_6v.pdf")
    ap.add_argument("--zip", type=Path, default=DEFAULT_SCRATCH / "evenki-2.1-lite.zip")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--skip-hash", action="store_true")
    args = ap.parse_args()
    stage(args.pdf, args.zip, args.out, skip_hash=args.skip_hash)


if __name__ == "__main__":
    main()
