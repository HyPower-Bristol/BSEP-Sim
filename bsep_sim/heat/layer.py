# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Thickness of the gas boundary layer along the wall and where the flow is accelerated enough to move it towards laminar (docs/models/heat-layer.md). SI units.

Thickness      the turbulent integral model of gas_integral.py on the wall temperatures of the cooling march, whatever gas side the march itself uses.
Acceleration   K = (mu/(rho u^2)) du/dx of the edge flow, and the largest K at or upstream of each place, because the layer keeps its history.
Bands          held data on heated air (docs/models/heat-laminarisation.md): below 3.3e-6 the measured heat flux is turbulent, up to 1e-5 it falls a little, above that it lies about
               midway between turbulent and laminar. Nothing switches at one value, so the wall is never called laminar here.

UNVALIDATED for combustion gas. The model has no laminar branch: in the upper bands the real layer is thinner than drawn."""
from __future__ import annotations

import numpy as np

K_LOW, K_HIGH = 3.3e-6, 1.0e-5                   # SP-8124 equation 4, and the upper band of the comparison with JPL data
BANDS = ("turbulent", "falling", "midway", "not compared")          # the last one is the wall behind the throat, where no data were compared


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
    K = acceleration_parameter(b["x"], u, b["rho_u"] / u, b["mu"])
    up = np.maximum.accumulate(np.maximum(K, 0.0))
    return dict(x=b["x"], r=b["r"], delta=b["delta"], delta_star=b["H"] * b["theta"], theta=b["theta"], re_theta=b["re_theta"], K=K, K_upstream=up, band=np.where(b["x"] > 0.0, 3, np.digitize(up, (K_LOW, K_HIGH))), wall_from=float(x[0]), wall_to=float(x[-1]))


def summary(d):
    """Numbers for the command line and the card."""
    i, conv = int(np.argmin(np.abs(d["x"]))), d["x"] <= 0.0
    k = int(np.argmax(np.where(conv, d["K"], -1.0)))
    first = [None if not (conv & (d["K_upstream"] > v)).any() else float(d["x"][np.nonzero(d["K_upstream"] > v)[0][0]]) for v in (K_LOW, K_HIGH)]
    core = float(((d["r"][i] - d["delta"][i]) / d["r"][i]) ** 2)
    return dict(delta_throat=float(d["delta"][i]), delta_max=float(d["delta"][conv].max()), delta_exit=float(d["delta"][-1]), delta_star_throat=float(d["delta_star"][i]), re_theta_throat=float(d["re_theta"][i]),
                re_theta_min=float(d["re_theta"][conv].min()), K_max=float(d["K"][k]), x_K_max=float(d["x"][k]), x_falling=first[0], x_midway=first[1], core_share_throat=core)


NOTE = ("UNVALIDATED for combustion gas. Turbulent model: where the acceleration is high the real layer is thinner and the heat flux lower than a turbulent model gives. "
        "The bands come from heated air in one nozzle")


def task(cfg, p, ctx):
    """Server task 'layer': the arrays and the summary, thinned to about 200 points."""
    from bsep_sim.server import compute
    if cfg.cooling is None:
        raise ValueError("the boundary layer needs a cooling circuit for the wall temperatures")
    ctx.progress(0.1, "gas boundary layer")
    d = along(compute.analyse_cooled(cfg)[0])
    k = max(1, len(d["x"]) // 200)
    return dict(task="layer", summary=summary(d), note=NOTE, limits=[K_LOW, K_HIGH], **{n: np.asarray(d[n])[::k].tolist() for n in ("x", "r", "delta", "delta_star", "K", "K_upstream", "band")})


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
    mm = lambda v: f"{1e3 * v:.3f} mm"          # noqa: E731
    print(f"gas boundary layer: {mm(s['delta_throat'])} thick at the throat, {mm(s['delta_max'])} at most upstream of it, {mm(s['delta_exit'])} at the exit")
    print(f"  displacement at the throat {mm(s['delta_star_throat'])}, Re_theta {s['re_theta_throat']:.0f} there and {s['re_theta_min']:.0f} at least upstream")
    print(f"  largest acceleration K = {s['K_max']:.1e} at x = {1e3 * s['x_K_max']:.1f} mm")
    for x, t in ((s["x_falling"], f"above {K_LOW:.1e}, where measured heat flux starts to fall below turbulent"), (s["x_midway"], f"above {K_HIGH:.0e}, where it lay midway between turbulent and laminar")):
        print(f"  {t}: " + ("nowhere" if x is None else f"from x = {1e3 * x:.1f} mm to the throat"))
    print(NOTE)
    if a.csv:
        keys = ("x", "r", "delta", "delta_star", "theta", "re_theta", "K", "K_upstream")
        Path(a.csv).write_text("\n".join([",".join(keys)] + [",".join(f"{v:.6g}" for v in row) for row in zip(*(d[k] for k in keys))]) + "\n", encoding="utf-8")
        print(f"wrote {a.csv}")
    if a.svg:
        from bsep_sim.report.figures import gas_layer
        Path(a.svg).write_text(str(gas_layer(d)), encoding="utf-8")
        print(f"wrote {a.svg}")
    return 0
