"""Record and verify the isolated comparison and the fixed-work experiment."""

import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from statistics import median
from tempfile import mkdtemp

from . import confirm, split
from .analysis import levels
from .design import PAIRS, REPEATS, WARMUP, Case, order
from .validate import accuracy, identity, memory, require, timing

FILES = ("follow-up.jsonl", "split-1.jsonl", "split-2.jsonl")


def check_workers(rows, expected):
    for row, (seed, reverse) in zip(rows, expected, strict=True):
        require(row["seed"] == seed and row["reverse"] is reverse, "Unexpected control worker")
        require(row["environment"] == rows[0]["environment"], "Mixed control environments")
        start, end = [datetime.fromisoformat(row[k]["utc"]) for k in ("start", "end")]
        require(start <= end, "Invalid control timestamps")


def check_follow_up(rows):
    check_workers(rows, confirm.CHECKS)
    for row in rows:
        case = Case("fast", 4096, 8)
        require(identity(row["timing"]) == case, "Wrong isolated comparison")
        timing(case, row["timing"], row["reverse"])
        for (kib, actual), expected in zip(row["fresh"], confirm.SIZES, strict=True):
            require(kib == expected and actual >= kib * 1024, "Invalid fresh allocation")
        for probe, c in zip(row["probes"], confirm.REQUESTS, strict=True):
            require(identity(probe) == c and probe["primer"] == 0, "Unexpected probe")
            memory(c, probe["sample"])
            active = probe["sample"][3]
            for step, expected in zip(probe["steps"], confirm.REQUESTS[c], strict=True):
                size, idle, current = step
                require(
                    size == expected and 0 <= idle and current >= active + size * 1024,
                    "Invalid cache probe",
                )
                active = current


def check_split(rows):
    check_workers(rows, split.WORKERS)
    for row in rows:
        keys = order(split.KEYS, row["seed"], row["reverse"])
        for cell, k in zip(row["cases"], keys, strict=True):
            require(cell["keys"] == k, "Wrong key count")
            case = Case("fast", k, 9)
            require(len(cell["pairs"]) == PAIRS, "Wrong split pair count")
            for i, (first, whole, divided) in enumerate(cell["pairs"]):
                require(first == split.ARMS[(i + WARMUP + row["reverse"]) % 2], "Wrong split order")
                require(all(type(t) is int and t > 0 for t in (whole, divided)), "Invalid duration")
            for name in split.ARMS:
                samples = cell["samples"][name]
                require(len(samples) == REPEATS, "Missing split memory sample")
                for sample in samples:
                    memory(case, sample)
                accuracy(case, cell["checks"][name])
            accuracy(case, cell["checks"]["between"])


def split_stats(rows, keys):
    cases = [c for row in rows for c in row["cases"] if c["keys"] == keys]
    peaks = [levels([s for c in cases for s in c["samples"][arm]])["peak"] for arm in split.ARMS]
    deltas = {
        order: [
            median(b - a for f, a, b in c["pairs"] if order is None or f == order) / 1000
            for c in cases
        ]
        for order in (None, *split.ARMS)
    }
    return peaks, deltas


def fingerprint(folder):
    paths = [folder / name for name in FILES]
    if (folder / "capture.json").exists():
        paths.append(folder / "capture.json")
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def load(folder):
    manifest = json.loads((folder / "controls.json").read_text())
    require(manifest == fingerprint(folder), "Modified control files")
    groups = [[json.loads(line) for line in (folder / f).read_text().splitlines()] for f in FILES]
    check_follow_up(groups[0])
    for rows in groups[1:]:
        check_split(rows)
        require(rows[0]["environment"] == groups[0][0]["environment"], "Different devices")
    return groups


def collect(target):
    if target.exists():
        raise FileExistsError(f"Choose a new directory, {target} already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(mkdtemp(prefix=target.name + ".incomplete-", dir=target.parent))
    try:
        for name in FILES:
            module, workers = (
                ("confirm", confirm.CHECKS) if name == FILES[0] else ("split", split.WORKERS)
            )
            print(f"Recording {name}", file=sys.stderr)
            with (staging / name).open("xb") as stream:
                for index in range(len(workers)):
                    args = [sys.executable, "-m", f"attention.{module}", str(index)]
                    stream.write(subprocess.check_output(args))
        (staging / "controls.json").write_text(json.dumps(fingerprint(staging), indent=2) + "\n")
        load(staging)
        staging.rename(target)
    except BaseException:
        print(f"Unverified controls retained at {staging}", file=sys.stderr)
        raise
