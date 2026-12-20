"""Inspect literal names and buffer file sizes in four isolated Metal captures.

Run python3 scripts/capture.py on Apple silicon. Each worker deletes its trace
before returning. The file layout can change with Metal. A name in a recording
does not establish dispatch order, block count or the role of any buffer.
"""

import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

CASES = ((1023, 8), (1024, 8), (4096, 8), (4096, 9))
SEED = 42
NAMES = (
    "queries",
    "keys",
    "values",
    "sdpa_vector_2pass_2_float16_t_64",
    "partials",
    "sums",
    "maxs",
    "blocks",
    "NQ_aligned",
    "NK_aligned",
    "qL_rem",
    "kL_rem",
)


def observe(trace: Path) -> dict:
    """Read only the capture record and the sizes of MTLBuffer entries."""
    record = (trace / "capture").read_bytes()
    tokens = set(record.split(b"\0")[1:-1])
    names = [name for name in NAMES if name.encode("ascii") in tokens]
    if not names:
        raise ValueError("No recognized names in the Metal capture record")

    # Linked entries count separately. These are file lengths, never a peak estimate.
    sizes, linked = [], []
    for entry in trace.glob("MTLBuffer-*"):
        if entry.resolve(strict=True).parent != trace.resolve() or not entry.is_file():
            raise ValueError("Unexpected Metal buffer entry")
        group = linked if entry.is_symlink() else sizes
        group.append(entry.stat().st_size)
    return {
        "names": names,
        "buffer_file_bytes": sorted(sizes),
        "buffer_link_target_bytes": sorted(linked),
    }


def capture(keys: int, queries: int) -> dict:
    import mlx.core as mx
    import numpy as np

    if not mx.metal.is_available():
        raise RuntimeError("Capture requires Metal")
    mx.set_default_device(mx.gpu)
    rng = np.random.default_rng(SEED)

    def tensor(rows, length):
        x = rng.standard_normal((1, 8, rows, 64), dtype=np.float32)
        return mx.array(x[:, :, -length:, :].astype(np.float16, order="C"))

    q, k, v = tensor(9, queries), tensor(4096, keys), tensor(4096, keys)
    mx.eval(q, k, v)
    mx.synchronize()
    mx.clear_cache()
    with TemporaryDirectory() as directory:
        trace = Path(directory).resolve() / "attention.gputrace"
        mx.metal.start_capture(str(trace))
        try:
            output = mx.fast.scaled_dot_product_attention(q, k, v, scale=0.125)
            mx.eval(output)
            mx.synchronize()
        finally:
            mx.metal.stop_capture()
        return {
            "device": mx.device_info()["device_name"],
            "macos": platform.mac_ver()[0],
            "mlx": mx.__version__,
            "numpy": np.__version__,
            "python": platform.python_version(),
            "keys": keys,
            "queries": queries,
            **observe(trace),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=int, choices=range(len(CASES)), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker is not None:
        print(json.dumps(capture(*CASES[args.worker])))
        return

    records = []
    for index in range(len(CASES)):
        result = subprocess.check_output(
            [sys.executable, __file__, "--worker", str(index)],
            env={**os.environ, "MTL_CAPTURE_ENABLED": "1"},
        )
        records.append(json.loads(result))
    print(json.dumps({"seed": SEED, "captures": records}, indent=2))


if __name__ == "__main__":
    main()
