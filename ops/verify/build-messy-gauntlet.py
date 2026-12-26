#!/usr/bin/env python3
"""Reusable scratch 'messy historian archive' fixture builder for W50.beta5-h-messy-gauntlet.

Builds a self-contained hostile/messy archive on scratch storage (never the real corpus)
containing:
  01-Unicode-RTL          Non-Latin (Greek/Arabic/Hebrew/CJK), diacritics/NFD, spaces,
                          heavy punctuation, and a ~220-byte long filename
  02-PDF-Named-Folders    Directories whose names end in `.pdf` (populated and empty)
  03-Encrypted            User-password-locked PDF + owner-restricted PDF (via qpdf)
  04-Corrupt              0-byte, truncated-header, garbage-renamed, and broken-xref PDFs
  05-Large-And-Geometry   320-page PDF + mixed-orientation / non-standard MediaBox/CropBox PDF
  06-Third-Party          ABBYY FineReader, Adobe Acrobat Pro, and macOS Preview-style PDFs
  07-Cloud-Placeholders   Simulated `.icloud` dataless placeholders + conflict copy
  08-ReadOnly-Folder      chmod 0555 directory containing a chmod 0444 PDF
  09-Concurrent-Targets   Control PDF + target PDF for external rename/edit tests

Also writes `.archive-suite-root.json` and `gauntlet-manifest.json` (SHA-256 baseline of
every untouched file) and supports `verify` and `unlock` subcommands.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import stat
import subprocess
import sys
import uuid
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    FloatObject,
    NameObject,
    NumberObject,
    RectangleObject,
    TextStringObject,
)
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


FORBIDDEN_TOKENS = ("google drive", "archival photos")
MARKER_NAME = ".messy-gauntlet-marker"


def ensure_safe_scratch(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    low = str(resolved).lower()
    for tok in FORBIDDEN_TOKENS:
        if tok in low:
            raise SystemExit(f"REFUSING to touch path resembling real corpus: {resolved}")
    return resolved


def ensure_owned_or_empty(dest: Path, *, allow_missing: bool) -> None:
    if not dest.exists():
        if allow_missing:
            return
        raise SystemExit(f"Target directory does not exist: {dest}")
    if not dest.is_dir():
        raise SystemExit(f"REFUSING to touch non-directory path: {dest}")
    has_marker = (dest / MARKER_NAME).is_file() or (dest / "gauntlet-manifest.json").is_file()
    is_empty = not any(dest.iterdir())
    if not has_marker and not is_empty:
        raise SystemExit(
            f"REFUSING to overwrite/unlock non-empty directory without {MARKER_NAME} or gauntlet-manifest.json: {dest}"
        )


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def make_simple_pdf(
    dest: Path,
    pages_text: list[str],
    *,
    title: str | None = None,
    producer: str | None = None,
    creator: str | None = None,
    pagesize: tuple[float, float] = letter,
) -> None:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize)
    if title:
        c.setTitle(title)
    for idx, text in enumerate(pages_text, start=1):
        c.setFont("Helvetica", 11)
        y = pagesize[1] - 72
        for line in text.splitlines():
            # Helvetica is WinAnsi; keep ASCII lines readable while preserving UTF-8 in PDF metadata/filename
            safe = line.encode("latin-1", "replace").decode("latin-1")
            c.drawString(54, y, safe[:110])
            y -= 16
            if y < 54:
                break
        c.showPage()
    c.save()
    buf.seek(0)
    if producer or creator or title:
        reader = PdfReader(buf)
        writer = PdfWriter()
        for p in reader.pages:
            writer.add_page(p)
        meta: dict[str, str] = {}
        if title:
            meta["/Title"] = title
        if producer:
            meta["/Producer"] = producer
        if creator:
            meta["/Creator"] = creator
        writer.add_metadata(meta)
        with dest.open("wb") as out:
            writer.write(out)
    else:
        dest.write_bytes(buf.getvalue())


def make_320_page_pdf(dest: Path) -> None:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.setTitle("Archival Register 320 Pages")
    for i in range(1, 321):
        c.setFont("Helvetica", 12)
        c.drawString(72, 720, f"MESSY_GAUNTLET_LARGE_REGISTER PAGE_TOKEN_{i:03d}")
        c.setFont("Helvetica", 10)
        c.drawString(72, 695, f"Record Group 84 — Consular Dispatches, Folio {i} of 320.")
        if i == 1:
            c.drawString(72, 670, "GAUNTLET_MARKER_FIRST_PAGE")
        elif i == 160:
            c.drawString(72, 670, "GAUNTLET_MARKER_MIDDLE_PAGE_160")
        elif i == 320:
            c.drawString(72, 670, "GAUNTLET_MARKER_LAST_PAGE_320")
        c.showPage()
    c.save()
    dest.write_bytes(buf.getvalue())


def make_mixed_geometry_pdf(dest: Path) -> None:
    specs = [
        ("Page 1: Standard US Letter Portrait (612x792)", (612, 792), 0, None, None),
        ("Page 2: US Letter Rotated 90 deg", (612, 792), 90, None, None),
        ("Page 3: Tabloid Landscape (1224x792)", (1224, 792), 0, None, None),
        ("Page 4: Tiny Archival Index Slip (216x144)", (216, 144), 0, None, None),
        (
            "Page 5: Oversized Map Sheet with Non-Zero MediaBox and CropBox",
            (2592, 1728),
            0,
            (100, 100, 2692, 1828),
            (150, 150, 2642, 1778),
        ),
        (
            "Page 6: Upside-down Rotate 180 with Negative Origin MediaBox",
            (612, 792),
            180,
            (-50, -50, 562, 742),
            None,
        ),
    ]
    writer = PdfWriter()
    for label, size, rotate, mediabox, cropbox in specs:
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=size)
        c.setFont("Helvetica", 10)
        c.drawString(24, max(24, size[1] - 36), label)
        c.drawString(24, max(12, size[1] - 54), "MESSY_GEOMETRY_TOKEN")
        c.showPage()
        c.save()
        buf.seek(0)
        page = PdfReader(buf).pages[0]
        if rotate:
            page[NameObject("/Rotate")] = NumberObject(rotate)
        if mediabox:
            page[NameObject("/MediaBox")] = RectangleObject(
                [FloatObject(v) for v in mediabox]
            )
        if cropbox:
            page[NameObject("/CropBox")] = RectangleObject(
                [FloatObject(v) for v in cropbox]
            )
        writer.add_page(page)
    writer.add_metadata({"/Title": "Mixed Orientation & Non-Standard MediaBox"})
    with dest.open("wb") as out:
        writer.write(out)


def make_encrypted_pdfs(folder: Path) -> None:
    plain_tmp = folder / "_tmp_plain.pdf"
    make_simple_pdf(
        plain_tmp,
        [
            "ENCRYPTED_SECRET_DOCUMENT_PAGE_1\nClassified diplomatic cable 1938.",
            "ENCRYPTED_SECRET_DOCUMENT_PAGE_2\nEnd of cable.",
        ],
        title="Encrypted Diplomatic Cable",
    )
    user_locked = folder / "user-password-locked.pdf"
    owner_restricted = folder / "owner-restricted-readable.pdf"

    subprocess.run(
        ["qpdf", "--encrypt", "secret123", "owner123", "256", "--", str(plain_tmp), str(user_locked)],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "qpdf",
            "--encrypt",
            "",
            "owner123",
            "256",
            "--extract=n",
            "--print=none",
            "--",
            str(plain_tmp),
            str(owner_restricted),
        ],
        check=True,
        capture_output=True,
    )
    plain_tmp.unlink()


def make_corrupt_pdfs(folder: Path) -> None:
    # 1. 0-byte PDF
    (folder / "zero-byte.pdf").write_bytes(b"")

    # 2. Truncated PDF (first 180 bytes of a valid PDF)
    sample = folder / "_tmp_sample.pdf"
    make_simple_pdf(sample, ["Sample text before truncation."])
    raw = sample.read_bytes()
    sample.unlink()
    (folder / "truncated-header.pdf").write_bytes(raw[:180])

    # 3. Garbage non-PDF bytes renamed to .pdf
    (folder / "garbage-renamed.pdf").write_bytes(
        b"This is definitely not a PDF file, just plain UTF-8 notes renamed to .pdf.\n"
        + bytes(range(128, 255))
    )

    # 4. Broken xref & trailer
    (folder / "broken-xref.pdf").write_bytes(
        b"%PDF-1.7\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [99 0 R] /Count 1 >>\nendobj\n"
        b"xref\n0 3\n0000000000 65535 f \n9999999999 00000 n \n"
        b"trailer\n<< /Size 3 /Root 1 0 R >>\nstartxref\n999999\n%%EOF\n"
    )


def build_fixture(dest: Path) -> dict:
    dest = ensure_safe_scratch(dest)
    ensure_owned_or_empty(dest, allow_missing=True)
    archive_dir = dest / "archive"
    notes_dir = dest / "notes-library"

    if dest.exists():
        unlock_tree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / MARKER_NAME).write_text("W50.beta5-h-messy-gauntlet scratch fixture\n", encoding="utf-8")
    archive_dir.mkdir(parents=True, exist_ok=True)
    notes_dir.mkdir(parents=True, exist_ok=True)

    root_guid = "b5000000-mess-4000-8000-000000000001".replace("mess", "5e55")
    # Write standard archive root marker so Reader, Notes, and CLI resolve durable links
    root_marker = {
        "guid": root_guid,
        "name": "Messy Historian Archive Gauntlet",
        "kind": "reader",
        "createdAt": "2026-12-25T00:00:00Z",
    }
    (archive_dir / ".archive-suite-root.json").write_text(
        json.dumps(root_marker, indent=2) + "\n", encoding="utf-8"
    )

    # 01: Non-Latin / RTL / diacritic / space / punctuation / long filenames
    f01 = archive_dir / "01-Unicode-RTL"
    f01.mkdir(exist_ok=True)
    unicode_cases = [
        ("Ελληνικά_Πρακτικά_1912.pdf", "GREEK_TOKEN_1912\nMinutes of the 1912 Hellenic Assembly."),
        ("وثيقة_تاريخية_١٩٢٣.pdf", "ARABIC_RTL_TOKEN_1923\nHistorical Ottoman-era municipal deed 1923."),
        ("מכתב_תעודה_1934.pdf", "HEBREW_RTL_TOKEN_1934\nArchival correspondence 1934."),
        ("明治三十八年_公文書_1905.pdf", "CJK_JAPANESE_TOKEN_1905\nMeiji 38 official dispatch 1905."),
        ("Café_naïve_résumé_über_Łódź_e\u0301.pdf", "DIACRITIC_NFD_TOKEN\nEuropean diplomatic dossier with NFD accent."),
        (
            "Box 12, Folder 3 (Copy #2) — 'Smith & Jones' [1941-45] $100% @home!.pdf",
            "PUNCTUATION_SPACE_TOKEN\nBox 12 Folder 3 Smith and Jones ledger.",
        ),
        (
            "1947-05-14_Record_Group_226_Office_of_Strategic_Services_Washington_Registry_"
            "SI_Intell_Field_Files_Correspondence_Regarding_Postwar_Reconstruction_and_"
            "Archival_Microfilm_Inventory_Box_412_Folder_09_Item_003_LongName.pdf",
            "LONG_FILENAME_TOKEN_220B\nOSS Washington Registry postwar correspondence.",
        ),
    ]
    for fname, body in unicode_cases:
        make_simple_pdf(f01 / fname, [body, f"Page 2 continuation of {body.splitlines()[0]}"], title=fname)

    # 02: .pdf-named folders
    f02 = archive_dir / "02-PDF-Named-Folders"
    f02_trap1 = f02 / "Deceptive Folder Named Like A Document.pdf"
    f02_trap2 = f02 / "Empty Trap.pdf"
    f02_trap1.mkdir(parents=True, exist_ok=True)
    f02_trap2.mkdir(parents=True, exist_ok=True)
    make_simple_pdf(
        f02_trap1 / "inside-pdf-named-folder.pdf",
        ["INSIDE_PDF_FOLDER_TOKEN\nLegitimate PDF nested inside a .pdf-named directory."],
        title="Nested Inside PDF Folder",
    )
    (f02_trap1 / "README.txt").write_text("Not a PDF, just a folder note.\n", encoding="utf-8")

    # 03: Encrypted / password-protected PDFs
    f03 = archive_dir / "03-Encrypted"
    f03.mkdir(exist_ok=True)
    make_encrypted_pdfs(f03)

    # 04: Corrupt / truncated / 0-byte PDFs
    f04 = archive_dir / "04-Corrupt"
    f04.mkdir(exist_ok=True)
    make_corrupt_pdfs(f04)

    # 05: 300+ page & mixed-orientation / non-standard MediaBox PDFs
    f05 = archive_dir / "05-Large-And-Geometry"
    f05.mkdir(exist_ok=True)
    make_320_page_pdf(f05 / "long-320-pages.pdf")
    make_mixed_geometry_pdf(f05 / "mixed-orientation-mediabox.pdf")

    # 06: Third-party scanner / Acrobat / Preview PDFs
    f06 = archive_dir / "06-Third-Party"
    f06.mkdir(exist_ok=True)
    make_simple_pdf(
        f06 / "abbyy-scanner-style.pdf",
        ["ABBYY_SCANNER_TOKEN\nScanned on Fujitsu ScanSnap with ABBYY FineReader 15."],
        title="ScanSnap ABBYY Batch 04",
        producer="ABBYY FineReader 15",
        creator="Fujitsu ScanSnap iX1600",
    )
    make_simple_pdf(
        f06 / "acrobat-pro-style.pdf",
        [
            "ACROBAT_PRO_TOKEN\nCombined archival binder created in Adobe Acrobat Pro DC.",
            "ACROBAT_PRO_PAGE_2\nSecond folio of binder.",
        ],
        title="Acrobat Pro Archival Binder",
        producer="Adobe PDF Library 17.0",
        creator="Adobe Acrobat Pro DC 2024",
    )
    make_simple_pdf(
        f06 / "macos-preview-style.pdf",
        [
            "MACOS_PREVIEW_TOKEN\nExported from macOS Preview Quartz PDFContext.",
            "MACOS_PREVIEW_PAGE_2\nAnnotated folio.",
        ],
        title="Preview Exported Scan",
        producer="macOS Version 15.2 (Build 24C101) Quartz PDFContext",
        creator="Preview",
    )

    # 07: Simulated cloud dataless placeholder files + conflict copy
    f07 = archive_dir / "07-Cloud-Placeholders"
    f07.mkdir(exist_ok=True)
    # Standard macOS iCloud evicted placeholder plist-like stub (`.name.pdf.icloud`)
    (f07 / ".evicted-archival-letter.pdf.icloud").write_text(
        "bplist00-simulated-icloud-placeholder-evicted-archival-letter.pdf\n",
        encoding="utf-8",
    )
    (f07 / ".وثيقة_سحابية.pdf.icloud").write_text(
        "bplist00-simulated-icloud-placeholder-rtl.pdf\n",
        encoding="utf-8",
    )
    make_simple_pdf(
        f07 / "regular-cloud-sibling.pdf",
        ["CLOUD_SIBLING_LOCAL_TOKEN\nLocal downloaded sibling next to placeholders."],
        title="Cloud Sibling Local",
    )
    make_simple_pdf(
        f07 / "regular-cloud-sibling (Charles's conflicted copy 2026-12-01).pdf",
        ["CLOUD_CONFLICT_COPY_TOKEN\nDropbox conflict copy of regular-cloud-sibling.pdf."],
        title="Cloud Conflict Copy",
    )

    # 08: Read-only folder (chmod 0555) with read-only PDF (chmod 0444)
    f08 = archive_dir / "08-ReadOnly-Folder"
    f08.mkdir(exist_ok=True)
    ro_pdf = f08 / "readonly-letter-1919.pdf"
    make_simple_pdf(
        ro_pdf,
        ["READONLY_FOLDER_TOKEN_1919\nLetter stored in a read-only archival folder."],
        title="Read-Only 1919 Letter",
    )

    # 09: Concurrent external edit/rename targets
    f09 = archive_dir / "09-Concurrent-Targets"
    f09.mkdir(exist_ok=True)
    make_simple_pdf(
        f09 / "untouched-control.pdf",
        ["CONCURRENT_UNTOUCHED_CONTROL_TOKEN\nMust remain byte-identical throughout."],
        title="Untouched Control",
    )
    make_simple_pdf(
        f09 / "mutable-target.pdf",
        ["CONCURRENT_MUTABLE_INITIAL_TOKEN\nWill be externally modified/renamed during live test."],
        title="Mutable Target",
    )

    # Compute SHA-256 baseline BEFORE locking 08-ReadOnly-Folder (readable either way)
    untouched_hashes: dict[str, str] = {}
    for p in sorted(archive_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(archive_dir).as_posix()
        if rel == "09-Concurrent-Targets/mutable-target.pdf":
            continue
        if rel == ".archive-suite-root.json":
            continue
        untouched_hashes[rel] = sha256_file(p)

    # Lock 08-ReadOnly-Folder to 0555 and its PDF to 0444
    os.chmod(ro_pdf, 0o444)
    os.chmod(f08, 0o555)

    manifest = {
        "rootGuid": root_guid,
        "archiveDir": str(archive_dir),
        "notesDir": str(notes_dir),
        "untouchedCount": len(untouched_hashes),
        "untouchedSha256": untouched_hashes,
        "mutableTarget": "09-Concurrent-Targets/mutable-target.pdf",
    }
    manifest_path = dest / "gauntlet-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def verify_fixture(dest: Path, manifest_path: Path) -> int:
    dest = ensure_safe_scratch(dest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    archive_dir = dest / "archive"
    expected: dict[str, str] = manifest["untouchedSha256"]

    mutated: list[str] = []
    missing: list[str] = []
    ok = 0
    for rel, want in expected.items():
        p = archive_dir / rel
        if not p.is_file():
            missing.append(rel)
            continue
        got = sha256_file(p)
        if got != want:
            mutated.append(f"{rel} (want {want[:12]} got {got[:12]})")
        else:
            ok += 1

    print(f"SHA-256 verification: {ok}/{len(expected)} untouched files byte-identical")
    if missing:
        print(f"MISSING ({len(missing)}): {missing}", file=sys.stderr)
    if mutated:
        print(f"MUTATED ({len(mutated)}): {mutated}", file=sys.stderr)
    return 0 if (not missing and not mutated) else 1


def unlock_tree(dest: Path) -> None:
    dest = ensure_safe_scratch(dest)
    if not dest.exists():
        return
    ensure_owned_or_empty(dest, allow_missing=True)
    for root, dirs, files in os.walk(dest, topdown=True):
        root_p = Path(root)
        try:
            mode = root_p.stat().st_mode
            if not (mode & stat.S_IWUSR):
                os.chmod(root_p, mode | stat.S_IWUSR | stat.S_IXUSR)
        except OSError:
            pass
        for name in dirs:
            dp = root_p / name
            try:
                mode = dp.stat().st_mode
                if not (mode & stat.S_IWUSR):
                    os.chmod(dp, mode | stat.S_IWUSR | stat.S_IXUSR)
            except OSError:
                pass
        for name in files:
            fp = root_p / name
            try:
                mode = fp.stat().st_mode
                if not (mode & stat.S_IWUSR):
                    os.chmod(fp, mode | stat.S_IWUSR)
            except OSError:
                pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build", help="Build the messy archive fixture in a scratch directory")
    p_build.add_argument("dest", type=Path)

    p_verify = sub.add_parser("verify", help="Verify 100%% SHA-256 preservation of untouched files")
    p_verify.add_argument("dest", type=Path)
    p_verify.add_argument("--manifest", type=Path, default=None)

    p_unlock = sub.add_parser("unlock", help="Restore user write bits on read-only folders for cleanup")
    p_unlock.add_argument("dest", type=Path)

    args = parser.parse_args()
    if args.cmd == "build":
        m = build_fixture(args.dest)
        print(f"Built messy gauntlet fixture at {m['archiveDir']} ({m['untouchedCount']} untouched files, guid={m['rootGuid']})")
        return 0
    if args.cmd == "verify":
        mp = args.manifest or (args.dest / "gauntlet-manifest.json")
        return verify_fixture(args.dest, mp)
    if args.cmd == "unlock":
        unlock_tree(args.dest)
        print(f"Unlocked {args.dest}")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
