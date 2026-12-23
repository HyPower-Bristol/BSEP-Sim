# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Thickness of the gas boundary layer along the wall and where the flow is accelerated enough to move it towards laminar (docs/models/heat-layer.md). SI units.

Thickness      the turbulent integral model of gas_integral.py on the wall temperatures of the cooling march, whatever gas side the march itself uses.
Acceleration   K of NASA SP-8124 equation 4 (heat/laminar.py), and the largest K at or upstream of each place, because the layer keeps its history.
Bands          measured over predicted heat flux of the same turbulent model on heated air (docs/models/heat-laminarisation.md), median of the stations in each band of K:
               1.13 below 3.3e-6, 0.96 up to 5e-6, 0.79 above. The first is the unsafe side. Nothing switches at one value, so the wall is never called laminar here.
Wall           the layer starts at the injector face. Outside every jacket the wall temperature is assumed (nearest cooled station, or a straight line
               between two jackets), and the layer is not drawn there.

UNVALIDATED for combustion gas. The model has no laminar branch: in the upper bands the real layer is thinner than drawn."""
from __future__ import annotations

import numpy as np

K_LOW, K_HIGH = 3.3e-6, 5.0e-6                   # SP-8124 equation 4, and a second step chosen after the comparison with the JPL data
K_DATA = (1.1e-6, 2.14e-5)                       # smallest and largest K of the 282 stations
MEASURED = (1.13, 0.96, 0.79)                    # measured over turbulent prediction in the three bands, medians of data/validation/laminarisation_jpl_TR32-415.csv
BANDS = ("below", "between", "above", "not compared")          # the last one: behind the throat, or K outside K_DATA, where no data were compared


def along(res, n=400):
    """dict of arrays along the wall of an analysed, cooled engine: x, r, delta, delta_star, theta, re_theta, K, K_upstream, band (index of BANDS)."""
    from bsep_sim.heat.gas_integral import IntegralGas
    from bsep_sim.heat.laminar import acceleration_parameter
    from bsep_sim.thermochem import cea
    cfg, con, o = res.config, res.contour, res.config.operating
    if not getattr(res, "circuits", None):
        raise ValueError("the boundary layer needs the wall temperatures of a cooling march")
    if cfg.film is not None:
        raise ValueError("the boundary layer is not calculated with film cooling: the film lies between it and the wall")
    tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    g = IntegralGas(con, res.perf.tc * o.eta_cstar ** 2, res.perf.gamma_chamber, tr.cp, tr.mu, tr.pr, res.mdot, r_curv=cfg.chamber.r1_over_rt * con.r_t, n_steps=n)
    pts = {}
    for c in res.circuits:
        for leg in c["legs"]:
            pts.update({round(float(x), 9): float(T) for x, T in zip(leg.x, leg.T_wg)})
    x = np.array(sorted(pts))
    b = g.set_wall(x, np.array([pts[v] for v in x]))
    u = b["mach"] * np.sqrt(g.gamma * 8314.462618 / res.perf.mw_chamber * b["t_static"])
    K = acceleration_parameter(b["x"], b["r"], u, b["rho_u"] / u, b["mu"])
    up = np.maximum.accumulate(np.maximum(K, 0.0))
    band = np.where((b["x"] > 0.0) | (up < K_DATA[0]) | (up > K_DATA[1]), 3, np.digitize(up, (K_LOW, K_HIGH)))
    cooled = np.zeros(len(b["x"]), bool)                           # a wall outside the span of every circuit has no temperature of its own
    for c in res.circuits:
        ends = [float(v) for leg in c["legs"] for v in (np.min(leg.x), np.max(leg.x))]
        cooled |= (b["x"] >= min(ends) - 1e-6) & (b["x"] <= max(ends) + 1e-6)
    return dict(x=b["x"], r=b["r"], delta=b["delta"], delta_star=b["H"] * b["theta"], theta=b["theta"], re_theta=b["re_theta"], K=K, K_upstream=up, band=band, cooled=cooled)


def summary(d):
    """Numbers for the command line and the card. A value on a wall without a jacket is None."""
    x, on, conv = d["x"], d["cooled"], d["x"] <= 0.0
    i, k = int(np.argmin(np.abs(x))), int(np.argmax(np.where(conv, d["K"], -1.0)))
    first = [None if not (conv & (d["K_upstream"] > v)).any() else float(x[np.nonzero(d["K_upstream"] > v)[0][0]]) for v in (K_LOW, K_HIGH)]
    at = lambda key, j: float(d[key][j]) if on[j] else None          # noqa: E731
    free = [(float(x[a]), float(x[b - 1])) for a, b in _runs(~on)]
    return dict(delta_throat=at("delta", i), delta_max=float(d["delta"][conv & on].max()) if (conv & on).any() else None, delta_exit=at("delta", -1), delta_star_throat=at("delta_star", i),
                re_theta_throat=at("re_theta", i), K_max=float(d["K"][k]), x_K_max=float(x[k]), x_above=first, measured=list(MEASURED), not_cooled=free)


def _runs(on):
    """(first, last + 1) of every stretch where `on` holds."""
    e = np.flatnonzero(np.diff(np.concatenate([[0], np.asarray(on, int), [0]])))
    return list(zip(e[::2], e[1::2]))


NOTE = ("UNVALIDATED for combustion gas. Turbulent model: where the acceleration is high the real layer is thinner and the heat flux lower than a turbulent model gives. "
        "The ratios come from heated air in one nozzle")


def task(cfg, p, ctx):
    """Server task 'layer': the arrays and the summary, thinned to about 200 points."""
    from bsep_sim.server import compute
    if cfg.cooling is None:
        raise ValueError("the boundary layer needs a cooling circuit for the wall temperatures")
    ctx.progress(0.1, "gas boundary layer")
    d = along(compute.analyse_cooled(cfg)[0])
    k = max(1, len(d["x"]) // 200)
    return dict(task="layer", summary=summary(d), note=NOTE, limits=[K_LOW, K_HIGH], **{n: np.asarray(d[n])[::k].tolist() for n in ("x", "r", "delta", "delta_star", "K", "K_upstream", "band", "cooled")})


TASKS = {"layer": task}
DESCRIPTIONS = {"layer": "thickness of the gas boundary layer along the wall and the acceleration of the flow"}


def add_cli(sub):
    p = sub.add_parser("layer", help="thickness of the gas boundary layer along the wall, and where the flow accelerates strongly (docs/models/heat-layer.md)")
    p.add_argument("config", help="design file with a cooling block")
    p.add_argument("--svg", default=None, help="write the drawing to this file")
    p.add_argument("--csv", default=None, help="write the values along the wall to this file")


def run_cli(a, cfg):
    from pathlib import Path

    from bsep_sim.engine.analysis import analyze
    d = along(analyze(cfg.model_copy(update=dict(transient=None, losses=None, structures=None))))
    s = summary(d)
    mm = lambda v: "not known" if v is None else f"{1e3 * v:.3f} mm"          # noqa: E731
    print(f"gas boundary layer: {mm(s['delta_throat'])} thick at the throat, {mm(s['delta_max'])} at most upstream of it, {mm(s['delta_exit'])} at the exit")
    if s["re_theta_throat"] is not None:
        print(f"  displacement at the throat {mm(s['delta_star_throat'])}, Re_theta {s['re_theta_throat']:.0f} there")
    for x0, x1 in s["not_cooled"]:
        print(f"  no jacket from x = {1e3 * x0:.0f} to {1e3 * x1:.0f} mm: the layer is not shown there, and its wall temperature is assumed for what lies downstream (nearest cooled station, or a straight line between two jackets)")
    print(f"  largest acceleration K = {s['K_max']:.1e} at x = {1e3 * s['x_K_max']:.1f} mm (SP-8124 equation 4)")
    print("  measured heat flux over this turbulent model on heated air, by the largest K upstream:")
    a0, a1 = s["x_above"]
    for t, x, m in ((f"{K_DATA[0]:.1e} to {K_LOW:.1e}", None, MEASURED[0]), (f"{K_LOW:.1e} to {K_HIGH:.1e}", a0, MEASURED[1]), (f"above {K_HIGH:.1e}", a1, MEASURED[2])):
        print(f"    {t:<20} {m:.2f}" + ("" if m == MEASURED[0] else ", nowhere here" if x is None else f", from x = {1e3 * x:.1f} mm on"))
    print(NOTE)
    if a.csv:
        keys = ("x", "r", "delta", "delta_star", "theta", "re_theta", "K", "K_upstream", "cooled")
        Path(a.csv).write_text("\n".join([",".join(keys)] + [",".join(f"{v:.6g}" for v in row) for row in zip(*(d[k] for k in keys))]) + "\n", encoding="utf-8")
        print(f"wrote {a.csv}")
    if a.svg:
        from bsep_sim.report.figures import gas_layer
        Path(a.svg).write_text(str(gas_layer(d)), encoding="utf-8")
        print(f"wrote {a.svg}")
    return 0
