#!/usr/bin/env python3
"""Automated triage of 'downloaded' click-through leads for ArchiveOCRBench.

Inspects every ``"status": "downloaded"`` JSON in
``execution-plans/items/W52.bench-expand-clickthroughs/`` together with its
cached download folder under
``~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/<id>/``.

Cross-checks against ``manifest-ext-v1.jsonl`` and
``execution-plans/items/W52.bench-expand-slices/`` to detect leads that have
already been frozen, measures file/page/image/text/script statistics on PDFs,
HTML/XML/TXT, EPUBs, ZIPs, and image folders, and buckets each lead into:
  - ``already_frozen`` (syncs ``status`` -> ``"frozen"`` + ``frozen_stratum``)
  - ``ready``          (>=10 usable scans/plates AND target-script text layer; 20-40 preferred when abundant)
  - ``needs_pair``     (scans without target-script text, or text without >=10 scans)
  - ``drop``           (missing/empty/corrupt, <10 pages, or unsuitable)

Strictly writes compact metadata only (never raw text excerpts or scan data).
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import unicodedata
import zipfile
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
DEFAULT_CLICKTHROUGHS_DIR = (
    REPO_ROOT / "execution-plans" / "items" / "W52.bench-expand-clickthroughs"
)
DEFAULT_SLICES_DIR = (
    REPO_ROOT / "execution-plans" / "items" / "W52.bench-expand-slices"
)
DEFAULT_MANIFEST_PATH = (
    REPO_ROOT
    / "ArchiveProcessor"
    / "segbench-results"
    / "bench-corpus"
    / "manifest-ext-v1.jsonl"
)
DEFAULT_CACHE_ROOT = (
    pathlib.Path.home() / "Library" / "Caches" / "ArchiveSuiteRehearsal" / "clickthroughs"
)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".gif", ".webp", ".jp2", ".bmp"}
TEXT_EXTS = {".txt", ".xml", ".html", ".htm", ".csv", ".tsv", ".md", ".tei"}
PDF_EXTS = {".pdf"}
EPUB_EXTS = {".epub"}
ZIP_EXTS = {".zip"}

STOPWORDS = {
    "the", "and", "for", "from", "with", "into", "that", "this", "vol", "volume",
    "part", "book", "text", "texts", "documents", "document", "manuscript",
    "manuscripts", "edition", "series", "archive", "archives", "collection",
    "collections", "journal", "library", "university", "press", "history",
    "language", "languages", "dictionary", "grammar", "letters", "papers",
    "records", "century", "early", "modern", "medieval", "ancient", "old",
    "new", "north", "south", "east", "west", "latin", "english", "spanish",
    "french", "german", "arabic", "coptic", "greek", "tibetan", "maori",
    "cook", "islands", "pdf", "html", "xml", "tei", "ocr", "htr",
    # Names of holding institutions: two works in one archive are not one work.
    "archivo", "general", "indias", "biblioteca", "nacional", "bibliotheque",
    "nationale", "national", "museum", "institute",
    # Generic repository/dataset words that cause cross-work collisions (e.g. Zenodo GT sets).
    "zenodo", "ground", "truth", "dataset", "datasets", "data", "corpus",
    "benchmark", "page", "pages", "pagexml", "alto", "transkribus",
    "escriptorium", "brill", "gallica", "iiif", "github", "gitlab",
    "huggingface", "record", "file", "files", "sample", "samples",
    "training", "test", "validation", "annotated", "transcription",
    "transcriptions", "handwritten", "printed",
}

TAG_RE = re.compile(r"<[^>]+>")
FROZEN_NOTE_RE = re.compile(
    r"\bfrozen\b[^.\n]{0,80}?\bstratum\s+([A-Z]\d+)\b", re.IGNORECASE
)
SLICE_FROZEN_RE = re.compile(
    r"(?:##\s*(?:\d+\.\s*)?Frozen\s+Stratum:\s*`?([A-Z]\d+)`?|"
    r"\bFreeze\s+`?([A-Z]\d+)`?\b)",
    re.IGNORECASE,
)


def classify_script(ch: str) -> str | None:
    """Map a Unicode letter character to a coarse script name."""
    if not ch or not unicodedata.category(ch).startswith("L"):
        return None
    cp = ord(ch)
    if 0x0041 <= cp <= 0x024F or 0x1E00 <= cp <= 0x1EFF or 0x2C60 <= cp <= 0x2C7F:
        return "Latin"
    if 0x0370 <= cp <= 0x03FF or 0x1F00 <= cp <= 0x1FFF:
        if 0x03E2 <= cp <= 0x03EF:
            return "Coptic"
        return "Greek"
    if 0x2C80 <= cp <= 0x2CFF:
        return "Coptic"
    if 0x0400 <= cp <= 0x052F or 0x2DE0 <= cp <= 0x2DFF or 0xA640 <= cp <= 0xA69F:
        return "Cyrillic"
    if 0x0530 <= cp <= 0x058F:
        return "Armenian"
    if 0x0590 <= cp <= 0x05FF:
        return "Hebrew"
    if 0x0600 <= cp <= 0x06FF or 0x0750 <= cp <= 0x077F or 0x08A0 <= cp <= 0x08FF or 0xFB50 <= cp <= 0xFDFF or 0xFE70 <= cp <= 0xFEFF:
        return "Arabic"
    if 0x0700 <= cp <= 0x074F:
        return "Syriac"
    if 0x0900 <= cp <= 0x097F:
        return "Devanagari"
    if 0x0980 <= cp <= 0x09FF:
        return "Bengali"
    if 0x0B80 <= cp <= 0x0BFF:
        return "Tamil"
    if 0x0E00 <= cp <= 0x0E7F:
        return "Thai"
    if 0x0F00 <= cp <= 0x0FFF:
        return "Tibetan"
    if 0x10A0 <= cp <= 0x10FF or 0x2D00 <= cp <= 0x2D2F or 0x1C90 <= cp <= 0x1CBF:
        return "Georgian"
    if 0x1200 <= cp <= 0x139F or 0x2D80 <= cp <= 0x2DDF:
        return "Ethiopic"
    if 0x1780 <= cp <= 0x17FF:
        return "Khmer"
    if 0x2D30 <= cp <= 0x2D7F:
        return "Tifinagh"
    if 0x3040 <= cp <= 0x30FF:
        return "Kana"
    if 0x4E00 <= cp <= 0x9FFF or 0x3400 <= cp <= 0x4DBF or 0x20000 <= cp <= 0x2A6DF:
        return "Han"
    if 0xAC00 <= cp <= 0xD7AF or 0x1100 <= cp <= 0x11FF:
        return "Hangul"
    if 0x10840 <= cp <= 0x1085F:
        return "Aramaic"
    name = unicodedata.name(ch, "")
    first = name.split(" ", 1)[0] if name else "Other"
    return first.title() if first else "Other"


def count_scripts(text: str) -> tuple[int, dict[str, int]]:
    """Return (non_whitespace_chars, script_counts) for text."""
    non_ws = 0
    counts: collections.Counter[str] = collections.Counter()
    for ch in text:
        if not ch.isspace():
            non_ws += 1
        sc = classify_script(ch)
        if sc:
            counts[sc] += 1
    return non_ws, dict(counts)


def expected_scripts_from_label(language_script: str) -> set[str]:
    """Infer acceptable target Unicode script(s) from a lead's language_script."""
    low = (language_script or "").lower()
    scripts: set[str] = set()
    if "arabic" in low or "ajami" in low or "jawi" in low or "nastaliq" in low or "nasta" in low:
        scripts.add("Arabic")
    if "coptic" in low:
        scripts.add("Coptic")
    if "nubian" in low:
        # Old Nubian uses the Coptic Unicode block (with Greek letters).
        scripts.update({"Coptic", "Greek"})
    if "aramaic" in low:
        # Scholarly Aramaic editions use either Imperial Aramaic or Hebrew square script.
        scripts.update({"Aramaic", "Hebrew"})
    if "hebrew" in low or "yiddish" in low:
        scripts.add("Hebrew")
    if "syriac" in low or "estrangelo" in low or "serto" in low:
        scripts.add("Syriac")
    if "greek" in low:
        scripts.add("Greek")
    if "cyrillic" in low or "russian" in low or "ukrainian" in low:
        scripts.add("Cyrillic")
    if "devanagari" in low or "nepali" in low or "sanskrit" in low or "hindi" in low:
        scripts.add("Devanagari")
    if "tibetan" in low:
        scripts.add("Tibetan")
    if "ethiopic" in low or "amharic" in low or "ge'ez" in low or "geez" in low:
        scripts.add("Ethiopic")
    if "armenian" in low:
        scripts.add("Armenian")
    if "georgian" in low:
        scripts.add("Georgian")
    if "bengali" in low:
        scripts.add("Bengali")
    if "tamil" in low:
        scripts.add("Tamil")
    if "thai" in low:
        scripts.add("Thai")
    if "khmer" in low:
        scripts.add("Khmer")
    if "tifinagh" in low:
        scripts.add("Tifinagh")
    if "japanese" in low:
        scripts.update({"Han", "Kana"})
    if "chinese" in low or "hanja" in low:
        scripts.add("Han")
    if "korean" in low or "hangul" in low:
        scripts.update({"Hangul", "Han"})
    if not scripts or "latin" in low or "latn" in low or "roundhand" in low or "manuscript" in low:
        if not scripts:
            scripts.add("Latin")
    return scripts


