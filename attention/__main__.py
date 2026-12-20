"""Measure attention on Metal or replay saved worker records offline."""

import argparse
import subprocess
from pathlib import Path

from .analysis import compare, report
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
    args = parser.parse_args()
    try:
        if args.action == "compare":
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
