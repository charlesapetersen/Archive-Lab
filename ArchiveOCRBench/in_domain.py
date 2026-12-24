"""The in-domain candidate ledger (W52.bench-indomain-candidate-recs): readers trained on material like a stratum's.

`data/in_domain_candidates.json` records them apart from the leaderboards, so a recommendation never enters a score.
`problems` checks each quoted figure against the results and that no check rests on an exposed stratum. `public_view`
is what the public page may show, and `app_view` what the Processor's settings table carries.
"""
import json
import re
from pathlib import Path

LEDGER = Path(__file__).resolve().parent / "data" / "in_domain_candidates.json"
VERIFIED, UNVERIFIED, FAILED = "transfer-verified", "unverified-transfer", "did-not-hold-up"
OVERLAP_UNKNOWN = "training-overlap-unknown"
FLOOR, MARGIN = 50.0, 5.0
TERMS = ("open", "non-commercial")
CLOUD_TOKENS = ("claude", "gemini", "gpt-", "gpt ", "openai", "anthropic", "subscription", "cloud api")
MODEL_ALIASES = {
    "churro-3b": ("churro3b", "fschurro"),
    "emem-indic": ("ememindic",),
    "altslate-indic": ("indicocr09b",),
    "qari-2b": ("qariocr", "fsqari"),
    "mannheim-german": ("germanhandwriting",),
    "catmus-medieval": ("catmusmedieval",),
    "bbaw-greek": ("greekminuscule",),
    "biblia": ("biblia",),
    "surya-fidel": ("suryafidel",),
    "honkoku": ("honkoku",),
    "bandit": ("banditocr",),
}
# The Processor's script and language ids, as the public map words them.
SCRIPTS = {
    "latin": r"^Latin(?!.*(Fraktur|Kurrent|blackletter))", "fraktur": r"Fraktur|blackletter", "kurrent": r"Kurrent",
    "arabic": r"^Arabic", "persianOttomanUrdu": r"^Arabic", "hebrew": r"^Hebrew", "greek": r"^Greek",
    "cyrillic": r"Cyrillic", "devanagari": r"^Devanagari", "japanese": r"^Japanese", "korean": r"Hanja",
    "Mlym": "Malayalam", "Knda": "Kannada", "Guru": "Gurmukhi", "Gujr": "Gujarati", "Telu": "Telugu", "Orya": "Odia",
    "Beng": "Bengali", "Taml": "Tamil", "Newa": "Newa", "Khmr": "Khmer", "Tibt": "Tibetan", "Syrc": "Syriac",
    "Ethi": "Ethiopic", "Armn": "Armenian", "Sinh": "Sinhala"}
LANGUAGES = {
    "ar": r"^Arabic", "cu": "Slavonic", "da": "Danish", "en": "English", "es": "Spanish", "fa": "Persian",
    "fr": "French", "grc": "Greek", "it": "Italian", "la": "Latin", "mr": "Marathi", "nl": "Dutch",
    "no": "Norwegian", "ota": "Ottoman", "pt": "Portuguese", "tr": "Turkish", "ur": "Urdu"}


def load():
    return json.loads(LEDGER.read_text(encoding="utf-8"))


def verdict(entry, model):
    """The ledger's `rule`: every check must pass both marks before assessing transfer."""
    if not entry["checks"]:
        return UNVERIFIED

    def passes(check):
        other = check["best_other_local"]
        return check["nes"] >= FLOOR and (other is None or check["nes"] >= other["nes"] - MARGIN)

    if not all(map(passes, entry["checks"])):
        return FAILED
    return OVERLAP_UNKNOWN if model.get("training_overlap") else VERIFIED


def _is_cloud_reader(reader, row=None):
    if row and row.get("mode") == "cloud":
        return True
    low = reader.casefold()
    return any(tok in low for tok in CLOUD_TOKENS)


def _norm_reader(text):
    return re.sub(r"[^a-z0-9]+", "", text.casefold())


def _model_key_for_reader(reader, exact_readers):
    if reader in exact_readers:
        return exact_readers[reader]
    normalized = _norm_reader(reader)
    for key, aliases in MODEL_ALIASES.items():
        if any(alias in normalized for alias in aliases):
            return key
    return None


