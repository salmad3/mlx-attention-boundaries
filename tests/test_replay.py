"""Offline regression tests mutate copies, leaving the evidence intact."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from attention.analysis import compare, levels, medians, summarize
from attention.archive import collect, load
from attention.design import PAIRED, SURVEY, WORKERS
from attention.inspector import export
from attention.validate import validate


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = load(Path("results"))

    def test_complete_study(self):
        self.assertEqual((len(WORKERS), len(PAIRED), len(SURVEY)), (8, 16, 144))
        self.assertEqual(len(summarize(self.runs)["cases"]), len(PAIRED))

    def test_median_of_paired_differences(self):
        # Median(B) - median(A) = 0, median(B - A) = 2.
        data = {"workers": [{"pairs": [[8, 1000, 3000], [9, 3000, 5000], [8, 5000, 1000]]}]}
        self.assertEqual(medians(data), [2])
        self.assertEqual(medians(data, 8), [-1])
        self.assertEqual(medians(data, 9), [2])

    def test_excess_before_taking_ranges(self):
        samples = [[0, 10, 110, 40, 70, 10], [0, 11, 101, 51, 50, 11]]
        self.assertEqual(levels(samples), {"peak": [90, 100], "live": [30, 40], "excess": [50, 70]})

    def test_comparison_covers_all_pairs(self):
        output = io.StringIO()
        with redirect_stdout(output):
            compare(self.runs, self.runs)
        self.assertEqual(len(output.getvalue().splitlines()), len(PAIRED) + 3)

    def test_worker_order(self):
        with self.assertRaisesRegex(ValueError, "identity"):
            validate(self.runs[::-1])

    def test_missing_or_duplicated_shape(self):
        for section in ("memory", "timing", "drains"):
            run = deepcopy(self.runs[0])
            run[section][1] = run[section][0]
            with self.assertRaisesRegex(ValueError, "shapes"):
                validate([run, *self.runs[1:]])

    def test_malformed_samples(self):
        for path, value in [
            (("memory", 0, "samples", 0, 2), 0),
            (("memory", 0, "samples", 0, 5), 0),
            (("memory", 0, "error", "max_abs"), float("nan")),
            (("memory", 0, "rows"), []),
            (("timing", 0, "suffix", "relative_l2"), 1.0),
            (("timing", 0, "pairs", 1, 0), 999),
            (("timing", 0, "pairs", 0, 1), -1),
            (("timing", 0, "pairs", 0, 2), True),
            (("drains", 0, "steps", 0, 0), 123),
            (("primers", 1, "primer"), 12),
            (("environment", "mlx"), "other"),
        ]:
            with self.subTest(path=path):
                run = deepcopy(self.runs[0])
                target = run
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    validate([run, *self.runs[1:]])

    def test_manifest_fails_closed(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / "manifest.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "worker files"):
                load(Path(tmp))

    def test_export_matches_reference_and_refuses_overwrite(self):
        repeat = load(Path("results/repeat"))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "offline"
            index = export(self.runs, repeat, folder)
            self.assertEqual(index.name, "index.html")
            self.assertEqual(len(list(folder.iterdir())), 4)
            for f in folder.iterdir():
                self.assertEqual(f.read_bytes(), (Path("docs") / f.name).read_bytes())
            with self.assertRaises(FileExistsError):
                export(self.runs, repeat, folder)

    def test_failed_collection_retains_complete_workers(self):
        with (
            TemporaryDirectory() as tmp,
            patch("attention.archive.sys.platform", "darwin"),
            patch("attention.archive.platform.machine", return_value="arm64"),
            patch(
                "attention.archive.subprocess.check_output",
                side_effect=[json.dumps(self.runs[0]), RuntimeError("stopped")],
            ),
            redirect_stderr(io.StringIO()) as err,
        ):
            target = Path(tmp) / "first"
            with self.assertRaisesRegex(RuntimeError, "stopped"):
                collect(target)
            self.assertFalse(target.exists())
            (saved,) = Path(tmp).glob("first.incomplete-*/worker-0.jsonl")
            self.assertIn(str(saved.parent), err.getvalue())

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            collect(Path("results"))
