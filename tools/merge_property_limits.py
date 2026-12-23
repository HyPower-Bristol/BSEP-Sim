# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve the merge of fix/property-limits into the wiki. Delete this file once both are on main.

    git merge --no-commit origin/fix/property-limits          # stops with five conflicts
    python tools/merge_property_limits.py
    python docs/tools/reference_tables.py && mkdocs build --strict && python -m pytest tests/test_fuel_state.py tests/test_reference_pages.py
    git add -A && git commit

The wiki has to be HEAD. Three sentences that go out of date without a conflict are changed as well. It stops without writing when a file is not as expected."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HUNK = re.compile(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", re.S)

FUEL_T, FUEL_P = "field('operating.fuel_T') + '<div", "field('operating.fuel_T') + field('operating.fuel_p', { showHelp: 1 }) + '<div"
CYL42 = "The lowest life of that set is hard to read in the scan. It is 58 here and 56 in the data of that comparison."
CYL42_NEW = ("The last digit of the lowest life, cylinder 42, cannot be read with certainty in the scan. It is 58 in `data/verification/external_benchmarks` and 56 in "
             "`data/extracted/structures`, which that comparison used, and neither has been preferred.")


def swap(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"expected once: {old[:70]}")
    return text.replace(old, new)


CONFLICTS = {                                             # file: (side of the wiki, side of fix/property-limits) -> text
    "bsep_sim/web/js/p_design.js": lambda w, p: swap(w, FUEL_T, FUEL_P),
    "docs/models/nozzle-discharge.md": lambda w, p: p,
    "docs/models/propellants.md": lambda w, p: p,
    "docs/references.bib": lambda w, p: w + "}\n\n" + p,          # both sides, and the brace that closes the entry before
    "docs/verification/external-benchmarks.md": lambda w, p: swap(w, CYL42, CYL42_NEW),
}
SENTENCES = {
    "docs/models/nozzle-extension.md": ("The extension check gives no warning between the two, so read a wall above 1,033 K as **not checked** for creep and life.",
                                        "The extension check warns between the two, and the creep and life of a wall above 1,033 K read **not checked**."),
    "docs/guide/extension.md": ("The stage gives no warning between the two.", "Between the two the stage warns that the life of the wall is not known."),
    "docs/models/thermochem-cea.md": ("An engine run takes the enthalpy at 1 atm, so above about 470 K the value is that of vapour and the Isp reads up to 4 s high",
                                      "An engine run takes the enthalpy at 1 atm unless [`operating.fuel_p`](#fuel-pressure) says otherwise. Above about 470 K that is the value of "
                                      "vapour and the Isp reads up to 4 s high. The run warns"),
}


def main():
    out = {}
    try:
        for name, pick in CONFLICTS.items():
            text = (ROOT / name).read_bytes().decode()
            if len(HUNK.findall(text)) != 1:
                raise ValueError(f"{name}: expected one conflict")
            out[name] = HUNK.sub(lambda m: pick(m[1], m[2]), text)
        for name, (old, new) in SENTENCES.items():
            out[name] = swap((ROOT / name).read_bytes().decode(), old, new)
    except ValueError as e:
        sys.exit(f"nothing written: {e}")
    for name, text in out.items():
        (ROOT / name).write_bytes(text.encode())
    print("resolved " + ", ".join(out))


if __name__ == "__main__":
    main()
