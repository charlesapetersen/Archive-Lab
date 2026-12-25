"""Project the engineering benchmark into a public, aggregate-only dataset."""

import base64
import json
import re
import shutil
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import in_domain


ABLATION_PREFIXES = ("enh-", "dewarp-", "regions-", "layout-photo-", "colour-", "gw-regions-")
CHART_KEYS = {"overall", "typewritten", "printed", "handwritten"}
TAG_KEYS = {"clippings", "tables", "table_form"}
ESTIMATED_GPU_USD_PER_HOUR = 1.20
GPU_ESTIMATE_BASIS = f"Est. Colab / rented GPU (${ESTIMATED_GPU_USD_PER_HOUR:.2f}/GPU-hr)"
WAVE_TAG = re.compile(r"\bW\d+\.[A-Za-z0-9._-]+\b", re.IGNORECASE)
PRIVATE_TEXT = re.compile(
    r"stanford|farmshare|sherlock|stanton|rg ?165|sc0122|sasha|illustrated review|shils|"
    r"deaver|herrnstein|spcex6zg|b78dwr9g|ubsmgh6j|the owner|p081|segbench-results|"
    r"claude:viewport-fit-sides|chatgpt subscription|charlesapetersen/archive-suite/blob|data:image/|\bthis mac\b",
    re.IGNORECASE,
)
STRATA = {
    "L1": "19th-Century English Letters & Diaries",
    "L2": "English Manuscripts, 1700–1850",
    "L3": "Typescripts & Telegrams",
    "L4": "Ledgers & Forms",
    "L5": "Dutch & Romance-Language Handwriting",
    "L6": "German Kurrent",
    "L7": "Charters Written Before 1600",
    "L8": "Early Printed Books, Including Fraktur",
    "L9": "Historical Broadsheets",
    "N1": "Arabic Manuscripts",
    "N2": "Cyrillic Documents",
    "N3": "Greek Minuscule Manuscripts",
    "N4": "Hebrew Manuscript Book Hands",
    "N5": "Chinese Print",
    "N6": "Devanagari Print",
}
SCRIPTS = {
    "Latn": "Latin", "Arab": "Arabic", "Cyrl": "Cyrillic", "Grek": "Greek",
    "Hebr": "Hebrew", "Hans": "Chinese", "Hant": "Traditional Chinese", "Deva": "Devanagari",
    "Jpan": "Japanese", "Hang": "Hangul", "Kore": "Hangul–Hanja", "Hani": "Han characters",
    "Syrj": "Syriac (Serto)", "Aran": "Arabic (Nastaliq)", "Taml+Latn": "Tamil and Latin",
    "Tibt": "Tibetan",
}


def _strip_sealed_parens(value: str, keep_year_ranges: bool = False) -> str:
    """Strip parenthetical metadata from sealed extension fields.

    When keep_year_ranges is True, keep only pure numeric year/range tags such as
    '(1651–1698)' or '(1915 CE)' so titles, authors, archives, datasets, and
    shelfmarks can never leak through public HTML.
    """
    year_only = re.compile(r"^\s*\d{3,4}(?:\s*[–—-]\s*\d{3,4})?(?:\s*(?:CE|BCE))?\s*$")
    kept: list[str] = []

    def _replace(match: re.Match) -> str:
        inner = match.group(1)
        if keep_year_ranges and year_only.match(inner):
            token = f"\x00YR{len(kept)}\x00"
            kept.append(f" ({inner.strip()})")
            return token
        return ""

    prev = None
    while prev != value:
        prev = value
        value = re.sub(r"\(([^()]*)\)", _replace if keep_year_ranges else "", value)
    for idx, tag in enumerate(kept):
        value = value.replace(f"\x00YR{idx}\x00", tag)
    value = re.sub(r"\s+([,;:.])", r"\1", value)
    value = re.sub(r"\s{2,}", " ", value)
    return value.strip(" ,;–—-")


def seal_extension_place(place: str) -> str:
    place = sanitize_text(place)
    exact = {
        "St. Catherine's Monastery, Mount Sinai, Egypt": "Mount Sinai, Egypt",
    }
    if place in exact:
        return exact[place]
    place = re.sub(r"^The Pentagon,\s*", "", place, flags=re.I)
    place = re.sub(r"^St\.\s*Catherine['’]s Monastery,\s*", "", place, flags=re.I)
    place = _strip_sealed_parens(place, keep_year_ranges=False)
    return place


def seal_extension_kind(kind: str) -> str:
    kind = sanitize_text(kind)
    exact = {
        "The Acts of Lālibalā (handwritten)": "Handwritten manuscript",
        "Printed poetry (The Bells of Dawn)": "Printed poetry",
        "The History of the Land of Gondar (handwritten)": "Handwritten chronicle",
    }
    if kind in exact:
        return exact[kind]
    kind = _strip_sealed_parens(kind, keep_year_ranges=False)
    return kind


def seal_extension_era(era: str) -> str:
    era = sanitize_text(era)
    era = _strip_sealed_parens(era, keep_year_ranges=True)
    return era


def seal_extension_period_detail(detail: str) -> str:
    detail = sanitize_text(detail)
    detail = _strip_sealed_parens(detail, keep_year_ranges=False)
    return detail


def sanitize_text(value: str) -> str:
    """Rewrite known private labels in display text. Exported fields are selected separately."""
    replacements = (
        (r"\s*\((?:(?:subscription|low effort route|signed-in subscription route|low|high)[^)]*|[^)]*Antigravity subscription)[^)]*\)", ""),
        (r"\s*(?:signed-in subscription route|via Antigravity CLI|via Google subscription|at \$0 in API charges)", ""),
        (r"\s*\(app OCR request[^)]*\)", ""),
        (r"\bCompact Colab L4 Batch\b", "Cloud GPU batch"),
        (r"\b(?:Wave|wave)\s*[123](?:\s*[A-Za-z0-9._-]+)?\b", ""),
        (r"\b(?:Codex|ChatGPT|Gemini|Claude) subscription(?: route)?\b", ""),
        (r"\(Stanford gateway, price estimated\)", "(hosted API, est. price)"),
        (r"\b(?:Stanford )?gateway\b", "hosted API"),
        (r"\((?:FarmShare|Sherlock)\)", "(open GPU)"),
        (r"\b(?:Stanford )?(?:FarmShare|Sherlock)\b", "University GPU cluster"),
        (r"\(Colab\)", "(cloud GPU)"),
        (r"\b(?:Google )?Colab\b", "Cloud GPU"),
        (r"\(Mac; the Processor['’]s label reader\)", "(Mac, 4-bit MLX)"),
        (r"\bApple M3 Pro, 18 GB\b", "Apple Silicon Mac (M3 Pro, 18 GB)"),
        (r"\b(?:on )?this Mac\b", "on Apple Silicon Mac"),
        (r"\b(?:the )?owner['’]s 96\b|\bowner ?96\b|^the 96$", "Archival 96"),
        (r"\b(?:the )?owner['’]s\b", "the adjudicator’s"),
        (r"\bthe owner\b", "the human adjudicator"),
        (r"^owner[- ]", "Archival "),
        (r"\bowner[- ]", "archival "),
        (r"\bthe app\b", "the pipeline"),
        (r"\bthe Processor\b", "Archive Lab"),
        (r"\bStanton\b", "Archival Box A"),
        (r"\bRG ?165\b", "Archival Box B"),
        (r"\bSC0122\b", "Archival Box C"),
        (r"\bSasha\b", "Archival Box D"),
        (r"\bIllustrated Review\b", "Archival Periodical Box"),
        (r"\bShils\b", "Archival Folder A"),
        (r"\bDeaver\b", "Archival Folder B"),
        (r"\bHerrnstein\b", "Archival Folder C"),
        (r"\b(?:spcex6zg|b78dwr9g|ubsmgh6j)\b", "archival collection"),
    )
    value = WAVE_TAG.sub("", value)
    for pattern, replacement in replacements:
        value = re.sub(pattern, replacement, value, flags=re.IGNORECASE)
    value = re.sub(r"\bgpt-6\.2-sol\b", "GPT-6.2 Sol", value, flags=re.IGNORECASE)
    value = re.sub(r"(?:,\s*)?\bprompt\s+(?:c3|g2)\b,?\s*", "", value, flags=re.IGNORECASE)
    value = re.sub(r"\b(?:c3|g2)\b", "", value, flags=re.IGNORECASE)
    value = re.sub(r"\(\s*\)", "", value)
    value = re.sub(r"\(\s*,\s*", "(", value)
    value = re.sub(r"\s+([,;)])", r"\1", value)
    return " ".join(value.split()).strip(" ,;")


