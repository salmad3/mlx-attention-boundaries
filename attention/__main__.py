"""Measure attention on Metal or replay saved worker records offline."""

import argparse
import subprocess
from pathlib import Path
from statistics import median

from . import controls
from .analysis import compare, kib, medians, report
from .archive import collect, load
from .inspector import export


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("run", help="record a new study on Apple silicon")
    run.add_argument("directory", type=Path)
    verify = commands.add_parser("verify", help="check saved measurements and print a summary")
    verify.add_argument("directory", type=Path, nargs="?", default=Path("results"))
    diff = commands.add_parser("compare", help="compare two verified runs side by side")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument(
        "--inspect", type=Path, metavar="DIR", help="export an offline inspector to a new directory"
    )
    for name, help_text in (
        ("controls", "record the follow-up and split experiments"),
        ("verify-controls", "verify control files and display timing differences"),
    ):
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        if args.action in ("controls", "verify-controls"):
            if args.action == "controls":
                controls.collect(args.directory)
            checks, *splits = controls.load(args.directory)
            values = medians({"workers": [row["timing"] for row in checks]})
            print(f"Isolated nine minus eight   {median(values):+.1f} µs")
            print("Split minus whole           Peak KiB (whole → split)")
            for i, rows in enumerate(splits, 1):
                for keys in controls.split.KEYS:
                    peaks, deltas = controls.split_stats(rows, keys)
                    print(
                        f"Run {i}   {keys}   {median(deltas[None]):+7.1f} µs    {kib(peaks[0])} → {kib(peaks[1])}"
                    )
        elif args.action == "compare":
            before, after = load(args.before), load(args.after)
            compare(before, after)
            if args.inspect:
                print(export(before, after, args.inspect))
        else:
            if args.action == "run":
                collect(args.directory)
            report(load(args.directory))
    except (
        subprocess.SubprocessError,
        OSError,
        RuntimeError,
        KeyError,
        ValueError,
        TypeError,
    ) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
