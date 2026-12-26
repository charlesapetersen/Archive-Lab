#!/usr/bin/env python3
"""Deterministic builder for N417: 20c Italian archival typescripts (1945–1946).

Stages 11 pure typescript leaves (21,881 chars; excluding handwritten pp. 7 & 9
and sparse 6-line closing p. 5) from:
  Garibaldi Mauri (dir.), "Relazione sull'attività partigiana della 3a Brigata
  Lecco" (PSIUP Federazione Circondariale del Lario / CLN Alta Italia Oliveto
  Lario, May 1945 – Feb 1946; Public Domain, Fondazione Giangiacomo Feltrinelli
  via Wikimedia Commons / Italian Wikisource).

Combines four distinct physical archival typescript layers:
  - Official PSIUP Lecco letterhead cover letter & report (PDF pp. 1–4)
  - Draft plain-sheet typescript report (PDF pp. 6, 8)
  - CLN Alta Italia Oliveto Lario green-ink carbon copy (PDF pp. 10–11)
  - Faded-ribbon carbon retyping of the 3a Brigata report (PDF pp. 12–14)

Ground truth: diplomatic line-for-line transcription visually verified directly
against each 150-dpi rendered scan image (Unicode NFC).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
from PIL import Image

STRATUM = "N417"
SOURCE = "it-lecco-brigata-1945"
PDF_FILENAME = "Relazione_sull'attività_partigiana_della_3a_Brigata_Lecco_1945.pdf"
PDF_SHA256 = "ee20879458bf209ea139fb180fdf050531d81776c075bb54920bdde389dde34f"
COMMONS_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:Relazione_sull%27attivit%C3%A0_partigiana_della_3a_Brigata_Lecco_1945.pdf"
)
WIKISOURCE_URL = (
    "https://it.wikisource.org/wiki/"
    "Indice:Relazione_sull%27attivit%C3%A0_partigiana_della_3a_Brigata_Lecco_1945.pdf"
)
PDF_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/1/15/"
    "Relazione_sull%27attivit%C3%A0_partigiana_della_3a_Brigata_Lecco_1945.pdf"
)

DEFAULT_RAW_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-it-typescript/raw"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/it-lecco-brigata-1945"

# (page_id, pdf_page, leaf_label, description)
PAGES: list[tuple[str, int, str, str]] = [
    ("p01", 1, "Cover letter (25/2/1946)", "PSIUP Lecco letterhead cover letter to Ufficio Reduci e Partigiani Milano"),
    ("p02", 2, "Report p. 1 (PSIUP letterhead)", "3a Brigata G.A.P.-S.A.P. Matteotti origin, command, strength table, armament"),
    ("p03", 3, "Report p. 2 (PSIUP letterhead)", "Actions 1–9, factory warnings, armed actions, clandestine losses start"),
    ("p04", 4, "Report p. 3 (PSIUP letterhead)", "Losses, missing, wounded, arrests, dissolution order start"),
    ("p06", 6, "Draft p. 1 (plain sheet)", "Alternate draft typescript: formation, command, activities"),
    ("p08", 8, "Draft p. 2 (plain sheet)", "Alternate draft typescript: armed actions, Valbrona, losses"),
    ("p10", 10, "CLN Oliveto Lario p. 1 (green carbon)", "CLN Alta Italia letterhead report on insurrection (15/5/1945)"),
    ("p11", 11, "CLN Oliveto Lario p. 2 (green carbon)", "Defense of Scolobietta bridge, arrests, demobilization"),
    ("p12", 12, "Carbon retyping p. 1 (faded ribbon)", "Re-typed carbon copy of 3a Brigata report p. 1"),
    ("p13", 13, "Carbon retyping p. 2 (faded ribbon)", "Re-typed carbon copy of 3a Brigata report p. 2"),
    ("p14", 14, "Carbon retyping p. 3 (faded ribbon)", "Re-typed carbon copy of 3a Brigata report p. 3 with dissolution"),
]


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_stage(
    img_dir: pathlib.Path,
    transcript_dir: pathlib.Path,
    stage_dir: pathlib.Path,
) -> dict:
    pages_out = stage_dir / "pages"
    pages_out.mkdir(parents=True, exist_ok=True)

    source_pairs: list[dict] = []
    manifest_rows: list[dict] = []
    total_chars = 0
    total_lines = 0

    for idx, (pid, pdf_page, leaf_label, desc) in enumerate(PAGES, start=1):
        src_img = img_dir / f"page-{pdf_page:02d}.jpg"
        src_txt = transcript_dir / f"{pid}.txt"
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing rendered image: {src_img}")
        if not src_txt.is_file():
            raise FileNotFoundError(f"Missing transcript: {src_txt}")

        dst_img = pages_out / f"{SOURCE}__{pid}.jpg"
        dst_txt = pages_out / f"{SOURCE}__{pid}.txt"

        img_bytes = src_img.read_bytes()
        dst_img.write_bytes(img_bytes)

        text = unicodedata.normalize("NFC", src_txt.read_text(encoding="utf-8").strip()) + "\n"
        dst_txt.write_text(text, encoding="utf-8")

        with Image.open(dst_img) as im:
            width, height = im.width, im.height

        img_sha = sha256_file(dst_img)
        txt_sha = sha256_file(dst_txt)
        n_chars = len(text)
        n_lines = len(text.splitlines())
        total_chars += n_chars
        total_lines += n_lines

        page_entry = {
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": pid,
            "image_file": f"pages/{SOURCE}__{pid}.jpg",
            "truth_file": f"pages/{SOURCE}__{pid}.txt",
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": width,
            "height": height,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "pdf_page": pdf_page,
            "leaf_label": leaf_label,
        }
        source_pairs.append(page_entry)

        manifest_rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": pid,
            "image_file": f"pages/{SOURCE}__{pid}.jpg",
            "truth_file": f"pages/{SOURCE}__{pid}.txt",
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": width,
            "height": height,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "image_url": PDF_URL,
            "item_url": COMMONS_URL,
            "reference_url": WIKISOURCE_URL,
            "language": "Italian",
            "script": "Latn",
            "document_date": "1945–1946",
            "era": "1945–1946 (postwar Italian Resistance archival typescripts)",
            "era_bucket": "1900_present",
            "kind": "20c Italian archival typescripts (PSIUP letterhead, draft carbon, green-ink CLN carbon copy, faded-ribbon retyping)",
            "document_type": "Partisan brigade archival activity & insurrection reports (3a Brigata G.A.P.–S.A.P. 'Matteotti', Lecco; CLN Alta Italia, Oliveto Lario)",
            "publication_city": "Lecco",
            "publication_country": "Italy",
            "collection": "Fondazione Giangiacomo Feltrinelli (via Wikimedia Commons / Italian Wikisource)",
            "contamination": f"Audited against CHURRO-DS cbeaba69; see {STRATUM}-churro-audit.json.",
            "licence": "Public Domain (Fondazione Giangiacomo Feltrinelli via Wikimedia Commons)",
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "Diplomatic line-for-line transcription visually verified directly against each 150-dpi "
                "rendered 1945–1946 archival typescript image (Unicode NFC). Preserves original typewriter "
                "orthography, accents (UNITA', ATTIVITA', perchè, nonchè), punctuation, spacing, abbreviations "
                "(Spett/le, Vs/, N°, Avv., Dott., ./., .../..), and line-break hyphenations. Includes printed "
                "letterheads; omits handwritten signatures, rubber stamps, and stray pencil/pen annotations "
                "(retaining the typed/interlined correction 'Murano Via Calle Conterie N°22' on p04)."
            ),
            "data_source": f"Wikimedia Commons {PDF_FILENAME} PDF page {pdf_page} ({leaf_label}: {desc}).",
        })

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )
    mrows_path = stage_dir / "manifest_rows.jsonl"
    mrows_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )

    draw_sha = hashlib.sha256(
        "\n".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in source_pairs).encode("utf-8")
    ).hexdigest()
    summary_obj = {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "draw_sha256": draw_sha,
        "source_pairs_sha256": sha256_file(pairs_path),
    }
    (stage_dir / "summary.json").write_text(
        json.dumps(summary_obj, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return summary_obj


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--img-dir", type=pathlib.Path, default=DEFAULT_RAW_DIR / "rendered")
    ap.add_argument("--transcript-dir", type=pathlib.Path, default=DEFAULT_RAW_DIR.parent / "transcripts")
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    summary = build_stage(args.img_dir, args.transcript_dir, args.stage_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
