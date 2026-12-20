"""Follow-up tests specified after the main study. Run separately from it."""

import gc
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from itertools import product

from .design import Case

CHECKS = tuple(product((131, 149, 167, 191), (False, True)))
REQUESTS = {
    Case("h10", 4096, 8): (1280, 40, 40),
    Case("h10", 4096, 9): (1280, 40, 40),
    Case("h6", 4096, 8): (768, 24, 24),
    Case("fast", 1025, 8): (1024, 32, 32),
}
SIZES = (24, 32, 40, 48)


def conditions():
    def pmset(*options):
        return subprocess.check_output(["/usr/bin/pmset", "-g", *options], text=True)

    source = re.search(r"'(AC Power|Battery Power|UPS Power)'", pmset("batt"))
    mode = re.search(r"^\s*powermode\s+(\d+)", pmset(), re.MULTILINE)
    return {
        "utc": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "source": source[1] if source else None,
        "power_mode": int(mode[1]) if mode else None,
    }


def worker(index):
    from .worker import allocate, clear, environment, mx, probe, timed_pair

    if not mx.metal.is_available():
        raise RuntimeError("Metal required")
    mx.set_default_device(mx.gpu)
    seed, reverse = CHECKS[index]
    start = conditions()
    gc.disable()
    try:
        timing = timed_pair(seed, Case("fast", 4096, 8), int(not reverse))
    finally:
        gc.enable()
    end = conditions()
    fresh = []
    for kib in SIZES:
        clear()
        base = mx.get_active_memory()
        buf = allocate(kib)
        fresh.append([kib, mx.get_active_memory() - base])
        del buf
    return {
        "seed": seed,
        "reverse": reverse,
        "environment": environment(),
        "start": start,
        "end": end,
        "timing": timing,
        "fresh": fresh,
        "probes": [probe(seed, c, requests=sizes) for c, sizes in REQUESTS.items()],
    }


if __name__ == "__main__":
    if len(sys.argv) == 2:
        print(json.dumps(worker(int(sys.argv[1])), allow_nan=False))
    else:
        for i in range(len(CHECKS)):
            data = subprocess.check_output([sys.executable, "-m", "attention.confirm", str(i)])
            print(data.decode().strip(), flush=True)
