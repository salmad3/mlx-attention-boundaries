"""Specific empirical claims about the recorded M3 Max, never required of a new device."""

import json
import unittest
from datetime import datetime
from pathlib import Path
from statistics import median

from attention.analysis import medians, summarize
from attention.archive import load
from attention.confirm import CHECKS, REQUESTS
from attention.design import Case
from attention.validate import identity, memory, timing
from scripts.capture import CASES


class RecordedEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full = [load(Path(path)) for path in ("results", "results/repeat")]
        cls.checks = [
            json.loads(row) for row in Path("results/follow-up.jsonl").read_text().splitlines()
        ]

    def test_controls_and_exact_steps(self):
        for run in self.full:
            for worker in run:
                for row in worker["primers"]:
                    idle, base, peak, live, cached, _ = row["sample"]
                    size = row["primer"]
                    self.assertEqual(idle, size * 1024)
                    output = {8: {0: 8, 15: 15, 16: 8}, 9: {0: 9, 15: 15, 16: 16}}
                    self.assertEqual(live - base, 1024 * output[row["q"]][size])
                    self.assertEqual(peak - live, 1088 * 1024 if row["q"] == 8 else 0)
                    unused = 16 * 1024 if size == 16 and row["q"] == 8 else 0
                    self.assertEqual(cached, peak - live + unused)
                for row in worker["drains"]:
                    sizes = [step[0] for step in row["steps"]]
                    self.check_drain(row, sizes, row["keys"] == 1023 or row["q"] == 9)

    def check_drain(self, row, sizes, empty):
        memory(identity(row), row["sample"])
        _, base, peak, live, cached, _ = row["sample"]
        self.assertEqual(live - base, identity(row).output_bytes)
        self.assertEqual(cached, peak - live)
        self.assertEqual(cached, 0 if empty else 1024 * sum(sizes))
        for (_, left, active), size in zip(row["steps"], sizes, strict=True):
            self.assertEqual(cached - left, 0 if empty else 1024 * size)
            self.assertEqual(active - live, 1024 * size)
            live, cached = active, left
        self.assertEqual(cached, 0)

    def test_unseen_head_count_and_rounding(self):
        expected = [[1280, 48, 48], [1280, 48, 48], [768, 32, 32], [1024, 32, 32]]
        for row in self.checks:
            self.assertEqual(row["fresh"], [[24, 32768], [32, 32768], [40, 49152], [48, 49152]])
            for r, c, sizes in zip(row["probes"], REQUESTS, expected, strict=True):
                self.assertEqual(identity(r), c)
                self.assertEqual(tuple(s[0] for s in r["steps"]), REQUESTS[c])
                self.check_drain(r, sizes, c.q == 9)

    def test_timing_control(self):
        previous = None
        for row, (seed, reverse) in zip(self.checks, CHECKS, strict=True):
            self.assertEqual((row["seed"], row["reverse"]), (seed, reverse))
            self.assertEqual(row["environment"], self.full[0][0]["environment"])
            for info in (row["start"], row["end"]):
                self.assertEqual((info["source"], info["power_mode"]), ("AC Power", 2))
                now = datetime.fromisoformat(info["utc"])
                if previous:
                    self.assertGreater(now, previous)
                previous = now
            c = Case("fast", 4096, 8)
            self.assertEqual(identity(row["timing"]), c)
            timing(c, row["timing"], reverse)
            pairs = row["timing"]["pairs"]
            for subset in (pairs[:20], pairs[20:], pairs[::2], pairs[1::2]):
                self.assertGreater(median(b - a for _, a, b in subset), 0)

    def test_primary_numbers(self):
        for run, expected, positives in zip(self.full, (393, 240), (319, 316), strict=True):
            by_key = {
                c["keys"]: c
                for c in summarize(run)["cases"]
                if c["variant"] == "fast" and c["q"] == 8
            }
            for k, c in by_key.items():
                eight = (8 if k < 1024 else 552 if k == 1024 else 1096) * 1024
                self.assertEqual(c["peak"], [[eight] * 2, [9 * 1024] * 2])
            c = by_key[4096]
            self.assertEqual(round(median(medians(c))), expected)
            self.assertEqual(sum(b > a for w in c["workers"] for _, a, b in w["pairs"]), positives)
            for first in (None, 8, 9):
                self.assertGreater(min(medians(c, first)), 0)
        case = {"workers": [r["timing"] for r in self.checks]}
        self.assertEqual(round(median(medians(case))), 250)

    def test_capture_tokens(self):
        captures = json.loads(Path("results/capture.json").read_text())["captures"]
        for row, (k, q) in zip(captures, CASES, strict=True):
            self.assertEqual((row["keys"], row["queries"]), (k, q))
            if k >= 1024 and q == 8:
                self.assertTrue(
                    {"sdpa_vector_2pass_2_float16_t_64", "partials", "sums", "maxs", "blocks"}
                    <= set(row["names"])
                )
            if q == 9:
                self.assertTrue({"NQ_aligned", "NK_aligned"} <= set(row["names"]))
