"""Host-side input matching and independent reference arithmetic."""

from functools import lru_cache

import numpy as np


@lru_cache(maxsize=6)
def _bank(seed, heads, kv_heads, width):
    # Drawing full banks makes the final rows identical across lengths and
    # avoids any dependence on case order. Cast *after* the common draws.
    rng = np.random.default_rng(seed)
    return tuple(
        rng.standard_normal((1, h, n, width), dtype=np.float32)
        for h, n in ((heads, 4096), (kv_heads, 8192), (kv_heads, 8192))
    )


def inputs(seed, case):
    bank = _bank(seed, case.heads, case.kv_heads, case.width)
    dtype = np.float16 if case.precision == 2 else np.float32
    return tuple(
        x[:, :, -n:, :].astype(dtype, order="C")
        for x, n in zip(bank, (case.q, case.keys, case.keys), strict=True)
    )


def reference(case, q, k, v):
    """FP64 stable softmax on selected rows, with the last query at the last key."""
    rows = np.array(case.rows)
    query = q[:, :, rows, :].astype(np.float64)
    # Grouped heads share KV on the device. Repeat only for the CPU calculation.
    groups = case.heads // case.kv_heads
    key, value = (np.repeat(x.astype(np.float64), groups, axis=1) for x in (k, v))
    scores = (query @ key.swapaxes(-1, -2)) / np.sqrt(case.width)
    if case.variant == "causal":
        last_allowed = case.keys - case.q + rows
        scores[:, :, np.arange(case.keys) > last_allowed[:, None]] = -np.inf
    weights = np.exp(scores - scores.max(axis=-1, keepdims=True))
    return (weights / weights.sum(axis=-1, keepdims=True)) @ value


def errors(actual, target):
    if actual.shape != target.shape or not np.isfinite(actual).all():
        raise ValueError("Nonfinite or incompatible output")
    delta = actual.astype(np.float64) - target
    return {
        "max_abs": float(np.max(np.abs(delta))),
        "relative_l2": float(np.linalg.norm(delta) / np.linalg.norm(target)),
    }