def sanitize_route_name(value: str) -> str:
    value = re.sub(
        r"\(3\.8 sends (?:g2|it); figures are Gemini 3\.7 Flash['’]s.*?\)",
        "(Gemini 3.7 Flash, hosted API)",
        value, flags=re.IGNORECASE,
    )
    value = re.sub(r"; not in the app(?=\))|\s*\(no key\)", "", value, flags=re.IGNORECASE)
    value = sanitize_text(value)
    # Keep public headings about the reader, not the account or orchestration path.
    value = re.sub(r"\s*\((?:hosted API|app OCR request via Google)\)\s*$", "", value, flags=re.I)
    return " ".join(value.split()).strip(" ,;")


def reader_name(value, where=None):
    """Use the model name and where it ran, keeping run settings out of headings."""
    name = sanitize_route_name(value).split(" (", 1)[0]
    name = re.sub(
        r", (?:its [^,]+ prompt|card prompt and blocks|not a VLM|open sweep settings|"
        r"native(?: Markdown| prompt)?|doc2md|fp8 at load time)(?=$| \()",
        "", name, flags=re.I,
    )
    name = re.sub(r"(?<!\w)(?:4-bit|8-bit|bf16|fp8|q8_0|mlx-vlm|llama\.cpp)\b", "", name, flags=re.I)
    name = re.sub(r"(?:-|\s)+(?=$)", "", name)
    return name + (f" ({sanitize_text(where)})" if where else "")


def gpu_rental_usd(gpu_hours_per_100k):
    return max(0.01, round(gpu_hours_per_100k / 100 * ESTIMATED_GPU_USD_PER_HOUR, 2))


def sanitize_machine(value: str) -> str:
    if "Apple M3 Pro, 18 GB" in value:
        return "Apple Silicon Mac (M3 Pro, 18 GB)"
    if match := re.search(r"\b(one|two|four) NVIDIA (\w+)", value):
        count = {"one": 1, "two": 2, "four": 4}[match[1]]
        return f"{count}x NVIDIA {match[2]}"
    if match := re.search(r"\b(one|two|four) (?:48 or 80 GB )?GPUs?", value):
        count = {"one": 1, "two": 2, "four": 4}[match[1]]
        spec = "48/80 GB " if "48 or 80 GB" in match[0] else ""
        return f"{count}x {spec}GPU"
    return sanitize_text(value)


def canonical_route(route_id):
    return route_id != "owner-tess-contrast" and not route_id.startswith(ABLATION_PREFIXES)


def public_route_id(route_id):
    """Preserve safe identifiers, replacing institutional hardware labels consistently."""
    return (route_id.replace("farmshare", "gpu-l40s")
            .replace("sherlock", "gpu-cluster")
            .replace("owner-tess-", "archival-tess-"))


def select(mapping, *fields):
    return {key: mapping[key] for key in fields if key in mapping}


def percent(value):
    return None if value is None else round(100 * value, 4)


def route_panel(route):
    if route["panel"] == "mac" or route["id"] == "apple-vision":
        return "mac"
    if route.get("free_cluster"):
        return "cluster"
    if route["panel"] == "farmshare":
        return "gpu"
    # The engineering 'local' panel hosted its models on an API.
    return "cloud"


def export_route(route):
    panel = route_panel(route)
    hours = (route.get("hw") or {}).get("gpu_hours_per_100k")
    estimated = panel == "cluster" and hours is not None
    where = {"cloud": "Cloud API", "mac": "Mac", "cluster": "Rented GPU", "gpu": "Rented GPU"}[panel]
    if route["id"] == "qwen3.8-27b-farmshare":
        where += ", L40S"
    if route["id"] == "qwen3.8-27b-sherlock":
        where += ", second test setup"
    if route["id"] == "gemini4-hydrogen-app":
        where = "Hosted reading"
    row = {
        "id": public_route_id(route["id"]),
        "name": reader_name(route["name"], where) + (" (earlier truth)" if route.get("prior_ocr_truth") else ""),
        "prior_ocr_truth": route.get("prior_ocr_truth", False),
        "run_detail": sanitize_route_name(route["name"]),
        "panel": panel,
        "std": gpu_rental_usd(hours) if estimated else None if panel == "cluster" else route["std"],
        "batch": None if panel == "cluster" else route["batch"],
        "price_estimated": estimated,
        "price_basis": (
            GPU_ESTIMATE_BASIS if estimated else
            "Same model at OpenRouter rates" if panel == "gpu" else
            "Rented GPU (timing not recorded)" if panel == "cluster" else
            "Free on your Mac" if panel == "mac" else
            "Published cloud rate estimate" if re.search(
                r"estimat|AI Studio", route["name"], re.I
            ) or route["id"].startswith("claude-sonnet") else "Cloud service charge"
        ),
    }
    if route.get("machine") or route.get("cluster"):
        row["machine"] = sanitize_machine(route.get("machine") or route["cluster"])
    hardware = route.get("hw") or {}
    row.update(select(hardware, "seconds", "peak_gb", "peak_max_gb", "photos_per_hour", "gpu_hours_per_100k"))
    if route.get("lfl"):
        row["matched_timing"] = select(route["lfl"], "seconds", "pages")
    return row


def export_charts(charts, allowed, keys, routes):
    estimates = {row["id"]: {"std": row["std"], "batch": row["batch"]}
                 for row in routes if row["panel"] == "cluster"}
    return [
        {
            **select(chart, "key", "n", "words"),
            "scores": {allowed[rid]: value for rid, value in chart["scores"].items() if rid in allowed},
            "prices": {
                **{allowed[rid]: value for rid, value in chart.get("prices", {}).items() if rid in allowed},
                **{allowed[rid]: estimates[allowed[rid]] for rid in chart["scores"]
                   if rid in allowed and allowed[rid] in estimates},
            },
        }
        for chart in charts if chart["key"] in keys
    ]


def export_headline(headline, allowed):
    rows = [
        {"id": allowed[row["id"]], **select(row, "pages", "answered", "nes_answered", "strict",
                                           "transport", "model", "cap", "refusal", "empty", "public_pages", "word_f1")}
        for row in headline["rows"] if row["id"] in allowed
    ]
    return {"scorable_pages": max((row["pages"] for row in rows), default=None), "rows": rows}


def mac_comparison(built, routes, scores):
    rows = []
    for route in routes:
        rid = route["id"]
        if route["panel"] != "mac" or rid not in scores["overall"]:
            continue
        timing = route.get("matched_timing", {})
        row = {
            **select(route, "id", "name", "run_detail", "machine", "seconds", "peak_gb", "peak_max_gb", "matched_timing"),
            "nes": scores["overall"][rid][0],
            "pages": scores["overall"][rid][2],
            "handwritten_nes": scores.get("handwritten", {}).get(rid, [None])[0],
        }
        if row.get("seconds") is None and timing:
            row.update(seconds=timing["seconds"], timing_pages=timing["pages"])
        rows.append(row)

    ovis = {row[0]: row for row in built.get("ovis_full_comparison") or []}
    overall = ovis.get("Owner photographs")
    if overall and overall[4] is not None:
        hand = ovis.get("Handwriting")
        timing = built.get("ovis_mac_summary") or {}
        rows.append({
            "id": "ovisocr3-mac-bf16", "name": "OvisOCR3 (Mac)", "nes": overall[4],
            "run_detail": "OvisOCR3 BF16 (Mac)",
            "pages": overall[2], "handwritten_nes": hand[4] if hand else None,
            "seconds": timing.get("median_s"), "timing_pages": timing.get("pages"),
            "peak_gib": timing.get("peak_worker_gib"),
        })
    return sorted(rows, key=lambda row: -row["nes"])


def label_for(rid, names):
    return names[rid] if rid in names else sanitize_route_name(rid)


def gpu_results(hardware):
    throughput = []
    for row in hardware.get("truth", []):
        detail = sanitize_route_name(row.get("name") or row["label"])
        hours = row.get("gpu_hours_100k")
        estimated = row.get("usd_1000") is None and hours is not None
        throughput.append({
            **select(row, "gpus", "nes", "ok", "n", "clippings", "per_hour", "gpu_hours_100k"),
            "name": reader_name(detail), "run_detail": detail,
            "usd_1000": gpu_rental_usd(hours) if estimated else row.get("usd_1000"),
            "price_estimated": estimated,
        })
    repeated = {name for name, count in Counter(row["name"] for row in throughput).items() if count > 1}
    run_numbers = Counter()
    for row in throughput:
        name = row["name"]
        run_numbers[name] += 1
        row["name"] += f" (Rented GPU, test {run_numbers[name]})" if name in repeated else " (Rented GPU)"
    refs = {
        "ll-doclayout-pvl": "LightOnOCR + PaddleOCR-VL + DocLayout",
        "glm-ocr-doclayout": "GLM-OCR + DocLayout",
        "ll-doclayout-glm": "LightOnOCR + GLM-OCR + DocLayout",
        "gpt-5.6-luna-paddlex": "GPT-5.6 Luna + PP-DocLayout",
        "gpt-5.6-luna-wholepage": "GPT-5.6 Luna, whole page",
    }
    news = [
        {"name": sanitize_route_name(row["name"]),
         "method": sanitize_text(re.sub(r" \([^)]*\.py\)|, the kit's .*", "", row["how"])),
         **select(row, "overall", "broadsheet", "page", "per_hour", "answered", "usd_1000")}
        for row in hardware.get("news", [])
    ]
    references = [
        {"name": label_for(row["label"], refs), **select(row, "overall", "broadsheet", "page")}
        for row in hardware.get("news_reference", [])
    ]
    return throughput, {"runs": news, "references": references}


