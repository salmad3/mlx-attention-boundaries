"""Aggregate paired differences within each process before combining processes."""

import json
from dataclasses import asdict, replace
from statistics import median

from .design import PAIRED
from .validate import identity


def span(values):
    values = list(values)
    return [min(values), max(values)]


def levels(samples):
    return {
        "peak": span(peak - base for _, base, peak, *_ in samples),
        "live": span(live - base for _, base, _, live, *_ in samples),
        "excess": span(peak - live for _, _, peak, live, *_ in samples),
    }


def summarize(runs):
    samples = {}
    workers = {c: [] for c in PAIRED}
    for run in runs:
        for row in run["memory"]:
            samples.setdefault(identity(row), []).extend(row["samples"])
        for row in run["timing"]:
            workers[identity(row)].append(
                {"seed": run["seed"], "reverse": run["reverse"], "pairs": row["pairs"]}
            )

    cases = []
    for case in PAIRED:
        both = (case, replace(case, q=case.q + 1))
        small, large = (levels(samples[c]) for c in both)
        memory = {key: [small[key], large[key]] for key in small}
        cases.append({**asdict(case), **memory, "workers": workers[case]})
    env = runs[0]["environment"]
    return {"device": env["device"], "mlx": env["mlx"], "cases": cases}


def medians(case, first=None):
    """One signed median in µs per process, optionally filtered by call order."""
    return [
        median(b - a for start, a, b in worker["pairs"] if first is None or start == first) / 1000
        for worker in case["workers"]
    ]


def side(case, i):
    return median(median(pair[i + 1] for pair in w["pairs"]) for w in case["workers"]) / 1000


def kib(bounds):
    return "–".join(f"{n / 1024:g}" for n in dict.fromkeys(bounds))


def label(case):
    return f"{case['variant']:<8} {case['keys']:>5}  {case['q']}→{case['q'] + 1:<2}"


def describe(case):
    peaks = "→".join(map(kib, case["peak"]))
    return f"{peaks:>17}  {median(medians(case)):+8.1f}"


def report(runs):
    data = summarize(runs)
    print(f"{data['device']}   MLX {data['mlx']}   {len(runs)} processes")
    print("Method    Keys  Q             Peak KiB     Δ µs     Range of process medians")
    for case in data["cases"]:
        low, high = span(medians(case))
        print(f"{label(case)} {describe(case)}     {low:+7.1f} to {high:+7.1f}")


def compare(before, after):
    a, b = map(summarize, (before, after))
    for name, run in (("A", before), ("B", after)):
        print(name, json.dumps(run[0]["environment"]))
    print("Method    Keys  Q           A peak KiB   A Δ µs         B peak KiB   B Δ µs")
    for left, right in zip(a["cases"], b["cases"], strict=True):
        print(f"{label(left)} {describe(left)} {describe(right)}")
