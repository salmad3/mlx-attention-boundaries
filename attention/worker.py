"""One Metal process. Keep timing, allocator probes and CPU checks separate."""

import json
import os
import platform
import sys
from dataclasses import asdict, replace
from time import perf_counter_ns

import mlx.core as mx
import numpy as np

from .conditions import conditions
from .design import DRAINS, PAIRED, PAIRS, PRIMERS, REPEATS, SURVEY, WARMUP, WORKERS, Case, order
from .inputs import errors, inputs, reference


def synchronize(*arrays):
    mx.eval(*arrays)
    mx.synchronize()


def operation(case):
    scale = case.width**-0.5
    if case.variant == "explicit":

        def explicit(q, k, v):
            scores = (q @ k.swapaxes(-1, -2)) * scale
            return mx.softmax(scores, axis=-1, precise=True) @ v

        return explicit

    mask = "causal" if case.variant == "causal" else None

    def fast(q, k, v):
        return mx.fast.scaled_dot_product_attention(q, k, v, scale=scale, mask=mask)

    return fast


def timed_pair(seed, case, start):
    big = replace(case, q=case.q + 1)
    q, k, v = inputs(seed, big)
    short = q[:, :, 1:, :].copy()
    if not np.array_equal(short, inputs(seed, case)[0]):
        raise ValueError("Query suffix mismatch")
    a, b, key, value = map(mx.array, (short, q, k, v))
    synchronize(a, b, key, value)
    fn = operation(case)
    queries = (a, b)
    pairs = []
    for i in range(WARMUP + PAIRS):
        first = (i + start) % 2
        durations = [0, 0]
        for index in (first, 1 - first):
            query = queries[index]
            mx.synchronize()
            begin = perf_counter_ns()
            output = fn(query, key, value)
            mx.eval(output)
            mx.synchronize()
            durations[index] = perf_counter_ns() - begin
            del output
        if i >= WARMUP:
            pairs.append([case.q + first, *durations])

    # Validate the suffix using the exact resident tensors from the timing pass.
    x, y = [np.asarray(fn(query, key, value), dtype=np.float64) for query in queries]
    return {**asdict(case), "pairs": pairs, "suffix": errors(x, y[:, :, 1:, :])}


def clear():
    mx.synchronize()
    mx.clear_cache()
    if mx.get_cache_memory() != 0:
        raise RuntimeError("MLX cache did not clear")


def allocate(kib):
    # mx.zeros also creates a one-byte scalar, which would contaminate the pool.
    buffer = mx.array(np.zeros(kib * 1024, dtype=np.uint8))
    synchronize(buffer)
    return buffer


def measure(fn, args, primer=0, requests=()):
    clear()
    if primer:
        allocate(primer)
    idle = mx.get_cache_memory()
    base = mx.get_active_memory()
    mx.reset_peak_memory()
    output = fn(*args)
    synchronize(output)
    peak = mx.get_peak_memory()
    live = mx.get_active_memory()
    cached = mx.get_cache_memory()
    if output.shape != args[0].shape or output.dtype != args[0].dtype:
        raise ValueError("Unexpected output layout")

    # Keep the output and each new allocation live while probing the idle pool.
    steps = []
    held = []
    for kib in requests:
        held.append(allocate(kib))
        steps.append([kib, mx.get_cache_memory(), mx.get_active_memory()])
    del held, output
    mx.synchronize()
    released = mx.get_active_memory()
    if released != base:
        raise RuntimeError(f"Active bytes changed after release: {base} to {released}")
    return [idle, base, peak, live, cached, released], steps


def survey(seed, case):
    host = inputs(seed, case)
    clear()
    args = tuple(map(mx.array, host))
    synchronize(*args)
    fn = operation(case)
    synchronize(fn(*args))
    samples = [measure(fn, args)[0] for _ in range(REPEATS)]
    expected = reference(case, *host)
    y = np.asarray(fn(*args))
    if not np.isfinite(y).all():
        raise ValueError("Nonfinite output")
    return {
        **asdict(case),
        "samples": samples,
        "rows": case.rows,
        "error": errors(y[:, :, case.rows, :], expected),
    }


def probe(seed, case, primer=0, requests=()):
    clear()
    args = tuple(map(mx.array, inputs(seed, case)))
    synchronize(*args)
    fn = operation(case)
    synchronize(fn(*args))
    sample, steps = measure(fn, args, primer, requests)
    return {**asdict(case), "primer": primer, "sample": sample, "steps": steps}


def environment():
    info = mx.device_info()
    return {
        "device": info["device_name"],
        "architecture": info["architecture"],
        "macos": platform.mac_ver()[0],
        "python": platform.python_version(),
        "mlx": mx.__version__,
        "numpy": np.__version__,
        "page_bytes": os.sysconf("SC_PAGE_SIZE"),
    }


def run(index):
    if not mx.metal.is_available():
        raise RuntimeError("Measurement requires Apple silicon and Metal")
    mx.set_default_device(mx.gpu)
    seed, reverse = WORKERS[index]
    start = conditions()
    timing = [
        timed_pair(seed, case, (PAIRED.index(case) + reverse) % 2)
        for case in order(PAIRED, seed, reverse)
    ]
    end = conditions()
    memory = [survey(seed, case) for case in order(SURVEY, seed, reverse)]
    drains = [probe(seed, c, requests=DRAINS[c]) for c in order(DRAINS, seed, reverse)]
    primes = [
        probe(seed, Case("fast", 4096, q), primer=kib)
        for q, kib in order([(n, p) for n in (8, 9) for p in PRIMERS], seed, reverse)
    ]
    return {
        "seed": seed,
        "reverse": reverse,
        "environment": environment(),
        "conditions": {"start": start, "end": end},
        "timing": timing,
        "memory": memory,
        "drains": drains,
        "primers": primes,
    }


if __name__ == "__main__":
    json.dump(run(int(sys.argv[1])), sys.stdout, allow_nan=False)
