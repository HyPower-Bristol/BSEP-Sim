# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Roughness curves by print angle against printed walls of another process (docs/verification/roughness-by-angle.md, which holds the plan and the limit).

    python tools/check_roughness_angle.py            writes data/validation/roughness_by_angle.csv"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.heat import roughness_orientation as ro  # noqa: E402

DATA = ROOT / "data/extracted/coolant/20210022811_LP-DED_roughness_vs_angle.csv"
OUT = ROOT / "data/validation/roughness_by_angle.csv"
FACTOR = 1.5


def compare(curve="composite"):
    """[dict(tilt, side, face_angle, measured, curve, ratio)], roughness in um."""
    xs, ras = ro.curve_points(curve)[:2]
    with DATA.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(v for v in f if not v.startswith("#")))
    out = []
    for r in rows:
        c = 1e6 * float(ro.ra_at(float(r["face_angle_deg"]), xs, ras))
        out.append(dict(tilt=float(r["tilt_deg"]), side=r["side"], face_angle=float(r["face_angle_deg"]), measured=float(r["Sa_um"]), curve=c, ratio=c / float(r["Sa_um"])))
    return out


def verdict(rows):
    """(every ratio within the factor, the same side rougher at every tilt above 0)"""
    at = {(r["tilt"], r["side"]): r for r in rows}
    tilts = sorted({r["tilt"] for r in rows if r["tilt"] > 0})
    same = all((at[t, "lower"]["curve"] > at[t, "upper"]["curve"]) == (at[t, "lower"]["measured"] > at[t, "upper"]["measured"]) for t in tilts)
    return all(1 / FACTOR <= r["ratio"] <= FACTOR for r in rows), same


def main():
    rows = compare()
    with OUT.open("w", encoding="utf-8", newline="") as f:
        f.write("# tools/check_roughness_angle.py: composite curve (laser powder bed IN718) and measured Sa of walls by laser powder directed energy deposition, um\n")
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
    for r in rows:
        print(f"{r['tilt']:4.0f} deg {r['side']:5s} face {r['face_angle']:4.0f}  measured {r['measured']:5.1f}  curve {r['curve']:5.1f} um  ratio {r['ratio']:.2f}")
    print("within a factor of 1.5: %s, same side rougher: %s" % verdict(rows))


if __name__ == "__main__":
    main()
