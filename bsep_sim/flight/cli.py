# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep flight`, `bsep vehicle` and `bsep apogee` (docs/models/flight.md, docs/models/vehicle-import.md)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from bsep_sim.textio import EXAMPLES

COMMANDS = ("flight", "vehicle", "apogee")


def add_cli(sub):
    f = sub.add_parser("flight", help="fly a vehicle to apogee and down: constant thrust, an engine design with its start and shutdown, a throttle schedule or a thrust table")
    f.add_argument("flight", help="flight config YAML (configs/flight_example.yaml)")
    f.add_argument("--engine", default=None, metavar="CONFIG", help="engine config: its thrust and flows replace the engine block")
    f.add_argument("--burn", type=float, default=None, metavar="S", help="with --engine: burn time (default: that of the flight config)")
    f.add_argument("--profile", choices=["steady", "transient"], default="steady", help="with --engine: design point held, or its start, burn and shutdown profile")
    f.add_argument("--schedule", default=None, metavar="CSV", help="with --engine: throttle plan with columns t_s, pc_bar and optionally of")
    f.add_argument("--thrust", default=None, metavar="CSV", help="thrust table with columns t_s, thrust_N, mdot_ox, mdot_fuel")
    f.add_argument("--size-tanks", type=float, nargs="?", const=0.05, default=None, metavar="ULLAGE", help="set the tank lengths for the burn with this ullage share (default 0.05)")
    f.add_argument("--mode", choices=["6dof", "3dof"], default=None)
    f.add_argument("-o", "--out", default=None, metavar="CSV", help="time history")
    f.add_argument("--save", default=None, metavar="YAML", help="write the flight config that was flown")
    v = sub.add_parser("vehicle", help="read the airframe, dry mass and parachutes of an OpenRocket (.ork) or RASAero (.CDX1) file into a flight config")
    v.add_argument("file")
    v.add_argument("--base", default=None, metavar="YAML", help="flight config that gives the engine, tanks and launch (default configs/flight_example.yaml)")
    v.add_argument("-o", "--out", default=None, metavar="YAML", help="write the flight config")
    p = sub.add_parser("apogee", help="O/F, chamber pressure and area ratio for the highest apogee of a vehicle with fixed tanks")
    p.add_argument("config", help="engine config")
    p.add_argument("flight", help="flight config YAML")
    p.add_argument("--of", default=None, metavar="LO:HI")
    p.add_argument("--pc", default=None, metavar="LO:HI", help="bar")
    p.add_argument("--eps", default=None, metavar="LO:HI")
    p.add_argument("--ullage", type=float, default=0.05)
    p.add_argument("--sigma-over-rho", type=float, default=None, metavar="M2/S2", help="working stress over density of the tank wall: adds the tank mass 2 p V / (sigma / rho)")
    p.add_argument("--tank-p-over-pc", type=float, default=1.5, help="tank pressure over chamber pressure (with --sigma-over-rho)")
    p.add_argument("--full", action="store_true", help="run the cooling march and the losses for every design (slower)")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--fresh", action="store_true", help="start again. The files already in the study folder are kept in a before_ folder")
    p.add_argument("-o", "--out", default=None, help="study folder (default runs/studies/apogee_<name>)")


def load_flight(path):
    import yaml
    from bsep_sim.flight.config import FlightConfig
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(d, dict) or "body" not in d:
        raise ValueError(f"{path}: not a flight config (no top-level body)")
    try:
        return FlightConfig.model_validate(d)
    except ValueError as e:
        errs = e.errors() if hasattr(e, "errors") else []
        raise ValueError(f"{path}: " + ("; ".join(f"{'.'.join(map(str, x['loc'])) or 'config'}: {x['msg']}" for x in errs) or str(e))) from None


def _dump(cfg, path):
    import yaml
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(yaml.safe_dump(cfg.model_dump(mode="json", exclude_none=True), sort_keys=False), encoding="utf-8")
    print(f"written to {path}")


