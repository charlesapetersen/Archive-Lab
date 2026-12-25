#!/usr/bin/env python3
"""Unit tests for note_link_mac_verify.py (pure Python, no GPU/MLX/Vision required)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import note_link_mac_verify as M  # noqa: E402


class MacVerifyUnitTests(unittest.TestCase):
    def test_parse_swapusage_mib(self):
        raw = "total = 4096.00M  used = 2925.25M  free = 1170.75M  (encrypted)\n"
        parsed = M.parse_swapusage(raw)
        self.assertEqual(parsed["total_bytes"], 4096 * 1024 * 1024)
        self.assertEqual(parsed["used_bytes"], int(round(2925.25 * 1024 * 1024)))
        self.assertEqual(parsed["free_bytes"], int(round(1170.75 * 1024 * 1024)))

    def test_parse_ps_lines_detects_heavy_workers_and_ignores_self(self):
        ps_out = "\n".join([
            "100 0.1 12000 /usr/bin/python3 note_link_mac_verify.py check-quiescence",
            "200 95.4 256000 /opt/bin/python phase2_assemble.py run --workers 6",
            "201 102.0 300000 /path/ArchiveProcessor --corpus-conversion assemble-stream",
            "202 0.0 8000 /bin/zsh",
        ])
        busy = M.parse_ps_lines(ps_out, self_pid=100)
        self.assertEqual([b["pid"] for b in busy], [200, 201])
        self.assertIn("phase2_assemble.py", busy[0]["matched"])
        self.assertIn("--corpus-conversion", busy[1]["matched"])

    def test_parse_pmset_sleep_wake_filters_window(self):
        log = "\n".join([
            "2026-12-25 13:00:00 -0800 Sleep               Entering Sleep state",
            "2026-12-25 13:30:10 -0800 DarkWake            DarkWake from Deep Idle",
            "2026-12-25 13:31:00 -0800 Assertions          PID 123 PreventUserIdleSystemSleep",
            "2026-12-25 14:00:00 -0800 Wake                Wake from Deep Idle",
        ])
        from datetime import datetime
        t0 = datetime(2026, 12, 25, 13, 25, 0).timestamp()
        t1 = datetime(2026, 12, 25, 13, 35, 0).timestamp()
        events = M.parse_pmset_sleep_wake(log, t0, t1)
        self.assertEqual(len(events), 1)
        self.assertIn("DarkWake", events[0])

    def test_build_scorecard_gates(self):
        q = {"quiescent": True}
        comb = {
            "pin_ok": True,
            "combined_lifetime_sum_bytes": 5_500_000_000,
            "swap_peak_delta_bytes": 10_000_000,
            "sleep_wake_events": [],
        }
        books = [{
            "book": "fresh-no_notes_control-1",
            "combined_lifetime_sum_bytes": 5_200_000_000,
            "swap_peak_delta_bytes": 0,
            "cached_tiles": 0,
            "wrong": 0,
            "duplicates": 0,
            "sleep_wake_events": [],
        }]
        sc = M.build_scorecard(q, comb, books)
        self.assertTrue(sc["summary"]["all_gates_passed"])

        # Exceeding 0.250 GiB swap fails the gate
        books[0]["swap_peak_delta_bytes"] = M.SWAP_GROWTH_GATE_BYTES + 1
        sc2 = M.build_scorecard(q, comb, books)
        self.assertFalse(sc2["summary"]["all_gates_passed"])
        self.assertFalse(sc2["summary"]["gates"]["isolated_swap_le_0_250_gib"])


if __name__ == "__main__":
    unittest.main()
