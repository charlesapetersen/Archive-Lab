#!/usr/bin/env python3
"""Stage N373: Waldo L. Schmitt Tortugas Field Journal (1924).

Closes Tier 1.a slot ``en-hw-19c-20c-medical-scientific`` (19c–mid-20c English
clinical casebooks, laboratory notebooks & field journals, 1840–1960) with 12
clean, visually verified 1-to-1 handwritten narrative pages (both ink and
pencil cursive, July 15 – August 21, 1924) from Smithsonian carcinologist
Waldo L. Schmitt's field journal at the Carnegie Institution's Marine
Laboratory, Dry Tortugas, Florida.

Sources:
- Images: Internet Archive ``waldolschmittpa00schml`` (Smithsonian Institution
  Archives / Biodiversity Heritage Library / Smithsonian Field Book Project;
  ``waldolschmittpa00schml.pdf``, 72 leaves, resized to max-edge 2048 px RGB
  JPEG q90; ``publish_image=false``, ``licence_permits_images=false``).
- Transcriptions: Internet Archive ``waldolschmittpa00schmm`` (Smithsonian
  Institution Archives typed archival transcript of the same field book,
  ``waldolschmittpa00schmm.pdf``, 53 leaves). Because the archival typed
  transcript is a scanned typescript (noisy DjVu OCR), all 12 page texts were
  read directly from the rendered typescript page images and visually
  cross-checked against the corresponding original handwritten notebook pages.

Alignment & GT policy (Tier 2 reference, external-human-unreviewed):
- Every selected original handwritten leaf maps cleanly 1-to-1 to a complete
  contiguous entry on its paired archival typescript page (zero dropped lines,
  zero interleaved leaves, zero ``?`` blank gaps).
- On pages where a typed archival leaf continues onto the next original leaf
  (p29, p40, p47, p50, p54, p66), the transcription stops cleanly at the exact
  boundary of the original handwritten leaf.
- On p58 (leaf 104), the archivist's pencil correction ``Hypnea`` for typed
  ``Hymea`` is used (matching Schmitt's handwritten page).
- Unicode NFC normalized; original scientific spelling, measurements, and
  abbreviations retained verbatim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
from PIL import Image

STRATUM = "N373"
SOURCE = "en-schmitt-tortugas-1924"
ORIG_IA_ID = "waldolschmittpa00schml"
TX_IA_ID = "waldolschmittpa00schmm"
ORIG_IA_URL = f"https://archive.org/details/{ORIG_IA_ID}"
TX_IA_URL = f"https://archive.org/details/{TX_IA_ID}"
ORIG_PDF_URL = f"https://archive.org/download/{ORIG_IA_ID}/{ORIG_IA_ID}.pdf"
TX_PDF_URL = f"https://archive.org/download/{TX_IA_ID}/{TX_IA_ID}.pdf"
MAX_EDGE = 2048
JPEG_QUALITY = 90

LICENCE = (
    "Images: Smithsonian Institution Archives / Biodiversity Heritage Library "
    "(Internet Archive waldolschmittpa00schml; Smithsonian Field Book Project; "
    "no explicit licenseurl — private evaluation only, publish_image=false, "
    "licence_permits_images=false). Transcription: Smithsonian Institution "
    "Archives typed archival transcript (Internet Archive "
    "waldolschmittpa00schmm)."
)

CONVENTION = (
    "Verbatim English transcription read visually from the Smithsonian "
    "Institution Archives typed transcript (waldolschmittpa00schmm.pdf) and "
    "cross-checked page-by-page against the original handwritten field journal "
    "(waldolschmittpa00schml.pdf) for 12 clean 1-to-1 narrative pages "
    "(July 15 – August 21, 1924; ink and pencil cursive, with margin notes "
    "and scientific binomial nomenclature). Stops cleanly at each original "
    "leaf boundary; archivist pencil corrections (e.g., Hypnea for Hymea on "
    "leaf 104) incorporated; Unicode NFC (Tier 2 external-human-unreviewed)."
)

PAGES: list[dict[str, object]] = [
    {
        "page_id": "schmitt1924_p01_l47",
        "orig_pdf_page": 1,
        "leaf": 47,
        "tx_pdf_page": 1,
        "tx_leaf": 1,
        "document_date": "1924-07-15",
        "kind": "Tortugas field journal, July 15, 1924 — arrival, launch specs & Fort Jefferson (ink)",
    },
    {
        "page_id": "schmitt1924_p29_l75",
        "orig_pdf_page": 29,
        "leaf": 75,
        "tx_pdf_page": 15,
        "tx_leaf": 15,
        "document_date": "1924-07-24",
        "kind": "Tortugas field journal, July 24, 1924 — Vellela dredge, Gebia & Portunid color notes (pencil)",
    },
    {
        "page_id": "schmitt1924_p39_l85",
        "orig_pdf_page": 39,
        "leaf": 85,
        "tx_pdf_page": 24,
        "tx_leaf": 23,
        "document_date": "1924-07-30",
        "kind": "Tortugas field journal, July 30, 1924 — Long Key seining & Bush Key reef (ink)",
    },
    {
        "page_id": "schmitt1924_p40_l86",
        "orig_pdf_page": 40,
        "leaf": 86,
        "tx_pdf_page": 25,
        "tx_leaf": 24,
        "document_date": "1924-07-31",
        "kind": "Tortugas field journal, July 31, 1924 — hardiness of Xanthids in stagnant water (ink)",
    },
    {
        "page_id": "schmitt1924_p47_l93",
        "orig_pdf_page": 47,
        "leaf": 93,
        "tx_pdf_page": 31,
        "tx_leaf": 29,
        "document_date": "1924-08-05",
        "kind": "Tortugas field journal, August 5, 1924 — boat dredge off Loggerhead Key & Calappa (pencil)",
    },
    {
        "page_id": "schmitt1924_p50_l96",
        "orig_pdf_page": 50,
        "leaf": 96,
        "tx_pdf_page": 33,
        "tx_leaf": 31,
        "document_date": "1924-08-07",
        "kind": "Tortugas field journal, August 7, 1924 — dredging East Key & Middle Key (pencil)",
    },
    {
        "page_id": "schmitt1924_p52_l98",
        "orig_pdf_page": 52,
        "leaf": 98,
        "tx_pdf_page": 34,
        "tx_leaf": 32,
        "document_date": "1924-08-08",
        "kind": "Tortugas field journal, August 8, 1924 — laboratory upkeep & Bird Key Harbor dredging (pencil)",
    },
    {
        "page_id": "schmitt1924_p54_l100",
        "orig_pdf_page": 54,
        "leaf": 100,
        "tx_pdf_page": 36,
        "tx_leaf": 34,
        "document_date": "1924-08-10",
        "kind": "Tortugas field journal, August 10, 1924 — Loggerhead Key beach & sketch map (pencil)",
    },
    {
        "page_id": "schmitt1924_p58_l104",
        "orig_pdf_page": 58,
        "leaf": 104,
        "tx_pdf_page": 41,
        "tx_leaf": 38,
        "document_date": "1924-08-14",
        "kind": "Tortugas field journal, August 14, 1924 — loggerhead sponge & Long Key Shoal (pencil)",
    },
    {
        "page_id": "schmitt1924_p62_l108",
        "orig_pdf_page": 62,
        "leaf": 108,
        "tx_pdf_page": 45,
        "tx_leaf": 41,
        "document_date": "1924-08-17",
        "kind": "Tortugas field journal, August 17, 1924 — Stenopus hispidus & beach cross-section (pencil)",
    },
    {
        "page_id": "schmitt1924_p65_l111",
        "orig_pdf_page": 65,
        "leaf": 111,
        "tx_pdf_page": 47,
        "tx_leaf": 43,
        "document_date": "1924-08-20",
        "kind": "Tortugas field journal, August 20, 1924 — Callianassa burrows & Bush Key reef (pencil)",
    },
    {
        "page_id": "schmitt1924_p66_l112",
        "orig_pdf_page": 66,
        "leaf": 112,
        "tx_pdf_page": 48,
        "tx_leaf": 44,
        "document_date": "1924-08-21",
        "kind": "Tortugas field journal, August 21, 1924 — Hippa search & Mithrax verrucosus (pencil)",
    },
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--src-dir",
        type=pathlib.Path,
        required=True,
        help="Directory holding waldolschmittpa00schml.pdf, waldolschmittpa00schmm.pdf, and hi_orig/orig_pXX.jpg",
    )
    parser.add_argument(
        "--tx-dir",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Models/archive-suite/bench-corpus/N373/pages",
        help="Directory holding verified archival typescript .txt files for each page",
    )
    parser.add_argument(
        "--out",
        type=pathlib.Path,
        required=True,
        help="Output staging directory",
    )
    args = parser.parse_args()

    orig_pdf = args.src_dir / f"{ORIG_IA_ID}.pdf"
    tx_pdf = args.src_dir / f"{TX_IA_ID}.pdf"
    orig_pdf_sha = sha256_file(orig_pdf)
    tx_pdf_sha = sha256_file(tx_pdf)

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    pairs = []
    manifest_rows = []
    digest_h = hashlib.sha256()
    total_lines = 0
    total_chars = 0

    for entry in PAGES:
        pid = str(entry["page_id"])
        pnum = int(entry["orig_pdf_page"])
        leaf = int(entry["leaf"])
        tx_p = int(entry["tx_pdf_page"])
        tx_leaf = int(entry["tx_leaf"])
        src_img = args.src_dir / "hi_orig" / f"orig_p{pnum:02d}.jpg"

        out_base = f"{SOURCE}__{pid}"
        out_img = pages_dir / f"{out_base}.jpg"
        out_txt = pages_dir / f"{out_base}.txt"
        src_txt = args.tx_dir / f"{out_base}.txt"

        im = Image.open(src_img).convert("RGB")
        w, h = im.size
        if max(w, h) > MAX_EDGE:
            scale = MAX_EDGE / max(w, h)
            im = im.resize((int(round(w * scale)), int(round(h * scale))), Image.LANCZOS)
        im.save(out_img, format="JPEG", quality=JPEG_QUALITY)
        rw, rh = im.size

        text = unicodedata.normalize("NFC", src_txt.read_text(encoding="utf-8").strip()) + "\n"
        out_txt.write_text(text, encoding="utf-8")

        img_sha = sha256_file(out_img)
        txt_sha = sha256_file(out_txt)
        n_lines = len(text.splitlines())
        n_chars = len(text)
        total_lines += n_lines
        total_chars += n_chars

        digest_h.update(f"{out_base}\t{img_sha}\t{txt_sha}\n".encode("utf-8"))

        pairs.append({
            "source": SOURCE,
            "page_id": pid,
            "image": f"pages/{out_base}.jpg",
            "truth": f"pages/{out_base}.txt",
            "orig_pdf_page": pnum,
            "leaf": leaf,
            "tx_pdf_page": tx_p,
            "tx_leaf": tx_leaf,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "truth_lines": n_lines,
            "truth_chars": n_chars,
        })

        manifest_rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": pid,
            "language": "English",
            "script": "Latn",
            "doc_type": "handwriting",
            "era": "Early 20c scientific field journal (1924)",
            "document_date": entry["document_date"],
            "collection": (
                "Waldo L. Schmitt Papers: field notes, Tortugas, July 15–August 26, 1924, "
                "Smithsonian Institution Archives / Biodiversity Heritage Library / "
                "Smithsonian Field Book Project."
            ),
            "source_work": (
                f"Waldo L. Schmitt Tortugas Field Journal — {entry['document_date']} "
                f"(leaf {leaf}, orig PDF p.{pnum}, typed leaf {tx_leaf})"
            ),
            "kind": entry["kind"],
            "source_page": f"orig PDF p.{pnum} (leaf {leaf}) / tx PDF p.{tx_p} (leaf {tx_leaf})",
            "source_filename": f"{out_base}.jpg",
            "image": f"pages/{out_base}.jpg",
            "truth": f"pages/{out_base}.txt",
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "reference_pdf_sha256": tx_pdf_sha,
            "source_pdf_sha256": orig_pdf_sha,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "width": rw,
            "height": rh,
            "edition_url": ORIG_IA_URL,
            "item_url": f"{ORIG_IA_URL}/page/n{pnum - 1}",
            "image_url": ORIG_PDF_URL,
            "reference_url": TX_IA_URL,
            "reference_pdf_url": TX_PDF_URL,
            "publication_city": "Dry Tortugas, Florida (Carnegie Institution Marine Laboratory)",
            "publication_country": "US",
            "licence": LICENCE,
            "licence_permits_images": False,
            "publish_image": False,
            "gt_origin": "external-human-unreviewed",
            "convention": CONVENTION,
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit "
                "(metadata, passage, exact image SHA-256, held-out perceptual)."
            ),
        })

    draw_sha256 = digest_h.hexdigest()
    pairs_path = args.out / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in pairs) + "\n",
        encoding="utf-8",
    )
    manifest_path = args.out / "manifest-rows.jsonl"
    manifest_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )

    summary = {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(PAGES),
        "total_lines": total_lines,
        "total_chars": total_chars,
        "draw_sha256": draw_sha256,
        "source_pairs_sha256": sha256_file(pairs_path),
        "orig_pdf_sha256": orig_pdf_sha,
        "tx_pdf_sha256": tx_pdf_sha,
    }
    (args.out / "stage-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