def report(f):
    s = f.summary
    print(f"apogee {s['apogee_m']:.0f} m at {s['t_apogee']:.1f} s, Mach {s['max_mach']:.2f}, max q {s['max_q_pa'] / 1e3:.0f} kPa, "
          f"max acceleration {s['max_acceleration']:.0f} m/s2, lift-off mass {s['liftoff_mass']:.2f} kg")
    if "static_margin_min" in s:
        print(f"static margin to burnout {s['static_margin_min']:.2f} to {s['static_margin_max']:.2f} calibres")
    print(f"\n{'event':34s}{'t, s':>9s}{'altitude, m':>13s}{'speed, m/s':>12s}")
    for e in f.events:
        print(f"{e['name'][:33]:34s}{e['t']:9.2f}{e['altitude']:13.1f}{e['speed']:12.1f}")
    if f.descent is not None:
        for d in f.descent.devices:
            print(f"{d['name']}: opening load {d['load']:.0f} N, descent rate at the end of its phase {d['rate']:.1f} m/s")
        print(f"landing {f.descent.landing['distance']:.0f} m from the pad")
    for d in f.dropped:
        if d["landing"] is None:
            print(f"{d['name']}: descent NOT CHECKED")
            continue
        print(f"{d['name']}: lands at {d['landing']['t']:.1f} s, {d['landing']['rate']:.1f} m/s, {d['landing']['distance']:.0f} m from the pad")
    for c in f.checks:
        lim = " to ".join(f"{x:g}" for x in (c["min"], c["max"]) if x is not None)
        word = "NOT CHECKED" if c["status"] == "not_checked" else c["status"]
        print(f"  [{word}] {c['name']}: " + (c["note"] if c["value"] is None else f"{c['value']:.2f} {c['unit']}") + (f" (limit {lim})" if lim else ""))
    for x in f.flags:
        print(f"  note: {x}")


def _flight(a):
    import numpy as np
    from bsep_sim.flight import engine_history as eh
    from bsep_sim.flight.config import never_lifted, simulate_flight, size_tanks
    cfg = load_flight(a.flight)
    if a.thrust and a.engine:
        raise ValueError("give --thrust or --engine, not both")
    if (a.schedule or a.profile != "steady") and not a.engine:
        raise ValueError("--schedule and --profile need --engine")
    flags = []
    if a.thrust or a.engine:
        if a.thrust:
            h = eh.read_thrust(a.thrust, cfg.engine.exit_area)
        else:
            from bsep_sim.engine import io
            res = eh.analysed(io.load(a.engine))
            burn = a.burn or cfg.engine.burn_time
            if a.schedule:
                h = eh.schedule(res, *eh.read_schedule(a.schedule))
            else:
                h = eh.transient(res, burn=None if res.config.transient and res.config.transient.profile == "table" else burn) if a.profile == "transient" else eh.steady(res, burn)
        flags = h.flags
        cfg = eh.apply(cfg, h, ullage=a.size_tanks)
        print(f"engine: {h.source}. Impulse {h.impulse / 1e3:.2f} kN s in vacuum, oxidiser {h.m_ox:.2f} kg, fuel {h.m_fuel:.2f} kg")
    elif a.size_tanks is not None:
        cfg = size_tanks(cfg, a.size_tanks)
    if a.size_tanks is not None:
        for n, k in (("oxidiser", cfg.ox_tank), ("fuel", cfg.fuel_tank)):
            print(f"{n} tank: {k.mass:.2f} kg, {np.pi * k.radius ** 2 * k.length * 1e3:.2f} L, {k.length * 1e3:.0f} mm long at {k.radius * 1e3:.0f} mm radius")
    if a.mode:
        cfg = cfg.model_copy(update=dict(mode=a.mode))
    f = simulate_flight(cfg)
    if stuck := never_lifted(cfg, f):
        raise ValueError(stuck)
    f.flags += flags
    report(f)
    if a.out:
        tr, dg = f.trajectory, f.diagnostics
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        with open(a.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["t_s", "east_m", "north_m", "altitude_m", "speed_m_s", "mach", "q_Pa", "mass_kg", "thrust_N"])
            for i in range(len(tr.t)):
                w.writerow([f"{x:.6g}" for x in (tr.t[i], *tr.pos[i], dg["airspeed"][i], dg["mach"][i], dg["q"][i], dg["mass"][i], dg["thrust"][i])])
        print(f"\nwritten to {a.out}")
    if a.save:
        _dump(cfg, a.save)
    # a limit that was set and not worked out counts as not met. The flutter screen without a stiffness is only reported
    return 1 if any(c["status"] == "fail" or (c["status"] != "pass" and (c["min"] is not None or c["max"] is not None)) for c in f.checks) else 0


