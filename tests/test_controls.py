"""Guard the fixed-work comparison independently of the main worker grid."""

import unittest
from copy import deepcopy
from pathlib import Path
from statistics import median
from unittest.mock import patch

from attention import controls


class ControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.isolated, *cls.splits = controls.load(Path("results"))

    def test_same_work_memory_and_latency(self):
        for rows, expected in zip(self.splits, (-201, -200), strict=True):
            peaks, times = controls.split_stats(rows, 4096)
            self.assertEqual(peaks, [[9 * 1024] * 2, [1174 * 1024] * 2])
            self.assertEqual(round(median(times[None])), expected)
            for arm in ("whole", "split"):
                self.assertLess(max(times[arm]), 0)
            for row in rows:
                for cell in row["cases"]:
                    if cell["keys"] == 4096:
                        self.assertLess(cell["checks"]["between"]["max_abs"], 0.000062)

    def test_missing_control_fails(self):
        with self.assertRaises(ValueError):
            controls.check_follow_up(self.isolated[:-1])
        with self.assertRaises(ValueError):
            controls.check_split(self.splits[0][1:])

    def test_order_and_errors_checked(self):
        for path, value in [
            (("pairs", 0, 0), "split"),
            (("pairs", 1, 1), 0),
            (("samples", "whole", 1, 2), 0),
            (("checks", "between", "max_abs"), float("inf")),
            (("checks", "whole", "relative_l2"), 0.5),
        ]:
            with self.subTest(path=path):
                data = deepcopy(self.splits[0])
                target = data[0]["cases"][0]
                for k in path[:-1]:
                    target = target[k]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    controls.check_split(data)

    @patch("attention.controls.WARMUP", 7)
    def test_odd_warmup_reverses_first_recorded_arm(self):
        data = deepcopy(self.splits[0])
        for row in data:
            for cell in row["cases"]:
                for pair in cell["pairs"]:
                    pair[0] = "whole" if pair[0] == "split" else "split"
        controls.check_split(data)

    def test_invalid_probe(self):
        data = deepcopy(self.isolated)
        data[0]["probes"][0]["steps"][1][0] = 1
        with self.assertRaisesRegex(ValueError, "cache probe"):
            controls.check_follow_up(data)