def problems(ledger, scores, baseline):
    """What is wrong with the ledger, as sentences. `scores` are the extension scores and `baseline` the rows on the
    frozen strata (`stratum`, `route`, `nes`, `n`), both with NES as a fraction."""
    out, seen, measured, exposed, local_pool = [], set(), {}, {}, {}
    exact_readers = {}
    for row in scores:
        measured.setdefault((row["stratum"], row["reader"]), []).append(
            (100 * row["nes"], row["pages"], row.get("report")))
        if row.get("eligibility") != "recall-diagnostic" and not _is_cloud_reader(row["reader"], row):
            local_pool.setdefault(row["stratum"], []).append((100 * row["nes"], int(row["pages"]), row["reader"]))
    for row in baseline:
        measured.setdefault((row["stratum"], row["route"]), []).append((100 * float(row["nes"]), int(row["n"]), None))
        if not row.get("contaminated") and not _is_cloud_reader(row["route"], row):
            local_pool.setdefault(row["stratum"], []).append((100 * float(row["nes"]), int(row["n"]), row["route"]))
    for entry in ledger["entries"]:
        exposed.setdefault(entry["model"], set()).update(entry["exposed_strata"])
        for check in entry["checks"]:
            exact_readers[check["reader"]] = entry["model"]
    for key, model in ledger["models"].items():
        if model["terms"] not in TERMS or not model["licence"] or not model["url"].startswith("https://"):
            out.append(f"{key}: a listed model needs known terms, a licence and a link")
        restricted = any(mark in model["licence"].casefold() for mark in ("-nc", "research"))
        if restricted != (model["terms"] == "non-commercial"):
            out.append(f"{key}: terms {model['terms']!r} do not match {model['licence']}")
        if key not in exposed:
            out.append(f"{key}: no entry uses it")
    for entry in ledger["entries"]:
        name = entry["id"]
        if name in seen:
            out.append(f"{name}: listed twice")
        seen.add(name)
        if entry["model"] not in ledger["models"]:
            out.append(f"{name}: unknown model {entry['model']}")
            continue
        if not entry["scripts"] or ("latin" in entry["scripts"] and not (entry["languages"] and entry["years"])):
            out.append(f"{name}: needs a script, and languages and years when the script is the Latin alphabet")
        expected = verdict(entry, ledger["models"][entry["model"]])
        if entry["transfer"] != expected:
            out.append(f"{name}: says {entry['transfer']}, its checks give {expected}")
        for row in entry["checks"] + entry["queued"]:
            if row["stratum"] in exposed[entry["model"]]:
                out.append(f"{name}: {row['stratum']} is exposed for this model, so it is no transfer check")
        for check in entry["checks"]:
            other = check["best_other_local"]
            quoted = [(check["reader"], check["nes"], check["pages"], check["report"])]
            if other:
                quoted.append((other["reader"], other["nes"], None, None))
            for reader, nes, pages, report in quoted:
                rows = measured.get((check["stratum"], reader), [])
                if not any(abs(got - nes) <= 0.051 and pages in (None, n) and (report is None or source in (None, report))
                           for got, n, source in rows):
                    out.append(f"{name}: {reader} at {nes} on {check['stratum']} is not in the results")
            eligible_others = [
                (got, reader)
                for got, n, reader in local_pool.get(check["stratum"], [])
                if n == check["pages"]
                and reader != check["reader"]
                and _model_key_for_reader(reader, exact_readers) != entry["model"]
                and check["stratum"] not in exposed.get(_model_key_for_reader(reader, exact_readers), ())
            ]
            if eligible_others:
                best_nes, best_reader = max(eligible_others, key=lambda item: item[0])
                if other is None:
                    out.append(
                        f"{name}: missing best_other_local on {check['stratum']}; "
                        f"strongest eligible local reader is {best_reader} at {best_nes:.2f}"
                    )
                elif best_nes > other["nes"] + 0.051:
                    out.append(
                        f"{name}: best_other_local on {check['stratum']} cites {other['reader']} at {other['nes']}, "
                        f"but strongest eligible local reader is {best_reader} at {best_nes:.2f}"
                    )
    return out


def _card(ledger, entry):
    model = ledger["models"][entry["model"]]
    return {"id": entry["id"], "reader": model["name"], "url": model["url"], "licence": model["licence"],
            "terms": model["terms"], "click_through": model["terms"] == "non-commercial", "material": entry["material"],
            "transfer": entry["transfer"], "note": entry["note"],
            "training_overlap": model.get("training_overlap"),
            "tested_pages": sum(check["pages"] for check in entry["checks"]),
            "nes_low": min((check["nes"] for check in entry["checks"]), default=None),
            "nes_high": max((check["nes"] for check in entry["checks"]), default=None)}


def _years(period):
    """The first and last year a map period names, or None when it names none."""
    years = []
    for number, ordinal in re.findall(r"(\d+)(st|nd|rd|th)?", period):
        years += [100 * (int(number) - 1), 100 * int(number)] if ordinal else [int(number)]
    if not years:
        return None
    if "BCE" in period:
        years = [-year for year in years]
    return min(years), max(years)


def similar(entry, item):
    """Whether a map stratum is material like the entry's, from what the public map already says about it. Nothing
    here reads the exposure or the checks, so the answer tells a reader nothing about either."""
    script, language = item["script"], item["languages"]
    german_hand = "kurrent" in entry["scripts"] and script == "Latin" and "German" in language
    if item["medium"] not in entry["media"] or not (
            german_hand or any(re.search(SCRIPTS[key], script) for key in entry["scripts"])):
        return False
    if entry["languages"] and not any(re.search(LANGUAGES[key], language) for key in entry["languages"]):
        return False
    years = _years(item["period_detail"])
    return not (years and entry["years"]) or (years[0] <= entry["years"][1] and years[1] >= entry["years"][0])


def public_view(ledger, frozen, items):
    """The public page's rows. `frozen` strata, whose sources are public, are linked by the ledger's own record. A
    sealed stratum is linked only by `similar`, and never beside a model whose name would give the source away."""
    rows = []
    for entry in ledger["entries"]:
        linked = set()
        if entry["transfer"] != FAILED:
            linked = set(entry["exposed_strata"]) | {row["stratum"] for row in entry["checks"] + entry["queued"]}
            linked &= set(frozen)
            if not ledger["models"][entry["model"]].get("names_source"):
                linked |= {item["id"] for item in items if similar(entry, item)}
        row = {**_card(ledger, entry), "strata": sorted(linked)}
        # The public page carries no institution's name, so a model page whose address has one is linked by a search.
        row["url"] = ledger["models"][entry["model"]].get("public_url", row["url"])
        rows.append(row)
    return rows


def app_view(ledger):
    """The Processor's rows for matching by script, language, dates and medium."""
    return [{**_card(ledger, entry), "scripts": entry["scripts"], "languages": entry["languages"],
             "years": entry["years"], "media": entry["media"]}
            for entry in ledger["entries"] if entry["transfer"] != FAILED]
