# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep heatflux` and `bsep firefilter`, and the same two jobs for the app (docs/models/inverse-heat-flux.md)."""
from __future__ import annotations

import csv
import io
from pathlib import Path

import numpy as np

CMDS = ("heatflux", "firefilter")
LEAD = 0.3                   # s before ignition that a stretch starts when none is given


def add_cli(sub):
    def common(p):
        p.add_argument("file", help="data file of a logger, read through its channel map")
        p.add_argument("--map", required=True, metavar="MAP.yaml", help="channel map, see bsep testdata")
        p.add_argument("--p-amb", type=float, default=None, help="ambient pressure of the day, bar abs")
        p.add_argument("--from", dest="start", type=float, default=None, help="start of the stretch, s")
        p.add_argument("--to", dest="stop", type=float, default=None, help="end of the stretch, s")
        p.add_argument("-o", "--out", default=None, metavar="CSV", help="write the result against time")
    p = sub.add_parser("heatflux", help="heat flux at the hot wall from thermocouples inside it (inverse conduction)")
    common(p)
    p.add_argument("--tc", action="append", required=True, metavar="NAME:DEPTH_MM[:LAG_MS]", help="thermocouple of the map, its depth from the hot wall and the time constant of its junction. Give it twice for two")
    p.add_argument("--material", required=True, help="liner condition of the materials library, for example IN718")
    p.add_argument("--radius-mm", type=float, default=None, help="hot wall radius of a round chamber (default: flat)")
    p.add_argument("--thickness-mm", type=float, default=None, help="wall thickness, needed with --far")
    p.add_argument("--far", default=None, metavar="insulated | H:T", help="far side of the wall: insulated, or the coolant's coefficient in W/(m2 K) and temperature in K. Not needed with two thermocouples")
    p.add_argument("--share", type=float, default=None, help="2 sigma of the flux over its peak that is accepted (default 0.05)")
    p = sub.add_parser("firefilter", help="flows and c* efficiency through a burn, filtered from pressure and feed readings")
    common(p)
    p.add_argument("engine", help="engine config or as-built hardware file, for the ideal c* and the injector")
    p.add_argument("--throat-mm", type=float, default=None, help="measured throat diameter (default: of the engine file)")
    p.add_argument("--injector", action="store_true", help="also use the pressures ahead of the injector with the CdA of the engine file")


def _record(path, cmap, p_amb, name=None):
    from bsep_sim.data import daq
    return daq.load(path, cmap, p_amb, name)


def _burn(rec):
    """(ignition, shutdown) that the chamber pressure shows, None where it does not."""
    from bsep_sim.data import daq
    e = {x["name"]: x["t"] for x in daq.events(rec) if x["found"]}
    get = lambda w: next((v for k, v in e.items() if k.startswith(w)), None)                                     # noqa: E731
    return get("Ignition"), get("90 %"), get("Shutdown")


def heat_flux(rec, tcs, material, *, radius=None, thickness=None, far=None, share=None, start=None, stop=None):
    """tcs: [dict(name, depth m, lag s or None)]. far: None, "insulated" or (h, T). dict for the app and the command."""
    from bsep_sim.data import inverse as iv
    for c in tcs:
        if c["name"] not in rec.tcs:
            raise ValueError(f"the map has no wall thermocouple {c['name']!r}. It has {', '.join(rec.tcs) or 'none'}")
    where = {rec.tcs[c["name"]][1] for c in tcs}
    if len(where) > 1:
        raise iv.NotDetermined("the thermocouples are at different places along the wall. One heat flux needs them one above the other")
    k, cp, rho, span = iv.material(material)
    wall = iv.Wall(k, cp, rho, thickness=thickness, radius=radius, far=far, name=material)
    ign, _, _ = _burn(rec) if "pc" in rec.si else (None, None, None)
    if start is None and ign is not None:
        start = max(float(rec.t[0]), ign - LEAD)
    names, depths = [c["name"] for c in tcs], [c["depth"] for c in tcs]
    y = [rec.tcs[n][0] for n in names]
    r = iv.solve(rec.t, y, depths, wall, lag=[c.get("lag") for c in tcs], share=share or iv.SHARE, start=start, stop=stop, k_range=span)
    hand = iv.by_hand(r, rec.t, y, depths, wall)
    flags = list(r.flags) + (["NOT CHECKED: the place of the thermocouples along the wall is not in the map"] if None in where else [])
    return dict(t=r.t, q=r.q, T_hot=r.T_hot, sigma=r.sigma, tau=r.tau, shift=r.shift, steps=r.r, dt=r.dt, noise=dict(zip([names[i] for i in np.argsort(depths)], r.noise.tolist())), peak=float(np.nanmax(r.q)), material=material, checks=[hand] if hand else [], flags=flags)


