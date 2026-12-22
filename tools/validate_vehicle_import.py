#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cross-code check of the vehicle import, the flight and the descent against OpenRocket (docs/models/vehicle-import.md).

  python tools/validate_vehicle_import.py FILE.ork [FILE.ork ...] [-o data/validation/flight_openrocket_cross_code.csv]

An .ork file saved with its simulation data holds OpenRocket's own thrust, mass, centre of gravity, centre of pressure and altitude
against time. Each airframe is imported, given that thrust and motor mass, flown here from the same rod and wind, and the results are
put side by side. The example files used are in the OpenRocket 24.12 core library (Maven Central, info.openrocket:core) and are not kept
in this repository. This compares two codes with a common drag method, so it checks the import and the integration. It is no test of the
drag method against flights.

Used: one or two stages, a fin set of three or more, no pods. A flight counts for apogee when no recovery device opens before it."""
import argparse
import csv
import io
import sys
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsep_sim.flight import config as fc  # noqa: E402
from bsep_sim.flight import trajectory as tj  # noqa: E402
from bsep_sim.flight import vehicle_import as vi  # noqa: E402


def simulations(path):
    """Stored simulations of a file: dict(name, cond, events, col) for the branch of the top stage."""
    import xml.etree.ElementTree as ET
    raw = Path(path).read_bytes()
    root = ET.fromstring(zipfile.ZipFile(io.BytesIO(raw)).read("rocket.ork") if raw[:2] == b"PK" else raw)
    default = next((c.get("configid") for c in root.findall("rocket/motorconfiguration") if c.get("default") == "true"), None)
    for s in root.findall(".//simulation"):
        b = s.find(".//databranch")
        if b is None or not b.findall("datapoint"):
            continue
        d = np.array([[float(x) for x in p.text.split(",")] for p in b.findall("datapoint")])
        c = s.find("conditions")
        yield dict(name=s.findtext("name"), default=c.findtext("configid") == default, cond={e.tag: e.text for e in c},
                   events=[(e.get("type"), float(e.get("time"))) for e in b.findall("event")], col=dict(zip(b.get("types").split(","), d.T)))


def grain(t, F, m, x_cg, L=0.1, R=0.01):
    """(engine block, grain, propellant mass) of a motor from its thrust and mass history."""
    keep = np.concatenate([[True], np.diff(t) > 1e-9])
    t, F, m = t[keep], F[keep], np.minimum.accumulate(m[keep])
    used = m[0] - m
    tm = np.unique(np.concatenate([np.linspace(0, t[-1], 60), t]))
    md = np.maximum(np.gradient(np.interp(tm, t, used), tm), 0)
    md *= used[-1] / np.trapezoid(md, tm)
    h = dict(t=list(tm), thrust=list(np.interp(tm, t, F)), mdot_ox=list(md), mdot_fuel=list(0 * md), test_ambient_pa=101325.0, source="OpenRocket thrust curve")
    return dict(exit_area=0.0, nozzle_station=0.0, history=h), dict(mass=float(used[-1]), x_cg=x_cg, length=L, radius=R)


def run(path, mode="6dof"):
    imp = vi.read(path)
    bad = [n for n in imp.notes if "podset" in n or "parallelstage" in n or "tube fins" in n or "left out of the aero" in n]
    if bad or len(imp.stages) > 2 or not imp.stages[-1].fins:
        return [], bad or ["stages or fins outside the scope of this check"]
    rows = []
    for s in simulations(path):
        c = s["col"]
        t, M, mm, F, cg = c["Time"], c["Mass"], c["Motor mass"], c["Thrust"], c["CG location"]
        ev = s["events"]
        when = lambda k: [e for n, e in ev if n == k]
        if not s["default"] and len(imp.stages) > 1:
            continue
        dry = vi.combine([l for st in imp.stages for l in st.lumps])
        i0 = 0
        x_m = (M[i0] * cg[i0] - dry[0] * dry[1]) / mm[i0]
        base = dict(name="x", body={}, dry=[], launch=dict(rail_length=float(s["cond"]["launchrodlength"]), elevation_deg=90 - abs(float(s["cond"]["launchrodangle"])),
                                                           site_altitude=max(float(s["cond"].get("launchaltitude", 0)), 0.0)), mode=mode, allow_transonic=True, engine={})
        base["body"] = dict(roughness=0.0)
        if len(imp.stages) == 1:
            tb = max(when("burnout") or [t[F > 0][-1]])
            w = t <= tb + 1e-9
            e, g = grain(t[w], F[w], mm[w], x_m)
            base.update(engine=e, grain=g)
            cfgd, _ = vi.merge(imp, base)
            cfgd["dry"].append(dict(name="motor case", mass=float(mm[w][-1]), x_cg=x_m))
        else:
            ts = when("stageseparation")[0]
            t2 = next(x for x in sorted(when("ignition") + when("motorignition")) if x >= ts - 1e-6)
            tb1 = min(when("burnout"))
            w1 = t <= tb1
            i = int(np.searchsorted(t, ts + 0.02))
            case1 = mm[np.searchsorted(t, ts) - 1] - mm[i]
            up = mm[i]
            w2 = (t >= t2) & (t <= max(when("burnout")))
            # motor stations from the two totals: the top stage alone after separation, then the full stack
            d2 = imp.dry(0)
            x2 = (M[i] * cg[i] - d2[0] * d2[1]) / up
            x1 = (M[0] * cg[0] - dry[0] * dry[1] - up * x2) / (mm[0] - up)
            e1, g1 = grain(t[w1], F[w1], mm[w1] - up - case1, x1)
            e2, g2 = grain(t[w2] - t2, F[w2], mm[w2], x2)
            base.update(engine=e2, grain=g2, boosters=[dict(engine=e1, grain=g1, dry=[dict(mass=1.0, x_cg=1.0)], sections=[dict(length=1, radius=1)], ignition_delay=t2 - ts)])
            cfgd, _ = vi.merge(imp, base)
            cfgd["dry"].append(dict(name="motor case", mass=float(mm[w2][-1]), x_cg=x2))
            cfgd["boosters"][0]["dry"].append(dict(name="motor case", mass=float(case1), x_cg=x1))
            cfgd["boosters"][0]["separation_delay"] = ts - tb1
        cfg = fc.FlightConfig.model_validate(cfgd)
        f = fc.simulate_flight(cfg)
        q = f.summary
        z, v = c["Altitude"], c["Total velocity"]
        t_apo = t[np.argmax(z)]
        opens = [x for x in when("recoverydevicedeployment")]
        clean = not opens or min(opens) >= t_apo - 0.05
        j = int(np.argmax(v))
        rk = fc.phases(cfg)[-1].rocket
        cp = tj.static_aero(rk.aero, float(c["Mach number"][j]), 1e-4, True, True).x_cp
        row = dict(file=Path(path).stem, simulation=s["name"], dry_mass_kg=dry[0], dry_mass_or_kg=M[0] - mm[0],
                   cp_m=cp, cp_or_m=c["CP location"][j], v_max=float(np.linalg.norm(f.trajectory.vel_inertial(), axis=1).max()), v_max_or=v.max(),
                   mach_or=c["Mach number"].max(), apogee_m=q["apogee_m"], apogee_or_m=z.max(), apogee_counts=clean, wind_or=c["Wind velocity"].mean() if "Wind velocity" in c else 0.0)
        if f.descent is not None and "rate" in f.descent.devices[-1]:
            row.update(landing_rate=f.descent.landing["rate"], landing_rate_or=-c["Vertical velocity"][-3:].mean())
        rows.append(row)
    return rows, []


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("-o", "--out", default=None)
    a = ap.parse_args()
    out = []
    for f in a.files:
        try:
            r, why = run(f)
        except (ValueError, KeyError, StopIteration, IndexError) as e:
            r, why = [], [f"{type(e).__name__}: {e}"]
        for w in why:
            print(f"{Path(f).name}: not used ({w})")
        out += r
    keys = ["file", "simulation", "dry_mass_kg", "dry_mass_or_kg", "cp_m", "cp_or_m", "v_max", "v_max_or", "mach_or", "apogee_m", "apogee_or_m",
            "apogee_counts", "wind_or", "landing_rate", "landing_rate_or"]
    for r in out:
        print(f"{r['file'][:26]:26s} {r['simulation'][:22]:22s} m {r['dry_mass_kg']:.4f}/{r['dry_mass_or_kg']:.3f} cp {r['cp_m']:.3f}/{r['cp_or_m']:.3f} v {r['v_max']:.1f}/{r['v_max_or']:.1f} "
              f"M {r['mach_or']:.2f} z {r['apogee_m']:.1f}/{r['apogee_or_m']:.1f} {'' if r['apogee_counts'] else '(early opening)'} down {r.get('landing_rate', float('nan')):.2f}/{r.get('landing_rate_or', float('nan')):.2f}")
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, keys, restval="", lineterminator="\n")
            w.writeheader()
            for r in out:
                w.writerow({k: (f"{v:.5g}" if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
