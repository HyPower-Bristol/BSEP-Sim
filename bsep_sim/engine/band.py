# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Held-out residual band on the cooling result (generic form of the study-script `residual`).

The regen march over-predicts the jacket coolant temperature rise of engines that fired (R2S 2026 blind runs).
The residuals, dT_pred/dT_meas, are read from data/validation/r2s26_*_blind.csv
through the verification registry (entry r2s26_steady): nothing is typed in here, and nothing is fitted.

Method: the engine is re-analysed with the Bartz constant multiplied by s on a grid of s (analysis.analyze gas_scale).
For each held residual k, s is chosen so that the predicted coolant rise of circuit 0 falls by k, i.e. the residual is
matched in the quantity it was measured in; the wall temperatures and structures margins are read at that s
(linear interpolation between grid points). A uniform scale along the wall is assumed; CR-171714 says Bartz
over-predicts more away from the throat, so throat values are optimistic. It is a band of what the held residuals
imply, not a correction and not an uncertainty: a design that needs the residual to survive is not supported by the
unmodified model.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

import numpy as np

SCALES = (1.0, 0.6, 0.4, 0.3, 0.2, 0.12)
from bsep_sim.props.fluids import FUEL_COOLANTS


@dataclass
class Band:
    applicable: bool
    source: str                                  # registry headline the residuals came from
    points: list = field(default_factory=list)   # one dict per grid scale
    rows: list = field(default_factory=list)     # one dict per held residual
    needed: dict | None = None                   # residual bracket needed for the structures screen to have data
    threshold: dict | None = None                # residual at which steady T_wg max reaches the tensile-data edge
    threshold_startup: dict | None = None        # the same with the start-up overshoot added (report, transient)
    flags: list = field(default_factory=list)


def tensile_edge(cfg):
    """Upper temperature of the configured tensile table (K), or None if there is no IN718 structures block."""
    if cfg.structures is None or not cfg.liner.startswith("IN718"):
        return None
    from bsep_sim.structures import allowables as al
    try:
        return float(al.range_K(cfg.structures.tensile_condition)[1])
    except ValueError:
        return None


def threshold(points, T_limit, overshoot=0.0):
    """Residual (pred/meas coolant rise) at which the steady T_wg max plus `overshoot` reaches T_limit: the gas scale
    is interpolated linearly between the two computed grid points that bracket the crossing (as the
    survival-case study scripts), and the coolant rise is read at that scale.
    Returns dict(scale, pred_over_meas, T_limit, overshoot_K, bracket) or a dict with a `note` if there is no crossing."""
    ok = sorted((p for p in points if "error" not in p), key=lambda p: p["scale"])
    target = T_limit - overshoot
    s = np.array([p["scale"] for p in ok])
    T = np.array([p.get("T_hot_max", p["T_wg_max"]) for p in ok])          # with the heat that spreads sideways in the wall, where the structures screen gives it
    dT = np.array([p["dT_coolant"] for p in ok])
    base = dict(T_limit=T_limit, overshoot_K=overshoot)
    if T[-1] <= target:
        return dict(base, scale=1.0, pred_over_meas=1.0, note="as built: no residual needed")
    if T[0] > target:
        return dict(base, scale=np.nan, pred_over_meas=np.nan,
                    note=f"beyond the grid: hot wall {T[0]:.0f} K at the lowest scale s = {s[0]:g}")
    j = int(np.nonzero(T > target)[0][0])        # first grid point above the target; j >= 1 here
    w = (target - T[j - 1]) / (T[j] - T[j - 1])
    sk = float(s[j - 1] + w * (s[j] - s[j - 1]))
    dTk = float(dT[j - 1] + w * (dT[j] - dT[j - 1]))
    return dict(base, scale=sk, pred_over_meas=float(dT[-1] / dTk),
                bracket=(float(dT[-1] / dT[j - 1]), float(dT[-1] / dT[j])), note="")


