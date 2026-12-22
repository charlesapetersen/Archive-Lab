#!/usr/bin/env python3
"""Unit tests for gpt_6_luna_workflows.py (W46.gpt-6-luna-app-workflows)."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import gpt_6_luna_workflows as W


class TestGpt6LunaWorkflows(unittest.TestCase):
    def test_token_totals_mixed_shapes(self) -> None:
        replies = [
            {"usage": {"total": {"inputTokens": 100, "cachedInputTokens": 40, "outputTokens": 12, "reasoningOutputTokens": 5}}},
            {"usage": {"input_tokens": 200, "cached_input_tokens": 80, "output_tokens": 18, "reasoning_output_tokens": 3}},
            {"usage": {}},
        ]
        tot = W.token_totals(replies)
        self.assertEqual(tot, {"input": 300, "cached_input": 120, "output": 30, "reasoning_output": 8})

    def test_latency_summary(self) -> None:
        self.assertEqual(W.latency_summary([]), {"median": None, "p95": None, "max": None})
        vals = [1.0, 2.0, 3.0, 4.0, 10.0]
        s = W.latency_summary(vals)
        self.assertEqual(s["median"], 3.0)
        self.assertEqual(s["max"], 10.0)
        self.assertGreaterEqual(s["p95"], 3.0)

    def test_atomic_write_json_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sub" / "out.json"
            payload = {"model": W.MODEL, "effort": W.EFFORT, "n": 42}
            W.atomic_write_json(p, payload)
            self.assertTrue(p.is_file())
            self.assertEqual(json.loads(p.read_text()), payload)

    def test_constants_match_spec(self) -> None:
        self.assertEqual(W.MODEL, "gpt-6-luna")
        self.assertEqual(W.EFFORT, "low")
        self.assertEqual(W.C3_ATTEMPTS, 2)


if __name__ == "__main__":
    unittest.main()
