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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = REPO_ROOT / "ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl"
PANEL_DATA_PATH = REPO_ROOT / "ArchiveOCRBench/data/panel-data.json"
COVERAGE_PLAN_PATH = REPO_ROOT / "ArchiveOCRBench/data/bench_coverage_plan.json"
FINEWEB2_PIN_PATH = REPO_ROOT / "ArchiveOCRBench/data/fineweb2_counts_pinned.json"
DEFAULT_META_OUT = REPO_ROOT / "ArchiveOCRBench/data/strata_index_meta.json"
DEFAULT_TARGETS_OUT = REPO_ROOT / "ArchiveOCRBench/data/ai_index_targets.json"

CATEGORY_PRECEDENCE = [
    "3_tables_ledgers",
    "6_underrepresented_languages_scripts",
    "5_pre_modern_paleography",
    "2_degraded_microfilm",
    "4_historical_handwriting_cursive",
    "1_historical_print_complex_layout",
]

VALID_CATEGORIES = set(CATEGORY_PRECEDENCE) | {"excluded_atlas_only"}
VALID_ACQUISITION_MEDIA = {"microfilm", "direct_scan", "photocopy", "carbon", "stencil_mimeo", "unknown"}
VALID_DEGRADATION_RATINGS = {"<5%", "5-25%", ">25%", "pending"}
VALID_EXPOSURE_STATUSES = {"none_known", "related_edition", "suspected", "known_overlap"}
VALID_ELIGIBILITY_STATUSES = {"pending", "eligible", "excluded"}
CONVENTION_FLAG_KEYS = (
    "include_running_heads",
    "include_folios",
    "include_marginalia",
    "include_footnotes",
    "join_line_wrap_hyphens",
    "expand_abbreviations",
    "include_deletions",
)

# Newly frozen strata present in manifest-ext-v1.jsonl before the next panel-data.json rebuild.
# All 7 are Tier 1 (external-human-verified) with verified diplomatic/human transcriptions.
NEWLY_FROZEN_TIER1_FALLBACK: dict[str, dict[str, Any]] = {
    "L83": {"gt_tier": "Tier 1", "medium": "print", "era": "1500_1750"},
    "L84": {"gt_tier": "Tier 1", "medium": "handwriting", "era": "1000_1500"},
    "N115": {"gt_tier": "Tier 1", "medium": "handwriting", "era": "0_1000"},
    "N116": {"gt_tier": "Tier 1", "medium": "handwriting", "era": "0_1000"},
    "N117": {"gt_tier": "Tier 1", "medium": "handwriting", "era": "1000_1500"},
    "N118": {"gt_tier": "Tier 1", "medium": "handwriting", "era": "1900_present"},
    "N119": {"gt_tier": "Tier 1", "medium": "print", "era": "1900_present"},
}