def held_residuals(root=None):
    """{team: (min, max)} of dT_pred/dT_meas over solved rows, and the registry headline."""
    from bsep_sim.validation import registry as rg
    status, head, det = rg.r2s26_steady(root or rg.ROOT)
    if status != "VALIDATED-WITH-RESIDUAL":
        return {}, f"{status}: {head}"
    return {k: (v["min"], v["max"]) for k, v in det["per_team"].items()}, head


def scale_for(cfg, ratio, tol=1e-3):
    """Gas-side scale at which the coolant temperature rise of circuit 0 is 1 / ratio of that of the design as it is: the residual matched in
    the quantity it was measured in, as in `residual_band`. Solved on this design with the IPA property table."""
    from scipy.optimize import brentq
    from bsep_sim.engine.analysis import analyze
    if not ratio >= 1.0:
        raise ValueError(f"over-prediction {ratio}: give 1 or more (predicted over measured coolant rise)")
    if cfg.cooling is None:
        raise ValueError("an over-prediction of the coolant rise needs a cooling block")
    c = cfg.model_copy(update=dict(losses=None, structures=None))

    def rise(s):
        q = analyze(c, gas_scale=s, ipa_table=True).circuits[0]
        return q["T_out"] - q["cfg"].T_in
    full = rise(1.0)
    return 1.0 if ratio == 1.0 else float(brentq(lambda s: rise(s) / full - 1.0 / ratio, 0.05, 1.0, xtol=tol, rtol=1e-6))


def over_prediction_cases(cfg, ratios):
    """Study cases for a robust optimisation: the gas side as it is, and one case for each over-prediction of the coolant rise."""
    g = (cfg.gas_side.model_dump(mode="json") if cfg.gas_side is not None else dict(scale=1.0))
    return {f"over_{k:g}x": dict(gas_side=dict(g, scale=g["scale"] * scale_for(cfg, k))) for k in sorted({1.0, *map(float, ratios)})}


def _point(cfg_dict, s):
    from bsep_sim import quiet
    quiet.known()
    from bsep_sim.engine.analysis import analyze, stations
    from bsep_sim.engine.config import EngineConfig
    try:
        res = analyze(EngineConfig.model_validate(cfg_dict), gas_scale=s)
    except Exception as e:                      # a failed grid point is reported, not hidden
        return dict(scale=s, error=f"{type(e).__name__}: {e}")
    return _from_result(res, s, stations)


def _from_result(res, s, stations=None):
    if stations is None:
        from bsep_sim.engine.analysis import stations
    c = res.circuits[0]
    st = stations(res)
    sel = (st["circuit"] == 0) & (st["leg"] == 0)
    sm = res.summary
    return dict(scale=s, dT_coolant=float(c["T_out"] - c["cfg"].T_in), T_wg_max=sm["T_wg_max"], T_hot_max=sm.get("structures_T_hot_max", sm["T_wg_max"]),
                T_wc_max=sm["T_wc_max"], q_max=sm["q_max"], structures_ok=sm.get("structures_ok", np.nan),
                min_sf_yield=sm.get("min_sf_yield", np.nan) if sm.get("structures_ok") == 1.0 else np.nan,
                max_melan_hot=sm.get("max_melan_hot", np.nan) if sm.get("structures_ok") == 1.0 else np.nan,
                x=st["x"][sel].tolist(), T_wg=st["T_wg"][sel].tolist(), T_wc=st["T_wc"][sel].tolist())


