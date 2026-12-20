import unittest
from dataclasses import replace

import numpy as np

from attention.design import PAIRED, SURVEY, Case, order
from attention.inputs import errors, inputs, reference


class InputTests(unittest.TestCase):
    def test_matched_rows_in_every_pair(self):
        for small in PAIRED:
            big = replace(small, q=small.q + 1)
            self.assertIn(small, SURVEY)
            self.assertIn(big, SURVEY)
            short = inputs(17, small)
            long = inputs(17, big)
            self.assertEqual(sum(x.nbytes for x in short), small.input_bytes)
            for a, b in zip(short, long, strict=True):
                self.assertTrue(a.flags.c_contiguous)
                np.testing.assert_array_equal(a, b[:, :, -a.shape[2] :, :])

    def test_causal_offset(self):
        # Equal logits give running means of the first 3, then all 4, values.
        case = Case("causal", 4, 2)
        q, k, v = inputs(29, case)
        q.fill(0)
        v[:] = np.array([1, 2, 3, 10])[:, None]
        y = reference(case, q, k, v)
        np.testing.assert_array_equal(y[:, :, 0], 2)
        np.testing.assert_array_equal(y[:, :, 1], 4)

    def test_grouped_heads_use_contiguous_groups(self):
        case = Case("gqa", 32, 9)
        q, k, v = inputs(29, case)
        v[:, 0], v[:, 1] = 3, -1
        y = reference(case, q, k, v)
        np.testing.assert_allclose(y[:, :4], 3)
        np.testing.assert_allclose(y[:, 4:], -1)

    def test_large_logits_keep_original_row_ids(self):
        case = Case("fast", 2, 33)
        q, k, v = inputs(29, case)
        q.fill(1000)
        k.fill(1)
        k[:, :, 1] *= -1
        q[:, :, 16] *= -1
        y = reference(case, q, k, v)
        np.testing.assert_array_equal(y, v[:, :, [0, 1, 0]])

    def test_nonfinite_and_broadcast_rejected(self):
        with self.assertRaises(ValueError):
            errors(np.array([np.nan]), np.ones(1))
        with self.assertRaises(ValueError):
            errors(np.ones(2), np.ones(1))

    def test_order_is_reversible_and_complete(self):
        for cases in (PAIRED, SURVEY):
            self.assertEqual(len(set(cases)), len(cases))
            self.assertEqual(order(cases, 29, True), order(cases, 29, False)[::-1])
