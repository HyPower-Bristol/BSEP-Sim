# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Metrics a study can use as objective, constraint or record: every summary key (as `summary:<key>`) plus the derived ones
below, each with a plain-English label and unit. `available` says whether a base config can supply one."""
from __future__ import annotations

import re
from dataclasses import dataclass

G0 = 9.80665


class MetricError(ValueError):
    pass


@dataclass(frozen=True)
class Metric:
    name: str
    label: str
    unit: str
    fn: object
    needs: tuple = ()
    params: tuple = ()
    note: str = ""


class Ctx:
    def __init__(self, res, params):
        self.res, self.params, self._sec, self.closeout = res, params, {}, None

    def s(self, k):
        if k not in self.res.summary:
            raise MetricError(f"summary has no '{k}' (the config lacks the block that computes it)")
        return float(self.res.summary[k])

    def c0(self, suffix):
        k = next((k for k in self.res.summary if k.startswith("c0_") and k.endswith(suffix)), None)
        if k is None:
            raise MetricError("no cooling circuit result")
        return float(self.res.summary[k])

    def printed(self, k):
        """Lowest value of a print quantity over the whole length of every circuit (engine.print_limits.measure). The 3-D surface is made only for the
        quantities that need it, since it takes longer than a coarse march."""
        solid = k in ("rib", "channel", "roof", "closeout")
        if solid not in self._sec:
            from bsep_sim.engine.print_limits import measured
            self._sec[solid] = measured(self.res, solid, self.closeout)
        return self._sec[solid][k][0]


def _stacked(c):
    p = c.params
    return c.s("fuel_p_margin") / 1e5 - (p["dp_factor"] - 1.0) * c.c0("_dp") / 1e5 - p["manifold_bar"] - p["injector_cd_bar"]


def _chug(c):
    from bsep_sim.stability import chug
    from bsep_sim.thermochem import cea
    cfg, o, f = c.res.config, c.res.config.operating, c.res.config.feed
    nu = chug.dlncstar_dlnR(o.of, lambda of: cea.performance(o.pc, of, cfg.chamber.eps, o.ipa_dfh_source, frozen=o.frozen, fuel_T=o.fuel_T, **o.prop).cstar)
    g = chug.gains(f.dp_inj_over_pc_ox, f.dp_inj_over_pc_fuel, o.of, nu=nu)
    return 1.0 - (abs(g.A_o) + abs(g.B_f))


def _flight(name):
    def fn(c):
        from bsep_sim.flight.apogee import metric
        return metric(name)(c)
    return fn


def _isp_delivered(c):
    return c.s("isp_sl_delivered")


M = [
    Metric("thrust_N", "Sea-level thrust, ideal 1-D", "N", lambda c: c.res.thrust),
    Metric("thrust_delivered_N", "Sea-level thrust with divergence, friction and kinetic losses", "N", lambda c: c.res.mdot * G0 * c.s("isp_sl_delivered"), ("losses",)),
    Metric("isp_ideal_s", "Sea-level Isp, ideal 1-D (CEA)", "s", lambda c: c.res.isp_sl),
    Metric("isp_div_s", "Sea-level Isp with nozzle divergence loss", "s", lambda c: c.s("isp_sl_div"), ("parabola",)),
    Metric("isp_delivered_s", "Delivered sea-level Isp (divergence, friction, kinetics, c* efficiency is an input)", "s", _isp_delivered, ("losses",)),
    Metric("cstar_m_s", "Delivered c*", "m/s", lambda c: c.res.cstar),
    Metric("tc_ideal_K", "Ideal chamber temperature", "K", lambda c: c.s("tc_ideal")),
    Metric("mdot_kg_s", "Total mass flow", "kg/s", lambda c: c.res.mdot),
    Metric("mdot_fuel_kg_s", "Fuel mass flow", "kg/s", lambda c: c.res.mdot_fuel),
    Metric("mdot_ox_kg_s", "Oxidiser mass flow", "kg/s", lambda c: c.res.mdot_ox),
    Metric("mdot_fuel_margin_kg_s", "Fuel flow below the stand limit (>= 0 passes)", "kg/s", lambda c: c.res.config.feed.mdot_fuel_max - c.res.mdot_fuel, ("mdot_fuel_max",)),
    Metric("mdot_ox_margin_kg_s", "Oxidiser flow below the stand limit (>= 0 passes)", "kg/s", lambda c: c.res.config.feed.mdot_ox_max - c.res.mdot_ox, ("mdot_ox_max",)),
    Metric("r_t_mm", "Throat radius", "mm", lambda c: c.s("r_t_mm")),
    Metric("length_mm", "Engine length, injector to exit", "mm", lambda c: c.s("length_mm")),
    Metric("pe_over_psep", "Exit pressure / separation pressure (separation margin; > 1 = no separation)", "-", lambda c: c.s("pe_over_psep")),
    Metric("T_wg_max_K", "Peak hot-wall temperature", "K", lambda c: c.s("T_wg_max"), ("cooling",)),
    Metric("T_wc_max_K", "Peak coolant-side wall temperature", "K", lambda c: c.s("T_wc_max"), ("cooling",)),
    Metric("T_coolant_out_K", "Coolant outlet temperature", "K", lambda c: c.c0("_T_out"), ("cooling",)),
    Metric("q_max_MW_m2", "Peak hot-wall heat flux", "MW/m2", lambda c: c.s("q_max") / 1e6, ("cooling",)),
    Metric("Q_jacket_kW", "Heat into the coolant", "kW", lambda c: c.s("Q_jacket") / 1e3, ("cooling",)),
    Metric("u_max_m_s", "Peak coolant velocity", "m/s", lambda c: c.s("u_max"), ("cooling",)),
    Metric("jacket_dp_bar", "Jacket pressure drop", "bar", lambda c: c.c0("_dp") / 1e5, ("cooling",)),
    Metric("n_channels", "Channels at the throat", "-", lambda c: float(c.res.config.cooling[0].n_channels), ("cooling",)),
    Metric("rib_min_mm", "Minimum rib between channels (normal to the channel)", "mm", lambda c: 1e3 * c.printed("rib"), ("cooling",)),
    Metric("rib_tip_min_mm", "Minimum rib between the roof tips (normal to the channel)", "mm", lambda c: 1e3 * c.printed("rib_tip"), ("cooling",)),
    Metric("channel_min_mm", "Smallest channel dimension (normal width or height)", "mm", lambda c: 1e3 * c.printed("channel"), ("cooling",)),
    Metric("liner_min_mm", "Thinnest liner", "mm", lambda c: 1e3 * c.printed("liner"), ("cooling",)),
    Metric("roof_min_deg", "Shallowest channel roof, from horizontal as printed", "deg", lambda c: c.printed("roof"), ("cooling",)),
    Metric("closeout_mm", "Closeout thickness", "mm", lambda c: 1e3 * c.printed("closeout"), ("cooling",), ("closeout_mm",), "taken from the design by a study with print limits"),
    Metric("pressure_margin_bar", "Fuel delivery pressure to spare (model, no allowances)", "bar", lambda c: c.s("fuel_p_margin") / 1e5, ("cooling", "feed")),
    Metric("pressure_margin_stacked_bar", "Fuel delivery pressure to spare with the stacked-error allowance", "bar", _stacked, ("cooling", "feed"),
           ("dp_factor", "manifold_bar", "injector_cd_bar"), "margin - (dp_factor - 1) x jacket dP - manifold - injector Cd allowance"),
    Metric("ox_pressure_margin_bar", "Oxidiser delivery pressure to spare", "bar", lambda c: c.s("ox_p_margin") / 1e5, ("cooling", "feed")),
    Metric("chug_margin", "Chug margin: 1 - (|A_o| + |B_f|); > 0 is unconditionally stable (Wenzel-Szuch)", "-", _chug, ("feed",)),
    Metric("min_sf_yield", "Minimum yield safety factor (wall screen)", "-", lambda c: c.s("min_sf_yield"), ("cooling", "structures")),
    Metric("max_melan_hot", "Peak hot-face Melan ratio (> 1 = cyclic plasticity)", "-", lambda c: c.s("max_melan_hot"), ("cooling", "structures")),
    Metric("max_shakedown_ratio", "Peak shakedown ratio", "-", lambda c: c.s("max_shakedown_ratio"), ("cooling", "structures")),
    Metric("life_fires", "Wall life, fires (wall screen)", "-", lambda c: c.s("min_life"), ("cooling", "structures"), note="not a number where the screen gives no life"),
    Metric("apogee_m", "Apogee of the vehicle with this engine and full tanks (3-DOF)", "m", _flight("apogee_m"), (), ("flight",), "flight = a flight config"),
    Metric("flight_burn_s", "Burn time from the vehicle's tanks", "s", _flight("flight_burn_s"), (), ("flight",)),
    Metric("liftoff_mass_kg", "Lift-off mass of the vehicle", "kg", _flight("liftoff_mass_kg"), (), ("flight",)),
    Metric("rail_exit_m_s", "Speed leaving the launch rail", "m/s", _flight("rail_exit_m_s"), (), ("flight",)),
]
METRICS = {m.name: m for m in M}
SHAPE = {"n_channels", "rib_min_mm", "rib_tip_min_mm", "channel_min_mm", "liner_min_mm", "roof_min_deg", "closeout_mm"}       # of the channels alone: the march does not change them


# a summary value that is a metric above, or rests on the same model: name -> (name the checks know it by, factor to its unit). A limit on either one gets the same checks
SAME = [(re.compile(p), n, f) for p, n, f in (
    ("T_wg_max", "T_wg_max_K", 1.0), ("T_wc_max", "T_wc_max_K", 1.0), ("wall2d_T_wg_max", "wall2d_T_wg_max", 1.0), ("q_max", "q_max_MW_m2", 1e-6), (r"Q_jacket|c\d+_.*_Q", "Q_jacket_kW", 1e-3),
    (r"c\d+_.*_T_out", "T_coolant_out_K", 1.0), (r"c\d+_.*_dp", "jacket_dp_bar", 1e-5), ("u_max", "u_max_m_s", 1.0), ("fuel_p_margin", "pressure_margin_bar", 1e-5),
    ("ox_p_margin", "ox_pressure_margin_bar", 1e-5), ("fuel_p_required", "fuel_p_required", 1e-5), ("ox_p_required", "ox_p_required", 1e-5), (r"min_sf_.*|surv_.*", "min_sf_yield", 1.0),
    ("max_melan_hot", "max_melan_hot", 1.0), ("max_shakedown_ratio", "max_shakedown_ratio", 1.0), ("min_life", "life_fires", 1.0))]


def same(name):
    """-> (the name that the checks of a study know a metric by, the factor from its unit): `summary:fuel_p_margin`, in Pa, is `pressure_margin_bar`."""
    k = name.removeprefix("summary:")
    return next(((n, f) for p, n, f in SAME if p.fullmatch(k)), (name, 1.0)) if k != name else (name, 1.0)


RAW = dict(T_wg_max="T_wg_max_K", T_wc_max="T_wc_max_K", q_max="q_max_MW_m2", Q_jacket="Q_jacket_kW", u_max="u_max_m_s", fuel_p_margin="pressure_margin_bar", ox_p_margin="ox_pressure_margin_bar",
           min_sf_yield="min_sf_yield", max_melan_hot="max_melan_hot", max_shakedown_ratio="max_shakedown_ratio", min_life="life_fires")          # summary keys whose limits carry checks under the name of the metric


def get(name):
    if name in METRICS:
        return METRICS[name]
    if name.startswith("summary:"):
        k = name[8:]
        return Metric(name, f"Summary value '{k}'", "", lambda c: c.s(k))
    raise MetricError(f"metric '{name}' is not available; `list_metrics()` lists them (or use summary:<key>)")


def why_not(m, base, params):
    """Reason `m` cannot be computed for this base config, or None."""
    if m.name.startswith("summary:"):
        return None
    b = base or {}
    f = b.get("feed") or {}
    miss = [t for t, ok in (("cooling", bool(b.get("cooling"))), ("feed", bool(f)), ("losses", b.get("losses") is not None),
                            ("structures", b.get("structures") is not None and str(b.get("liner", "")).startswith("IN718")),
                            ("parabola", (b.get("chamber") or {}).get("divergent") in ("parabola", "tic", "toc") or (b.get("chamber") or {}).get("lambda_div") is not None),
                            ("mdot_fuel_max", f.get("mdot_fuel_max") is not None), ("mdot_ox_max", f.get("mdot_ox_max") is not None)) if t in m.needs and not ok]
    if miss:
        return "the config has no " + ", ".join({"cooling": "cooling block", "feed": "feed block", "losses": "losses block", "structures": "structures block with an IN718 liner",
                                                  "parabola": "bell nozzle with a divergence efficiency (parabola or MOC contour)", "mdot_fuel_max": "feed.mdot_fuel_max", "mdot_ox_max": "feed.mdot_ox_max"}[t] for t in miss)
    gap = [k for k in m.params if k not in (params.get(m.name) or {})]
    return f"needs metric_params.{m.name}: {gap}" if gap else None


def list_metrics(base=None, params=None):
    """[{name, label, unit, available, why}] for a UI picker; base is an engine config dict (None = do not check)."""
    out = [dict(name=m.name, label=m.label, unit=m.unit, note=m.note, params=list(m.params), available=(why_not(m, base, params or {}) is None) if base is not None else True,
                why=why_not(m, base, params or {}) if base is not None else None) for m in M]
    out.append(dict(name="summary:<key>", label="Any raw summary value of the analysis (see EngineResult.summary)", unit="", note="", params=[], available=True, why=None))
    return out


def compute(names, res, params):
    c = Ctx(res, {})
    if "closeout_mm" in params:
        c.closeout = 1e-3 * params["closeout_mm"]["closeout_mm"]
    out = {}
    for n in names:
        m = get(n)
        c.params = params.get(n) or {}
        v = float(m.fn(c))
        out[n] = v
    return out