def fire_filter(rec, hw, *, throat_d=None, injector=False, start=None, stop=None):
    """dict for the app and the command. hw: engine.hardware.Hardware."""
    import math

    from bsep_sim.data import kalman
    from bsep_sim.engine.hardware import density
    o = hw.config.operating
    _, up, down = _burn(rec) if "pc" in rec.si else (None, None, None)
    start, stop = start if start is not None else up, stop if stop is not None else None if down is None else down - 0.1
    mean = lambda k: None if k not in rec.si else float(np.nanmedian(rec.si[k][(rec.t >= (start or rec.t[0])) & (rec.t <= (stop or rec.t[-1]))]))                  # noqa: E731
    cda, rho, notes = {}, {}, []
    for side, fluid, T in (("ox", o.oxidizer, mean("T_ox_delivery") or o.ox_T or 90.17), ("fuel", o.fuel, mean("T_jacket_out") if hw.config.cooling else mean("T_fuel_delivery") or o.fuel_T)):
        v, p = getattr(hw, f"cda_{side}"), mean(f"p_{side}_manifold")
        if not injector or p is None:
            continue
        if fluid == "N2O":
            notes.append("NOT CHECKED: the pressure ahead of the oxidiser injector is not used, because N2O passes the holes as two phases and the filter holds the liquid formula")
            continue
        if v is None or T is None:
            notes.append(f"NOT CHECKED: the pressure ahead of the {'oxidiser' if side == 'ox' else 'fuel'} injector is not used, because {'the engine file has no CdA' if v is None else 'the temperature ahead of it was not measured'}")
            continue
        cda[side], rho[side] = float(hw.effective_cda(side)[0]), density(fluid, T, p)
    At = float(hw.throat_area) if throat_d is None else math.pi * throat_d ** 2 / 4
    if throat_d is None:
        notes.append("NOT CHECKED: the throat of the engine file is used, no measured one is entered")
    cs = kalman.cstar_table(hw.config, rec.p_amb or 101325.0, mean("T_jacket_in") or mean("T_fuel_delivery") or o.fuel_T, o.ox_T if o.oxidizer == "N2O" else None)
    keys = ["pc", "mdot_ox", "mdot_fuel"] + (["p_ox_manifold", "p_fuel_manifold"] if injector else [])
    k = kalman.track(rec.t, {q: rec.si[q] for q in keys if q in rec.si}, At, cs, cda=cda, rho=rho, start=start, stop=stop)
    return dict(t=k.t, mdot_ox=k.x[:, 0], mdot_fuel=k.x[:, 1], eta=k.x[:, 2], sd=k.sd, tau_flow=k.tau[0], tau_eta=k.tau[1], whiteness=k.whiteness, dt=k.dt, used=sorted(cda), throat_area=At, checks=k.checks, flags=notes + k.flags)


def csv_of(rec, columns):
    """Columns [(name, array)] against time, under lines that name the source."""
    from bsep_sim.data.export import _plain
    out = io.StringIO()
    out.write(f"# file: {_plain(rec.file)}\n# sha256: {rec.sha256}\n")
    w = csv.writer(out, lineterminator="\n")
    w.writerow([n for n, _ in columns])
    for row in zip(*(v for _, v in columns)):
        w.writerow([f"{x:.7g}" for x in row])
    return out.getvalue()