def public_corpus(public, scorers, vision, names, *, sol_run=None, luna_run=None):
    strata = {
        key: {
            "title": STRATA.get(key, key),
            "script": SCRIPTS.get(row["script"], row["script"]),
            "group": "Latin" if row["script"] == "Latn" else "Non-Latin",
            **select(row, "pages", "reference_pages"),
        }
        for key, row in sorted(public.get("strata", {}).items())
    }
    pages = sum(row["pages"] for row in strata.values())
    reference_pages = sum(row["reference_pages"] for row in strata.values())
    sweep = public.get("open_sweep") or {}
    measured = defaultdict(dict)
    for row in sweep.get("rows", []):
        measured[row["route"]][row["subset"], row["stratum"]] = row

    models = []
    for rid, rows in measured.items():
        full = rows.get(("full895", "all"))
        if not full:
            continue
        meta = sweep.get("routes", {}).get(rid, {})
        minutes = meta.get("server_min")
        models.append({
            "name": reader_name(meta.get("model", rid).split("/")[-1]
                                .replace("churro-3B", "CHURRO-3B")
                                .replace("PP-OCRv6_medium_det + _rec (stock pipeline)", "PP-OCRv6 Medium"),
                                "Rented GPU"),
            "mode": "open",
            "nes": full["nes"], "answered": full["ok"], "pages": full["n"],
            "original": rows.get(("original440", "all"), {}).get("nes"),
            "gpu_minutes": None if minutes is None else minutes * (meta.get("gpus") or 1),
            "strata": {key: rows["full895", key]["nes"] for key in strata if ("full895", key) in rows},
        })

    # The scorer export has the hosted score over the full set. Join strata only
    # when directly measured rows are present in the live data.
    hosted = defaultdict(list)
    for row in scorers.get("public895", []):
        if row["family"] == "gateway":
            hosted[row["route"]].append(row)
    for rid, rows in hosted.items():
        full = next((row for row in rows if row["n"] == pages and row.get("stratum") in (None, "all")), None)
        if full:
            per_stratum = {
                row["stratum"]: row["nes"] for row in rows
                if row.get("stratum") in strata and row["n"] == strata[row["stratum"]]["pages"]
            }
            original = next((row["nes"] for row in rows if row.get("subset") == "original440"
                             and row["n"] == reference_pages and row.get("stratum") in (None, "all")), None)
            models.append({
                "name": label_for(rid, names), "mode": "cloud", "nes": full["nes"],
                "answered": full["ok"], "pages": full["n"], "original": original,
                "strata": per_stratum, "gpu_minutes": None,
            })
    hydrogen = scorers.get("hydrogen_public")
    if hydrogen:
        models.append({
        "name": "Gemini 4 Hydrogen", "mode": "cloud",
            "nes": hydrogen["strict_nes"], "answered": hydrogen["read"], "pages": hydrogen["pages"],
            "original": None, "gpu_minutes": None,
            "strata": {key: row["strict_h2"] for key, row in hydrogen["by_stratum"].items()},
        })
    for name, run, grouping in (("GPT-6.2 Sol", sol_run, "strata"),
                                ("GPT-6 Luna", luna_run, "groups")):
        if not run:
            continue
        route = run["routes"]["gpt"]
        models.append({
            "name": name, "mode": "cloud",
            "nes": route["strict_nes"], "answered": route["answered"], "pages": route["attempted"],
            "original": None, "gpu_minutes": None,
            "strata": {key: row["routes"]["gpt"]["strict_nes"] for key, row in run[grouping].items()},
        })
    refs = defaultdict(dict)
    for row in public.get("rows", []):
        refs[row["route"]][row["stratum"]] = row
    references = [
        {
            "name": label_for(rid, names), "mode": "reference",
            "original": rows.get("all", {}).get("nes"),
            "answered": rows.get("all", {}).get("ok"), "pages": rows.get("all", {}).get("n"),
            "strata": {key: rows[key]["nes"] for key in strata if key in rows},
        }
        for rid, rows in refs.items()
    ]
    specialists = [
        {"name": label_for(row["route"].removeprefix("fs-"), {"biblia": "BiblIA", "churro": "CHURRO-3B"}),
         "overlap": sanitize_text(row.get("contaminated") or "").replace("biblia", "BiblIA"),
         **select(row, "stratum", "n", "ok", "nes", "nes_mapped", "nes_no_marks",
                  "vs_gemini", "vs_gemini_lo", "vs_gemini_hi")}
        for row in public.get("specialists", [])
    ]
    vision_rows = [
        {"group": STRATA.get(row["group"], sanitize_text(row["group"])),
         "reading_room": row["group"].startswith("Owner") or
         sanitize_text(row["group"]).startswith("Archival") or row["group"] == "L3",
         **select(row, "n", "english", "auto", "delta", "lo", "hi", "answered_english", "answered_auto")}
        for row in vision.get("rows", [])
    ]
    return {
        "strata": strata, "pages": pages, "reference_pages": reference_pages,
        "extension_coverage": [
            {"stratum": row["stratum"], "language": sanitize_text(row["language"]),
             "script": SCRIPTS.get(row["script"], sanitize_text(row["script"])),
             "era": seal_extension_era(row["era"]), "kind": seal_extension_kind(row["kind"]), "pages": row["pages"]}
            for row in public.get("extension_coverage", [])
        ],
        "extension_scores": [
            {"stratum": row["stratum"], "reader": sanitize_text(row["reader"]), "setting": sanitize_text(row["setting"]),
             **select(row, "pages", "with_text", "nes", "nes_answered", "status_counts", "chars_read", "truth_chars", "terms_found", "terms")}
            for row in public.get("extension_scores", [])
        ],
        "open_sweep": sorted(models, key=lambda row: -row["nes"]),
        "references": references, "specialists": specialists,
        "in_domain_candidates": export_in_domain(public),
        "hydrogen": select(hydrogen or {}, "pages", "read", "strict_nes", "answered_nes",
                           "paired_vs_38_on_440", "paired_vs_37_on_895"),
        "churro_overlap": select(public.get("churro_overlap") or {}, "churro_test_pages", "bench_pages",
                                 "overlap_895", "overlap_440", "overlap_455", "exact_bytes", "perceptual", "by_stratum"),
        "vision_language_auto": vision_rows,
        "world_era": export_world_era(public.get("world_era")),
        "coverage_progress": export_coverage_progress(public.get("coverage_progress")),
    }


def export_in_domain(public):
    ledger = public.get("in_domain_candidates")
    if not ledger:
        return []
    items = (export_world_era(public.get("world_era")) or {}).get("items", [])
    return in_domain.public_view(ledger, public["strata"], items)


WORLD_ERA_REGIONS = (
    {"id": "west_europe_americas", "label": "Western Europe & Americas"},
    {"id": "mesoamerica", "label": "Mesoamerica"},
    {"id": "caribbean", "label": "Caribbean"},
    {"id": "south_america", "label": "South America"},
    {"id": "northern_europe", "label": "Northern Europe"},
    {"id": "central_eastern_europe", "label": "Central & Eastern Europe"},
    {"id": "mena", "label": "Middle East & North Africa"},
    {"id": "west_africa", "label": "West Africa"},
    {"id": "central_africa", "label": "Central Africa"},
    {"id": "east_africa", "label": "East Africa"},
    {"id": "southern_africa", "label": "Southern Africa"},
    {"id": "east_asia", "label": "East Asia"},
    {"id": "himalayas_tibetan_plateau", "label": "Himalayas & Tibetan Plateau"},
    {"id": "south_asia", "label": "South Asia"},
    {"id": "se_asia_other", "label": "Southeast Asia & Other"},
    {"id": "oceania", "label": "Oceania"},
)
WORLD_ERA_ERAS = (
    {"id": "pre0", "label": "Pre-0 BCE (Antiquity)"},
    {"id": "0_1000", "label": "0–1000 CE (1st Millennium)"},
    {"id": "1000_1500", "label": "1000–1500 CE (High & Late Medieval)"},
    {"id": "1500_1750", "label": "1500–1750 (Early Modern)"},
    {"id": "1750_1900", "label": "1750–1900 (18th–19th c.)"},
    {"id": "1900_present", "label": "1900–Present (20th–21st c.)"},
)
WORLD_ERA_MEDIA = (
    {"id": "handwriting", "label": "Handwriting"},
    {"id": "print", "label": "Print"},
    {"id": "newspaper", "label": "Newspapers"},
    {"id": "typescript", "label": "Typescripts"},
    {"id": "ledger_form", "label": "Ledgers & Forms"},
)
WORLD_ERA_CORPORA = ("frozen_895", "extension")
WORLD_ERA_REGION_IDS = frozenset(r["id"] for r in WORLD_ERA_REGIONS)
WORLD_ERA_ERA_IDS = frozenset(e["id"] for e in WORLD_ERA_ERAS)
WORLD_ERA_MEDIUM_IDS = frozenset(m["id"] for m in WORLD_ERA_MEDIA)


