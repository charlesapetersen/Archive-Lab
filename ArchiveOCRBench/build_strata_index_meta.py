#!/usr/bin/env python3
"""Build ArchiveOCR-Index v1.0 7-field sidecar metadata and shortfall view.

Single source of truth for schema and rules:
    execution-plans/archiveocr-index-v1-plan.md (§3.1, §3.2, §4.1, §6)

Outputs (additive beside bench_coverage_plan.json; never mutates historian goals):
    ArchiveOCRBench/data/strata_index_meta.json
    ArchiveOCRBench/data/ai_index_targets.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = REPO_ROOT / "ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl"
PANEL_DATA_PATH = REPO_ROOT / "ArchiveOCRBench/data/panel-data.json"
GT_REVIEW_PATH = REPO_ROOT / "ArchiveProcessor/scripts/segbench/corpus/gt_review.json"
COVERAGE_PLAN_PATH = REPO_ROOT / "ArchiveOCRBench/data/bench_coverage_plan.json"
FINEWEB2_PIN_PATH = REPO_ROOT / "ArchiveOCRBench/data/fineweb2_counts_pinned.json"
DEFAULT_META_OUT = REPO_ROOT / "ArchiveOCRBench/data/strata_index_meta.json"
DEFAULT_TARGETS_OUT = REPO_ROOT / "ArchiveOCRBench/data/ai_index_targets.json"

CATEGORY_PRECEDENCE = [
    "3_tables_ledgers",
    "5_pre_modern_paleography",
    "6_underrepresented_languages_scripts",
    "2_degraded_microfilm",
    "7_marginalia_mixed_layout",
    "4_historical_handwriting_cursive",
    "1_historical_print_complex_layout",
]

VALID_CATEGORIES = set(CATEGORY_PRECEDENCE) | {"excluded_atlas_only", "unmapped_pending_audit"}
VALID_ACQUISITION_MEDIA = {"microfilm", "direct_scan", "photocopy", "carbon", "stencil_mimeo", "unknown"}
VALID_DEGRADATION_RATINGS = {"<5%", "5-25%", ">25%", "pending"}
VALID_DIFFICULTY_RATINGS = {"accessible", "challenging", "pending"}
VALID_EXPOSURE_STATUSES = {"none_known", "related_edition", "suspected", "known_overlap"}
VALID_ELIGIBILITY_STATUSES = {"pending", "eligible", "excluded"}
VALID_CONVENTION_FLAGS_STATUSES = {"verified", "pending_audit"}
CONVENTION_FLAG_KEYS = (
    "include_running_heads",
    "include_folios",
    "include_marginalia",
    "include_footnotes",
    "join_line_wrap_hyphens",
    "expand_abbreviations",
    "include_deletions",
)

DIFFICULTY_ACCESSIBLE_FLOOR = 2
DIFFICULTY_CHALLENGING_FLOOR = 3

# Audited per-cluster (or per-stratum) overrides populated ONLY from verified human audits
# (never from keyword heuristics). Missing entries stay null / pending_audit so downstream
# prompt_contract.validate_convention_flags() cannot silently send guessed flags.
AUDITED_CONVENTION_FLAGS: dict[str, dict[str, bool]] = {}
AUDITED_ACQUISITION_MEDIA: dict[str, str] = {
    "N145": "microfilm",  # SB Zsn 128163 MR; Divergent Discourses corpus paper, RET 74
}
AUDITED_DIFFICULTY_RATINGS: dict[str, str] = {}

SCRIPT_ALIASES: dict[str, str] = {
    "Latin": "Latn",
    "Korean": "Hang",
    "Kore": "Hang",
    "Aran": "Arab",
}

RAW_LANG_TO_FINEWEB2: dict[tuple[str, str], list[tuple[str, str]]] = {
    ("Amharic", "Ethi"): [("amh", "Ethi")],
    ("Albanian", "Latn"): [("als", "Latn")],
    ("Ancient Greek", "Grek"): [("grc", "Grek")],
    ("Arabic", "Arab"): [("arb", "Arab")],
    ("Arabic (Christian Arabic)", "Arab"): [("arb", "Arab")],
    ("Aramaic", "Hebr"): [("arc", "Hebr")],
    ("Aramaic, Hebrew", "Hebr"): [("arc", "Hebr"), ("heb", "Hebr")],
    ("Aramaic, Hebrew, Judaeo-Arabic", "Hebr"): [("arc", "Hebr"), ("heb", "Hebr"), ("jrb", "Hebr")],
    ("Aramaic, Judaeo-Arabic", "Hebr"): [("arc", "Hebr"), ("jrb", "Hebr")],
    ("Armenian", "Armn"): [("hye", "Armn")],
    ("Balinese", "Bali"): [("ban", "Bali")],
    ("Belarusian", "Cyrl"): [("bel", "Cyrl")],
    ("Bengali", "Beng"): [("ben", "Beng")],
    ("Bulgarian", "Cyrl"): [("bul", "Cyrl")],
    ("Burmese", "Mymr"): [("mya", "Mymr")],
    ("Catalan", "Latn"): [("cat", "Latn")],
    ("Cherokee", "Cher"): [("chr", "Cher")],
    ("Chinese", "Hant"): [("cmn", "Hani")],
    ("Classical Armenian", "Armn"): [("xcl", "Armn")],
    ("Classical Ethiopic (Geʾez)", "Ethi"): [("gez", "Ethi")],
    ("Classical Nahuatl", "Latn"): [("nci", "Latn")],
    ("Colonial Valley Zapotec (with Spanish notarial lines)", "Latn"): [("zab", "Latn"), ("spa", "Latn")],
    ("Coptic", "Copt"): [("cop", "Copt")],
    ("Croatian", "Latn"): [("hrv", "Latn")],
    ("Czech", "Latn"): [("ces", "Latn")],
    ("Dakota", "Latn"): [("dak", "Latn")],
    ("Danish", "Latn"): [("dan", "Latn")],
    ("Dutch", "Latn"): [("nld", "Latn")],
    ("Eastern Turki (Chagatai)", "Arab"): [("chg", "Arab")],
    ("English", "Latin"): [("eng", "Latn")],
    ("English", "Latn"): [("eng", "Latn")],
    ("English (with French, Spanish & Taíno terms)", "Latn"): [("eng", "Latn"), ("fra", "Latn"), ("spa", "Latn")],
    ("Estonian", "Latn"): [("ekk", "Latn")],
    ("Finnish", "Latn"): [("fin", "Latn")],
    ("French", "Latn"): [("fra", "Latn")],
    ("French Guianese Creole", "Latn"): [("gcr", "Latn")],
    ("German", "Latn"): [("deu", "Latn")],
    ("Ge’ez", "Ethi"): [("gez", "Ethi")],
    ("Greek", "Grek"): [("ell", "Grek")],
    ("Greek (Ancient)", "Grek"): [("grc", "Grek")],
    ("Gujarati", "Gujr"): [("guj", "Gujr")],
    ("Hausa", "Arab"): [("hau", "Arab")],
    ("Hawaiian", "Latn"): [("haw", "Latn")],
    ("Hebrew", "Hebr"): [("heb", "Hebr")],
    ("Hebrew/Aramaic", "Hebr"): [("heb", "Hebr"), ("arc", "Hebr")],
    ("Hindustani", "Guru"): [("hin", "Guru")],
    ("Hungarian", "Latn"): [("hun", "Latn")],
    ("Icelandic", "Latn"): [("isl", "Latn")],
    ("Indonesian", "Latn"): [("ind", "Latn")],
    ("Irish", "Latn"): [("gle", "Latn")],
    ("Italian", "Latn"): [("ita", "Latn")],
    ("Japanese", "Jpan"): [("jpn", "Jpan")],
    ("Javanese", "Java"): [("jav", "Java")],
    ("Javanese", "Latn"): [("jav", "Latn")],
    ("Judaeo-Arabic", "Hebr"): [("jrb", "Hebr")],
    ("Kanak languages (New Caledonia) / French", "Latn"): [("fra", "Latn"), ("kdk", "Latn")],
    ("Kannada", "Knda"): [("kan", "Knda")],
    ("Kariri (Kipeá / Quiriri) / Portuguese", "Latn"): [("kzw", "Latn"), ("por", "Latn")],
    ("Kazakh", "Cyrl"): [("kaz", "Cyrl")],
    ("Khmer", "Khmr"): [("khm", "Khmr")],
    ("Korean", "Hang"): [("kor", "Hang")],
    ("Korean", "Kore"): [("kor", "Hang")],
    ("Latin", "Latn"): [("lat", "Latn")],
    ("Latvian", "Latn"): [("lvs", "Latn")],
    ("Lenni Lenape (Delaware) / English", "Latn"): [("unm", "Latn"), ("eng", "Latn")],
    ("Lithuanian", "Latn"): [("lit", "Latn")],
    ("Macedonian", "Cyrl"): [("mkd", "Cyrl")],
    ("Malagasy", "Latn"): [("plt", "Latn")],
    ("Malay (Jawi)", "Arab"): [("zsm", "Arab")],
    ("Malayalam", "Mlym"): [("mal", "Mlym")],
    ("Maltese", "Latn"): [("mlt", "Latn")],
    ("Mapudungun and Spanish", "Latn"): [("arn", "Latn"), ("spa", "Latn")],
    ("Marathi", "Deva"): [("mar", "Deva")],
    ("Mauritian Creole (with French editorial footnotes)", "Latn"): [("mfe", "Latn"), ("fra", "Latn")],
    ("Medieval Latin / Medieval Catalan", "Latn"): [("lat", "Latn"), ("cat", "Latn")],
    ("Mota / English", "Latn"): [("mtt", "Latn"), ("eng", "Latn")],
    ("Muisca / Spanish", "Latn"): [("chb", "Latn"), ("spa", "Latn")],
    ("Māori", "Latn"): [("mri", "Latn")],
    ("Māori / English", "Latn"): [("mri", "Latn"), ("eng", "Latn")],
    ("NSW Aboriginal dialects / English", "Latn"): [("xdk", "Latn"), ("eng", "Latn")],
    ("Nahuatl / Spanish", "Latn"): [("nci", "Latn"), ("spa", "Latn")],
    ("Narrinyeri / Kaurna / Ramindjeri / Barngarla / Diyari / English", "Latn"): [("nay", "Latn"), ("eng", "Latn")],
    ("Nepali", "Deva"): [("npi", "Deva")],
    ("Newar (Nepal Bhasa)", "Newa"): [("new", "Newa")],
    ("Ngarla / Italian", "Latn"): [("nrk", "Latn"), ("ita", "Latn")],
    ("Norwegian", "Latn"): [("nob", "Latn")],
    ("Odia", "Orya"): [("ory", "Orya")],
    ("Old Church Slavonic", "Cyrs"): [("chu", "Cyrs")],
    ("Old English", "Latn"): [("ang", "Latn")],
    ("Old English, Latin", "Latn"): [("ang", "Latn"), ("lat", "Latn")],
    ("Old Korean", "Hani"): [("oko", "Hani")],
    ("Old Norwegian", "Latn"): [("non", "Latn")],
    ("Old Tupi (Tupinambá) / Portuguese", "Latn"): [("tpw", "Latn"), ("por", "Latn")],
    ("Papiamentu / Dutch", "Latn"): [("pap", "Latn"), ("nld", "Latn")],
    ("Persian", "Arab"): [("fas", "Arab")],
    ("Polish", "Latn"): [("pol", "Latn")],
    ("Portuguese", "Latn"): [("por", "Latn")],
    ("Portuguese (19th-century Brazilian)", "Latn"): [("por", "Latn")],
    ("Quechua (Quichua) / English", "Latn"): [("quz", "Latn"), ("eng", "Latn")],
    ("Romanian", "Latn"): [("ron", "Latn")],
    ("Russian", "Cyrl"): [("rus", "Cyrl")],
    ("Sahidic Coptic", "Copt"): [("cop", "Copt")],
    ("Serbian", "Cyrl"): [("srp", "Cyrl")],
    ("Sinhala", "Sinh"): [("sin", "Sinh")],
    ("Slovak", "Latn"): [("slk", "Latn")],
    ("Slovenian", "Latn"): [("slv", "Latn")],
    ("Spanish", "Latin"): [("spa", "Latn")],
    ("Assamese", "Beng"): [("asm", "Beng")],
    ("Spanish", "Latn"): [("spa", "Latn")],
    ("Spanish (19th-century Colombian)", "Latn"): [("spa", "Latn")],
    ("St. Lawrence Island Yupik", "Latn"): [("ess", "Latn")],
    ("Sundanese", "Latn"): [("sun", "Latn")],
    ("Swahili", "Arab"): [("swh", "Arab")],
    ("Swahili", "Latn"): [("swh", "Latn")],
    ("Swedish", "Latn"): [("swe", "Latn")],
    ("Syriac", "Syre"): [("syc", "Syrc")],
    ("Tagalog", "Latn"): [("fil", "Latn")],
    ("Tamil and English", "Taml+Latn"): [("tam", "Taml"), ("eng", "Latn")],
    ("Telugu", "Telu"): [("tel", "Telu")],
    ("Thai", "Thai"): [("tha", "Thai")],
    ("Tibetan", "Tibt"): [("bod", "Tibt")],
    ("Turkish", "Latn"): [("tur", "Latn")],
    ("Ukrainian", "Cyrl"): [("ukr", "Cyrl")],
    ("Urdu", "Aran"): [("urd", "Arab")],
    ("Urdu", "Arab"): [("urd", "Arab")],
    ("Victorian Aboriginal languages / English", "Latn"): [("gdh", "Latn"), ("eng", "Latn")],
    ("Vietnamese", "Latn"): [("vie", "Latn")],
    ("Vietnamese (Chữ Nôm) / Literary Chinese", "Hani"): [("vie", "Hani"), ("cmn", "Hani")],
    ("Welsh", "Latn"): [("cym", "Latn")],
    ("Wendat (Huron) and French", "Latn"): [("wdt", "Latn"), ("fra", "Latn")],
    ("Eastern Yiddish", "Hebr"): [("ydd", "Hebr")],
    ("Western Yiddish", "Hebr"): [("yih", "Hebr")],
    ("Wiradjuri / English", "Latn"): [("wrh", "Latn"), ("eng", "Latn")],
    ("Wolof", "Arab"): [("wol", "Arab")],
    ("Yucatec Maya", "Latn"): [("yua", "Latn")],
    ("isiXhosa", "Latn"): [("xho", "Latn")],
    ("isiZulu", "Latn"): [("zul", "Latn")],
}

CATEGORY_TARGETS: dict[str, dict[str, Any]] = {
    "1_historical_print_complex_layout": {
        "label": "Historical Print & Complex Layout",
        "target_clusters": 15,
        "normal_minimum": 12,
        "hard_floor": 10,
        "pages_per_cluster": 10,
        "script_family_cap": 2,
        "conditional": False,
    },
    "2_degraded_microfilm": {
        "label": "Degraded & Microfilm Sources",
        "target_clusters": 15,
        "normal_minimum": 12,
        "hard_floor": 10,
        "pages_per_cluster": 10,
        "script_family_cap": 2,
        "conditional": False,
    },
    "3_tables_ledgers": {
        "label": "Tables & Ledgers",
        "target_clusters": 15,
        "normal_minimum": 12,
        "hard_floor": 10,
        "pages_per_cluster": 10,
        "script_family_cap": 2,
        "conditional": True,
    },
    "4_historical_handwriting_cursive": {
        "label": "Historical Handwriting & Cursive",
        "target_clusters": 15,
        "normal_minimum": 12,
        "hard_floor": 10,
        "pages_per_cluster": 10,
        "script_family_cap": 2,
        "conditional": False,
    },
    "5_pre_modern_paleography": {
        "label": "Pre-Modern Paleography",
        "target_clusters": 15,
        "normal_minimum": 12,
        "hard_floor": 10,
        "pages_per_cluster": 10,
        "script_family_cap": 2,
        "conditional": False,
    },
    "6_underrepresented_languages_scripts": {
        "label": "Underrepresented Languages & Scripts",
        "target_clusters": 15,
        "normal_minimum": 12,
        "hard_floor": 10,
        "pages_per_cluster": 10,
        "script_family_cap": 2,
        "conditional": False,
    },
    "7_marginalia_mixed_layout": {
        "label": "Marginalia, Glosses & Mixed Print+Handwriting",
        "target_clusters": 15,
        "normal_minimum": 12,
        "hard_floor": 10,
        "pages_per_cluster": 10,
        "script_family_cap": 2,
        "conditional": True,
    },
}


def slugify(text: str, max_len: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if not s:
        s = "cluster"
    if len(s) > max_len:
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:6]
        s = f"{s[: max_len - 7].rstrip('-')}-{digest}"
    return s


_IIIF_IMAGE_RE = re.compile(
    r"/([^/]+)/(?:full|square|\d+,\d*,\d*,\d*|pct:[^/]+)/[^/]+/[^/]+/[^/]+\.(?:jpg|jpeg|png|tif|tiff|webp)$",
    re.IGNORECASE,
)


def url_cluster_key(url: str) -> str:
    parsed = urlparse(url)
    path = (parsed.path or "").rstrip("/")
    m = _IIIF_IMAGE_RE.search(path)
    if m:
        return slugify(m.group(1))
    tail = path.strip("/").split("/")[-1]
    if not tail:
        tail = parsed.netloc or url
    return slugify(tail)


def assign_page_cluster_ids(stratum: str, rows: list[dict[str, Any]]) -> dict[str, str]:
    """Deterministically map each page_id in a stratum to a page-level source_cluster_id."""
    work_urls = {r["work_url"] for r in rows if r.get("work_url")}
    collections = {r["collection"] for r in rows if r.get("collection")}
    edition_urls = {r["edition_url"] for r in rows if r.get("edition_url")}
    pdf_shas = {r["source_pdf_sha256"] for r in rows if r.get("source_pdf_sha256")}
    item_urls = {r["item_url"] for r in rows if r.get("item_url")}

    out: dict[str, str] = {}
    if len(work_urls) > 1:
        for r in rows:
            wu = r.get("work_url") or r.get("collection") or r.get("source") or stratum
            key = url_cluster_key(wu) if wu.startswith("http") else slugify(wu)
            out[r["page_id"]] = f"{stratum}:{key}"
    elif len(collections) > 1:
        for r in rows:
            col = r.get("collection") or r.get("source") or stratum
            out[r["page_id"]] = f"{stratum}:{slugify(col)}"
    elif len(edition_urls) > 1 and len(edition_urls) < len(rows):
        for r in rows:
            eu = r.get("edition_url") or r.get("source") or stratum
            key = url_cluster_key(eu) if eu.startswith("http") else slugify(eu)
            out[r["page_id"]] = f"{stratum}:{key}"
    elif len(pdf_shas) > 1 and len(pdf_shas) < len(rows):
        for r in rows:
            ps = (r.get("source_pdf_sha256") or "")[:12] or slugify(r.get("source") or stratum)
            out[r["page_id"]] = f"{stratum}:pdf-{ps}"
    elif len(item_urls) > 1 and len(item_urls) < len(rows):
        for r in rows:
            iu = r.get("item_url") or r.get("source") or stratum
            key = url_cluster_key(iu) if iu.startswith("http") else slugify(iu)
            out[r["page_id"]] = f"{stratum}:{key}"
    else:
        src = rows[0].get("source") or rows[0].get("collection") or stratum
        cid = f"{stratum}:{slugify(src)}"
        for r in rows:
            out[r["page_id"]] = cid
    return out


def resolve_acquisition_medium(cid: str, stratum: str, rows: list[dict[str, Any]]) -> str:
    """Return acquisition_medium from verified overrides or explicit structured manifest fields only."""
    for key in (cid, stratum):
        if key in AUDITED_ACQUISITION_MEDIA:
            val = AUDITED_ACQUISITION_MEDIA[key]
            if val not in VALID_ACQUISITION_MEDIA:
                raise ValueError(f"Invalid AUDITED_ACQUISITION_MEDIA value for {key}: {val!r}")
            return val
    for r in rows:
        explicit = r.get("acquisition_medium")
        if isinstance(explicit, str) and explicit.strip():
            val = explicit.strip()
            return val if val in VALID_ACQUISITION_MEDIA else "unknown"
    return "unknown"


def resolve_convention_flags(cid: str, stratum: str) -> tuple[dict[str, bool | None], str]:
    """Return verified boolean convention flags only; never silently guess from prose keywords."""
    for key in (cid, stratum):
        if key in AUDITED_CONVENTION_FLAGS:
            raw = AUDITED_CONVENTION_FLAGS[key]
            if set(raw.keys()) != set(CONVENTION_FLAG_KEYS) or any(type(v) is not bool for v in raw.values()):
                raise ValueError(f"Invalid AUDITED_CONVENTION_FLAGS entry for {key}")
            return dict(raw), "verified"
    return {k: None for k in CONVENTION_FLAG_KEYS}, "pending_audit"


def resolve_difficulty_rating(cid: str, stratum: str) -> str:
    """Return human-assigned observable rubric difficulty rating (never inferred from model scores)."""
    for key in (cid, stratum):
        if key in AUDITED_DIFFICULTY_RATINGS:
            val = AUDITED_DIFFICULTY_RATINGS[key]
            if val not in VALID_DIFFICULTY_RATINGS:
                raise ValueError(f"Invalid AUDITED_DIFFICULTY_RATINGS value for {key}: {val!r}")
            return val
    return "pending"


def derive_medium_and_era_from_manifest(rows: list[dict[str, Any]]) -> tuple[str, str]:
    """Derive fallback (medium, era_bucket) from manifest rows when a stratum predates panel-data rebuild."""
    modality = str(rows[0].get("modality") or "").strip().lower()
    if modality in ("print", "handwriting", "typescript", "newspaper", "ledger_form"):
        medium = modality
    else:
        kind_low = str(rows[0].get("kind") or "").lower()
        if any(w in kind_low for w in ("handwrit", "manuscript", "cursive", "bookhand", "codex", "ostracon", "papyr")):
            medium = "handwriting"
        elif "typescript" in kind_low:
            medium = "typescript"
        elif "ledger" in kind_low or "table" in kind_low:
            medium = "ledger_form"
        else:
            medium = "print"

    era_bucket = str(rows[0].get("era_bucket") or "").strip()
    if not era_bucket:
        earliest = earliest_year_from_era(str(rows[0].get("era") or ""))
        if earliest is not None:
            if earliest < 0:
                era_bucket = "pre0"
            elif earliest < 1000:
                era_bucket = "0_1000"
            elif earliest < 1500:
                era_bucket = "1000_1500"
            elif earliest < 1750:
                era_bucket = "1500_1750"
            elif earliest < 1900:
                era_bucket = "1750_1900"
            else:
                era_bucket = "1900_present"
    return medium, era_bucket


def gt_tier_from_origin(gt_origin: str | None) -> str:
    if gt_origin == "external-human-verified":
        return "Tier 1"
    if gt_origin == "external-human-unreviewed":
        return "Tier 2"
    return "unrated"


def primary_script_family(fw_pairs: list[str], rows: list[dict[str, Any]]) -> str:
    if fw_pairs and "_" in fw_pairs[0]:
        return fw_pairs[0].split("_", 1)[1]
    raw_sc = str(rows[0].get("script") or "").strip() if rows else ""
    raw_sc = raw_sc.split("+")[0].strip()
    return SCRIPT_ALIASES.get(raw_sc, raw_sc or "unknown")


def primary_lang_script_family(fw_pairs: list[str], rows: list[dict[str, Any]]) -> str:
    if fw_pairs:
        return fw_pairs[0]
    raw_lang = slugify(str(rows[0].get("language") or "unknown"), max_len=24) if rows else "unknown"
    return f"{raw_lang}_{primary_script_family(fw_pairs, rows)}"


_CHURRO_AUDIT_FILENAME_OVERRIDES = {
    # bdrc-tibetan-uchen-churro-audit.json carries a stale internal "stratum": "N78"
    # field; its manifest contamination record ties it to N85.
    "bdrc-tibetan-uchen-churro-audit.json": "N85",
}


def _count_field(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return max(0, value)
    if isinstance(value, list):
        return len(value)
    return 0


def load_churro_audit_receipts(corpus_dir: Path | None = None) -> dict[str, dict[str, int]]:
    """Load per-stratum *-churro-audit*.json receipts and normalize overlap counts."""
    base = corpus_dir if corpus_dir is not None else MANIFEST_PATH.parent
    receipts: dict[str, dict[str, int]] = {}
    if not base.exists():
        return receipts
    for path in sorted(base.glob("*churro-audit*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(doc, dict):
            continue
        sid = _CHURRO_AUDIT_FILENAME_OVERRIDES.get(path.name)
        if not sid:
            m = re.match(r"^([A-Za-z]\d+)-", path.name)
            if m:
                sid = m.group(1).upper()
            elif isinstance(doc.get("stratum"), str) and doc["stratum"].strip():
                sid = doc["stratum"].strip().upper()
        if not sid:
            continue
        exact_hits = max(
            _count_field(doc.get("image_byte_sha256_hits")),
            _count_field(doc.get("exact_byte_matches")),
            _count_field(doc.get("exact_image_matches")),
            _count_field(doc.get("exact")),
            _count_field(doc.get("churro_image_sha_matches")),
            _count_field(doc.get("retained_image_sha256_hits_count")),
        )
        heldout_hits = _count_field(doc.get("heldout_matches"))
        passage_hits = max(
            _count_field(doc.get("passage_hit_count")),
            _count_field(doc.get("passage_hits")),
        )
        prev = receipts.get(sid)
        if prev is None:
            receipts[sid] = {
                "overlap": exact_hits + heldout_hits,
                "exact_hits": exact_hits,
                "heldout_matches": heldout_hits,
                "passage_hits": passage_hits,
            }
        else:
            prev["exact_hits"] = max(prev["exact_hits"], exact_hits)
            prev["heldout_matches"] = max(prev["heldout_matches"], heldout_hits)
            prev["passage_hits"] = max(prev["passage_hits"], passage_hits)
            prev["overlap"] = prev["exact_hits"] + prev["heldout_matches"]
    return receipts


_NEGATION_PREFIX_RE = re.compile(
    r"(?:\b(?:no|zero|none|not|without|distinct\s+from|disjoint\s+from|separate\s+from|unrelated\s+to)\b|\b0(?:/\d+)?\b)",
    re.IGNORECASE,
)


def _clause_has_unnegated_term(clause: str, terms: tuple[str, ...]) -> bool:
    for term in terms:
        for match in re.finditer(re.escape(term), clause, re.IGNORECASE):
            # Inspect the full preceding clause slice so comma-separated negations like
            # "no manifest duplicate, intra-draw duplicate, image-SHA-256, passage or held-out perceptual match"
            # are properly treated as negated.
            prefix = clause[: match.start()]
            if _NEGATION_PREFIX_RE.search(prefix):
                continue
            return True
    return False


def infer_exposure_status(
    stratum: str,
    rows: list[dict[str, Any]],
    churro_by_stratum: dict[str, Any],
) -> str:
    ch = churro_by_stratum.get(stratum)
    if isinstance(ch, int) and ch > 0:
        return "known_overlap"
    if isinstance(ch, dict):
        overlap_n = max(
            _count_field(ch.get("overlap")),
            _count_field(ch.get("overlap_pages")),
            _count_field(ch.get("matched_pages")),
            _count_field(ch.get("exact_hits")),
            _count_field(ch.get("image_byte_sha256_hits")),
            _count_field(ch.get("heldout_matches")),
            _count_field(ch.get("passage_hits")),
        )
        if overlap_n > 0:
            return "known_overlap"
    blob = " ".join(str(r.get("contamination") or "") for r in rows[:3]).lower()
    clauses = [c.strip() for c in re.split(r"[.;\n]+", blob) if c.strip()]
    known_terms = (
        "known overlap", "exact image match", "held-out overlap", "direct overlap", "training split",
        "uses a train split with no independent holdout",
        "churro-ds upstream", "upstream source of churro-ds", "appears in churro-ds",
    )
    suspected_terms = ("suspected overlap", "possible overlap", "near-duplicate", "perceptual match")
    related_terms = ("related edition", "same archive", "other volumes", "sibling volume", "companion volume")
    if any(_clause_has_unnegated_term(c, known_terms) for c in clauses):
        return "known_overlap"
    if any(_clause_has_unnegated_term(c, suspected_terms) for c in clauses):
        return "suspected"
    if any(_clause_has_unnegated_term(c, related_terms) for c in clauses):
        return "related_edition"
    return "none_known"


def earliest_year_from_era(era_text: str) -> int | None:
    if not era_text:
        return None
    # Strip Hijri (AH / A.H.) years so e.g. "(1393 AH / 1973 CE)" yields 1973, not 1393.
    cleaned = re.sub(r"\b\d{3,4}\s*a\.?h\.?\b|\ba\.?h\.?\s*\d{3,4}\b", " ", era_text, flags=re.IGNORECASE)
    if re.search(r"\b(bce|b\.c\.)\b", cleaned.lower()):
        return -100
    years = [int(m) for m in re.findall(r"\b(\d{3,4})\b", cleaned)]
    if years:
        return min(years)
    centuries = [int(m) for m in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)[- ]century\b", cleaned.lower())]
    if centuries:
        return (min(centuries) - 1) * 100
    return None


def resolve_fineweb2_pairs(
    rows: list[dict[str, Any]],
    fw_audited: dict[str, dict[str, Any]],
) -> tuple[list[str], bool, list[str]]:
    """Map manifest (language, script) pairs to FineWeb-2 keys without raising on new pairs."""
    raw_pairs = sorted({(r.get("language") or "", r.get("script") or "") for r in rows})
    fw_keys: list[str] = []
    unmapped: list[str] = []
    has_below_100m = False

    iso_by_pair: dict[tuple[str, str], str] = {}
    for r in rows:
        iso_val = str(r.get("iso_639_3") or "").strip().lower()
        if iso_val:
            iso_by_pair.setdefault((r.get("language") or "", r.get("script") or ""), iso_val)

    for raw_pair in raw_pairs:
        mapped = RAW_LANG_TO_FINEWEB2.get(raw_pair)
        if mapped is None:
            iso_guess = iso_by_pair.get(raw_pair)
            raw_sc = raw_pair[1].split("+")[0].strip() if raw_pair[1] else ""
            sc_norm = SCRIPT_ALIASES.get(raw_sc, raw_sc)
            candidate = f"{iso_guess}_{sc_norm}" if (iso_guess and sc_norm) else ""
            if candidate and candidate in fw_audited:
                mapped = [(iso_guess, sc_norm)]
            else:
                unmapped.append(f"{raw_pair[0]}|{raw_pair[1]}")
                continue
        for iso, sc in mapped:
            key = f"{iso}_{sc}"
            if key not in fw_keys:
                fw_keys.append(key)
            # Per plan §3.1: pairs absent from FineWeb-2 count as below 100M words.
            entry = fw_audited.get(key)
            if entry is None or entry.get("below_100m", True):
                has_below_100m = True

    return fw_keys, has_below_100m, unmapped


def detect_marginalia_and_mixed_traits(
    rows: list[dict[str, Any]],
    conv_flags: dict[str, bool | None] | None = None,
) -> tuple[bool, bool]:
    """Detect separate observable sidecar flags: (has_marginalia, has_mixed_print_hw)."""
    explicit_marg = any(r.get("has_marginalia") is True for r in rows)
    explicit_mixed = any(r.get("has_mixed_print_hw") is True for r in rows)
    flag_marg = bool((conv_flags or {}).get("include_marginalia") is True)
    blob = " ".join(
        f"{r.get('kind') or ''} {r.get('layout') or ''} {r.get('document_type') or ''}"
        for r in rows[:5]
    ).lower()
    has_marginalia = explicit_marg or flag_marg or any(
        w in blob for w in ("marginalia", "scholia", "interlinear", "gloss", "apparatus criticus", "commentary")
    )
    has_mixed_print_hw = explicit_mixed or any(
        w in blob
        for w in (
            "mixed print",
            "mixed typed/printed and handwritten",
            "print+handwriting",
            "print + handwriting",
            "handwritten insertion",
            "handwritten edit",
            "annotated typescript",
            "filled-in form",
            "pre-printed form",
            "questionnaire forms with handwritten",
            "printed book proof with handwritten",
            "handwritten fill-ins",
        )
    )
    return has_marginalia, has_mixed_print_hw


def classify_category_and_eligibility(
    stratum: str,
    gt_tier: str,
    medium: str,
    era_bucket: str,
    rows: list[dict[str, Any]],
    fw_audited: dict[str, dict[str, Any]],
    *,
    cat5_before_cat6: bool = True,
    has_marginalia: bool | None = None,
    has_mixed_print_hw: bool | None = None,
) -> tuple[str, dict[str, str], list[str], bool, list[str]]:
    """Assign category strictly by plan §3.1 deterministic precedence (never raises on new pairs)."""
    raw_pairs = sorted({(r.get("language") or "", r.get("script") or "") for r in rows})
    fw_keys, has_below_100m, unmapped = resolve_fineweb2_pairs(rows, fw_audited)

    if gt_tier != "Tier 1":
        return (
            "excluded_atlas_only",
            {"status": "excluded", "reason": f"Non-Tier-1 ({gt_tier or 'unrated'}); retained in Historian Atlas."},
            fw_keys,
            has_below_100m,
            unmapped,
        )

    kind_blob = " ".join(str(r.get("kind") or "") for r in rows[:3]).lower()
    era_text = str(rows[0].get("era") or "")
    earliest = earliest_year_from_era(era_text)
    is_latin_script = all(sc in ("Latn", "Latin") for _, sc in raw_pairs)

    # 3. Tables & Ledgers (conditional — non-tabular questionnaire forms route to Cat 7, not Cat 3 grid metric)
    is_nontabular_form = "questionnaire form" in kind_blob
    if (not is_nontabular_form) and (medium == "ledger_form" or any(w in kind_blob for w in ("ledger", "census table", "shipping table", "market table"))):
        return (
            "3_tables_ledgers",
            {"status": "pending", "reason": "Tables & Ledgers candidate pending Stage P3 scorer validation."},
            fw_keys,
            has_below_100m,
            unmapped,
        )

    if unmapped and not has_below_100m:
        return (
            "unmapped_pending_audit",
            {"status": "pending", "reason": f"Unmapped (language, script) pair(s) pending FineWeb-2 audit: {', '.join(unmapped)}."},
            fw_keys,
            False,
            unmapped,
        )

    row_modality = str(rows[0].get("modality") or "").strip().lower()
    is_print = (row_modality == "print") or (medium == "print" and row_modality != "handwriting")
    is_premodern_bucket = era_bucket in ("pre0", "0_1000", "1000_1500")
    is_premodern_text = (earliest is not None and earliest < 1500) or any(
        w in kind_blob for w in ("medieval", "papyr", "ostracon", "codex", "charter", "parchment", "14th-century")
    )
    # Per plan §3.1, print incunables (modality="print", e.g. L123) stay in Category 1, not Cat 5 paleography.
    is_premodern = (not is_print) and (is_premodern_bucket or (medium == "handwriting" and is_premodern_text))

    if is_premodern and (cat5_before_cat6 or not has_below_100m):
        return (
            "5_pre_modern_paleography",
            {"status": "eligible", "reason": f"Pre-modern paleography ({era_text or era_bucket})."},
            fw_keys,
            has_below_100m,
            unmapped,
        )
    if has_below_100m:
        below_list = [k for k in fw_keys if fw_audited.get(k, {}).get("below_100m", True)]
        return (
            "6_underrepresented_languages_scripts",
            {"status": "eligible", "reason": f"FineWeb-2 <100M words ({', '.join(below_list)})."},
            fw_keys,
            True,
            unmapped,
        )

    # 2. Degraded & Microfilm Sources (candidates flagged pending two-rater §3.3 audit)
    is_degraded_candidate = any(
        w in kind_blob for w in ("degraded", "microfilm", "carbon", "mimeo", "faded", "bleed-through", "stained")
    )
    if is_degraded_candidate:
        return (
            "2_degraded_microfilm",
            {"status": "pending", "reason": "Degraded/microfilm candidate pending two-rater §3.3 impairment rating."},
            fw_keys,
            False,
            unmapped,
        )

    # 7. Marginalia, Glosses & Mixed Print+Handwriting (conditional)
    det_marg, det_mixed = detect_marginalia_and_mixed_traits(rows)
    eff_marg = det_marg if has_marginalia is None else has_marginalia
    eff_mixed = det_mixed if has_mixed_print_hw is None else has_mixed_print_hw
    if eff_marg or eff_mixed:
        traits = [t for t, ok in (("marginalia/commentary", eff_marg), ("mixed print+handwriting", eff_mixed)) if ok]
        return (
            "7_marginalia_mixed_layout",
            {"status": "eligible", "reason": f"Marginalia/mixed-modality layout ({', '.join(traits)}; {era_text or era_bucket})."},
            fw_keys,
            False,
            unmapped,
        )

    # Clean typescript exclusion (§3.1)
    if medium == "typescript" or "typescript" in kind_blob:
        return (
            "excluded_atlas_only",
            {"status": "excluded", "reason": "Clean typescript excluded from v1.0 index (retained in Historian Atlas)."},
            fw_keys,
            False,
            unmapped,
        )

    # 4. Historical Handwriting & Cursive
    if medium == "handwriting" or any(w in kind_blob for w in ("handwrit", "manuscript", "cursive", "correspondence")):
        return (
            "4_historical_handwriting_cursive",
            {"status": "eligible", "reason": f"Post-1500 historical handwriting/cursive ({era_text or era_bucket})."},
            fw_keys,
            False,
            unmapped,
        )

    # Clean post-1850 single-column mainstream Latin print exclusion (§3.1)
    is_complex_layout = any(
        w in kind_blob
        for w in (
            "newspaper",
            "gazette",
            "periodical",
            "multi-column",
            "marginal",
            "commentary",
            "blackletter",
            "fraktur",
            "long s",
            "long-s",
            "woodblock",
            "vertical",
            "dictionary",
            "grammar",
            "bilingual",
        )
    )
    if is_latin_script and not is_complex_layout and earliest is not None and earliest >= 1850:
        return (
            "excluded_atlas_only",
            {"status": "excluded", "reason": f"Post-1850 mainstream Latin print ({earliest}); retained in Historian Atlas."},
            fw_keys,
            False,
            unmapped,
        )

    # 1. Historical Print & Complex Layout
    return (
        "1_historical_print_complex_layout",
        {"status": "eligible", "reason": f"Historical print or complex layout ({era_text or era_bucket})."},
        fw_keys,
        False,
        unmapped,
    )


def _summarize_category_targets(clusters: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    cat_stats: dict[str, dict[str, Any]] = {}
    for cat, spec in CATEGORY_TARGETS.items():
        cap = spec["script_family_cap"]
        cat_clusters = [c for c in clusters.values() if c["category"] == cat]
        eligible = [c for c in cat_clusters if c["eligibility"]["status"] == "eligible"]
        pending = [c for c in cat_clusters if c["eligibility"]["status"] == "pending"]
        excluded = [c for c in cat_clusters if c["eligibility"]["status"] == "excluded"]
        eligible_10p = [c for c in eligible if c["page_count"] >= spec["pages_per_cluster"]]
        pending_10p = [c for c in pending if c["page_count"] >= spec["pages_per_cluster"]]

        by_script = Counter(c["script_family"] for c in eligible_10p)
        by_lang_script = Counter(c["lang_script_family"] for c in eligible_10p)
        n_raw = len(eligible_10p)
        n_capped_script = sum(min(n, cap) for n in by_script.values())
        n_capped_lang_script = sum(min(n, cap) for n in by_lang_script.values())

        n_accessible = sum(1 for c in eligible_10p if c["difficulty_rating"] == "accessible")
        n_challenging = sum(1 for c in eligible_10p if c["difficulty_rating"] == "challenging")
        n_diff_pending = sum(1 for c in eligible_10p if c["difficulty_rating"] == "pending")
        meets_diff_floors = (
            n_accessible >= DIFFICULTY_ACCESSIBLE_FLOOR and n_challenging >= DIFFICULTY_CHALLENGING_FLOOR
        )

        # Enforce <=2-per-script-family cap for readiness & shortfalls.
        n_ready = n_capped_script
        target = spec["target_clusters"]
        norm_min = spec["normal_minimum"]
        hard_floor = spec["hard_floor"]

        if spec["conditional"] and n_ready < hard_floor:
            status = "pilot_pending"
        elif n_ready >= target:
            status = "ready"
        elif n_ready >= norm_min:
            status = "meets_normal_min"
        elif n_ready >= hard_floor:
            status = "meets_hard_floor"
        else:
            status = "below_floor"

        cat_stats[cat] = {
            "label": spec["label"],
            "conditional": spec["conditional"],
            "target_clusters": target,
            "normal_minimum": norm_min,
            "hard_floor": hard_floor,
            "pages_per_cluster": spec["pages_per_cluster"],
            "target_pages": target * spec["pages_per_cluster"],
            "script_family_cap": cap,
            "eligible_clusters_total": len(eligible),
            "eligible_clusters_10plus_pages": n_raw,
            "eligible_clusters_10plus_pages_capped_by_script": n_capped_script,
            "eligible_clusters_10plus_pages_capped_by_lang_script": n_capped_lang_script,
            "eligible_10p_script_family_counts": dict(sorted(by_script.items())),
            "difficulty_accessible_floor": DIFFICULTY_ACCESSIBLE_FLOOR,
            "difficulty_challenging_floor": DIFFICULTY_CHALLENGING_FLOOR,
            "accessible_clusters_10plus_pages": n_accessible,
            "challenging_clusters_10plus_pages": n_challenging,
            "difficulty_pending_clusters_10plus_pages": n_diff_pending,
            "meets_difficulty_floors": meets_diff_floors,
            "pending_clusters_total": len(pending),
            "pending_clusters_10plus_pages": len(pending_10p),
            "excluded_clusters_total": len(excluded),
            "shortfall_to_target": max(0, target - n_ready),
            "shortfall_to_normal_min": max(0, norm_min - n_ready),
            "shortfall_to_hard_floor": max(0, hard_floor - n_ready),
            "category_status": status,
        }
        if cat == "7_marginalia_mixed_layout":
            cat_stats[cat]["has_marginalia_clusters_10p"] = sum(
                1 for c in eligible_10p if c.get("has_marginalia")
            )
            cat_stats[cat]["has_mixed_print_hw_clusters_10p"] = sum(
                1 for c in eligible_10p if c.get("has_mixed_print_hw")
            )
    return cat_stats


def build_all() -> tuple[dict[str, Any], dict[str, Any]]:
    panel_data = json.loads(PANEL_DATA_PATH.read_text(encoding="utf-8"))
    gt_strata = json.loads(GT_REVIEW_PATH.read_text(encoding="utf-8")).get("strata", {})
    fw_pin = json.loads(FINEWEB2_PIN_PATH.read_text(encoding="utf-8"))
    # A pair can have a pinned high-resource count before it has a detailed audit row.
    fw_audited = fw_pin["audited_pairs"] | {
        pair: {"below_100m": False}
        for pair in fw_pin["pairs_at_or_above_100m"]
        if pair not in fw_pin["audited_pairs"]
    }

    we_items = {item["id"]: item for item in panel_data["public"]["world_era"]["items"]}
    churro_by_stratum = dict(panel_data["public"].get("churro_overlap", {}).get("by_stratum", {}) or {})
    for sid, rec in load_churro_audit_receipts().items():
        if sid not in churro_by_stratum:
            churro_by_stratum[sid] = rec
        elif isinstance(churro_by_stratum[sid], int):
            if rec["overlap"] > churro_by_stratum[sid]:
                churro_by_stratum[sid] = rec
        elif isinstance(churro_by_stratum[sid], dict):
            merged = dict(churro_by_stratum[sid])
            for k, v in rec.items():
                merged[k] = max(_count_field(merged.get(k)), v)
            churro_by_stratum[sid] = merged

    by_stratum: dict[str, list[dict[str, Any]]] = defaultdict(list)
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            by_stratum[row["stratum"]].append(row)

    clusters: dict[str, dict[str, Any]] = {}
    alt_clusters_cat6_first: dict[str, dict[str, Any]] = {}
    strata_index: dict[str, dict[str, Any]] = {}
    all_unmapped: set[str] = set()

    for stratum in sorted(by_stratum):
        rows = by_stratum[stratum]
        gt_origin = gt_strata.get(stratum, {}).get("gt_origin")
        gt_tier = gt_tier_from_origin(gt_origin)

        if stratum in we_items:
            info = we_items[stratum]
            medium = info.get("medium") or derive_medium_and_era_from_manifest(rows)[0]
            era_bucket = info.get("era") or derive_medium_and_era_from_manifest(rows)[1]
        else:
            medium, era_bucket = derive_medium_and_era_from_manifest(rows)

        page_to_cluster = assign_page_cluster_ids(stratum, rows)
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in rows:
            grouped[page_to_cluster[r["page_id"]]].append(r)

        cluster_ids = sorted(grouped)
        strata_index[stratum] = {
            "gt_tier": gt_tier,
            "gt_origin": gt_origin or "missing",
            "pages": len(rows),
            "cluster_count": len(cluster_ids),
            "source_cluster_ids": cluster_ids,
        }

        for cid in cluster_ids:
            c_rows = grouped[cid]
            acq = resolve_acquisition_medium(cid, stratum, c_rows)
            conv_flags, conv_status = resolve_convention_flags(cid, stratum)
            has_marg, has_mixed = detect_marginalia_and_mixed_traits(c_rows, conv_flags)
            category, eligibility, fw_keys, below_100m, unmapped = classify_category_and_eligibility(
                stratum,
                gt_tier,
                medium,
                era_bucket,
                c_rows,
                fw_audited,
                has_marginalia=has_marg,
                has_mixed_print_hw=has_mixed,
            )
            alt_cat, alt_elig, _, _, _ = classify_category_and_eligibility(
                stratum,
                gt_tier,
                medium,
                era_bucket,
                c_rows,
                fw_audited,
                cat5_before_cat6=False,
                has_marginalia=has_marg,
                has_mixed_print_hw=has_mixed,
            )
            all_unmapped.update(unmapped)

            diff_rating = resolve_difficulty_rating(cid, stratum)
            exposure = infer_exposure_status(stratum, c_rows, churro_by_stratum)
            script_fam = primary_script_family(fw_keys, c_rows)
            lang_script_fam = primary_lang_script_family(fw_keys, c_rows)

            rec = {
                "source_cluster_id": cid,
                "category": category,
                "acquisition_medium": acq,
                "degradation_rating": "pending",
                "difficulty_rating": diff_rating,
                "convention_flags": conv_flags,
                "convention_flags_status": conv_status,
                "has_marginalia": has_marg,
                "has_mixed_print_hw": has_mixed,
                "exposure_status": exposure,
                "eligibility": eligibility,
                "stratum": stratum,
                "gt_tier": gt_tier,
                "page_count": len(c_rows),
                "script_family": script_fam,
                "lang_script_family": lang_script_fam,
                "fineweb2_pairs": fw_keys,
                "fineweb2_below_100m": below_100m,
            }
            if unmapped:
                rec["unmapped_language_scripts"] = unmapped
            clusters[cid] = rec
            alt_clusters_cat6_first[cid] = {
                **rec,
                "category": alt_cat,
                "eligibility": alt_elig,
            }

    meta_doc = {
        "schema_version": 2,
        "plan_authority": "execution-plans/archiveocr-index-v1-plan.md",
        "gt_tier_source": "ArchiveProcessor/scripts/segbench/corpus/gt_review.json",
        "fineweb2_pin": {
            "dataset": fw_pin["dataset"],
            "hf_revision": fw_pin["hf_revision"],
            "source_csv_sha256": fw_pin["source_csv_sha256"],
            "threshold_words": fw_pin["threshold_words"],
            "english_override": fw_pin["english_override"],
        },
        "category_precedence": CATEGORY_PRECEDENCE,
        "summary": {
            "strata_total": len(strata_index),
            "tier1_strata": sum(1 for v in strata_index.values() if v["gt_tier"] == "Tier 1"),
            "clusters_total": len(clusters),
            "pages_total": sum(v["pages"] for v in strata_index.values()),
            "unmapped_language_script_pairs": sorted(all_unmapped),
            "by_category_clusters": dict(sorted(Counter(c["category"] for c in clusters.values()).items())),
            "by_eligibility_clusters": dict(sorted(Counter(c["eligibility"]["status"] for c in clusters.values()).items())),
            "by_convention_flags_status": dict(sorted(Counter(c["convention_flags_status"] for c in clusters.values()).items())),
            "by_difficulty_rating": dict(sorted(Counter(c["difficulty_rating"] for c in clusters.values()).items())),
        },
        "strata": strata_index,
        "clusters": clusters,
    }

    # Additive shortfall view beside bench_coverage_plan.json (never mutates historian goals)
    cat_stats = _summarize_category_targets(clusters)
    alt_stats = _summarize_category_targets(alt_clusters_cat6_first)

    targets_doc = {
        "schema_version": 2,
        "plan_authority": "execution-plans/archiveocr-index-v1-plan.md",
        "companion_to": "ArchiveOCRBench/data/bench_coverage_plan.json",
        "historian_plan_modified": False,
        "tie_breaker_only": True,
        "fineweb2_pin": meta_doc["fineweb2_pin"],
        "sampling_rule": "15 independent page-level source clusters x 10 pages per cluster (fixed seed); script family cap <=2 clusters; >=2 accessible and >=3 challenging clusters per category.",
        "categories": cat_stats,
        "precedence_sensitivity": {
            "note": "Plan §3.1 assigns Category 5 before Category 6. The counterfactual reports counts under the former Category 6-first order.",
            "active_order": "cat5_before_cat6",
            "cat6_before_cat5": {
                cat: {
                    "eligible_clusters_10plus_pages": alt_stats[cat]["eligible_clusters_10plus_pages"],
                    "eligible_clusters_10plus_pages_capped_by_script": alt_stats[cat]["eligible_clusters_10plus_pages_capped_by_script"],
                    "eligible_clusters_10plus_pages_capped_by_lang_script": alt_stats[cat]["eligible_clusters_10plus_pages_capped_by_lang_script"],
                    "eligible_10p_script_family_counts": alt_stats[cat]["eligible_10p_script_family_counts"],
                    "category_status": alt_stats[cat]["category_status"],
                }
                for cat in ("5_pre_modern_paleography", "6_underrepresented_languages_scripts")
            },
        },
    }
    return meta_doc, targets_doc


def main() -> int:
    parser = argparse.ArgumentParser(description="Build strata_index_meta.json and ai_index_targets.json")
    parser.add_argument("--meta-out", type=Path, default=DEFAULT_META_OUT)
    parser.add_argument("--targets-out", type=Path, default=DEFAULT_TARGETS_OUT)
    parser.add_argument("--check", action="store_true", help="Exit non-zero if generated files differ on disk")
    args = parser.parse_args()

    meta_doc, targets_doc = build_all()
    meta_text = json.dumps(meta_doc, indent=2, ensure_ascii=False) + "\n"
    targets_text = json.dumps(targets_doc, indent=2, ensure_ascii=False) + "\n"

    if args.check:
        ok = True
        if not args.meta_out.exists() or args.meta_out.read_text(encoding="utf-8") != meta_text:
            print(f"DRIFT: {args.meta_out}")
            ok = False
        if not args.targets_out.exists() or args.targets_out.read_text(encoding="utf-8") != targets_text:
            print(f"DRIFT: {args.targets_out}")
            ok = False
        return 0 if ok else 1

    args.meta_out.write_text(meta_text, encoding="utf-8")
    args.targets_out.write_text(targets_text, encoding="utf-8")
    print(f"Wrote {args.meta_out} ({args.meta_out.stat().st_size} bytes)")
    print(f"Wrote {args.targets_out} ({args.targets_out.stat().st_size} bytes)")
    print("Summary:", json.dumps(meta_doc["summary"], indent=2))
    print("\nAI Index Targets Shortfall View (capped by <=2 per script family):")
    for cat, st in targets_doc["categories"].items():
        print(
            f"  {cat:38s}: raw10p={st['eligible_clusters_10plus_pages']:2d} "
            f"cap_sc={st['eligible_clusters_10plus_pages_capped_by_script']:2d} "
            f"pend10p={st['pending_clusters_10plus_pages']:2d} "
            f"shortfall_target={st['shortfall_to_target']:2d} "
            f"diff_ok={st['meets_difficulty_floors']} "
            f"status={st['category_status']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