RAW_LANG_TO_FINEWEB2: dict[tuple[str, str], list[tuple[str, str]]] = {
    ("Amharic", "Ethi"): [("amh", "Ethi")],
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
    ("Judaeo-Arabic", "Hebr"): [("jrb", "Hebr")],
    ("Kanak languages (New Caledonia) / French", "Latn"): [("fra", "Latn"), ("kdk", "Latn")],
    ("Kannada", "Knda"): [("kan", "Knda")],
    ("Kariri (Kipeá / Quiriri) / Portuguese", "Latn"): [("kzw", "Latn"), ("por", "Latn")],
    ("Khmer", "Khmr"): [("khm", "Khmr")],
    ("Korean", "Hang"): [("kor", "Hang")],
    ("Korean", "Kore"): [("kor", "Hang")],
    ("Latin", "Latn"): [("lat", "Latn")],
    ("Latvian", "Latn"): [("lvs", "Latn")],
    ("Lenni Lenape (Delaware) / English", "Latn"): [("unm", "Latn"), ("eng", "Latn")],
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
    ("Spanish", "Latn"): [("spa", "Latn")],
    ("Spanish (19th-century Colombian)", "Latn"): [("spa", "Latn")],
    ("St. Lawrence Island Yupik", "Latn"): [("ess", "Latn")],
    ("Swahili", "Arab"): [("swh", "Arab")],
    ("Swahili", "Latn"): [("swh", "Latn")],
    ("Swedish", "Latn"): [("swe", "Latn")],
    ("Tagalog", "Latn"): [("fil", "Latn")],
    ("Tamil and English", "Taml+Latn"): [("tam", "Taml"), ("eng", "Latn")],
    ("Telugu", "Telu"): [("tel", "Telu")],
    ("Thai", "Thai"): [("tha", "Thai")],
    ("Tibetan", "Tibt"): [("bod", "Tibt")],
    ("Turkish", "Latn"): [("tur", "Latn")],
    ("Ukrainian", "Cyrl"): [("ukr", "Cyrl")],
    ("Urdu", "Aran"): [("urd", "Arab")],
    ("Victorian Aboriginal languages / English", "Latn"): [("gdh", "Latn"), ("eng", "Latn")],
    ("Vietnamese", "Latn"): [("vie", "Latn")],
    ("Vietnamese (Chữ Nôm) / Literary Chinese", "Hani"): [("vie", "Hani"), ("cmn", "Hani")],
    ("Welsh", "Latn"): [("cym", "Latn")],
    ("Wendat (Huron) and French", "Latn"): [("wdt", "Latn"), ("fra", "Latn")],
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
}


def slugify(text: str, max_len: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if not s:
        s = "cluster"
    if len(s) > max_len:
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:6]
        s = f"{s[: max_len - 7].rstrip('-')}-{digest}"
    return s


def url_cluster_key(url: str) -> str:
    parsed = urlparse(url)
    tail = (parsed.path or "").strip("/").split("/")[-1]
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


def infer_acquisition_medium(rows: list[dict[str, Any]]) -> str:
    blob = " ".join(
        str(r.get(k) or "") for r in rows[:3] for k in ("kind", "collection", "source", "convention")
    ).lower()
    if "microfilm" in blob:
        return "microfilm"
    if "mimeo" in blob or "stencil" in blob:
        return "stencil_mimeo"
    if "carbon" in blob:
        return "carbon"
    if "photocopy" in blob:
        return "photocopy"
    if any(tok in blob for tok in ("scan", "photograph", "facsimile", "folio", "pdf", "iiif", "ostracon", "papyrus")):
        return "direct_scan"
    return "unknown"


def parse_convention_flags(convention: str) -> dict[str, bool]:
    low = (convention or "").lower()

    def _flag(patterns: tuple[str, ...], omit_patterns: tuple[str, ...], default: bool) -> bool:
        if any(p in low for p in omit_patterns):
            return False
        if any(p in low for p in patterns):
            return True
        return default

    include_running_heads = _flag(
        ("include running head", "read published running head", "keep running head", "running heads in page order"),
        ("omit running head", "exclude running head", "drop running head", "no running head", "without running head"),
        default=False,
    )
    include_folios = _flag(
        ("include folio", "include page number", "read published running heads and folios", "keep page number"),
        ("omit running heads, folios", "omit folios", "omit page number", "exclude folios", "exclude page number"),
        default=False,
    )
    include_marginalia = _flag(
        ("include marginal", "keep marginal", "transcribe marginal"),
        ("omit marginal", "exclude marginal", "drop marginal"),
        default=False,
    )
    include_footnotes = _flag(
        ("include footnote", "keep footnote", "transcribe footnote", "editorial footnotes"),
        ("omit footnote", "exclude footnote", "drop footnote"),
        default=False,
    )
    join_line_wrap_hyphens = _flag(
        ("join line-wrap hyphen", "join hyphenated", "rejoin hyphen", "join end-of-line hyphen"),
        ("preserve line-wrap hyphen", "keep hyphenation", "keep line-break hyphen", "do not join hyphen"),
        default=True,
    )
    expand_abbreviations = _flag(
        ("expand abbreviation", "abbreviations expanded"),
        ("keep abbreviation", "preserve abbreviation", "do not expand"),
        default=False,
    )
    include_deletions = _flag(
        ("include deletion", "keep deletion", "crossed-out", "strikethrough"),
        ("omit deletion", "exclude deletion", "drop deletion"),
        default=False,
    )
    return {
        "include_running_heads": include_running_heads,
        "include_folios": include_folios,
        "include_marginalia": include_marginalia,
        "include_footnotes": include_footnotes,
        "join_line_wrap_hyphens": join_line_wrap_hyphens,
        "expand_abbreviations": expand_abbreviations,
        "include_deletions": include_deletions,
    }


