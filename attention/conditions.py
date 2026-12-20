"""Record only the clock and power fields, never the full system report."""

import re
import subprocess
from datetime import UTC, datetime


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
