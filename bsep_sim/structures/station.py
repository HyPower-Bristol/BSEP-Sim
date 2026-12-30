# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-station structural margins for a design study: couples a heat.regen march to chamber_wall.py (elastic yield
screen) and life.py (CR-165585 ligament ratcheting + universal-slopes fatigue).

STATUS (carried on every returned row): UNVALIDATED for IN718 chambers.
  - temperatures: regen march is verified, not validated (docs/models/regen-cooling.md)
  - yield screen: closed-form statics/beam theory, verified analytically; no IN718 chamber strain/stress data exist
  - life: CR-165585 procedure was calibrated on Cu alloys; N_T = 750 n^1.25 and n = 0.2((Su-Sy)/Sy)^0.6 are copper
    correlations; creep (CR-168261) is not modelled; universal slopes validated on wrought IN718 at 300 K only
    (tools/validate_structures_mus_in718.py); wrought properties are used unless a LPBF condition is requested, and the
    LPBF conditions have no reduction of area (RA must then be supplied by the caller and is the caller's number).

Cycle definition (stated assumption, not a published constant): state A = uniform temperature T_start (pre-fire soak,
both ligament and closeout); state B = steady firing: ligament mean temperature T_i = (T_wg + T_wc)/2 from the march,
closeout/jacket temperature T_o = bulk coolant temperature T_b (option 'bulk') or a caller-supplied callable
T_o(x). The mismatch strain range is eps_th(T_i) - eps_th(T_o) with eps_th from allowables.thermal_strain (CR-165585
eq 21 bracket, max minus min with min = 0 for a single material and uniform start). The start-up chilldown overshoot
of CR-165585 Fig. 3 (transient, ligament colder than closeout) is not represented; the published A_bar = 0.35
closeout-temperature ratio (eq 24) is specific to that chamber and is not used.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import allowables as al
from . import chamber_wall as cw
from . import life as lf


@dataclass
class StationMargin:
    x: float
    T_wg: float
    T_wc: float
    dp: float
    stress: cw.WallStress
    sf_yield: float
    sf_yield_tube: float
    sf_rib: float
    eps_mismatch: float
    shakedown_ratio: float          # eps_mismatch / ((Sy_max+Sy_min)/E); > 1: plastic cycling (CR-165585 eq 21)
    ligament: lf.LigamentResult | None
    life_cycles: float
    life_mode: str
    life_extrapolated: bool         # outside the 61..1.7e5 cycle span of the universal-slopes validation data
    status: str = "UNVALIDATED (IN718 chamber)"


MUS_SPAN = (61.0, 167720.0)         # cycles spanned by the NASA TN D-7532 IN718 data used for validation


def assess_stations(res, channels, contour, p_gas, *, T_start=al.T_REF, closeout="bulk",
                    tensile_condition="wrought_SM_T19", modulus_condition="wrought_SM_T4", RA_pct=None,
                    required_cycles=None, allow_extrapolation=False, expansion_condition="wrought_SM_T5",
                    skip_life_without_ra=False, t_closeout=None, T_hot=None):
    """Margins at every station of a regen.march StationResult.

    res        StationResult (x, T_wg, T_wc, T_b, p [coolant, Pa]); x in march order
    channels   regen.Channels; section(x, r) supplies width (ligament span), height, liner t, land (rib width)
    contour    geometry.contour.Contour (radius(x))
    p_gas      float, callable x -> Pa, or array aligned with res.x
    closeout   'bulk' (T_o = T_b) or callable x -> K
    RA_pct     reduction of area [percent] to use for universal slopes if the tensile condition has none
    skip_life_without_ra  if the tensile condition has no RA and none is passed: compute yield and shakedown, and
               report life as NaN (LCF not assessable) instead of raising
    t_closeout closeout thickness [m]: adds the closeout-restraint membrane to the yield screen (chamber_wall.py);
               None leaves it out (non-conservative at the hot face)
    T_hot      hottest metal of the hot face at each station of res [K], from the 2-D wall section (engine.analysis.hot_faces). It replaces
               the march's T_wg, which leaves out the heat that spreads sideways. None: the march's T_wg
    Returns list[StationMargin]. Raises outside any property table unless allow_extrapolation, with the x of the
    station that lies furthest outside."""
    rows = []
    n = len(res.x)
    pg = np.broadcast_to(np.asarray(p_gas, float), (n,)) if not callable(p_gas) else np.array([p_gas(x) for x in res.x])
    ae, failed = allow_extrapolation, []
    for i in range(n):
        x = res.x[i]
        try:
            r = float(contour.radius(x))
            w_n, h, t, pitch, land, area, dh = channels.section(x, r)
            Twg, Twc = res.T_wg[i] if T_hot is None else float(T_hot[i]), res.T_wc[i]
            To = res.T_b[i] if closeout == "bulk" else float(closeout(x))
            Ti = 0.5 * (Twg + Twc)
            ws = cw.wall_stress(p_coolant=res.p[i], p_gas=pg[i], T_wg=Twg, T_wc=Twc, t=t, ell=w_n, w=land, r=r,
                                T_closeout=To, T_start=T_start, tensile_condition=tensile_condition,
                                modulus_condition=modulus_condition, allow_extrapolation=ae,
                                expansion_condition=expansion_condition, t_closeout=t_closeout, h=h)
            E, nu = ws.E, ws.nu
            ts = lambda T: al.thermal_strain(T, ae, expansion_condition)  # noqa: E731
            eps_mm = abs(ts(Ti) - ts(To))
            ten_i = al.tensile(Ti, tensile_condition, ae)
            Sy_max = ten_i["Sy"]
            Sy_min = al.yield_strength(T_start, tensile_condition, ae)
            shake = eps_mm / ((Sy_max + Sy_min) / E)
            alpha_lig = (ts(Ti) - ts(T_start)) / (Ti - T_start) \
                if abs(Ti - T_start) > 1.0 else al.mean_cte(Ti, ae, expansion_condition)
            ra = ten_i["RA_pct"] if ten_i["RA_pct"] is not None else RA_pct
            if ra is None and skip_life_without_ra:
                rows.append(StationMargin(x, Twg, Twc, res.p[i] - pg[i], ws, ws.sf_yield, ws.sf_yield_tube, ws.sf_rib,
                                          eps_mm, shake, None, float("nan"), "not assessed (no RA)", False))
                continue
            if ra is None:
                raise ValueError(f"tensile condition {tensile_condition!r} has no reduction of area. Pass RA_pct "
                                 "(universal slopes needs it)")
            curve = lf.MUSCurve(ten_i["Su"], E, ra)
            n_h = lf.strain_hardening_exponent(ten_i["Su"], Sy_max)
            lig = lf.ligament_life(ell=w_n, two_H=t, w=land, dp=res.p[i] - pg[i], Sy_max=Sy_max, Sy_min=Sy_min, E=E, alpha=alpha_lig,
                                   dT_lig=Twg - Twc, nu=nu, n=n_h, eps_mismatch=eps_mm, fatigue_curve=curve,
                                   scan_continued=False)
        except ValueError as e:
            try:          # the mean of the wall is looked up first. The hot face is the temperature to name when it is outside too
                al.tensile(float(res.T_wg[i]), tensile_condition, ae)
            except ValueError as face:
                e = face
            failed.append((x, e))
            continue
        ext = not (MUS_SPAN[0] <= lig.life_cycles <= MUS_SPAN[1])
        rows.append(StationMargin(x, Twg, Twc, res.p[i] - pg[i], ws, ws.sf_yield, ws.sf_yield_tube, ws.sf_rib,
                                  eps_mm, shake, lig, lig.life_cycles, lig.mode, ext))
    if failed:
        x, e = max(failed, key=lambda f: getattr(f[1], "beyond", 0.0))
        raise ValueError(f"station x = {x*1e3:.2f} mm: {e}") from e
    return rows


def summary(rows, required_cycles=None):
    """Governing (minimum) margins over the stations."""
    sf = min(rows, key=lambda r: r.sf_yield)
    lived = [r for r in rows if r.life_cycles == r.life_cycles]
    lf_ = min(lived, key=lambda r: r.life_cycles) if lived else None
    out = dict(min_sf_yield=sf.sf_yield, x_min_sf_yield=sf.x, min_sf_yield_tube=min(r.sf_yield_tube for r in rows),
               min_sf_rib=min(r.sf_rib for r in rows), min_life=lf_.life_cycles if lf_ else float("nan"),
               x_min_life=lf_.x if lf_ else float("nan"),
               max_shakedown_ratio=max(r.shakedown_ratio for r in rows),
               max_melan_hot=max(r.stress.melan_hot for r in rows), status="UNVALIDATED (IN718 chamber)")
    if required_cycles is not None and lf_ is not None:
        out["life_margin"] = lf_.life_cycles / required_cycles
    return out