def infer_exposure_status(
    stratum: str,
    rows: list[dict[str, Any]],
    churro_by_stratum: dict[str, Any],
) -> str:
    ch = churro_by_stratum.get(stratum)
    if isinstance(ch, int) and ch > 0:
        return "known_overlap"
    if isinstance(ch, dict):
        overlap_n = int(ch.get("overlap") or ch.get("overlap_pages") or ch.get("matched_pages") or 0)
        if overlap_n > 0:
            return "known_overlap"
    blob = " ".join(str(r.get("contamination") or "") for r in rows[:3]).lower()
    if any(k in blob for k in ("known overlap", "exact image match", "held-out overlap", "direct overlap", "training split")):
        return "known_overlap"
    if any(k in blob for k in ("suspected overlap", "possible overlap", "near-duplicate", "perceptual match")):
        return "suspected"
    if any(k in blob for k in ("related edition", "same archive", "other volumes", "sibling volume", "companion volume")):
        return "related_edition"
    return "none_known"


def earliest_year_from_era(era_text: str) -> int | None:
    if not era_text:
        return None
    if re.search(r"\b(bce|b\.c\.)\b", era_text.lower()):
        return -100
    years = [int(m) for m in re.findall(r"\b(\d{3,4})\b", era_text)]
    if years:
        return min(years)
    centuries = [int(m) for m in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)[- ]century\b", era_text.lower())]
    if centuries:
        return (min(centuries) - 1) * 100
    return None


