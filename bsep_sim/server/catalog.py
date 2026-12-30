# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Static and file-derived catalogues: heat-load tables, metrics, standard sweeps."""
from __future__ import annotations

from bsep_sim.engine import analysis as an
from bsep_sim.textio import GAS_SIDE, TABLES

PLAIN_SCALES = (("Bartz as published", 1.0), ("2.3x case (injector / near-wall assumption)", 0.247))


def heat_loads():
    """Plain Bartz scales and every CSV in data/gas_side/ with its ratio curve (x / r_t, h / Bartz)."""
    out = [dict(label=n, scale=s, ratio_table=None, x_over_rt=None, h_ratio=None) for n, s in PLAIN_SCALES]
    withdrawn = []
    for p in sorted((TABLES / "gas_side").glob("*.csv")):
        if p.name.startswith("._"):
            continue
        rel = GAS_SIDE + p.name
        try:
            label, x, h = an.gas_side_ratio(rel)
        except ValueError as e:
            out.append(dict(label=p.stem, scale=1.0, ratio_table=rel, error=str(e)))
            continue
        row = dict(label=label, scale=1.0, ratio_table=rel, x_over_rt=x, h_ratio=h, withdrawn="withdrawn" in label.lower())
        row.update(off=an.off_points(x, h), h_smooth=an.smooth_points(x, h))
        (withdrawn if row["withdrawn"] else out).append(row)
    return out + withdrawn


METRICS = [
    # key, label, unit, tier, where in the reply
    ("isp_sl", "Sea-level Isp (CEA 1-D, delivered c*)", "s", 1, "perf.isp_sl"),
    ("isp_sl_div", "Sea-level Isp with divergence loss", "s", 1, "perf.isp_sl_div"),
    ("thrust", "Sea-level thrust", "N", 1, "perf.thrust"), ("mdot", "Total propellant flow", "kg/s", 1, "perf.mdot"),
    ("cstar", "Delivered c*", "m/s", 1, "perf.cstar"), ("tc", "Ideal chamber temperature", "K", 1, "perf.tc"),
    ("pe", "Nozzle exit pressure", "Pa", 1, "perf.pe"), ("pe_over_psep", "Exit pressure / separation pressure", "", 1, "perf.pe_over_psep"),
    ("d_t", "Throat diameter", "m", 1, "geometry.d_t"), ("l_star", "Characteristic length", "m", 1, "geometry.l_star"),
    ("length", "Injector-to-exit length", "m", 1, "geometry.length"),
    ("min_rib", "Thinnest rib, normal", "m", 1, "circuits[].printability.min_rib"),
    ("fuel_available_for_jacket", "Fuel pressure available for the jacket", "Pa", 1, "feed.fuel.available_for_jacket"),
    ("T_wg_max", "Peak hot-wall temperature", "K", 2, "summary.T_wg_max"), ("T_wc_max", "Peak coolant-side wall temperature", "K", 2, "summary.T_wc_max"),
    ("q_max", "Peak wall heat flux", "W/m2", 2, "summary.q_max"), ("jacket_dp", "Jacket pressure drop", "Pa", 2, "summary.jacket_dp"),
    ("coolant_T_out", "Coolant outlet temperature", "K", 2, "summary.coolant_T_out"), ("Q_jacket", "Heat to the coolant", "W", 2, "summary.Q_jacket"),
    ("fuel_p_margin", "Fuel pressure to spare", "Pa", 2, "summary.fuel_p_margin"), ("u_max", "Peak coolant velocity", "m/s", 2, "summary.u_max"),
    ("isp_sl_delivered", "Delivered Isp (boundary layer, kinetics)", "s", "2b", "data.delivered.isp_sl_delivered"),
]


def metrics():
    out = [dict(key=k, label=l, unit=u, tier=t, path=p) for k, l, u, t, p in METRICS]
    try:
        from bsep_sim.optimise import list_metrics
        opt = list_metrics()
    except Exception:       # noqa: BLE001 - optimiser metrics are optional
        opt = []
    return dict(live=out, optimiser=opt)


SWEEPS = [
    dict(name="of", label="Mixture ratio", values=["of", "pc", "frozen", "eps"]), dict(name="pc", label="Chamber pressure", values=["pc", "of", "eps"]),
    dict(name="eps", label="Area ratio", values=["eps", "pc", "of"]), dict(name="altitude", label="Altitude", values=["alt", "pc", "of"]),
    dict(name="lstar", label="Characteristic length", values=["l_star", "pc"]), dict(name="throat", label="Throat size", values=["thrust", "r_t", "pc"]),
    dict(name="burn", label="Burn time from tank volumes", values=["v_fuel_l", "v_ox_l", "usable", "p_tank", "T_fuel", "T_ox"]),
]
