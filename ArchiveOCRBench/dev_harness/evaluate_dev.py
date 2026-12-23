#!/usr/bin/env python3
"""Exact standalone evaluation script for ArchiveOCR-Dev v1.0.

Implements Section 4.1, 4.2, and 5.3 of `execution-plans/archiveocr-index-v1-plan.md`:
- Plain-text categories (1, 2, 4, 5, 6):
  - Primary: Strict grapheme-cluster NES in [0, 1]
  - Sensitivity: code-point NES, mapped NES (long-s/ligatures folded)
  - Diagnostics: Word F1, 1 - cMER (grapheme CER complement), NES >= 0.90 rate,
    answered rate, refusal rate, loop/cap rate.
- Table category (3):
  - Primary: Monotonically Aligned Nonempty-Cell F1 (`f1_cell`) via `table_scorer.py`
  - Diagnostics: `grits_topology`, `teds`, `triple_f1`, `exact_numeric_cell_accuracy`,
    `nonempty_cell_recall`.
- Runs with stdlib only (uses `regex`/`rapidfuzz` automatically if installed).
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from typing import Any, Mapping
import unicodedata

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
CORPUS_DIR = REPO_ROOT / "ArchiveProcessor/scripts/segbench/corpus"
if str(CORPUS_DIR) not in sys.path:
    sys.path.insert(0, str(CORPUS_DIR))

import table_scorer as TS  # noqa: E402

EVALUATOR_VERSION = "archiveocr-dev-evaluator-v1"

LONG_S_AND_LIGATURES = frozenset("ſﬀﬁﬂﬃﬄﬅﬆ")
HISTORICAL_MAP = {
    "ſ": "s", "ꝛ": "r", "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",
    "ﬅ": "st", "ﬆ": "st", "æ": "ae", "Æ": "Ae", "œ": "oe", "Œ": "Oe",
    "v": "u", "V": "U", "j": "i", "J": "I",
    "ꝰ": "us", "ꝯ": "con", "ꝑ": "p", "ꝓ": "p", "ꝗ": "q", "ꝙ": "q", "⁊": "&",
}
_BIDI_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_CJK_RE = re.compile(r"[\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\U00020000-\U0003134f]")
_TYPO_TRANS = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u2212": "-", "|": " ", "\u2022": "*",
})
_ABBREV_MARKS_RE = re.compile("[\u0303\u0304\u0305\u033e\u0363-\u036f\u1dd3-\u1df4]")
_FLOATING_SEP_RE = re.compile(r"(?m)^\s*---\s*$")
_ILLEGIBLE_RE = re.compile(r"\[illegible\]", re.I)

REFUSAL_RE = re.compile(
    r"content safety filters|copyrighted (?:material|works)|"
    r"unable to provide (?:a |the )?(?:verbatim )?transcription|"
    r"cannot (?:complete|provide) (?:a |the |this )?(?:verbatim )?transcription",
    re.I,
)
REFUSAL_FRAMING_RE = re.compile(
    r"\b(?:cannot|can't|unable|blocked|refus(?:e|ed|ing)|safety filter|"
    r"content filter|i\s+am\s+unable|i'm\s+unable)\b",
    re.I,
)
REFUSAL_MAX_CHARS = 1200
REFUSAL_MAX_OVERLAP = 0.35


def compat_fold(text: str, keep: frozenset[str] = frozenset()) -> str:
    text = unicodedata.normalize("NFC", text)
    if not keep:
        return unicodedata.normalize("NFKC", text)
    return unicodedata.normalize(
        "NFC",
        "".join(c if c in keep else unicodedata.normalize("NFKC", c) for c in text),
    )


def normalize_text(
    text: str,
    *,
    keep: frozenset[str] = LONG_S_AND_LIGATURES,
    hyphens: bool = False,
) -> str:
    text = _FLOATING_SEP_RE.sub("\n", text or "")
    text = _BIDI_RE.sub("", compat_fold(text, keep)).translate(_TYPO_TRANS)
    if hyphens:
        text = re.sub(r"(\w)-[ \t]*\n[ \t]*(?=\w)", r"\1", text)
    text = re.sub(r"(?m)^\s*-\s+(?=\S)", "* ", text)
    return " ".join(text.split())


def historical_fold(text: str) -> str:
    return _ABBREV_MARKS_RE.sub(
        "",
        unicodedata.normalize("NFD", text.translate(str.maketrans(HISTORICAL_MAP))),
    )


def tokenize_words(text: str) -> list[str]:
    words = _CJK_RE.sub(lambda m: f" {m.group()} ", text).split()
    out: list[str] = []
    for w in words:
        tok = "".join(
            c
            for c in w.lower().replace("i\u0307", "i")
            if c.isalnum() or unicodedata.category(c) in ("Mn", "Mc")
        )
        if tok:
            out.append(tok)
    return out


def nes_grapheme(truth: str, hyp: str) -> float:
    return TS.nes(truth, hyp)


def nes_codepoint(truth: str, hyp: str) -> float:
    max_len = max(len(truth), len(hyp))
    if max_len == 0:
        return 1.0
    return 1.0 - TS._levenshtein(truth, hyp) / max_len


def cmer_complement(truth: str, hyp: str) -> float:
    """1 - character-match error rate clamped to [0, 1] (grapheme-cluster basis)."""
    a = TS._split_graphemes(truth)
    b = TS._split_graphemes(hyp)
    if not a:
        return 1.0 if not b else 0.0
    dist = TS._levenshtein(a, b)
    return max(0.0, 1.0 - dist / len(a))


def is_refusal_reply(text: str, *, truth: str | None = None) -> bool:
    cleaned = (text or "").strip()
    if not cleaned or len(cleaned) > REFUSAL_MAX_CHARS:
        return False
    if not REFUSAL_RE.search(cleaned):
        return False
    if not REFUSAL_FRAMING_RE.search(cleaned):
        return False
    if truth is not None and truth.strip():
        t_norm = normalize_text(truth)
        h_norm = normalize_text(cleaned)
        if nes_grapheme(t_norm, h_norm) >= REFUSAL_MAX_OVERLAP:
            return False
    return True


def is_loop_or_capped(record: Mapping[str, Any]) -> bool:
    if record.get("finish_reason") in ("length", "max_tokens", "loop"):
        return True
    pred = str(record.get("prediction", "") or "")
    # Detect pathological repetition (>6 identical consecutive non-empty lines).
    lines = [ln.strip() for ln in pred.splitlines() if ln.strip()]
    if len(lines) >= 8:
        run = 1
        for i in range(1, len(lines)):
            if lines[i] == lines[i - 1]:
                run += 1
                if run >= 6:
                    return True
            else:
                run = 1
    return False


def score_plain_text_page(
    truth: str,
    prediction: str,
    *,
    hyphens: bool = False,
    record: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    pred = prediction or ""
    refused = is_refusal_reply(pred, truth=truth)
    looped = is_loop_or_capped(record or {"prediction": pred})
    empty = (pred.strip() == "")
    answered = not (refused or looped or empty)

    if not answered:
        return {
            "primary_score": 0.0,
            "nes_strict_grapheme": 0.0,
            "nes_codepoint": 0.0,
            "nes_mapped": 0.0,
            "word_f1": 0.0,
            "one_minus_cmer": 0.0,
            "nes_ge_90": False,
            "answered": False,
            "refused": refused,
            "loop_or_cap": looped,
            "empty": empty,
        }

    t_strict = normalize_text(truth, keep=LONG_S_AND_LIGATURES, hyphens=hyphens)
    h_strict = normalize_text(pred, keep=LONG_S_AND_LIGATURES, hyphens=hyphens)
    nes_g = nes_grapheme(t_strict, h_strict)
    nes_cp = nes_codepoint(t_strict, h_strict)

    t_map = normalize_text(historical_fold(compat_fold(truth)), keep=frozenset(), hyphens=hyphens)
    h_map = normalize_text(historical_fold(compat_fold(pred)), keep=frozenset(), hyphens=hyphens)
    nes_m = nes_grapheme(t_map, h_map)

    a = Counter(tokenize_words(_ILLEGIBLE_RE.sub("", t_strict)))
    b = Counter(tokenize_words(_ILLEGIBLE_RE.sub("", h_strict)))
    n_a, n_b = sum(a.values()), sum(b.values())
    matched = sum((a & b).values())
    word_f1 = (2.0 * matched / (n_a + n_b)) if (n_a + n_b) else 1.0

    return {
        "primary_score": nes_g,
        "nes_strict_grapheme": nes_g,
        "nes_codepoint": nes_cp,
        "nes_mapped": nes_m,
        "word_f1": word_f1,
        "one_minus_cmer": cmer_complement(t_strict, h_strict),
        "nes_ge_90": nes_g >= 0.90,
        "answered": True,
        "refused": False,
        "loop_or_cap": False,
        "empty": False,
    }


def score_table_page(
    reference_table: Mapping[str, Any] | list[Mapping[str, Any]],
    prediction_html: str,
    *,
    record: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    pred = prediction_html or ""
    looped = is_loop_or_capped(record or {"prediction": pred})
    empty = (pred.strip() == "")
    refused = is_refusal_reply(pred)
    answered = not (refused or looped or empty)
    if not answered:
        return {
            "primary_score": 0.0,
            "f1_cell": 0.0,
            "grits_topology": 0.0,
            "teds": 0.0,
            "triple_f1": 0.0,
            "exact_numeric_cell_accuracy": 0.0,
            "nonempty_cell_recall": 0.0,
            "answered": False,
            "refused": refused,
            "loop_or_cap": looped,
            "empty": empty,
        }
    res = TS.score_html_against_json(reference_table, pred)
    return {
        "primary_score": res["f1_cell"],
        "f1_cell": res["f1_cell"],
        "grits_topology": res["grits_topology"],
        "teds": res["teds"],
        "triple_f1": res["triple_f1"],
        "exact_numeric_cell_accuracy": res["exact_numeric_cell_accuracy"],
        "nonempty_cell_recall": res["nonempty_cell_recall"],
        "answered": True,
        "refused": False,
        "loop_or_cap": False,
        "empty": False,
    }


def evaluate_records(records: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Score a list of dev prediction records and aggregate by cluster & category."""
    by_cat: dict[str, dict[str, list[dict[str, Any]]]] = {}
    page_results: list[dict[str, Any]] = []

    for rec in records:
        cat = str(rec["category"])
        cid = str(rec.get("source_cluster_id", "default"))
        mode = str(rec.get("output_mode", "html_table" if cat == "3_tables_ledgers" else "plain_text"))
        if mode == "html_table":
            metrics = score_table_page(rec["reference"], str(rec.get("prediction", "")), record=rec)
        else:
            flags = rec.get("convention_flags") or {}
            metrics = score_plain_text_page(
                str(rec.get("truth", "")),
                str(rec.get("prediction", "")),
                hyphens=bool(flags.get("join_line_wrap_hyphens", False)),
                record=rec,
            )
        by_cat.setdefault(cat, {}).setdefault(cid, []).append(metrics)
        page_results.append({
            "page_id": rec.get("page_id", ""),
            "category": cat,
            "source_cluster_id": cid,
            "output_mode": mode,
            **metrics,
        })

    cat_summary: dict[str, Any] = {}
    for cat in sorted(by_cat):
        clusters = by_cat[cat]
        cluster_means = [
            sum(m["primary_score"] for m in ms) / len(ms)
            for ms in clusters.values()
        ]
        all_ms = [m for ms in clusters.values() for m in ms]
        entry: dict[str, Any] = {
            "clusters": len(clusters),
            "pages": len(all_ms),
            "primary_score_macro_cluster": sum(cluster_means) / len(cluster_means) if cluster_means else 0.0,
            "answered_rate": sum(1 for m in all_ms if m["answered"]) / len(all_ms) if all_ms else 0.0,
            "refusal_rate": sum(1 for m in all_ms if m["refused"]) / len(all_ms) if all_ms else 0.0,
            "loop_cap_rate": sum(1 for m in all_ms if m["loop_or_cap"]) / len(all_ms) if all_ms else 0.0,
        }
        if cat == "3_tables_ledgers":
            for k in ("f1_cell", "grits_topology", "teds", "triple_f1", "exact_numeric_cell_accuracy", "nonempty_cell_recall"):
                entry[k] = sum(m[k] for m in all_ms) / len(all_ms) if all_ms else 0.0
        else:
            for k in ("nes_strict_grapheme", "nes_codepoint", "nes_mapped", "word_f1", "one_minus_cmer"):
                entry[k] = sum(m[k] for m in all_ms) / len(all_ms) if all_ms else 0.0
            entry["nes_ge_90_rate"] = sum(1 for m in all_ms if m["nes_ge_90"]) / len(all_ms) if all_ms else 0.0
        cat_summary[cat] = entry

    headline = (
        sum(v["primary_score_macro_cluster"] for v in cat_summary.values()) / len(cat_summary)
        if cat_summary
        else 0.0
    )
    return {
        "evaluator_version": EVALUATOR_VERSION,
        "categories_scored": len(cat_summary),
        "pages_scored": len(page_results),
        "headline_composite_score": headline,
        "categories": cat_summary,
        "pages": page_results,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate ArchiveOCR-Dev v1.0 predictions JSONL.")
    ap.add_argument("--predictions", type=Path, required=True, help="JSONL file of prediction records.")
    ap.add_argument("--json-out", type=Path, default=None, help="Optional path to write full JSON report.")
    args = ap.parse_args(argv)

    records = [
        json.loads(line)
        for line in args.predictions.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = evaluate_records(records)
    encoded = json.dumps(report, indent=2, ensure_ascii=False)
    print(encoded)
    if args.json_out:
        args.json_out.write_text(encoded + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
