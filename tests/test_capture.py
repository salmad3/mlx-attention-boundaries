"""Check capture extraction without importing MLX or accessing Metal."""

import json
import sys
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import capture


class CaptureTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.trace = Path(temp.name) / "attention.gputrace"
        self.trace.mkdir()
        self.record = self.trace / "capture"

    def test_exact_tokens_only_in_capture_record(self):
        self.record.write_bytes(
            b"queries\0prefix_sums\0blocksExtra\0partials\0unrelated\0partials\0maxs"
        )
        (self.trace / "library").write_bytes(b"\0sdpa_vector_2pass_2_float16_t_64\0")
        self.assertEqual(capture.observe(self.trace)["names"], ["partials"])

    def test_unsupported_record_fails_closed(self):
        self.record.write_bytes(b"\0other\0")
        with self.assertRaisesRegex(ValueError, "No recognized names"):
            capture.observe(self.trace)

    def test_links_are_reported_separately(self):
        self.record.write_bytes(b"\0sums\0")
        buffer = self.trace / "MTLBuffer-1-0"
        buffer.write_bytes(b"ab")
        (self.trace / "MTLBuffer-2-0").symlink_to(buffer.name)
        (self.trace / "MTLBuffer-3-0").write_bytes(b"c")
        result = capture.observe(self.trace)
        self.assertEqual(result["buffer_file_bytes"], [1, 2])
        self.assertEqual(result["buffer_link_target_bytes"], [2])

    def test_link_outside_trace_is_rejected(self):
        self.record.write_bytes(b"\0sums\0")
        outside = self.trace.parent / "other"
        outside.touch()
        (self.trace / "MTLBuffer-1-0").symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "Unexpected Metal buffer"):
            capture.observe(self.trace)

    def test_one_capture_enabled_process_per_case(self):
        with (
            patch.object(sys, "argv", ["capture.py"]),
            patch.object(sys, "stdout", new_callable=StringIO) as out,
            patch.object(capture.subprocess, "check_output", return_value=b"{}") as launch,
        ):
            capture.main()
        self.assertEqual(len(json.loads(out.getvalue())["captures"]), 4)
        self.assertEqual(launch.call_count, 4)
        for i, call in enumerate(launch.call_args_list):
            self.assertEqual(call.args[0][-2:], ["--worker", str(i)])
            self.assertEqual(call.kwargs["env"]["MTL_CAPTURE_ENABLED"], "1")
