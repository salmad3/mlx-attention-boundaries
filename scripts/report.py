"""Regenerate the reference figures, tables and local inspector inputs."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import median

from attention import controls
from attention.analysis import kib, levels, medians, side, span, summarize
from attention.archive import load
from attention.design import Case
from attention.inspector import browser_data
from attention.validate import identity
from scripts.figure import render


def collect_samples(runs):
    samples = defaultdict(list)
    for run in runs:
        for row in run["memory"]:
            samples[identity(row)].extend(row["samples"])
    return samples


def center(case):
    return median(medians(case))


def primary(data):
    return next(c for c in data["cases"] if identity(c) == Case("fast", 4096, 8))


def tables(groups, full, samples, splits):
    yield """# Recorded measurements

We ran the full study twice on the same inputs, then timed the primary comparison alone with new inputs. The [study design](design.md) explains how we paired the calls.

## Time added by the ninth query

For each pair, subtract the time for eight queries from the time for nine. The table reports the median of those differences in microseconds at 4,096 keys. Both full runs showed a slowdown, but the size changed substantially. We did not record power or thermal conditions for those runs, so we cannot attribute the difference to a specific cause. A and B used the same seed and opposite starting orders. Each half contains ten pairs in each order.

| Run | Pairs slower at nine | Median across processes (µs) |
| --- | ---: | ---: |"""
    for name, case in zip(("Run 1", "Run 2", "Isolated"), groups, strict=True):
        pairs = [pair for w in case["workers"] for pair in w["pairs"]]
        slower = sum(b > a for _, a, b in pairs)
        yield f"| {name} | {slower} / {len(pairs)} | {center(case):+.1f} |"
    yield """
### Differences by process

| Run | Seed | All | Eight first | Nine first | First half | Last half |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |"""
    for name, case in zip(("1", "2", "Isolated"), groups, strict=True):
        for worker in case["workers"]:
            pairs = worker["pairs"]
            parts = [
                pairs,
                *([p for p in pairs if p[0] == n] for n in (8, 9)),
                pairs[:20],
                pairs[20:],
            ]
            cells = [f"{median(b - a for _, a, b in part) / 1000:+.1f}" for part in parts]
            suffix = "B" if worker["reverse"] else "A"
            yield f"| {name} | {worker['seed']} {suffix} | " + " | ".join(cells) + " |"

    yield """
## Neighboring shapes and variants

The [variant definitions](reproduce.md#check-numerical-agreement) describe the change from the default. Times are in microseconds. For each quantity, take the median within a process, then the median across processes. The paired difference can differ from the subtraction of the two time columns. The range spans the eight process medians of paired differences.

Each peak is the increase in MLX active memory above the resident baseline in KiB. Each column summarizes 24 separate measurements with idle buffers cleared. A single value means all readings agreed before rounding. Explicit attention includes an additional two bytes in several rows.
"""
    for i, data in enumerate(full, 1):
        yield f"""### Run {i}

| Variant | Keys | Queries | Peak KiB | Smaller | Larger | Difference | Range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"""
        for c in data["cases"]:
            peaks = " → ".join(map(kib, c["peak"]))
            lo, hi = span(medians(c))
            yield (
                f"| {c['variant']} | {c['keys']:,} | {c['q']} → {c['q'] + 1} | {peaks} | "
                f"{side(c, 0):.1f} | {side(c, 1):.1f} | {center(c):+.1f} | {lo:+.1f} to {hi:+.1f} |"
            )
        yield ""
    yield """## Splitting the same nine queries

A negative difference means splitting was faster. The first two time columns summarize each arm separately. The paired difference is the median across process medians. The order columns give the range of process medians for each call order. All times are in microseconds.

| Run | Keys | Whole | Split | Difference | Whole first | Split first | Peak KiB, whole → split |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"""
    for i, rows in enumerate(splits, 1):
        for k in controls.split.KEYS:
            peaks, deltas = controls.split_stats(rows, k)
            cells = {"workers": [c for r in rows for c in r["cases"] if c["keys"] == k]}
            ranges = [f"{min(deltas[a]):+.1f} to {max(deltas[a]):+.1f}" for a in ("whole", "split")]
            yield (
                f"| {i} | {k:,} | {side(cells, 0):.1f} | {side(cells, 1):.1f} | {median(deltas[None]):+.1f} | "
                f"{ranges[0]} | {ranges[1]} | {kib(peaks[0])} → {kib(peaks[1])} |"
            )
    yield ""
    yield """## Memory sweep

Run 1, eight FP16 heads of width 64. The two implementations receive the same inputs. All sizes are in KiB. Excess is peak minus the active level while the output was live.

| Keys | Queries | Fast peak | Fast excess | Explicit peak |
| ---: | ---: | ---: | ---: | ---: |"""
    for case in sorted((c for c in samples if c.variant == "fast"), key=lambda c: (c.keys, c.q)):
        fast = levels(samples[case])
        explicit = levels(samples[Case("explicit", case.keys, case.q)])
        yield (
            f"| {case.keys:,} | {case.q:,} | {kib(fast['peak'])} | "
            f"{kib(fast['excess'])} | {kib(explicit['peak'])} |"
        )


def artifacts():
    runs = [load(Path(p)) for p in ("results", "results/repeat")]
    full = list(map(summarize, runs))
    checks, *splits = controls.load(Path("results"))
    isolated = {
        "workers": [{**r["timing"], "seed": r["seed"], "reverse": r["reverse"]} for r in checks]
    }
    groups = [*map(primary, full), isolated]
    samples = collect_samples(runs[0])
    for suffix in ("", "-mobile"):
        yield Path(f"figures/boundary{suffix}.svg"), render(samples, groups, bool(suffix))
    yield Path("docs/measurements.md"), "\n".join(tables(groups, full, samples, splits)) + "\n"
    yield Path("docs/data.js"), browser_data(full)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for path, content in artifacts():
        if args.check:
            if path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"Stale artifact: {path}")
        else:
            path.write_text(content, encoding="utf-8", newline="\n")
        print(path)