def classify_category_and_eligibility(
    stratum: str,
    gt_tier: str,
    medium: str,
    era_bucket: str,
    rows: list[dict[str, Any]],
    fw_audited: dict[str, dict[str, Any]],
) -> tuple[str, dict[str, str], list[str], bool]:
    """Assign category strictly by plan §3.1 deterministic precedence."""
    raw_pairs = sorted({(r.get("language") or "", r.get("script") or "") for r in rows})
    fw_keys: list[str] = []
    has_below_100m = False
    for raw_pair in raw_pairs:
        if raw_pair not in RAW_LANG_TO_FINEWEB2:
            raise ValueError(f"Unmapped (language, script) pair in {stratum}: {raw_pair!r}")
        for iso, sc in RAW_LANG_TO_FINEWEB2[raw_pair]:
            key = f"{iso}_{sc}"
            if key not in fw_keys:
                fw_keys.append(key)
            if fw_audited[key]["below_100m"]:
                has_below_100m = True

    if gt_tier != "Tier 1":
        return (
            "excluded_atlas_only",
            {"status": "excluded", "reason": f"Non-Tier-1 ({gt_tier or 'unrated'}); retained in Historian Atlas."},
            fw_keys,
            has_below_100m,
        )

    kind_blob = " ".join(str(r.get("kind") or "") for r in rows[:3]).lower()
    era_text = str(rows[0].get("era") or "")
    earliest = earliest_year_from_era(era_text)
    is_latin_script = all(sc in ("Latn", "Latin") for _, sc in raw_pairs)

    # 3. Tables & Ledgers (conditional — non-tabular forms deferred out of v1.0)
    if medium == "ledger_form" or any(w in kind_blob for w in ("ledger", "census table", "shipping table", "market table")):
        return (
            "3_tables_ledgers",
            {"status": "pending", "reason": "Tables & Ledgers candidate pending Stage P3 scorer validation."},
            fw_keys,
            has_below_100m,
        )

    # 6. Underrepresented Languages & Scripts (pinned FineWeb-2 <100M words)
    if has_below_100m:
        below_list = [k for k in fw_keys if fw_audited[k]["below_100m"]]
        return (
            "6_underrepresented_languages_scripts",
            {"status": "eligible", "reason": f"FineWeb-2 <100M words ({', '.join(below_list)})."},
            fw_keys,
            True,
        )

    # 5. Pre-Modern Paleography (pre-1500/1600 charters, medieval bookhands, codices, clean papyri)
    is_premodern_bucket = era_bucket in ("pre0", "0_1000", "1000_1500")
    is_premodern_text = (earliest is not None and earliest < 1500) or any(
        w in kind_blob for w in ("medieval", "papyr", "ostracon", "codex", "charter", "parchment", "14th-century")
    )
    if is_premodern_bucket or (medium == "handwriting" and is_premodern_text):
        return (
            "5_pre_modern_paleography",
            {"status": "eligible", "reason": f"Pre-modern paleography ({era_text or era_bucket})."},
            fw_keys,
            False,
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
        )

    # Clean typescript exclusion (§3.1)
    if medium == "typescript" or "typescript" in kind_blob:
        return (
            "excluded_atlas_only",
            {"status": "excluded", "reason": "Clean typescript excluded from v1.0 index (retained in Historian Atlas)."},
            fw_keys,
            False,
        )

    # 4. Historical Handwriting & Cursive
    if medium == "handwriting" or any(w in kind_blob for w in ("handwrit", "manuscript", "cursive", "correspondence")):
        return (
            "4_historical_handwriting_cursive",
            {"status": "eligible", "reason": f"Post-1500 historical handwriting/cursive ({era_text or era_bucket})."},
            fw_keys,
            False,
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
        )

    # 1. Historical Print & Complex Layout
    return (
        "1_historical_print_complex_layout",
        {"status": "eligible", "reason": f"Historical print or complex layout ({era_text or era_bucket})."},
        fw_keys,
        False,
    )


