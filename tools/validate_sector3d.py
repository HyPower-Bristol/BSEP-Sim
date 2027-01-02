# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""3-D sector (structures/sector3d.py) against CalculiX and against the 2-D wall cell, on the demo engine.

CalculiX reads the decks that the app writes and solves the same mesh with 20-node bricks. Needs ccx on the path (Debian and Ubuntu:
apt install calculix-ccx). Two stations, with the design's 30 degree helix and with straight channels.

    python tools/validate_sector3d.py            writes data/verification/sector3d_calculix.csv and sector3d_vs_2d.csv"""
from __future__ import annotations

import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim import quiet  # noqa: E402
from bsep_sim.engine import analysis, io  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.structures import sector3d as sec  # noqa: E402

OUT = ROOT / "data/verification"


def cases():
    base = io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").model_dump(mode="json")
    base.update(losses=None, transient=None)
    for helix in (30.0, 0.0):
        base["cooling"][0]["helix_deg"] = helix
        res = analysis.analyze(EngineConfig.model_validate(base))
        for x in (-0.05, -0.002):
            yield helix, res, x


def main():
    quiet.known()
    a, b = [], []
    for helix, res, x in cases():
        d = sec.solve(res, x, **sec.CHECKED)
        with tempfile.TemporaryDirectory() as tmp:
            c = sec.cross_check(d, res, tmp)
        for r in c["rows"]:
            a.append(dict(helix_deg=helix, x_mm=round(d["x"] * 1e3, 1), point=r["point"], T_K=round(r["T"], 1), T_calculix_K=round(r["T_ccx"], 1), vm_MPa=round(r["vm"] / 1e6, 1),
                          vm_calculix_MPa=round(r["vm_ccx"] / 1e6, 1), vm_ratio=round(r["vm"] / r["vm_ccx"], 4), max_displacement_difference_pct=round(100 * c["d_u_max"] / c["u_max"], 3)))
        d = sec.solve(res, x)
        for r in sec.against_2d(d, res)["rows"]:
            b.append(dict(helix_deg=helix, x_mm=round(d["x"] * 1e3, 1), quantity=r["label"], unit=r["unit"], sector=round(r["sector"], 1), cell_2d=round(r["cell"], 1),
                          ratio=round(r["sector"] / r["cell"], 4)))
    for name, rows in (("sector3d_calculix.csv", a), ("sector3d_vs_2d.csv", b)):
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, rows[0], lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(name)
        for r in rows:
            print(" ", *r.values())


if __name__ == "__main__":
    main()
