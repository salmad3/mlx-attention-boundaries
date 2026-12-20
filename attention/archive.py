"""A run contains one JSON Lines file per process with a metadata header."""

import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import mkdtemp

from .design import PAIRS, REPEATS, WARMUP, WORKERS
from .validate import validate

SECTIONS = ("timing", "memory", "drains", "primers")
PROTOCOL = {"schema": 1, "warmup": WARMUP, "pairs": PAIRS, "repeats": REPEATS}


def save_worker(path, run):
    header = {k: run[k] for k in ("seed", "reverse", "environment")}
    if "conditions" in run:
        header["conditions"] = run["conditions"]
    with path.open("x", encoding="utf-8") as stream:
        print(json.dumps({**PROTOCOL, **header}), file=stream)
        for section in SECTIONS:
            for record in run[section]:
                item = {"section": section, **record}
                print(json.dumps(item, allow_nan=False, separators=(",", ":")), file=stream)


def read_worker(path):
    with path.open(encoding="utf-8") as stream:
        run = json.loads(stream.readline())
        if any(run.get(key) != expected for key, expected in PROTOCOL.items()):
            raise ValueError(f"Different protocol in {path}")
        run.update({name: [] for name in SECTIONS})
        for line in stream:
            row = json.loads(line)
            section = row.pop("section")
            if section not in SECTIONS:
                raise ValueError(f"Unknown section {section}")
            run[section].append(row)
    return run


def fingerprint(folder):
    return {
        f.name: hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted(folder.glob("worker-*.jsonl"))
    }


def load(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    paths = [folder / f"worker-{i}.jsonl" for i in range(len(WORKERS))]
    if set(manifest) != {p.name for p in paths} or manifest != fingerprint(folder):
        raise ValueError(f"Missing, additional or modified worker files in {folder}")

    runs = [read_worker(p) for p in paths]
    validate(runs)
    return runs


def collect(target):
    """Publish a directory only after all fresh processes finish and validate."""
    if target.exists():
        raise FileExistsError(f"Choose a new directory, {target} already exists")
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise RuntimeError(
            "Recording requires Apple silicon. Use verify or compare for saved data."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, VECLIB_MAXIMUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    folder = Path(mkdtemp(prefix=f"{target.name}.incomplete-", dir=target.parent))
    try:
        for index, (seed, reverse) in enumerate(WORKERS):
            print(
                f"Worker {index + 1}/{len(WORKERS)}   seed {seed}   reverse {reverse}",
                file=sys.stderr,
            )
            raw = subprocess.check_output(
                [sys.executable, "-m", "attention.worker", str(index)], env=env
            )
            save_worker(folder / f"worker-{index}.jsonl", json.loads(raw))
        (folder / "manifest.json").write_text(json.dumps(fingerprint(folder), indent=2) + "\n")
        load(folder)
        folder.rename(target)
    except BaseException:
        print(f"Unverified records retained at {folder}", file=sys.stderr)
        raise