def residual_band(cfg, base=None, scales=SCALES, workers=None, root=None) -> Band:
    """cfg: EngineConfig. base: an already analysed EngineResult at scale 1 (saves one run)."""
    resid, head = held_residuals(root)
    if cfg.cooling is None:
        return Band(False, head, flags=["residual band: no cooling block"])
    if cfg.cooling[0].coolant not in FUEL_COOLANTS:
        return Band(False, head, flags=[f"residual band: held residuals are for alcohol-cooled jackets. Circuit 0 is "
                                        f"{cfg.cooling[0].coolant}"])
    if not resid:
        return Band(False, head, flags=[f"residual band: no held residuals ({head})"])
    cd = cfg.model_dump(mode="json")
    todo = [s for s in scales if not (base is not None and s == 1.0)]
    pts = [_from_result(base, 1.0)] if base is not None and 1.0 in scales else []
    if workers == 1:
        pts += [_point(cd, s) for s in todo]
    else:
        with ProcessPoolExecutor(max_workers=workers or min(len(todo), 6)) as ex:
            pts += list(ex.map(_point, [cd] * len(todo), todo))
    band = Band(True, head, points=sorted(pts, key=lambda p: p["scale"]))
    ok = [p for p in band.points if "error" not in p]
    for p in band.points:
        if "error" in p:
            band.flags.append(f"residual band: grid point s = {p['scale']:g} failed ({p['error']})")
    if not ok or ok[-1]["scale"] != 1.0:
        band.applicable = False
        band.flags.append("residual band: the model as built (s = 1) did not solve. No band")
        return band
    s = np.array([p["scale"] for p in ok])
    dT = np.array([p["dT_coolant"] for p in ok])
    frac = dT / dT[-1]
    if np.any(np.diff(frac) <= 0):
        band.flags.append("residual band: coolant rise not monotonic in the gas-side scale. Interpolation unreliable")
    prof_wg = np.array([p["T_wg"] for p in ok])
    prof_wc = np.array([p["T_wc"] for p in ok])
    factors = []
    for team, (lo, hi) in resid.items():
        factors += [(f"{team} min", lo), (f"{team} max", hi)]
    for name, k in factors:
        row = dict(residual=name, pred_over_meas=k)
        if 1.0 / k < frac[0]:
            row.update(scale=np.nan, note=f"beyond the grid (s < {s[0]:g})")
            band.rows.append(row)
            continue
        sk = float(np.interp(1.0 / k, frac, s))
        j = int(np.clip(np.searchsorted(s, sk), 1, len(s) - 1))
        w = (sk - s[j - 1]) / (s[j] - s[j - 1])
        both_ok = ok[j - 1]["structures_ok"] == 1.0 and ok[j]["structures_ok"] == 1.0
        lin = lambda key: float((1 - w) * ok[j - 1][key] + w * ok[j][key])          # noqa: E731
        row.update(scale=sk, dT_coolant=float(np.interp(sk, s, dT)), T_wg_max=lin("T_wg_max"),
                   T_wc_max=lin("T_wc_max"), q_max=lin("q_max"),
                   min_sf_yield=lin("min_sf_yield") if both_ok else np.nan,
                   max_melan_hot=lin("max_melan_hot") if both_ok else np.nan,
                   structures=("no structures block" if cfg.structures is None else "ok" if both_ok
                               else "outside material tables"),
                   T_wg=((1 - w) * prof_wg[j - 1] + w * prof_wg[j]).tolist(),
                   T_wc=((1 - w) * prof_wc[j - 1] + w * prof_wc[j]).tolist())
        band.rows.append(row)
    sok = [p["scale"] for p in ok if p["structures_ok"] == 1.0]
    if ok[-1]["structures_ok"] == 1.0:
        band.needed = dict(note="the structures screen has data at the model as built (no residual needed)")
    elif sok:
        s_hi = max(sok)
        s_lo = min(p["scale"] for p in ok if p["scale"] > s_hi)
        k = lambda sc: float(1.0 / np.interp(sc, s, frac))                           # noqa: E731
        band.needed = dict(note="residual needed for the structures screen to have data (grid bracket)",
                           pred_over_meas_from=k(s_lo), pred_over_meas_to=k(s_hi), scale_from=s_lo, scale_to=s_hi)
    elif cfg.structures is not None:
        band.needed = dict(note=f"structures screen outside the material tables at every grid scale down to "
                                f"s = {s[0]:g} (residual {1/frac[0]:.2f})")
    edge = tensile_edge(cfg)
    if edge is not None:
        band.threshold = threshold(band.points, edge)
    band.flags.append("residual band: held-out R2S 2026 residuals matched in coolant rise; uniform gas-side scale "
                      "along the wall (throat values optimistic); the band is a sensitivity range (no correction applied, no uncertainty stated)")
    return band
