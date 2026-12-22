# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Write docs/status/index.md and the README summary from docs/status/features.csv.

    python tools/status_table.py           # rewrite both
    python tools/status_table.py --check   # exit 1 if either is out of date (CI)
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "docs/status/features.csv"
PAGE = ROOT / "docs/status/index.md"
README = ROOT / "README.md"
BEGIN, END = "<!-- status:begin -->", "<!-- status:end -->"

RANKS = {
    5: ("Validated", "Compared against measured test data, with the held residual stated."),
    4: ("Verified", "Agrees with an independent code, an exact solution or a hand calculation that was run."),
    3: ("Works, unchecked", "Implemented and runs. No independent check yet, so results are UNVALIDATED."),
    2: ("Partial", "Partly built, or its check disagrees or was withdrawn."),
    1: ("Not built", "Listed so someone can pick it up."),
}

SCALE = "\n".join(["| Rank | Name | Meaning |", "|---|---|---|"]
                  + [f"| {r} | {n} | {m} |" for r, (n, m) in RANKS.items()])

NOTE = ("The rank measures how well a result has been checked. Accuracy is a separate question. A rank-5 model can "
        "still be far off, and the notes give the residual. The regen march, for example, over-predicts coolant "
        "temperature rise by 1.3 to 3.1 times.")


def summary(d):
    t = pd.crosstab(d.group, d["rank"]).reindex(columns=[5, 4, 3, 2, 1], fill_value=0)
    lines = ["| Area | 5 | 4 | 3 | 2 | 1 |", "|---|---|---|---|---|---|"]
    lines += [f"| {g} | " + " | ".join(str(v) for v in row) + " |" for g, row in t.iterrows()]
    tot = [int((d["rank"] == r).sum()) for r in (5, 4, 3, 2, 1)]
    lines.append("| **All** | " + " | ".join(f"**{v}**" for v in tot) + " |")
    return "\n".join(lines)


def page(d):
    out = ["# Feature status", "", "Every feature has a validation rank from 1 to 5.", "", SCALE, "", NOTE, "",
           "Ranks are kept in `docs/status/features.csv`. A rank of 4 or 5 must name its evidence there "
           "(a `bsep verify` registry check, a test, or a hand calculation), and CI checks that it does.", "",
           "## Summary", "", summary(d), ""]
    for g, rows in d.groupby("group", sort=False):
        out += [f"## {g}", "", "| Id | Feature | Rank | Evidence | Notes |", "|---|---|---|---|---|"]
        for r in rows.itertuples():
            ev = "" if pd.isna(r.evidence) else r.evidence.replace("; ", "<br>")
            notes = "" if pd.isna(r.notes) else r.notes
            out.append(f"| {r.id} | {r.feature.replace('|', '/')} | {r.rank} {RANKS[r.rank][0]} | {ev} | "
                       f"{notes.replace('|', '/')} |")
        out.append("")
    return "\n".join(out)


def readme_block(d):
    return "\n".join([BEGIN, "## Feature status", "",
                      "Every feature carries a validation rank from 1 to 5. Full list: [docs/status](docs/status/index.md).",
                      "", SCALE, "", NOTE, "", summary(d), END])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    d = pd.read_csv(CSV)
    new_page = page(d)
    text = README.read_text(encoding="utf-8")
    i, j = text.find(BEGIN), text.find(END)
    if i < 0 or j < 0:
        sys.exit(f"README.md needs the markers {BEGIN} and {END}")
    new_readme = text[:i] + readme_block(d) + text[j + len(END):]
    if a.check:
        stale = [p.name for p, new in ((PAGE, new_page), (README, new_readme)) if not p.exists() or p.read_text(encoding="utf-8") != new]
        if stale:
            sys.exit(f"out of date: {', '.join(stale)}; run python tools/status_table.py")
        return 0
    PAGE.write_text(new_page, encoding="utf-8")
    README.write_text(new_readme, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