def validate_world_era_provenance(doc):
    if not isinstance(doc, dict) or set(doc) != {"schema_version", "policy", "strata"}:
        raise ValueError("world_era_provenance.json must have only schema_version, policy and strata at the top level")
    if doc["schema_version"] != 2:
        raise ValueError(f"world_era_provenance.json schema_version must be 2, got {doc['schema_version']!r}")
    strata = doc["strata"]
    if not isinstance(strata, dict):
        raise ValueError("world_era_provenance.json must contain a 'strata' object")
    required_keys = {
        "lon", "lat", "place", "precision", "basis",
        "region", "era", "period_detail", "script", "languages", "kind", "corpus", "note",
        "countries", "medium",
    }
    optional_keys = {"geonames_id"}
    for sid, entry in strata.items():
        if not isinstance(entry, dict):
            raise ValueError(f"world_era provenance {sid}: expected an object")
        missing_keys = required_keys - set(entry)
        if missing_keys:
            raise ValueError(f"world_era provenance {sid}: missing keys {', '.join(sorted(missing_keys))}")
        extra_keys = set(entry) - required_keys - optional_keys
        if extra_keys:
            raise ValueError(f"world_era provenance {sid}: unknown keys {', '.join(sorted(extra_keys))}")
        for field, low, high in (("lon", -180, 180), ("lat", -60, 85)):
            value = entry.get(field)
            if type(value) not in (int, float) or not low <= value <= high:
                raise ValueError(f"world_era provenance {sid}: invalid {field}")
        if entry.get("precision") not in ("provenance", "regional_anchor", "planned_anchor"):
            raise ValueError(f"world_era provenance {sid}: invalid precision")
        for field in ("place", "basis"):
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"world_era provenance {sid}: missing {field}")
            if PRIVATE_TEXT.search(value) or WAVE_TAG.search(value) or sanitize_text(value) != value:
                raise ValueError(f"world_era provenance {sid}: {field} is not public-safe")
        if entry.get("region") not in WORLD_ERA_REGION_IDS:
            raise ValueError(f"world_era stratum {sid}: unknown region ID {entry.get('region')!r}")
        if entry.get("era") not in WORLD_ERA_ERA_IDS:
            raise ValueError(f"world_era stratum {sid}: unknown era ID {entry.get('era')!r}")
        if entry.get("medium") not in WORLD_ERA_MEDIUM_IDS:
            raise ValueError(f"world_era stratum {sid}: unknown medium ID {entry.get('medium')!r}")
        if entry.get("corpus") not in WORLD_ERA_CORPORA:
            raise ValueError(f"world_era stratum {sid}: unknown corpus {entry.get('corpus')!r}")
        for field in ("period_detail", "script", "languages", "kind"):
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"world_era stratum {sid}: missing {field}")
        if not isinstance(entry.get("note"), str):
            raise ValueError(f"world_era stratum {sid}: note must be a string")
        countries = entry.get("countries")
        if not isinstance(countries, list) or not countries or any(
            not isinstance(code, str) or not re.fullmatch(r"[A-Z]{2}", code) for code in countries
        ):
            raise ValueError(f"world_era stratum {sid}: missing or invalid country codes")
    return strata


def discloses_tier2(note):
    """Whether a note states the reference is Tier 2. "UN National Tier 2 language gap" names a language list."""
    return "Tier 2" in note.replace("National Tier 2", "")


def validate_tier2_notes(provenance, gt_strata, parents):
    """Refuse an extension stratum whose reviewed reference is Tier 2 and whose note does not say so."""
    missing = sorted(
        sid for sid, entry in provenance.items()
        if entry["corpus"] == "extension"
        and gt_strata.get(parents.get(sid, sid), {}).get("gt_origin") == "external-human-unreviewed"
        and not discloses_tier2(entry["note"])
    )
    if missing:
        raise ValueError(
            f"the note must disclose the Tier 2 reference for {', '.join(missing)} (gt_review.json: "
            "external-human-unreviewed). Say what the pages are, then the reason from review_evidence, e.g. "
            "\"... Tier 2 reference (independent proofreading undocumented).\" Set it with register_stratum.py "
            "--id <ID> --update --note, or register.note in freeze_stratum.py's --meta"
        )


