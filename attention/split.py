"""Keep the output fixed. Compare nine rows in one graph with eight plus one."""

import json
import sys
from itertools import product
from time import perf_counter_ns

from .conditions import conditions
from .design import PAIRS, REPEATS, WARMUP, Case, order

KEYS = (1023, 4096, 8192)
WORKERS = tuple(product((211, 229, 241, 269), (False, True)))
ARMS = ("whole", "split")


def compare(seed, keys, reverse):
    import numpy as np

    from .inputs import errors, inputs, reference
    from .worker import measure, mx, operation, synchronize

    case = Case("fast", keys, 9)
    host = inputs(seed, case)
    args = tuple(map(mx.array, host))
    synchronize(*args)
    fast = operation(case)

    def split(q, k, v):
        head = fast(q[:, :, :8, :], k, v)
        tail = fast(q[:, :, 8:, :], k, v)
        return mx.concatenate((head, tail), axis=2)

    methods = {"whole": fast, "split": split}
    pairs = []
    for i in range(WARMUP + PAIRS):
        calls = ARMS[::-1] if (i + reverse) % 2 else ARMS
        durations = {}
        for name in calls:
            fn = methods[name]
            mx.synchronize()
            start = perf_counter_ns()
            y = fn(*args)
            mx.eval(y)
            mx.synchronize()
            durations[name] = perf_counter_ns() - start
            del y
        if i >= WARMUP:
            pairs.append([calls[0], durations["whole"], durations["split"]])

    samples = {name: [measure(fn, args)[0] for _ in range(REPEATS)] for name, fn in methods.items()}
    target = reference(case, *host)
    outputs = {name: np.asarray(fn(*args), dtype=np.float64) for name, fn in methods.items()}
    checks = {name: errors(out, target) for name, out in outputs.items()}
    checks["between"] = errors(outputs["split"], outputs["whole"])
    return {"keys": keys, "pairs": pairs, "samples": samples, "checks": checks}


def worker(index):
    from .worker import environment, mx

    if not mx.metal.is_available():
        raise RuntimeError("Metal required")
    mx.set_default_device(mx.gpu)
    seed, reverse = WORKERS[index]
    start = conditions()
    rows = [compare(seed, k, reverse) for k in order(KEYS, seed, reverse)]
    return {
        "seed": seed,
        "reverse": reverse,
        "environment": environment(),
        "start": start,
        "end": conditions(),
        "cases": rows,
    }


if __name__ == "__main__":
    print(json.dumps(worker(int(sys.argv[1])), allow_nan=False))
