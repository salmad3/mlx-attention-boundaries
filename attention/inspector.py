"""Package a verified comparison as four offline browser files."""

import json
import shutil
from pathlib import Path

from .analysis import summarize


def browser_data(studies):
    return "window.studies = " + json.dumps(studies, separators=(",", ":"), allow_nan=False) + ";\n"


def export(before, after, target):
    source = Path(__file__).resolve().parents[1] / "docs"
    data = browser_data([summarize(before), summarize(after)])
    target.mkdir(parents=True, exist_ok=False)
    for name in ("index.html", "inspector.css", "inspector.js"):
        shutil.copyfile(source / name, target / name)
    (target / "data.js").write_text(data, encoding="utf-8", newline="\n")
    return target / "index.html"
