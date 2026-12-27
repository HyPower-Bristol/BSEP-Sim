# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Is there a normal shock in a jet that OpenFOAM solved, and how wide is it (docs/verification/plume-cfd.md)?

Behind a normal shock the flow is slower than sound. The width is twice the largest radius below the critical speed at each station, over the exit diameter.

    python tools/normal_shock.py RUN_FOLDER [OUT.json]"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def width(x, r, speed, critical, cell, start=1.0, stop=6.0):
    """{station: width}, lengths over the exit diameter. Stations without slow flow near the axis are left out. The mixing layer round the jet is slow as well, so only slow
    points that join up with the axis count."""
    out = {}
    for c in np.arange(start, stop, 0.1):
        k = np.abs(x - c) < 0.6 * cell
        o = np.argsort(r[k])
        slow = speed[k][o] < critical
        if len(slow) and slow[0]:
            n = len(slow) if slow.all() else int(np.argmin(slow))
            out[f"{c:.1f}"] = round(2 * float(r[k][o][n - 1]), 3)
    return out


def main(folder, out=None):
    from bsep_sim.cfd import cases
    from bsep_sim.cfd import openfoam as of
    m = of.status(folder)["meta"]
    j, f, d = m["jet"], cases.field(folder, "plume"), m["d_exit"] * 1e3
    critical = (2 * j["gamma"] * j["R"] * j["T0"] / (j["gamma"] + 1)) ** 0.5
    w = width(np.array(f["x"]) / d, np.array(f["y"]) / d, np.array(f["speed"]), critical, 1 / m["cells_across"])
    if out:
        Path(out).write_text(json.dumps(w) + "\n", encoding="utf-8", newline="\n")
    print(w or "no normal shock")
    return w


if __name__ == "__main__":
    main(*sys.argv[1:3])
