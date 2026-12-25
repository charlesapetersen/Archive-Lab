#!/usr/bin/env python3
"""Stage L174: Otomí / Hñähñu — Códice de Huichapan (c. 1632, BNAH 35-60).

Uses the 12 verified high-resolution INAH photographic folio JPGs staged in
~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/americas-otomi-codice-huichapan/folios/
paired with David Charles Wright Carr's 2015 born-digital diplomatic paleographic
transcription PDF (El-Codice-de-Huichapan_Wright-Carr_2015.pdf).

All extraction uses pure Python + pdftotext (no network, no heavy-lock).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path
from PIL import Image

STRATUM = "L174"
SOURCE = "inah-bnah-codice-huichapan-1632"
CLICK_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/americas-otomi-codice-huichapan"
FOLIOS_DIR = CLICK_DIR / "folios"
PDF_PATH = CLICK_DIR / "El-Codice-de-Huichapan_Wright-Carr_2015.pdf"
STAGE_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/l174-otomi-huichapan-stage"

# Exact verified mapping: (page_id, image_filename, folio_header_prefix, source_page_num)
PAGE_MAP = [
    ("f01r", "codice_1137.jpg", "Folio 1 recto/página 1", 1),
    ("f01v", "codice_1138.jpg", "Folio 1 verso/página 2", 2),
    ("f04v", "codice_1139.jpg", "Folio 4 verso/página 8 (fragmento)", 8),
    ("f06r", "codice_1141.jpg", "Folio 6 recto/página 11", 11),
    ("f07v", "codice_1142.jpg", "Folio 7 verso/página 14", 14),
    ("f12v", "codice_1144.jpg", "Folio 12 verso/página 24", 24),
    ("f14r", "codice_1145.jpg", "Folio 14 recto/página 27", 27),
    ("f25v", "codice_1147.jpg", "Folio 25 verso/página 50", 50),
    ("f27r", "codice_1148.jpg", "Folio 27 recto/página 53", 53),
    ("f27v", "codice_1149.jpg", "Folio 27 verso/página 54", 54),
    ("f31r", "codice_1150.jpg", "Folio 31 recto/página 61", 61),
    ("f32r", "codice_1152.jpg", "Folio 32 recto/página 63", 63),
]

EDITORIAL_BRACKETS_RE = re.compile(
    r"\[(?:"
    r"borrado(?:/roto)?|roto(?:/borrado)?|ilegible(?:/roto)?|tachado(?:/roto)?|"
    r"roto|borrado|ilegible|en blanco|sic[^\]]*|\?|"
    r"al margen[^\]]*|entre renglones:?|sello:?|a mano:?|otra mano[^\]]*|"
    r"tachado:[^\]]*|agregad[oa]s?[^\]]*"
    r")\]",
    re.IGNORECASE,
)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_folio_sections(pdf_path: Path) -> dict[str, str]:
    raw = subprocess.check_output(
        ["pdftotext", "-layout", str(pdf_path), "-"],
        text=True,
        errors="replace",
    )
    raw = raw.replace("\x0c", "\n")
    parts = re.split(r"(?m)^(Folio \d+ [^\n]+)$", raw)
    out: dict[str, str] = {}
    for i in range(1, len(parts), 2):
        hdr = parts[i].strip()
        body = parts[i + 1]
        out[hdr] = body
    return out


def clean_diplomatic_text(body: str) -> str:
    # Remove form feeds and standalone PDF page number footers
    text = body.replace("\x0c", "\n")
    # Remove structural column labels
    text = re.sub(r"(?m)^\s*Columna (?:izquierda|derecha)\s*$", "", text)
    # Remove standalone numeric PDF page footers (indented far right)
    text = re.sub(r"(?m)^[ \t]{20,}\d+\s*$", "", text)
    # Remove purely editorial bracketed apparatus notes
    text = EDITORIAL_BRACKETS_RE.sub(" ", text)
    # Remove remaining square brackets around paleographic expansions (e.g., s[an] -> san, a[ñ]os -> años)
    text = text.replace("[", "").replace("]", "")
    # Collapse horizontal whitespace per line and drop empty duplicate blank lines
    cleaned_lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            cleaned_lines.append(line)
    return unicodedata.normalize("NFC", "\n".join(cleaned_lines).strip())


def main() -> None:
    sections = extract_folio_sections(PDF_PATH)
    pages_dir = STAGE_DIR / "pages"
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for page_id, img_name, hdr, src_page in PAGE_MAP:
        if hdr not in sections:
            raise SystemExit(f"Missing folio header in PDF: {hdr!r}")
        img_src = FOLIOS_DIR / img_name
        if not img_src.exists():
            raise SystemExit(f"Missing image file: {img_src}")

        truth = clean_diplomatic_text(sections[hdr])
        if not truth:
            raise SystemExit(f"Empty truth for {page_id} ({hdr})")

        img_dst = pages_dir / f"{SOURCE}__{page_id}.jpg"
        txt_dst = pages_dir / f"{SOURCE}__{page_id}.txt"
        shutil.copy2(img_src, img_dst)
        txt_dst.write_text(truth + "\n", encoding="utf-8")

        with Image.open(img_dst) as im:
            w, h = im.size

        img_sha = sha256_file(img_dst)
        txt_sha = sha256_file(txt_dst)
        row = {
            "collection": "Códice de Huichapan (c. 1632, BNAH Testimonios Pictográficos 35–60, San Mateo Huichapan, Hidalgo, Mexico)",
            "contamination": (
                "17th-century archival manuscript held by BNAH/INAH (Mexico), digitized on "
                "repositorio.inah.gob.mx/o-53547. Diplomatic transcription by David Charles Wright Carr "
                "(2015 PDF revision, © 2001). No dedicated Otomí/Hñähñu OCR/HTR model found on Hugging Face "
                "(only text-only normalizer ElotlMX/otomi-normalizer-lora-qwen3.5-0.8b). "
                "CHURRO-DS overlap checked via L174-churro-audit.json."
            ),
            "convention": (
                "Early colonial Franciscan Otomí/Hñähñu diplomatic manuscript orthography "
                "(including ä, ë, ü, â, ê, î, ô, û, ñ, ç) with occasional Spanish administrative terms "
                "and year annotations. Editorial apparatus brackets ([borrado], [roto], [ilegible], "
                "[al margen ...], [entre renglones:], [?], [tachado: ...]), column labels, and PDF page "
                "numbers stripped; inline editorial abbreviation expansions kept (s[an] -> san, a[ñ]os -> años). NFC."
            ),
            "edition_url": "https://www.researchgate.net/publication/266260206_El_Codice_de_Huichapan",
            "era": "17th century (c. 1632)",
            "gt_origin": "external-human-verified",
            "height": h,
            "image_sha256": img_sha,
            "image_url": f"https://repositorio.inah.gob.mx/o-53547#{img_name}",
            "item_url": "https://repositorio.inah.gob.mx/o-53547",
            "kind": "Colonial indigenous historical annals & calendar manuscript in early Franciscan Otomí with pictograms",
            "language": "Otomí (Hñähñu)",
            "licence": (
                "Scans: Instituto Nacional de Antropología e Historia (INAH / BNAH, Mexico, "
                "repositorio.inah.gob.mx/o-53547). Transcription: © 2001 David Charles Wright Carr "
                "(2015 revision, ResearchGate; benchmark evaluation only, text NOT redistributed in git)."
            ),
            "page_id": page_id,
            "publication_country": "Mexico",
            "publish_image": False,
            "reference_url": "https://www.researchgate.net/publication/266260206_El_Codice_de_Huichapan",
            "script": "Latn",
            "source": SOURCE,
            "source_image_sha256": img_sha,
            "source_page": src_page,
            "stratum": STRATUM,
            "track": "breadth",
            "truth_chars": len(truth),
            "truth_sha256": txt_sha,
            "width": w,
        }
        rows.append(row)
        print(f"{page_id}: {img_name} -> {w}x{h}, {len(truth):4d} chars | {truth.splitlines()[0][:70]}")

    pairs_path = STAGE_DIR / "source-pairs.jsonl"
    pairs_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"\nStaged {len(rows)} pages ({sum(r['truth_chars'] for r in rows)} total chars) in {STAGE_DIR}")


if __name__ == "__main__":
    main()