def _far(text):
    if text is None or text == "insulated":
        return text
    try:
        h, T = (float(v) for v in text.split(":"))
    except ValueError:
        raise ValueError(f"--far {text!r}: give insulated, or H:T, for example 20000:330") from None
    return h, T


def cli_main(a) -> int:
    from bsep_sim.cli import _flags, _table
    from bsep_sim.data.daq_cli import read_map
    rec = _record(a.file, read_map(a.map), None if a.p_amb is None else a.p_amb * 1e5)
    if a.cmd == "heatflux":
        tcs = []
        for s in a.tc:
            p = s.rsplit(":", 2) if s.count(":") > 1 else s.rsplit(":", 1)
            try:
                tcs.append(dict(name=p[0], depth=float(p[1]) * 1e-3, lag=float(p[2]) * 1e-3 if len(p) > 2 else None))
            except (IndexError, ValueError):
                raise ValueError(f"--tc {s!r}: give NAME:DEPTH_MM or NAME:DEPTH_MM:LAG_MS") from None
        mm = lambda v: None if v is None else v * 1e-3                                                          # noqa: E731
        d = heat_flux(rec, tcs, a.material, radius=mm(a.radius_mm), thickness=mm(a.thickness_mm), far=_far(a.far), share=a.share, start=a.start, stop=a.stop)
        print(f"{rec.file}: heat flux at the hot wall, {a.material}\n")
        _table([dict(quantity="peak heat flux", value=d["peak"] / 1e6, unit="MW/m2"), dict(quantity="2 sigma from the noise of the readings", value=2 * d["sigma"] / 1e6, unit="MW/m2"),
                dict(quantity="lowest time constant that is resolved", value=1e3 * d["tau"], unit="ms"), dict(quantity="peak hot wall temperature", value=float(np.nanmax(d["T_hot"])), unit="K"), dict(quantity="future steps", value=d["steps"], unit=f"of {1e3 * d['dt']:.3g} ms")])
        cols = [("t [s]", d["t"]), ("heat flux [W/m2]", d["q"]), ("2 sigma [W/m2]", np.full(len(d["t"]), 2 * d["sigma"])), ("hot wall [K]", d["T_hot"])]
    else:
        from bsep_sim.engine.offdesign import load_hardware
        d = fire_filter(rec, load_hardware(a.engine), throat_d=None if a.throat_mm is None else a.throat_mm * 1e-3, injector=a.injector, start=a.start, stop=a.stop)
        print(f"{rec.file}: {d['t'][0]:.2f} to {d['t'][-1]:.2f} s\n")
        i = [0, len(d["t"]) // 4, len(d["t"]) // 2, 3 * len(d["t"]) // 4, -1]
        _table([dict(time_s=d["t"][j], ox_kg_s=d["mdot_ox"][j], fuel_kg_s=d["mdot_fuel"][j], eta_cstar=d["eta"][j], two_sigma=2 * d["sd"][j, 2]) for j in i])
        print(f"\nthe flows are followed with {1e3 * d['tau_flow']:.3g} ms, the efficiency with {1e3 * d['tau_eta']:.3g} ms")
        cols = [("t [s]", d["t"]), ("oxidiser flow [kg/s]", d["mdot_ox"]), ("fuel flow [kg/s]", d["mdot_fuel"]), ("c* efficiency", d["eta"]), ("2 sigma of the efficiency", 2 * d["sd"][:, 2])]
    if d["checks"]:
        print("\nchecks:")
        _table(d["checks"], ["quantity", "sim", "hand", "ratio", "method"])
    _flags(d["flags"])
    if a.out:
        Path(a.out).write_text(csv_of(rec, cols), encoding="utf-8")
        print(f"\nwritten to {a.out}")
    return 0