def build_all() -> tuple[dict[str, Any], dict[str, Any]]:
    panel_data = json.loads(PANEL_DATA_PATH.read_text(encoding="utf-8"))
    fw_pin = json.loads(FINEWEB2_PIN_PATH.read_text(encoding="utf-8"))
    fw_audited = fw_pin["audited_pairs"]

    we_items = {item["id"]: item for item in panel_data["public"]["world_era"]["items"]}
    churro_by_stratum = panel_data["public"].get("churro_overlap", {}).get("by_stratum", {}) or {}

    by_stratum: dict[str, list[dict[str, Any]]] = defaultdict(list)
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            by_stratum[row["stratum"]].append(row)

    clusters: dict[str, dict[str, Any]] = {}
    strata_index: dict[str, dict[str, Any]] = {}

    for stratum in sorted(by_stratum):
        rows = by_stratum[stratum]
        if stratum == "E4":
            # E4 is split into E4a/E4b in world_era.items; both are Tier 1 print.
            gt_tier = "Tier 1"
            medium = "print"
            era_bucket = "1900_present"
        elif stratum in we_items:
            info = we_items[stratum]
            gt_tier = info.get("gt_tier") or "Tier 2"
            medium = info.get("medium") or "print"
            era_bucket = info.get("era") or ""
        elif stratum in NEWLY_FROZEN_TIER1_FALLBACK:
            fb = NEWLY_FROZEN_TIER1_FALLBACK[stratum]
            gt_tier = fb["gt_tier"]
            medium = fb["medium"]
            era_bucket = fb["era"]
        else:
            gt_tier = "Tier 2"
            medium = "print"
            era_bucket = ""

        page_to_cluster = assign_page_cluster_ids(stratum, rows)
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in rows:
            grouped[page_to_cluster[r["page_id"]]].append(r)

        cluster_ids = sorted(grouped)
        strata_index[stratum] = {
            "gt_tier": gt_tier,
            "pages": len(rows),
            "cluster_count": len(cluster_ids),
            "source_cluster_ids": cluster_ids,
        }

        for cid in cluster_ids:
            c_rows = grouped[cid]
            category, eligibility, fw_keys, below_100m = classify_category_and_eligibility(
                stratum, gt_tier, medium, era_bucket, c_rows, fw_audited
            )
            acq = infer_acquisition_medium(c_rows)
            conv_flags = parse_convention_flags(c_rows[0].get("convention") or "")
            exposure = infer_exposure_status(stratum, c_rows, churro_by_stratum)
            clusters[cid] = {
                "source_cluster_id": cid,
                "category": category,
                "acquisition_medium": acq,
                "degradation_rating": "pending",
                "convention_flags": conv_flags,
                "exposure_status": exposure,
                "eligibility": eligibility,
                "stratum": stratum,
                "gt_tier": gt_tier,
                "page_count": len(c_rows),
                "fineweb2_pairs": fw_keys,
                "fineweb2_below_100m": below_100m,
            }

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    meta_doc = {
        "schema_version": 1,
        "generated_date": now_iso,
        "plan_authority": "execution-plans/archiveocr-index-v1-plan.md",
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
            "by_category_clusters": dict(sorted(Counter(c["category"] for c in clusters.values()).items())),
            "by_eligibility_clusters": dict(sorted(Counter(c["eligibility"]["status"] for c in clusters.values()).items())),
        },
        "strata": strata_index,
        "clusters": clusters,
    }

    # Additive shortfall view beside bench_coverage_plan.json (never mutates historian goals)
    cat_stats: dict[str, dict[str, Any]] = {}
    for cat, spec in CATEGORY_TARGETS.items():
        cat_clusters = [c for c in clusters.values() if c["category"] == cat]
        eligible = [c for c in cat_clusters if c["eligibility"]["status"] == "eligible"]
        pending = [c for c in cat_clusters if c["eligibility"]["status"] == "pending"]
        excluded = [c for c in cat_clusters if c["eligibility"]["status"] == "excluded"]
        eligible_10p = [c for c in eligible if c["page_count"] >= spec["pages_per_cluster"]]
        pending_10p = [c for c in pending if c["page_count"] >= spec["pages_per_cluster"]]
        n_ready = len(eligible_10p)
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
            "script_family_cap": spec["script_family_cap"],
            "eligible_clusters_total": len(eligible),
            "eligible_clusters_10plus_pages": n_ready,
            "pending_clusters_total": len(pending),
            "pending_clusters_10plus_pages": len(pending_10p),
            "excluded_clusters_total": len(excluded),
            "shortfall_to_target": max(0, target - n_ready),
            "shortfall_to_normal_min": max(0, norm_min - n_ready),
            "shortfall_to_hard_floor": max(0, hard_floor - n_ready),
            "category_status": status,
        }

    targets_doc = {
        "schema_version": 1,
        "generated_date": now_iso,
        "plan_authority": "execution-plans/archiveocr-index-v1-plan.md",
        "companion_to": "ArchiveOCRBench/data/bench_coverage_plan.json",
        "historian_plan_modified": False,
        "tie_breaker_only": True,
        "fineweb2_pin": meta_doc["fineweb2_pin"],
        "sampling_rule": "15 independent page-level source clusters x 10 pages per cluster (fixed seed); script/hand family cap <=2 clusters.",
        "categories": cat_stats,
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
    print("\nAI Index Targets Shortfall View:")
    for cat, st in targets_doc["categories"].items():
        print(
            f"  {cat:38s}: elig10p={st['eligible_clusters_10plus_pages']:3d} "
            f"pend10p={st['pending_clusters_10plus_pages']:2d} "
            f"shortfall_target={st['shortfall_to_target']:2d} "
            f"status={st['category_status']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
