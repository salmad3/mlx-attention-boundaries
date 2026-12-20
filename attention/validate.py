"""Structural and numerical guards that don't assume a particular chip's peaks."""

import math

from .design import DRAINS, PAIRED, PAIRS, PRIMERS, REPEATS, SURVEY, WARMUP, WORKERS, Case, order


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(record):
    require(type(record["keys"]) is int and type(record["q"]) is int, "Invalid shape")
    return Case(record["variant"], record["keys"], record["q"])


def accuracy(case, metrics):
    limit = 0.00002 if case.precision == 4 else 0.003
    for name in ("max_abs", "relative_l2"):
        value = metrics[name]
        require(
            type(value) in (int, float) and math.isfinite(value) and 0 <= value <= limit,
            f"{case} failed {name} guard ({value})",
        )


def memory(case, sample, primer=0):
    idle, base, peak, live, _cached, released = sample
    require(all(type(n) is int and n >= 0 for n in sample), f"{case} invalid byte counter")
    require(idle == 0 if not primer else idle >= primer * 1024, f"{case} wrong primer state")
    require(base >= case.input_bytes, f"{case} inputs missing")
    require(peak >= live >= base + case.output_bytes, f"{case} invalid peak or live level")
    require(released == base, f"{case} failed to release output")


def timing(case, row, reverse):
    pairs = row["pairs"]
    require(len(pairs) == PAIRS, f"{case} timing pair count")
    for i, (first, small, large) in enumerate(pairs):
        expected = case.q + (PAIRED.index(case) + reverse + WARMUP + i) % 2
        require(type(first) is int and first == expected, f"{case} wrong first query count")
        require(all(type(t) is int and t > 0 for t in (small, large)), f"{case} invalid timing")
    accuracy(case, row["suffix"])


def validate(runs):
    require(len(runs) == len(WORKERS), "Missing or extra workers")
    for run, (seed, reverse) in zip(runs, WORKERS, strict=True):
        require(run["seed"] == seed and run["reverse"] is reverse, "Worker identity mismatch")
        env = run["environment"]
        require(env == runs[0]["environment"], "Mixed environments")
        for name in ("device", "architecture", "macos", "python", "mlx", "numpy"):
            require(isinstance(env[name], str) and env[name].strip(), f"Missing {name}")
        require(type(env["page_bytes"]) is int and env["page_bytes"] > 0, "Invalid page size")

        for section, cases in (("timing", PAIRED), ("memory", SURVEY), ("drains", DRAINS)):
            actual = [identity(row) for row in run[section]]
            require(actual == order(cases, seed, reverse), f"Unexpected {section} shapes or order")
        for row in run["timing"]:
            timing(identity(row), row, reverse)
        for row in run["memory"]:
            case = identity(row)
            require(len(row["samples"]) == REPEATS, f"{case} memory repeats")
            for sample in row["samples"]:
                memory(case, sample)
            require(row["rows"] == case.rows, f"{case} wrong reference rows")
            accuracy(case, row["error"])
        for row in run["drains"]:
            case = identity(row)
            require(row["primer"] == 0, "Drain requires empty pool")
            memory(case, row["sample"])
            active = row["sample"][3]
            for step, kib in zip(row["steps"], DRAINS[case], strict=True):
                request, _idle, current = step
                require(all(type(n) is int and n >= 0 for n in step), "Invalid probe counter")
                require(
                    request == kib and current >= active + 1024 * kib, "Invalid probe allocation"
                )
                active = current
        expected = [(n, p) for n in (8, 9) for p in PRIMERS]
        for row, (n, p) in zip(run["primers"], order(expected, seed, reverse), strict=True):
            case = identity(row)
            require(case == Case("fast", 4096, n) and row["primer"] == p, "Wrong primer")
            require(not row["steps"], "Unexpected allocation probe")
            memory(case, row["sample"], p)