def _vehicle(a):
    from bsep_sim.flight import vehicle_import as vi
    from bsep_sim.flight.config import FlightConfig
    imp = vi.read(a.file)
    base = load_flight(a.base or EXAMPLES / "flight_example.yaml")
    d, notes = vi.merge(imp, base.model_dump(mode="json"))
    cfg = FlightConfig.model_validate(d)
    print(f"{imp.name} ({imp.source}): {len(imp.stages)} stage(s), length {imp.stages[-1].x_aft:.3f} m, body radius {imp.nose['radius'] * 1e3:.1f} mm")
    for i, s in enumerate(imp.stages):
        m = imp.dry(i)
        print(f"  {s.name}: " + (f"dry {m[0]:.3f} kg, centre of gravity {m[1]:.3f} m from the nose, " if m else "") + f"{len(s.fins)} fin set(s), {len(s.recovery)} recovery device(s)")
    for n in notes:
        print(f"  note: {n}")
    if a.out:
        _dump(cfg, a.out)
    return 0


def _range(s, scale=1.0):
    if s is None:
        return None
    lo, _, hi = s.partition(":")
    try:
        lo, hi = float(lo) * scale, float(hi) * scale
    except ValueError:
        raise ValueError(f"range {s!r}: use LOW:HIGH") from None
    if hi <= lo:
        raise ValueError(f"range {s!r}: the high end must be above the low end")
    return lo, hi


def _apogee(a):
    from bsep_sim.engine import io
    from bsep_sim.flight import apogee as ap
    from bsep_sim.optimise import StudySpec, run_study
    from bsep_sim.optimise.study import STUDIES
    cfg, fl = io.load(a.config), load_flight(a.flight)
    par = dict(ullage=a.ullage, tank_p_over_pc=a.tank_p_over_pc, **({"sigma_over_rho": a.sigma_over_rho} if a.sigma_over_rho else {}))
    r = _range
    spec = StudySpec.model_validate(ap.study(cfg.model_dump(mode="json"), fl.model_dump(mode="json"), r(a.of), r(a.pc, 1e5), r(a.eps), params=par,
                                             method=dict(seed=a.seed), fast=not a.full, name=f"apogee_{cfg.name}"))
    prog = lambda p: print(f"  {p['done']} designs, best {-p['best']:.0f} m" if isinstance(p.get("best"), float) else f"  {p['done']} designs", file=sys.stderr) if p["done"] % 40 == 0 else None
    out = a.out or STUDIES / spec.name
    res = run_study(spec, out, fresh=a.fresh, workers=a.workers, progress=prog)
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    now = ap.evaluate(analyze(EngineConfig.model_validate(spec.base_dict())), spec.metric_params["apogee_m"])
    b = res.best
    if b is None:
        print("no design met the limits. Reasons: " + "; ".join(sorted(set(str(x) for x in res.designs["reason"] if x))[:3]))
        return 1
    print(f"{'':22s}{'this design':>14s}{'best':>14s}")
    base = {v.path: _get(spec.base_dict(), v.path) / v.scale for v in spec.variables}
    for v in spec.variables:
        end = " (end of the range)" if min(b[v.path] - v.low, v.high - b[v.path]) < 0.01 * (v.high - v.low) else ""
        print(f"{v.label[:21]:22s}{base[v.path]:14.4g}{b[v.path]:14.4g} {v.unit}{end}")
    for k, lab, u in (("apogee_m", "Apogee", "m"), ("flight_burn_s", "Burn time", "s"), ("liftoff_mass_kg", "Lift-off mass", "kg"), ("rail_exit_m_s", "Speed off the rail", "m/s")):
        print(f"{lab:22s}{now[k]:14.4g}{b.get(k + '@base', float('nan')):14.4g} {u}")
    print("\n3-DOF flight with full tanks, UNVALIDATED. " + ("" if a.sigma_over_rho else "Tank mass does not change with pressure here (--sigma-over-rho adds it)."))
    if cfg.cooling and not a.full:
        print("NOT CHECKED: whether the wall of the best design survives. This search leaves the cooling out. Put its values into the design and use `bsep run`")
    print(f"written to {out}")
    return 0


def _get(d, path):
    from bsep_sim.optimise.spec import get_path
    v = get_path(d, path)
    return float("nan") if v is None else float(v)


def cli_main(a) -> int:
    return {"flight": _flight, "vehicle": _vehicle, "apogee": _apogee}[a.cmd](a)