def validate_map_date_tags(template, items, eras):
    """Exercise the template's actual date and tag formatters on the public map data."""
    match = re.search(r"function weBriefStratumDate[\s\S]*?\n(?=function weShowBriefTooltip)", template)
    if not match or not all(
        call in template for call in ("weBriefStratumTag(m.item, true)", "weBriefStratumTag(m.item, false)")
    ):
        raise ValueError("global-template.html is missing the world map date tag formatters or their calls")
    cases = [{key: item[key] for key in ("id", "era", "period_detail", "medium", "languages")} for item in items]
    cases.extend({"id": f"fallback:{era['id']}", "era": era["id"], "medium": "print", "languages": "Latin"}
                 for era in eras)
    node = shutil.which("node")
    jsc = Path("/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc")
    if not node and not jsc.is_file():
        raise ValueError("global-template.html date tag validation requires Node.js or macOS JavaScriptCore")
    read_input = "require('fs').readFileSync(0, 'utf8')" if node else "readline()"
    script = match.group(0) + f"\nconst cases = JSON.parse({read_input});\n" + """
const bad = [];
let briefer = 0;
for (const item of cases) {
  const compact = weBriefStratumDate(item, true);
  const full = weBriefStratumDate(item, false);
  if (!compact || !full || compact.length > 11 || full.length > 18 || compact.length > full.length ||
      !weBriefStratumTag(item, true).endsWith(` (${compact})`) ||
      !weBriefStratumTag(item, false).endsWith(` (${full})`)) bad.push(item.id);
  if (compact.length < full.length) briefer++;
}
(typeof print === "function" ? print : console.log)(JSON.stringify({bad, briefer}));
"""
    try:
        result = subprocess.run([node or str(jsc), "-e", script], input=json.dumps(cases) + "\n",
                                capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("global-template.html world map date tag formatters timed out") from exc
    if result.returncode:
        raise ValueError("global-template.html world map date tag formatters failed to run")
    report = json.loads(result.stdout)
    if report["bad"]:
        raise ValueError("global-template.html malformed world map date tags for " + ", ".join(report["bad"]))
    return report["briefer"]


def export_world_era(world_era):
    if not world_era:
        return None
    def clean_pick(pick):
        if not pick:
            return None
        return {"nes": pick["nes"], "reader": sanitize_route_name(sanitize_text(pick["reader"])),
                **select(pick, "scope", "parent_stratum", "metric", "nes_strict", "answered_pages", "refused_pages",
                         "pages_scored", "completion")}
    def clean_detail(detail):
        return {"nes": detail["nes"], "reader": sanitize_route_name(sanitize_text(detail["reader"])),
                **select(detail, "scope", "parent_stratum", "metric", "nes_strict", "answered_pages", "refused_pages",
                           "pages_scored", "completion")}
    def export_item(item):
        is_sealed = item.get("corpus") == "extension"
        raw_place = sanitize_text(item.get("place") or "")
        raw_kind = sanitize_text(item["kind"])
        raw_period = sanitize_text(item["period_detail"])
        cloud_scores = sorted(
            [clean_detail(row) for row in (item.get("score_details") or {}).get("cloud", [])],
            key=lambda row: -(row.get("nes") or 0),
        )
        local_scores = sorted(
            [clean_detail(row) for row in (item.get("score_details") or {}).get("local", [])],
            key=lambda row: -(row.get("nes") or 0),
        )
        return {
            "id": item["id"],
            "corpus": item["corpus"],
            "source_sealed": is_sealed,
            "status": item["status"],
            "region": item["region"],
            "region_label": sanitize_text(item["region_label"]),
            "era": item["era"],
            "era_label": sanitize_text(item["era_label"]),
            "period_detail": seal_extension_period_detail(raw_period) if is_sealed else raw_period,
            "script": sanitize_text(item["script"]),
            "languages": sanitize_text(item["languages"]),
            "kind": seal_extension_kind(raw_kind) if is_sealed else raw_kind,
            "medium": item.get("medium") or "print",
            "medium_label": sanitize_text(item.get("medium_label") or "Print"),
            "pages": item["pages"],
            "countries": list(item.get("countries") or []),
            "place": seal_extension_place(raw_place) if is_sealed else raw_place,
            "place_precision": sanitize_text(item.get("place_precision") or ""),
            "place_basis": "" if is_sealed else sanitize_text(item.get("place_basis") or ""),
            "lon": item.get("lon"),
            "lat": item.get("lat"),
            "x": item.get("x"),
            "y": item.get("y"),
            "best_cloud": clean_pick(item.get("best_cloud")),
            "best_local": clean_pick(item.get("best_local")),
            "best_app_local": clean_pick(item.get("best_app_local")),
            "score_scope": item.get("score_scope") or "stratum",
            "score_details": {
                "cloud": cloud_scores,
                "local": local_scores,
            },
            "parent_stratum": item.get("parent_stratum"),
            "cloud_local_gap": item.get("cloud_local_gap"),
            "verdict": item["verdict"],
            "gt_origin": item.get("gt_origin"),
            "gt_tier": item.get("gt_tier"),
            "note": "" if is_sealed else sanitize_text(item.get("note") or ""),
            "source_links": [] if is_sealed else [
                {"label": sanitize_text(link.get("label") or "Original archive / source ↗"),
                 "url": link.get("url")}
                for link in item.get("source_links", [])
                if link.get("url")
            ],
            "licences": [] if is_sealed else [sanitize_text(licence) for licence in item.get("licences", []) if licence],
            "has_sample": False if is_sealed else bool(item.get("has_sample")),
            "sample_url": None if is_sealed else item.get("sample_url"),
            "sample_image_url": None if is_sealed else item.get("sample_image_url"),
        }
    return {
        "regions": [{"id": r["id"], "label": sanitize_text(r["label"])} for r in world_era.get("regions", [])],
        "eras": [{"id": e["id"], "label": sanitize_text(e["label"])} for e in world_era.get("eras", [])],
        "media": [{"id": m["id"], "label": sanitize_text(m["label"])} for m in world_era.get("media", [])],
        "summary": dict(world_era.get("summary") or {}),
        "items": [export_item(item) for item in world_era.get("items", [])],
    }


def export_coverage_progress(cp):
    """Export Coverage Progress state for public/, preserving Option A Sealed Extension Holdout.

    Internal prose fields (`material_strategy`, `headroom_note`, `slot.notes`,
    `slot.lead`, `slot.format_note`, and Tier 2 `lead`) are strictly omitted on `public/`
    so no archive name, shelfmark, source title, or URL can leak through free-text notes.
    """
    if not cp:
        return None

    def clean_reader(name):
        return sanitize_route_name(sanitize_text(name)) if name else None

    def clean_stratum(st):
        return {
            **select(st, "stratum", "origin", "pages", "gemini_nes", "codex_sol_nes",
                     "claude_nes", "local_readers", "best_cloud_nes", "best_local_nes", "verdict"),
            "best_cloud_reader": clean_reader(st.get("best_cloud_reader")),
            "best_local_reader": clean_reader(st.get("best_local_reader")),
        }

    def clean_slot(sl):
        # Strictly omit internal `lead`, `notes`, `format_note`, raw `tries` prose, `held` lead IDs, and `known_source` URLs on public/.
        return {
            "slot_id": sl["slot_id"],
            "title": sanitize_text(sl.get("title") or ""),
            "modality": sl.get("modality") or "",
            "script": sanitize_text(sl.get("script") or ""),
            "period": sanitize_text(sl.get("period") or ""),
            "status": sl.get("status") or "open",
            "saturated": bool(sl.get("saturated")),
            "hard_flag": bool(sl.get("hard_flag")),
            **select(sl, "attempts", "max_attempts", "is_held", "has_known_source",
                     "fill_likelihood", "fill_likelihood_label", "fill_likelihood_note"),
            "strata": [clean_stratum(st) for st in sl.get("strata", [])],
        }

    def public_lang_summary(lang, slots):
        total = len(slots)
        covered = sum(1 for sl in slots if sl["status"] == "covered")
        open_n = sum(1 for sl in slots if sl["status"] == "open")
        sat_n = sum(1 for sl in slots if sl["saturated"])
        hard_n = sum(1 for sl in slots if sl["hard_flag"])
        hw_cov = sum(1 for sl in slots if sl["modality"] == "handwriting" and sl["status"] == "covered")
        hw_tot = sum(1 for sl in slots if sl["modality"] == "handwriting")
        ty_cov = sum(1 for sl in slots if sl["modality"] != "handwriting" and sl["status"] == "covered")
        ty_tot = sum(1 for sl in slots if sl["modality"] != "handwriting")
        parts = [f"{covered} of {total} planned slots covered"]
        if ty_tot and hw_tot:
            parts.append(f"Type {ty_cov}/{ty_tot}, Handwriting {hw_cov}/{hw_tot}")
        elif hw_tot:
            parts.append(f"Handwriting {hw_cov}/{hw_tot}")
        elif ty_tot:
            parts.append(f"Type {ty_cov}/{ty_tot}")
        if sat_n:
            parts.append(f"{sat_n} saturated")
        if hard_n:
            parts.append(f"{hard_n} hard-script")
        if open_n:
            parts.append(f"{open_n} open")
        return " · ".join(parts) + "."

    def clean_t1_lang(lang):
        slots = [clean_slot(sl) for sl in lang.get("slots", [])]
        return {
            "id": lang["id"],
            "name": sanitize_text(lang["name"]),
            "tier": lang["tier"],
            "subgroup": lang.get("subgroup") or "",
            "scripts": [sanitize_text(s) for s in lang.get("scripts", [])],
            "regions": [sanitize_text(r) for r in lang.get("regions", [])],
            "summary_note": public_lang_summary(lang, slots),
            **select(lang, "covered_slots", "open_slots", "total_slots", "complete",
                     "strata_count", "pages_total", "gemini_scored", "codex_sol_scored", "claude_scored",
                     "cloud_scored", "local_scored", "best_gemini_nes", "best_cloud_nes", "best_local_nes"),
            "slots": slots,
        }

    def clean_t2_top40(entry):
        return {
            "rank": entry.get("rank"),
            "id": entry["id"],
            "name": sanitize_text(entry["name"]),
            "script": sanitize_text(entry.get("script") or ""),
            "region": sanitize_text(entry.get("region") or ""),
            "tier1_ref": entry.get("tier1_ref"),
            "live_strata": list(entry.get("live_strata") or []),
            "covered": bool(entry.get("covered")),
            "covered_via": entry.get("covered_via"),
            **select(entry, "attempts", "max_attempts", "is_held", "fill_likelihood",
                     "fill_likelihood_label", "fill_likelihood_note",
                     "strata_count", "pages_total", "gemini_scored", "codex_sol_scored",
                     "claude_scored", "cloud_scored", "local_scored", "best_cloud_nes", "best_local_nes"),
        }

    def clean_t2_un(entry):
        return {
            "id": entry["id"],
            "name": sanitize_text(entry["name"]),
            "polities": [sanitize_text(p) for p in entry.get("polities", [])],
            "script": sanitize_text(entry.get("script") or ""),
            "region": sanitize_text(entry.get("region") or ""),
            "priority": bool(entry.get("priority")),
            "live_strata": list(entry.get("live_strata") or []),
            "covered": bool(entry.get("covered")),
            **select(entry, "attempts", "max_attempts", "is_held", "fill_likelihood",
                     "fill_likelihood_label", "fill_likelihood_note",
                     "strata_count", "pages_total", "gemini_scored", "codex_sol_scored",
                     "claude_scored", "cloud_scored", "local_scored", "best_cloud_nes", "best_local_nes"),
        }

    def clean_t3_stratum(row):
        return {
            "stratum": row["stratum"],
            "language": sanitize_text(row.get("language") or ""),
            "script": sanitize_text(row.get("script") or ""),
            "region": sanitize_text(row.get("region") or ""),
            "country": sanitize_text(row.get("country") or ""),
            **select(row, "pages", "gemini_nes", "codex_sol_nes", "claude_nes",
                     "local_readers", "best_cloud_nes", "best_local_nes", "verdict"),
        }

    policy = cp.get("policy") or {}
    t1 = cp.get("tier1") or {}
    t2 = cp.get("tier2") or {}
    t3 = cp.get("tier3") or {}
    return {
        "schema_version": cp.get("schema_version", 1),
        "policy": select(policy, "effort_split", "saturation_nes_threshold", "hard_script_nes_threshold"),
        "totals": dict(cp.get("totals") or {}),
        "tier1": {
            "summary": dict(t1.get("summary") or {}),
            "languages": [clean_t1_lang(lang) for lang in t1.get("languages", [])],
        },
        "tier2": {
            **select(t2, "top_40_covered", "top_40_total", "un_national_covered", "un_national_total"),
            "top_40_languages": [clean_t2_top40(e) for e in t2.get("top_40_languages", [])],
            "un_national_languages": [clean_t2_un(e) for e in t2.get("un_national_languages", [])],
        },
        "tier3": {
            "priority_regions": [sanitize_text(r) for r in t3.get("priority_regions", [])],
            **select(t3, "strata_count", "unique_languages", "distinct_regions",
                     "distinct_countries", "distinct_scripts", "distinct_scripts_outside_t1_t2"),
            "unique_language_names": [sanitize_text(x) for x in t3.get("unique_language_names", [])],
            "region_names": [sanitize_text(x) for x in t3.get("region_names", [])],
            "country_names": [sanitize_text(x) for x in t3.get("country_names", [])],
            "script_codes": [sanitize_text(x) for x in t3.get("script_codes", [])],
            "scripts_outside_t1_t2": [sanitize_text(x) for x in t3.get("scripts_outside_t1_t2", [])],
            "by_region": list(t3.get("by_region") or []),
            "by_script": list(t3.get("by_script") or []),
            "strata": [clean_t3_stratum(r) for r in t3.get("strata", [])],
        },
    }


def export_difficulty(difficulty, allowed, names):
    def cascade(row):
        label = sanitize_route_name(row["label"])
        label = re.sub(r"\s+(?:4-bit|8-bit)(?=\s|$)|\s+Q8_0|, llama\.cpp; OCRia-1 licence", "", label, flags=re.I)
        label = re.sub(r"checked against (.*?) at (0\.\d+)", lambda match:
                       f"compared with {match[1]} (below {round(float(match[2]) * 100)}% agreement)", label)
        return {"name": label,
                **select(row, "nes", "usd", "escalated", "failed", "family")}

    curves = difficulty.get("curves") or {}
    cascades = difficulty.get("cascades") or {}
    flags = []
    for row in difficulty.get("flags", []):
        best = max(row["signals"].items(), key=lambda item: item[1].get("auc") or -1, default=None)
        if best:
            flags.append({
                "name": label_for(row["id"], names), "signal": re.sub(
                    r"\s+(?:4-bit|8-bit)\b", "", sanitize_text(best[0])).replace(
                        "length against Apple Vision's", "Length compared with Apple Vision"),
                **select(row, "answered", "wrong"), **select(best[1], "auc", "caught_at_20"),
            })
    return {
        **select(difficulty, "pages", "routes_n", "wrong_bar"),
        "curves": {
            "bins": [select(row, "n", "difficulty", "kinds") for row in curves.get("bins", [])],
            "routes": [
                {"name": names[rid], "bins": [select(row, "nes", "failed") for row in rows]}
                for rid, rows in curves.get("routes", {}).items() if rid in allowed
            ],
        },
        "cascades": {
            **select(cascades, "n"),
            "frontier": [cascade(row) for row in cascades.get("frontier", [])],
            "singles": [cascade(row) for row in cascades.get("singles", [])],
            "budgets": [
                {"budget": row["budget"], "families": {
                    key: {"best": cascade(value["best"]), **select(value, "split_in", "split_out")}
                    for key, value in row["families"].items() if value and value.get("best")
                }}
                for row in cascades.get("budgets", [])
            ],
            "family_frontiers": {
                key: [cascade(row) for row in rows] for key, rows in cascades.get("family_frontiers", {}).items()
            },
        },
        "flags": flags,
    }


def practical_results(built, names):
    capture = built.get("capture_ladder") or {}
    defects = capture.get("variants", {})
    names = {
        "vision": "Apple Vision (Mac)", "lightonocr3-4b": "LightOnOCR-3 4B (Rented GPU)",
        "lightonocr3-0.8b": "LightOnOCR-3 0.8B (Rented GPU)", "glm-ocr": "GLM-OCR (Rented GPU)",
        "paddleocr-vl1.5": "PaddleOCR-VL 1.5 (Rented GPU)", "qwen3.5-4b": "Qwen3.5 4B (Rented GPU)",
        "ling3-flash-vl-fp8": "Ling 3 Flash VL (Rented GPU)", "gemini-3.7-flash-gw": "Gemini 3.7 Flash (Cloud API)",
        "ppocrv6": "PP-OCRv6",
        **names,
    }
    retry_names = {
        **names, "mlx-qwen3-vl-8b-4bit": "Qwen3-VL 8B (Mac)", "qwen3-vl-8b": "Qwen3-VL 8B (Rented GPU)",
        "qwen3.5-27b": "Qwen3.5 27B (Rented GPU)", "qwen3.6-27b": "Qwen3.6 27B (Rented GPU)",
        "qwen3.6-35b-a3b": "Qwen3.6 35B-A3B (Rented GPU)",
    }

    def photo_defect(value):
        value = value.replace("Augraphy ", "").replace(" (defaults)", "")
        value = value.replace("defocus, sigma ", "Out of focus by ").replace(" px", " pixels")
        return value.replace("Apple's quad corrected", "straightened using Apple’s four-corner crop")

    capture_rows = [
        {"reader": label_for(row["reader"], names),
         "defect": photo_defect(sanitize_text(defects.get(row["variant"], row["variant"]))),
         "nes": percent(row["nes"]), "delta": percent(row["d_nes"]["delta"]),
         **select(row, "n", "failed", "lost5", "baseline")}
        for row in capture.get("summary", [])
    ]

    arms = {
        "raw": "Original photograph", "quad": "Crop to the four corners", "uvdoc": "Flatten curves with UVDoc",
        "docres": "Flatten curves with DocRes", "shading": "Even out lighting", "sbb": "Convert to black and white with SBB",
        "gcdrnet": "Restore image with GCDRNet", "whole": "Whole page", "doclayout_yolo": "Sections found by DocLayout-YOLO",
        "pp-doclayoutv3": "Sections found by PP-DocLayoutV3", "tiles": "Overlapping crops",
        "docres-appearance": "Restore image with DocRes", "docres-deshadow": "Remove shadows with DocRes",
        "enc-2048-q85": "Resize to 2,048 pixels, JPEG quality 85",
        "enc-1600-q90": "Resize to 1,600 pixels, JPEG quality 90",
        "enc-2400-q90": "Resize to 2,400 pixels, JPEG quality 90",
    }
    dewarp = built.get("dewarp") or {}
    dewarp_rows = [row for row in dewarp.get("chart_rows", []) if row["group"] == "the 96"]
    # Apple's original and extracted-image cohorts appear separately in the source.
    raw_vision = [row for row in dewarp.get("rows", []) if row["reader"] == "apple-vision"
                  and row["arm"] == "raw" and row["pages"] in {"originals", "PDF images"}]
    if raw_vision and not any(row["route"] == "apple-vision" and row["arm"] == "raw" for row in dewarp_rows):
        n = sum(row["n"] for row in raw_vision)
        dewarp_rows.insert(0, {"route": "apple-vision", "arm": "raw", "n": n,
                               "nes": sum(row["n"] * row["nes"] for row in raw_vision) / n})
    dewarp_base = {row["route"]: row["nes"] for row in dewarp_rows if row["arm"] == "raw"}
    cleanup = built.get("enh_ocr") or {}
    regions = built.get("regions") or {}
    rotation = built.get("rotation") or {}
    loops = built.get("loops") or {}
    region_groups = {**{code: STRATA[code] for code in ("L1", "L4", "L9")},
                     "the 96": "Reading-Room Photographs"}

    def rotation_name(value):
        return (sanitize_route_name(value)
                .replace("Local Vision (RotationDetector, as shipped)", "Apple Vision (Mac)")
                .replace("PP-LCNet_x1_0_doc_ori (PaddleX)", "PaddleX page rotation (Mac)")
                .replace("Tesseract 5 OSD (--psm 0)", "Tesseract 5 (Mac)")
                .replace("llmSingle", "one cloud reading")
                .replace("llmMajority", "majority of three cloud readings")
                .replace("as the pipeline runs it", "using the standard instructions")
                .replace("abstains", "gives no answer")
                .replace("one comparative call", "compares four turns")
                .replace("comparative where", "compares four turns when")
                .replace("comparative agree", "agree on the best of four turns")
                .replace("8B comparative ($0)", "8B comparing four turns ($0)")
                .replace("4-bit, comparative prompt", "(Mac), compares four turns")
                .replace("4-bit, one-image prompt", "(Mac), sees one image"))
    return {
        "capture_ladder": capture_rows,
        "dewarp": [
            {"reader": label_for(row["route"], names), "arm": label_for(row["arm"], arms),
             "n": row["n"], "nes": percent(row["nes"]),
             "delta": percent(row["nes"] - dewarp_base[row["route"]]) if row["route"] in dewarp_base else None}
            for row in dewarp_rows
        ],
        "enh_ocr": [
            {"reader": label_for(row["reader"], names), "arm": label_for(row["arm"], arms),
             **select(row, "n", "restoration_only_k"),
             "nes": percent(row["nes"]), "delta": percent(row.get("d_nes"))}
            for row in cleanup.get("rows", []) if row["pages"] == "96"
        ],
        "regions": [
            {"group": region_groups[row["group"]], "reader": label_for(row["route"], names),
                 "arm": label_for(row["arm"], arms), "reading_room": row["group"] == "the 96",
                 **select(row, "n", "ok"),
             "nes": percent(row["nes"]), "whole_nes": percent(row.get("whole_nes_same"))}
            for row in regions.get("rows", []) if row["group"] in region_groups
        ],
        "rotation": [
            {
                "name": rotation_name(row["name"]),
                **{public: select(row[internal], "n", "pct", "axis", "flip", "abstain", "seconds")
                   for internal, public in (("all", "combined"), ("owner96", "reading_room"), ("public", "published"))
                   if (row.get(internal) or {}).get("n")},
            }
            for row in rotation.get("rows", [])
            if any((row.get(group) or {}).get("n") for group in ("all", "owner96", "public"))
        ],
        "loops": [
            {"name": label_for(row["route"], retry_names), **select(row, "caps"),
             "before": percent(row["before"]), "retry_first": percent(row["after_cascade"]),
             "second_reader_first": percent(row["after_cascade-readers"])}
            for row in loops.get("public895", [])
        ],
        "reading_room_loops": [
            {"name": label_for(row["route"].removeprefix("t96-"), retry_names), **select(row, "caps"),
             "retry_first": percent(row["arms"].get("cascade", {}).get("nes")),
             "second_reader_first": percent(row["arms"].get("cascade-readers", {}).get("nes"))}
            for row in loops.get("truth96", [])
        ],
    }


def export_segmentation(built):
    rows = []
    for row in built.get("segmentation", []):
        name = sanitize_route_name(row["name"]).replace("ChatGPT", "GPT-6.2 Sol")
        name = name.replace(" (GPT-6.2 Sol)", "") if "GPT-6.2 Sol" in name.split(" (")[0] else name
        name = (name.replace("on Apple Silicon Mac (8-bit on Apple Silicon Mac)", "(Mac)")
                .replace("zero-shot (open, Mac CPU)", "(Mac CPU)")
                .replace("refit on the development boxes (open, Mac CPU)", "(Mac CPU, trained on sample boxes)")
                .replace("on University GPU cluster (the corpus teacher)", "(Rented GPU)")
                .replace("4B, fine-tuned (trained on the corpus; University GPU cluster figures)",
                         "4B fine-tuned (Rented GPU)")
                .replace("Gemini only (Gemini 3.7 Flash, hosted API)", "Gemini 3.7 Flash (Cloud API)")
                .replace("Gemini only, text alone (budget) (Gemini 3.7 Flash, hosted API)",
                         "Gemini 3.7 Flash (Cloud API, text only)")
                .replace("Gemini only, text alone at the image level, <= 0.965 (3.7 Flash, hosted API)",
                         "Gemini 3.7 Flash (Cloud API, text only with more checks)"))
        price_basis = (
            "Fully manual" if row["nocheck"] is None else
            "Free on your Mac" if row.get("mac") else
            "Same model at OpenRouter rates" if row.get("farmshare") and row["std"] is not None else
            "Rented GPU (timing not recorded)" if row["std"] is None else "Published cloud rate estimate"
        )
        rows.append({**select(row, "nocheck", "checks", "after", "unflagged", "batch", "range", "repeat"),
                     "name": name, "price_basis": price_basis, "std": 0.0 if row.get("mac") else row["std"]})

    labels = {
        "all-new": "Every page starts a document", "no-boundaries": "One document for the entire stream",
        "rule-cues": "Rule-based cues", "rule-cues-sketch": "Simplified rule-based cues",
        "fs-qwen3.5-27b": "Qwen3.5 27B", "fs-seg-2b": "Fine-tuned Qwen3.5 2B",
        "fs-seg-4b": "Fine-tuned Qwen3.5 4B", "fs-seg-date-2b": "Joint segmentation + dating 2B",
        "window-cues-claude": "Claude, windowed", "window-cues-claude-cue": "Claude, windowed + cues",
        "window-cues-codex-gpt-6.2-sol-c3": "GPT-6.2 Sol, windowed",
        "gateway-gemini": "Gemini 3.7 Flash, windowed", "gateway-gemini-whole": "Gemini 3.7 Flash, whole stream",
        "gateway-glm": "GLM, windowed",
        "2b-it": "Fine-tuned Qwen3.5 2B, images and text", "4b-it": "Fine-tuned Qwen3.5 4B, images and text",
        "teacher-it": "Qwen3.5 27B teacher, images and text", "teacher-t": "Qwen3.5 27B teacher, text only",
        "flash-lite-t": "Gemini 3.1 Flash-Lite, text only",
        "gemini-k7-it": "Gemini 3.7 Flash, images and text", "gemini-k7-t": "Gemini 3.7 Flash, text only",
    }
    public = []
    for box in built.get("public_segmentation") or []:
        if not box.get("public"):
            continue
        measured = []
        for key, row in box["models"].items():
            measured.append({
                "name": label_for(key, labels),
                **select(row["metrics"], "pages_in_exact_doc", "boundary_f1", "false_splits", "false_merges"),
                **select(row.get("gateway") or {}, "cost_estimate"),
            })
        for key, row in box.get("failed", {}).items():
            measured.append({"name": label_for(key, labels), "status": "Could not finish the test",
                             **select(row.get("gateway") or {}, "cost_estimate")})
        public.append({
            "name": label_for(box["box"], {"CREST": "CIA CREST", "Lincoln": "Lincoln Papers"}),
            **select(box, "pages", "documents", "unsure_gaps"), "rows": measured,
        })

    tabme = built.get("seg_tabme") or {}

    def tabme_rows(source):
        return [
            {"name": label_for(row["arm"], labels),
             **select(row, "boundary_f1", "pages_exact", "doc_f1", "false_splits", "false_merges", "interval")}
            for row in source.get("rows", [])
        ]

    hosted = tabme.get("gateway") or {}
    return {
        "rows": rows, "public_segmentation": public,
        "seg_tabme": {
            **select(tabme, "pages", "documents", "gaps", "a04_cost"),
            "rows": tabme_rows(tabme),
            "references": [[sanitize_text(name), score] for name, score in tabme.get("refs", [])],
            "hosted_subset": {**select(hosted.get("subset") or {}, "pages", "documents"),
                              "cost_estimate": hosted.get("cost"), "rows": tabme_rows(hosted)},
        },
        "seg_adapt_lora": [
            {"set": sanitize_text(row["set"]), "arm": label_for(row["arm"], {
                "base": "Same model, no fine-tuning", "k50": "50 corrections", "k200": "200 corrections",
                "none": "No correction examples", "public": "Public examples",
             }),
             **select(row, "gaps", "errors", "err_per_100", "false_splits", "false_merges"),
             "paired": select(row.get("paired") or {}, "diff", "lo", "hi")}
            for row in (built.get("seg_adapt_lora") or {}).get("rows", []) if row["box"] == "Lincoln"
        ],
    }


DATING_NAMES = {
    "gemini-3.8-flash": "Gemini 3.8 Flash (Cloud API)",
    "fs-date-2b-nothink": "Qwen3.5 2B trained to find dates (Rented GPU)",
    "fs-date-4b-nothink": "Qwen3.5 4B trained to find dates (Rented GPU)",
    "qwen3.5-4b-nothink": "Qwen3.5 4B (Cloud API)",
    "fs-base-2b-nothink": "Qwen3.5 2B (Rented GPU)",
    "fs-base-4b-nothink": "Qwen3.5 4B (Rented GPU)",
    "mlx-date-2b-8bit-nothink": "Qwen3.5 2B trained to find dates (Mac)",
    "fs-seg-date-2b-nothink": "Qwen3.5 2B trained to sort and date (Rented GPU)",
    "mlx-seg-date-2b-8bit-nothink": "Qwen3.5 2B trained to sort and date (Mac)",
}


def handwriting_dating(built, names):
    handwriting = built.get("handwriting") or {}
    tunes = (built.get("ppocrv6_hands") or {}).get("tunes", [])
    dating = built.get("dating") or {}
    traceable = built.get("dating_traceable") or {}
    dating_rows = []
    if dating:
        # The cloud report groups year-tagged documents differently. Its full
        # 250-document match count is available on the paired evidence panel.
        cloud = next((row for row in traceable.get("rows", []) if row["name"] == dating["model"]), {})
        dating_rows.append({
            "name": label_for(dating["model"], DATING_NAMES),
            "exact": cloud.get("exact", {}).get("all year-tagged"),
            "in_text": cloud.get("exact", {}).get("in text"),
            "not_in_text": cloud.get("exact", {}).get("not in text"),
            "month": dating.get("month", {}).get("owner"),
            **select(dating, "documents", "usd_per_1000", "parse_failures"),
        })
    for rid, row in dating.get("open_models", {}).items():
        if row["parse_failures"] == row["documents"]:
            continue
        year = row["year"]
        dating_rows.append({
            "name": label_for(rid.removesuffix("-nothink"), names) if rid not in DATING_NAMES else DATING_NAMES[rid],
            "exact": year["all"]["exact"], "in_text": year["in text"]["exact"],
            "not_in_text": year["not in text"]["exact"], "month": row["month"].get("owner"),
            **select(row, "documents", "usd_per_1000", "parse_failures"),
        })
    public_rows = [
        {"name": label_for(rid, DATING_NAMES), "documents": row["documents"],
         "year": row["year"]["exact"], "month": row["month"]["exact"], "day": row["day"]["exact"],
         "full_date": row["day"]["full_date"]}
        for rid, row in (built.get("dating_public") or {}).get("models", {}).items()
    ]

    def trace_name(name):
        if name in DATING_NAMES:
            return DATING_NAMES[name]
        cleaned = (name
                   .replace("qwen3.6-27b-nothink", "Qwen3.6 27B")
                   .replace("mlx-date-2b-8bit-nothink", DATING_NAMES["mlx-date-2b-8bit-nothink"])
                   .replace(" (app prompt)", " with basic instructions")
                   .replace("-nothink", "")
                   .replace("trace prompt plain", "asked for evidence")
                   .replace("trace prompt neigh", "given dates from nearby documents")
                   .replace("trace prompt shots", "given worked examples")
                   .replace("trace-plain", "with evidence")
                   .replace("trace-neigh", "with neighboring dates")
                   .replace("trace-shots", "with examples")
                   .replace("residue stage", "fallback")
                   .replace("t=0", "without dates from nearby documents")
                   .replace("t=3", "with dates from nearby documents")
                   .replace(") (", ", "))
        return sanitize_route_name(cleaned)

    trace_rows = [
        {"name": trace_name(row["name"]), "method": "Several steps" if row["kind"] == "pipeline" else "One pass",
         "exact": row["exact"]["all year-tagged"], "in_text": row["exact"]["in text"],
         "not_in_text": row["exact"]["not in text"],
         **select(row, "valid", "unsupported", "invalid", "usd_1000", "gpu_s_1000")}
        for row in traceable.get("rows", [])
    ]
    return {
        "handwriting": {
            **select(handwriting, "pages", "words"),
            "rows": [
                {"name": reader_name(row["name"].replace(", NARA prompt", " with archival transcription instructions")
                                     .replace("on Vision's lines", "on lines found by Apple Vision"),
                                     "Mac" if key == "readers" or row["name"].startswith("Apple Vision") else "Cloud API"),
                 **select(row, "missed", "added", "seconds", "peak_gb", "download_gb")}
                for key in ("readers", "reference") for row in handwriting.get(key, [])
            ],
        },
        "ppocrv6_hands": {
            "tunes": [select(row, "n", "device", "pages", "tuned", "base", "delta", "lo", "hi", "minutes", "peak_gb")
                      for row in tunes if row["hand"] == "blackwell"],
        },
        "dating": {"documents": dating.get("documents"), "rows": dating_rows},
        "dating_public": {"documents": max((row["documents"] for row in public_rows), default=None), "rows": public_rows},
        "dating_traceable": trace_rows,
    }


def methodology(built, corpus):
    def rerun_label(raw_name):
        cleaned = sanitize_route_name(raw_name)
        base = reader_name(cleaned)
        if "Mac" in cleaned:
            return f"{base} (Mac)"
        return f"{base} (Cloud API)"

    noise = [
        {"name": rerun_label(route["name"]), "runs": len(route["runs_scored"]),
         "pages": route["all"]["pages"], "range_pp": percent(route["all"]["spread"]["strict"]["range"]),
         "sd_pp": percent(route["all"]["spread"]["strict"]["sd"]), "tie_pp": percent(route["tie_threshold"]),
         "by_kind": {
             kind: {"pages": row["pages"], "range_pp": percent(row["spread"]["strict"]["range"])}
             for kind, row in route.get("by_kind", {}).items()
         }}
        for route in (built.get("rerun_noise") or {}).get("routes", {}).values()
    ]
    bias = (built.get("ocr_scorers") or {}).get("truth_bias") or {}
    return noise, {
        "gpu_usd_per_hour": ESTIMATED_GPU_USD_PER_HOUR,
        "rerun_noise": noise,
        "churro_overlap": corpus["churro_overlap"],
        "truth_bias": {
            **select(bias.get("truth") or {}, "words", "agreed", "spans", "adjudicated"),
            **select(bias.get("score") or {}, "places", "pages", "judged", "truth_fault_places",
                     "charged_judged", "charged_truth_fault", "truth_fault_share", "bias_pts",
                     "bias_pts_ci", "drafter_lead_joined_pts", "material_pts"),
        },
    }


def build_public_payload(built: dict) -> dict:
    """Derive scores and display fields from the same in-memory data as the internal page."""
    canonical = [route for route in built["routes"] if canonical_route(route["id"])]
    routes = [export_route(route) for route in canonical]
    allowed = {source["id"]: public["id"] for source, public in zip(canonical, routes)}
    if len(set(allowed.values())) != len(routes):
        raise ValueError("Public route identifiers must be unique")
    names = {source["id"]: public["name"] for source, public in zip(canonical, routes)}
    charts = export_charts(built["charts"], allowed, CHART_KEYS, routes)
    scores = {chart["key"]: chart["scores"] for chart in charts}
    mac = mac_comparison(built, routes, scores)
    corpus = public_corpus(built.get("public") or {}, built.get("ocr_scorers") or {},
                           built.get("vision_language_auto") or {}, names,
                           sol_run=(built.get("gpt_subscription_ocr_full") or {}).get("public"),
                           luna_run=(built.get("gpt_luna_ocr") or {}).get("sets", {}).get("895"))
    throughput, news = gpu_results(built.get("farmshare") or {})
    reruns, methods = methodology(built, corpus)
    overall = scores["overall"]

    def best(panels):
        row = max((row for row in routes if row["panel"] in panels and row["id"] in overall
                   and not row["prior_ocr_truth"]),
                  key=lambda row: overall[row["id"]][0], default=None)
        if row is None:
            return None
        return {**select(row, "id", "name", "std", "price_basis"), "nes": overall[row["id"]][0]}

    difficulty = export_difficulty(built.get("difficulty") or {}, allowed, names)
    free_two_step = max((row for row in difficulty["cascades"]["frontier"] if row["usd"] == 0),
                        key=lambda row: row["nes"], default=None)
    return {
        "summary": {
            "canonical_routes": len(routes), "archival_pages": next(chart["n"] for chart in charts if chart["key"] == "overall"),
            "best_cloud": best({"cloud"}), "best_gpu": best({"gpu", "cluster"}), "best_mac": mac[0] if mac else None,
            "best_two_step": free_two_step,
            "public_pages": corpus["pages"], "public_strata": len(corpus["strata"]),
            "best_public": corpus["open_sweep"][0] if corpus["open_sweep"] else None,
        },
        "routes": routes, "charts": charts, "tag_charts": export_charts(built["tag_charts"], allowed, TAG_KEYS, routes),
        "headline": export_headline(built["headline"], allowed), "rerun_noise": reruns,
        "mac_local": mac, "gpu_throughput": throughput, "newsbench": news, "public_corpus": corpus,
        "difficulty": difficulty,
        "practical_lessons": practical_results(built, names), "segmentation": export_segmentation(built),
        "handwriting_dating": handwriting_dating(built, names), "methodology": methods,
    }


def render_public_page(template_text: str, public_payload: dict) -> str:
    """Embed JSON safely, rejecting private markers before any output is written."""
    payload = json.dumps(public_payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    # Script data is raw text in HTML. A label containing </script> must stay JSON.
    safe_json = payload.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    assets = Path(__file__).resolve().parent / "public" / "vendor"
    substitutions = {"__DATA__": safe_json}
    if "__CHART_JS__" in template_text:
        license_text = (assets / "chart.LICENSE.md").read_text()
        substitutions["__CHART_JS__"] = f"/*\n{license_text}*/\n" + (assets / "chart.umd.js").read_text()
    if "__WORLD_MAP_SVG__" in template_text:
        substitutions["__WORLD_MAP_SVG__"] = (assets / "world-map.svg").read_text()
    for name in ("bitter", "sourcesans3", "jetbrainsmono"):
        token = "__FONT_" + name.upper() + "__"
        if token in template_text:
            encoded = base64.b64encode((assets / f"{name}.woff2").read_bytes()).decode("ascii")
            substitutions[token] = "data:font/woff2;base64," + encoded
            license_token = "__LICENSE_" + name.upper() + "__"
            substitutions[license_token] = (assets / f"{name}.OFL.txt").read_text()
    page = re.sub("|".join(map(re.escape, substitutions)), lambda match: substitutions[match[0]], template_text)
    if PRIVATE_TEXT.search(page) or WAVE_TAG.search(page):
        # Keep the failure useful without copying the private text into logs.
        raise ValueError("Public HTML contains a private marker. Check projected labels before publishing.")
    return page