def _norm_url(url: str) -> str:
    u = (url or "").strip().lower()
    u = re.sub(r"^https?://", "", u)
    return u.rstrip("/")


def _distinctive_tokens(text: str) -> set[str]:
    toks = re.findall(r"[a-z0-9]{4,}", (text or "").lower())
    return {t for t in toks if t not in STOPWORDS and not t.isdigit()}


def load_manifest_strata(manifest_path: pathlib.Path) -> dict[str, dict[str, Any]]:
    """Load per-stratum metadata from manifest-ext-v1.jsonl."""
    strata: dict[str, dict[str, Any]] = {}
    if not manifest_path.exists():
        return strata
    with manifest_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            sid = row.get("stratum")
            if not sid:
                continue
            entry = strata.setdefault(
                sid,
                {
                    "stratum": sid,
                    "pages": 0,
                    "language": row.get("language", ""),
                    "script": row.get("script", ""),
                    "source": row.get("source", ""),
                    "collection": row.get("collection", ""),
                    "urls": set(),
                },
            )
            entry["pages"] += 1
            for k in ("edition_url", "work_url", "reference_url", "item_url"):
                val = row.get(k)
                if val:
                    entry["urls"].add(_norm_url(str(val)))
    return strata


def _languages_compatible(lead_lang: str, manifest_lang: str) -> bool:
    """Return True if lead language_script and manifest language share a non-generic language token."""
    generic = {"latin", "script", "manuscript", "print", "alphabet", "modern", "early", "ancient", "classical"}
    lead_toks = {t for t in re.findall(r"[a-z]{4,}", (lead_lang or "").lower()) if t not in generic}
    man_toks = {t for t in re.findall(r"[a-z]{4,}", (manifest_lang or "").lower()) if t not in generic}
    if not lead_toks or not man_toks:
        return True
    # Normalize Māori / Maori macrons by stripping accents on both sides
    def _fold(s: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    lead_folded = {_fold(t) for t in re.findall(r"[^\W\d_]{4,}", (lead_lang or "").lower()) if _fold(t) not in generic}
    man_folded = {_fold(t) for t in re.findall(r"[^\W\d_]{4,}", (manifest_lang or "").lower()) if _fold(t) not in generic}
    return bool(lead_folded & man_folded)


def _lead_language_label(lead: dict[str, Any]) -> str:
    """Return a combined language/script label supporting both legacy and split schemas."""
    combined = str(lead.get("language_script") or "").strip()
    if combined:
        return combined
    lang = str(lead.get("language") or "").strip()
    script = str(lead.get("script") or "").strip()
    if lang and script:
        return f"{lang} ({script})"
    return lang or script


def find_frozen_stratum(
    lead: dict[str, Any],
    manifest_strata: dict[str, dict[str, Any]],
    slices_dir: pathlib.Path | None = None,
) -> tuple[str | None, str]:
    """Detect whether a click-through lead has already been frozen into the manifest."""
    # A set holding several sources stays open when one of them is frozen; close it by hand.
    if lead.get("multi_source") is True:
        return None, ""
    lead_id = str(lead.get("id") or "")
    notes = str(lead.get("notes") or "")
    lead_lang = _lead_language_label(lead)

    # 1. Explicit freeze note inside the lead JSON itself, verified against manifest.
    m = FROZEN_NOTE_RE.search(notes)
    if m:
        sid = m.group(1).upper()
        if sid in manifest_strata and _languages_compatible(lead_lang, manifest_strata[sid]["language"]):
            return sid, f"lead notes cite frozen stratum {sid} (verified in manifest)"

    # 2. Slice freeze notes referencing clickthroughs/<id> in the same freeze section.
    if slices_dir and slices_dir.exists() and lead_id:
        needle = f"clickthroughs/{lead_id}"
        for md in sorted(slices_dir.glob("*.md")):
            try:
                body = md.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if needle not in body:
                continue
            # Split by level-2 headings so a sibling audit section in the same file
            # does not inherit the first section's frozen stratum ID.
            sections = re.split(r"(?m)(?=^##\s+)", body)
            for sec in sections:
                if needle not in sec:
                    continue
                sm = SLICE_FROZEN_RE.search(sec)
                if not sm:
                    continue
                sid = (sm.group(1) or sm.group(2) or "").upper()
                if sid in manifest_strata and _languages_compatible(
                    lead_lang, manifest_strata[sid]["language"]
                ):
                    return sid, f"slice note {md.name} froze {needle} as {sid}"

    # 3. Direct manifest match on exact URL or strong multi-token title+source overlap.
    lead_url = _norm_url(str(lead.get("url") or ""))
    if lead_url and len(lead_url) > 15:
        for sid, info in manifest_strata.items():
            if lead_url in info["urls"] and _languages_compatible(lead_lang, info["language"]):
                return sid, f"manifest {sid} shares exact URL ({lead_url})"

    lead_tokens = _distinctive_tokens(f"{lead_id} {lead.get('title', '')}")
    for sid, info in manifest_strata.items():
        if not _languages_compatible(lead_lang, info["language"]):
            continue
        m_tokens = _distinctive_tokens(f"{info.get('source', '')} {info.get('collection', '')}")
        overlap = lead_tokens & m_tokens
        if len(overlap) >= 3:
            sample = ", ".join(sorted(overlap)[:4])
            return sid, f"manifest {sid} ({info.get('source')}) matches tokens [{sample}]"

    return None, ""


def _run_cmd(cmd: list[str], timeout: int = 20) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "timeout"
    except OSError as exc:
        return -1, "", str(exc)


def inspect_pdf(pdf_path: pathlib.Path, timeout: int = 20) -> dict[str, Any]:
    """Inspect a PDF for page count, embedded images, and text-layer script breakdown."""
    result: dict[str, Any] = {
        "pages": 0,
        "images": 0,
        "pages_with_images": 0,
        "text_chars": 0,
        "script_counts": {},
        "sampled": False,
        "error": None,
    }
    pdfinfo_bin = shutil.which("pdfinfo")
    pdftotext_bin = shutil.which("pdftotext")
    pdfimages_bin = shutil.which("pdfimages")

    if pdfinfo_bin:
        rc, out, err = _run_cmd([pdfinfo_bin, str(pdf_path)], timeout=timeout)
        if rc == 0:
            m = re.search(r"^Pages:\s+(\d+)", out, re.MULTILINE)
            if m:
                result["pages"] = int(m.group(1))
        else:
            result["error"] = f"pdfinfo failed: {err.strip()[:120]}"

    if result["pages"] == 0:
        # Fallback to pypdf if pdfinfo unavailable or failed.
        try:
            import pypdf  # type: ignore

            reader = pypdf.PdfReader(str(pdf_path))
            result["pages"] = len(reader.pages)
            result["error"] = None
            text_chunks: list[str] = []
            pages_with_imgs = 0
            total_imgs = 0
            limit = min(len(reader.pages), 120)
            if limit < len(reader.pages):
                result["sampled"] = True
            for i in range(limit):
                page = reader.pages[i]
                t = page.extract_text() or ""
                if t:
                    text_chunks.append(t)
                try:
                    imgs = list(page.images)
                    if imgs:
                        pages_with_imgs += 1
                        total_imgs += len(imgs)
                except Exception:
                    pass
            non_ws, sc = count_scripts("\n".join(text_chunks))
            result["text_chars"] = non_ws
            result["script_counts"] = sc
            result["images"] = total_imgs
            result["pages_with_images"] = pages_with_imgs
            return result
        except Exception as exc:
            if not result["error"]:
                result["error"] = f"pypdf failed: {exc}"
            return result

    # Embedded image count via pdfimages -list
    if pdfimages_bin:
        cmd = [pdfimages_bin, "-list", str(pdf_path)]
        rc, out, err = _run_cmd(cmd, timeout=timeout)
        if rc != 0 and err == "timeout":
            result["sampled"] = True
            rc, out, err = _run_cmd(
                [pdfimages_bin, "-list", "-f", "1", "-l", "80", str(pdf_path)],
                timeout=timeout,
            )
        if rc == 0:
            img_pages: set[int] = set()
            img_count = 0
            for line in out.splitlines()[2:]:
                parts = line.split()
                if len(parts) >= 3 and parts[0].isdigit():
                    img_pages.add(int(parts[0]))
                    img_count += 1
            result["images"] = img_count
            result["pages_with_images"] = len(img_pages)

    # Embedded text layer via pdftotext
    if pdftotext_bin:
        rc, out, err = _run_cmd([pdftotext_bin, str(pdf_path), "-"], timeout=timeout)
        if rc != 0 and err == "timeout":
            result["sampled"] = True
            rc, out, err = _run_cmd(
                [pdftotext_bin, "-f", "1", "-l", "80", str(pdf_path), "-"],
                timeout=timeout,
            )
        if rc == 0:
            non_ws, sc = count_scripts(out)
            result["text_chars"] = non_ws
            result["script_counts"] = sc

    return result


def inspect_text_file(path: pathlib.Path) -> tuple[int, dict[str, int]]:
    """Extract non-whitespace char count and script histogram from a text/HTML/XML file."""
    raw = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix.lower() in {".html", ".htm", ".xml", ".tei"}:
        raw = TAG_RE.sub(" ", raw)
        raw = html.unescape(raw)
    return count_scripts(raw)


def inspect_epub(path: pathlib.Path) -> dict[str, Any]:
    """Inspect an EPUB archive for text chars, script breakdown, and embedded images."""
    text_chars = 0
    scripts: collections.Counter[str] = collections.Counter()
    images = 0
    error = None
    try:
        with zipfile.ZipFile(path, "r") as zf:
            for info in zf.infolist():
                ext = pathlib.Path(info.filename).suffix.lower()
                if ext in IMAGE_EXTS:
                    images += 1
                elif ext in {".xhtml", ".html", ".htm", ".xml"}:
                    data = zf.read(info.filename).decode("utf-8", errors="ignore")
                    cleaned = html.unescape(TAG_RE.sub(" ", data))
                    c, sc = count_scripts(cleaned)
                    text_chars += c
                    scripts.update(sc)
    except Exception as exc:
        error = f"epub error: {exc}"
    return {
        "text_chars": text_chars,
        "script_counts": dict(scripts),
        "images": images,
        "error": error,
    }


def inspect_zip(path: pathlib.Path, max_text_bytes: int = 4_000_000) -> dict[str, Any]:
    """Inspect a ZIP archive's member inventory and sample unencrypted text members."""
    images = 0
    text_files = 0
    pdfs = 0
    nested_zips = 0
    total_members = 0
    text_chars = 0
    scripts: collections.Counter[str] = collections.Counter()
    bytes_read = 0
    error = None
    try:
        with zipfile.ZipFile(path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                total_members += 1
                ext = pathlib.Path(info.filename).suffix.lower()
                if ext in IMAGE_EXTS:
                    images += 1
                elif ext in TEXT_EXTS or ext == ".json":
                    text_files += 1
                    is_encrypted = bool(info.flag_bits & 0x1)
                    if not is_encrypted and bytes_read < max_text_bytes and info.file_size <= max_text_bytes:
                        try:
                            raw = zf.read(info.filename).decode("utf-8", errors="ignore")
                            bytes_read += info.file_size
                            if ext in {".html", ".htm", ".xml", ".tei"}:
                                raw = html.unescape(TAG_RE.sub(" ", raw))
                            c, sc = count_scripts(raw)
                            text_chars += c
                            scripts.update(sc)
                        except Exception:
                            pass
                elif ext in PDF_EXTS:
                    pdfs += 1
                elif ext in ZIP_EXTS:
                    nested_zips += 1
    except Exception as exc:
        error = f"zip error: {exc}"
    return {
        "total_members": total_members,
        "images": images,
        "text_files": text_files,
        "pdfs": pdfs,
        "nested_zips": nested_zips,
        "text_chars": text_chars,
        "script_counts": dict(scripts),
        "error": error,
    }


def inspect_cache_dir(cache_dir: pathlib.Path, pdf_timeout: int = 20) -> dict[str, Any]:
    """Walk a downloaded lead's cache directory and summarize its contents."""
    stats: dict[str, Any] = {
        "exists": cache_dir.exists(),
        "file_count": 0,
        "total_bytes": 0,
        "image_files": 0,
        "text_files": 0,
        "json_files": 0,
        "pdf_files": 0,
        "epub_files": 0,
        "zip_files": 0,
        "pdf_pages_total": 0,
        "pdf_images_total": 0,
        "pdf_pages_with_images": 0,
        "pdf_text_chars": 0,
        "external_text_chars": 0,
        "text_chars_total": 0,
        "script_counts": {},
        "zip_images": 0,
        "zip_text_files": 0,
        "zip_nested_zips": 0,
        "errors": [],
    }
    if not cache_dir.exists():
        return stats

    scripts: collections.Counter[str] = collections.Counter()
    for root, _, fnames in os.walk(cache_dir):
        for fn in sorted(fnames):
            if fn.startswith("."):
                continue
            p = pathlib.Path(root) / fn
            try:
                sz = p.stat().st_size
            except OSError:
                continue
            stats["file_count"] += 1
            stats["total_bytes"] += sz
            ext = p.suffix.lower()
            if ext in IMAGE_EXTS:
                stats["image_files"] += 1
            elif ext in TEXT_EXTS:
                stats["text_files"] += 1
                c, sc = inspect_text_file(p)
                stats["external_text_chars"] += c
                scripts.update(sc)
            elif ext == ".json":
                stats["json_files"] += 1
                # Count non-metadata JSON files as text (skip fetch-result* and manifest.json)
                if not fn.startswith("fetch-result") and fn != "manifest.json":
                    c, sc = inspect_text_file(p)
                    stats["external_text_chars"] += c
                    scripts.update(sc)
            elif ext in PDF_EXTS:
                stats["pdf_files"] += 1
                info = inspect_pdf(p, timeout=pdf_timeout)
                stats["pdf_pages_total"] += info["pages"]
                stats["pdf_images_total"] += info["images"]
                stats["pdf_pages_with_images"] += info["pages_with_images"]
                stats["pdf_text_chars"] += info["text_chars"]
                scripts.update(info["script_counts"])
                if info["error"]:
                    stats["errors"].append(f"{fn}: {info['error']}")
            elif ext in EPUB_EXTS:
                stats["epub_files"] += 1
                info = inspect_epub(p)
                stats["external_text_chars"] += info["text_chars"]
                scripts.update(info["script_counts"])
                if info["error"]:
                    stats["errors"].append(f"{fn}: {info['error']}")
            elif ext in ZIP_EXTS:
                stats["zip_files"] += 1
                info = inspect_zip(p)
                stats["zip_images"] += info["images"]
                stats["zip_text_files"] += info["text_files"]
                stats["zip_nested_zips"] += info["nested_zips"]
                stats["external_text_chars"] += info["text_chars"]
                scripts.update(info["script_counts"])
                if info["error"]:
                    stats["errors"].append(f"{fn}: {info['error']}")

    stats["text_chars_total"] = stats["pdf_text_chars"] + stats["external_text_chars"]
    stats["script_counts"] = dict(scripts.most_common())
    return stats


def _format_top_scripts(script_counts: dict[str, int], limit: int = 3) -> str:
    if not script_counts:
        return "none"
    total = sum(script_counts.values()) or 1
    parts = []
    for name, cnt in sorted(script_counts.items(), key=lambda kv: -kv[1])[:limit]:
        pct = 100.0 * cnt / total
        parts.append(f"{name} {pct:.0f}% ({cnt:,})")
    return ", ".join(parts)


def triage_lead(
    lead: dict[str, Any],
    cache_root: pathlib.Path,
    manifest_strata: dict[str, dict[str, Any]],
    slices_dir: pathlib.Path | None = None,
    checked_date: str | None = None,
    pdf_timeout: int = 20,
) -> dict[str, Any]:
    """Triage one downloaded click-through lead into already_frozen / ready / needs_pair / drop."""
    checked = checked_date or dt.date.today().isoformat()
    lead_id = str(lead.get("id") or "")
    lang_script = _lead_language_label(lead)
    expected = expected_scripts_from_label(lang_script)

    # 1. Check already_frozen first.
    frozen_sid, frozen_reason = find_frozen_stratum(lead, manifest_strata, slices_dir)
    if frozen_sid:
        pages = manifest_strata[frozen_sid]["pages"]
        return {
            "id": lead_id,
            "bucket": "already_frozen",
            "frozen_stratum": frozen_sid,
            "checked_date": checked,
            "summary": f"Already frozen as {frozen_sid} ({pages} pp. in manifest); {frozen_reason}.",
            "metrics": {"manifest_pages": pages},
        }

    # 2. Inspect cached files.
    cache_dir = cache_root / lead_id
    stats = inspect_cache_dir(cache_dir, pdf_timeout=pdf_timeout)

    if not stats["exists"] or stats["file_count"] == 0 or stats["total_bytes"] == 0:
        return {
            "id": lead_id,
            "bucket": "drop",
            "frozen_stratum": None,
            "checked_date": checked,
            "summary": "Cache directory missing or empty (0 files).",
            "metrics": stats,
        }

    size_mb = stats["total_bytes"] / 1_000_000.0
    target_chars = sum(stats["script_counts"].get(s, 0) for s in expected)
    latin_chars = stats["script_counts"].get("Latin", 0)
    is_non_latin_target = "Latin" not in expected

    min_pages = 10
    has_archive_bundle = (
        (stats["zip_images"] >= min_pages and stats["zip_text_files"] >= min_pages)
        or (stats["zip_nested_zips"] > 0 and stats["total_bytes"] >= 10_000_000)
    )
    has_enough_scans = (
        stats["image_files"] >= min_pages
        or stats["pdf_pages_with_images"] >= min_pages
        or stats["zip_images"] >= min_pages
        or has_archive_bundle
    )
    has_target_text = (
        has_archive_bundle
        or (target_chars >= 500 if is_non_latin_target else target_chars >= 3000)
    )
    max_capacity = max(
        stats["image_files"],
        stats["pdf_pages_total"],
        stats["zip_images"],
        stats["zip_text_files"],
    )

    top_scripts = _format_top_scripts(stats["script_counts"])
    base_metrics = (
        f"{stats['file_count']} files ({size_mb:.1f} MB), "
        f"{stats['pdf_pages_total']} PDF pp. ({stats['pdf_pages_with_images']} pp. w/ {stats['pdf_images_total']} imgs), "
        f"{stats['image_files']} img files, {stats['text_chars_total']:,} text chars [{top_scripts}]"
    )

    if max_capacity < min_pages and not has_archive_bundle:
        bucket = "drop"
        reason = f"Below {min_pages}-page floor (max capacity {max_capacity}): {base_metrics}."
    elif has_archive_bundle and stats["pdf_files"] == 0 and stats["image_files"] == 0:
        bucket = "ready"
        reason = (
            f"Bundled archive ready for extraction ({stats['zip_files']} zip, "
            f"{stats['zip_nested_zips']} nested zip, {size_mb:.1f} MB)."
        )
    elif has_enough_scans and has_target_text:
        bucket = "ready"
        reason = f"Scans/plates and target-script text present: {base_metrics}."
    elif has_enough_scans and not has_target_text:
        if is_non_latin_target and latin_chars >= 5000 and target_chars == 0:
            bucket = "needs_pair"
            reason = (
                f"Has >={min_pages} scan/plate pages but 0 Unicode target-script chars "
                f"(legacy font or transliteration-only; needs Unicode transcript pair or drop): {base_metrics}."
            )
        else:
            bucket = "needs_pair"
            reason = (
                f"Scan-only or minimal text layer ({target_chars:,} target chars); "
                f"needs paired digital transcript: {base_metrics}."
            )
    elif (not has_enough_scans) and has_target_text:
        bucket = "needs_pair"
        reason = (
            f"Has target-script text ({target_chars:,} chars) but <{min_pages} photographic plate/scan pages "
            f"({stats['pdf_pages_with_images']} PDF img pp., {stats['image_files']} img files); "
            f"needs paired scans: {base_metrics}."
        )
    else:
        bucket = "drop"
        if is_non_latin_target and latin_chars >= 5000 and target_chars == 0:
            reason = f"Transliteration-only and <{min_pages} plate pages: {base_metrics}."
        else:
            reason = f"Neither >={min_pages} usable scans nor target-script text layer: {base_metrics}."

    # A raw-OCR text layer can never be reference text (Check 5), however much of it there is.
    if bucket == "ready" and (lead.get("pre_vet") or {}).get("text_layer_type") == "ocr":
        bucket = "needs_pair"
        reason = f"Text layer is machine OCR; needs a human-checked reference text: {base_metrics}."

    return {
        "id": lead_id,
        "bucket": bucket,
        "frozen_stratum": None,
        "checked_date": checked,
        "summary": reason,
        "metrics": stats,
    }


def render_summary_markdown(
    results: list[dict[str, Any]],
    checked_date: str,
) -> str:
    """Render TRIAGE_SUMMARY.md from triage results."""
    counts = collections.Counter(r["bucket"] for r in results)
    lines: list[str] = [
        "# Click-Through Download Triage Summary",
        "",
        f"Generated: `{checked_date}` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.",
        "",
        "## Counts by Bucket",
        "",
        "| Bucket | Count | Action |",
        "|---|---:|---|",
        f"| `already_frozen` | {counts['already_frozen']} | Synced JSON `status` → `\"frozen\"` + `frozen_stratum` |",
        f"| `ready` | {counts['ready']} | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |",
        f"| `needs_pair` | {counts['needs_pair']} | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |",
        f"| `drop` | {counts['drop']} | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |",
        f"| **Total triaged** | **{len(results)}** | |",
        "",
    ]

    bucket_order = [
        ("already_frozen", "Already Frozen (Status Synced)"),
        ("ready", "Ready for Immediate Extraction"),
        ("needs_pair", "Needs Pair (Scans-Only, Text-Only, or Legacy Font)"),
        ("drop", "Drop Candidates (<10 Pages or Unsuitable)"),
    ]
    for bkey, heading in bucket_order:
        items = [r for r in results if r["bucket"] == bkey]
        lines.append(f"## {heading} ({len(items)})")
        lines.append("")
        if not items:
            lines.append("_None._")
            lines.append("")
            continue
        lines.append("| Lead ID | Language / Script | Stratum / Target | Triage Summary |")
        lines.append("|---|---|---|---|")
        for r in sorted(items, key=lambda x: x["id"]):
            target = r.get("frozen_stratum") or r.get("stratum") or "—"
            summary = r["summary"].replace("|", "\\|")
            lang = (r.get("language_script") or "—").replace("|", "\\|")
            lines.append(f"| `{r['id']}` | {lang} | {target} | {summary} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def run_triage(
    clickthroughs_dir: pathlib.Path,
    cache_root: pathlib.Path,
    manifest_path: pathlib.Path,
    slices_dir: pathlib.Path | None,
    apply: bool = False,
    write_summary: pathlib.Path | None = None,
    checked_date: str | None = None,
    pdf_timeout: int = 20,
) -> list[dict[str, Any]]:
    """Run triage across all status=='downloaded' JSON files."""
    checked = checked_date or dt.date.today().isoformat()
    manifest_strata = load_manifest_strata(manifest_path)
    results: list[dict[str, Any]] = []

    for jp in sorted(clickthroughs_dir.glob("*.json")):
        data = json.loads(jp.read_text(encoding="utf-8"))
        if data.get("status") != "downloaded":
            continue
        if not data.get("id"):
            data["id"] = jp.stem
        res = triage_lead(
            lead=data,
            cache_root=cache_root,
            manifest_strata=manifest_strata,
            slices_dir=slices_dir,
            checked_date=checked,
            pdf_timeout=pdf_timeout,
        )
        res["stratum"] = data.get("stratum")
        res["language_script"] = _lead_language_label(data) or None
        res["json_path"] = str(jp)
        results.append(res)

        if apply:
            if res["bucket"] == "already_frozen" and res["frozen_stratum"]:
                data["status"] = "frozen"
                data["frozen_stratum"] = res["frozen_stratum"]
            data["triage"] = {
                "bucket": res["bucket"],
                "checked_date": res["checked_date"],
                "summary": res["summary"],
            }
            jp.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

    if write_summary is not None:
        md = render_summary_markdown(results, checked)
        write_summary.write_text(md, encoding="utf-8")

    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Triage downloaded ArchiveOCRBench click-through leads."
    )
    parser.add_argument(
        "--clickthroughs-dir",
        type=pathlib.Path,
        default=DEFAULT_CLICKTHROUGHS_DIR,
    )
    parser.add_argument(
        "--cache-root",
        type=pathlib.Path,
        default=DEFAULT_CACHE_ROOT,
    )
    parser.add_argument(
        "--manifest",
        type=pathlib.Path,
        default=DEFAULT_MANIFEST_PATH,
    )
    parser.add_argument(
        "--slices-dir",
        type=pathlib.Path,
        default=DEFAULT_SLICES_DIR,
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write triage metadata and already_frozen status updates back to JSON files.",
    )
    parser.add_argument(
        "--write-summary",
        type=pathlib.Path,
        default=None,
        help="Path to write TRIAGE_SUMMARY.md.",
    )
    parser.add_argument(
        "--checked-date",
        default=dt.date.today().isoformat(),
        help="Override ISO date recorded in triage metadata (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--pdf-timeout",
        type=int,
        default=20,
        help="Per-PDF timeout in seconds for pdfinfo/pdfimages/pdftotext.",
    )
    args = parser.parse_args(argv)

    results = run_triage(
        clickthroughs_dir=args.clickthroughs_dir,
        cache_root=args.cache_root,
        manifest_path=args.manifest,
        slices_dir=args.slices_dir,
        apply=args.apply,
        write_summary=args.write_summary,
        checked_date=args.checked_date,
        pdf_timeout=args.pdf_timeout,
    )
    counts = collections.Counter(r["bucket"] for r in results)
    print(
        f"Triaged {len(results)} downloaded leads: "
        f"already_frozen={counts['already_frozen']}, "
        f"ready={counts['ready']}, "
        f"needs_pair={counts['needs_pair']}, "
        f"drop={counts['drop']}"
    )
    for r in results:
        tag = f"{r['bucket']}"
        if r.get("frozen_stratum"):
            tag += f"({r['frozen_stratum']})"
        print(f"  [{tag:20s}] {r['id']}: {r['summary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
