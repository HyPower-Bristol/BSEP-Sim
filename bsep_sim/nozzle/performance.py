# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sea-level performance of a contour with flow separation.

Ideal (1-D, CEA) thrust coefficient with the separated portion treated by the Kalt-Badal (1965) method:
Eq (3) F_sl = p_c A_t c_f,i + int_{A_i}^{A_0.95} p dA + int_{A_0.95}^{A_e} p dA - p_a A_e, closed by
- Eq (1)/(4)/(5): eps_0.95 - eps_i = (eps_i - 1)/2.4 (case A, eps_i <= eps_e/1.6 + 0.38) or (eps_e - eps_i)/1.45 (case B),
- int_{A_i}^{A_0.95} p dA = 0.55 (p_i + p_0.95)(A_0.95 - A_i), p_0.95 = 0.95 p_a,
- mean pressure 0.975 p_a over A_0.95..A_e,
which gives Eq (6). c_f,i is the ideal vacuum thrust coefficient of the nozzle cut at A_i (momentum + p_i A_i
over p_c A_t); here it comes from CEA at eps_i, consistent with c* and gamma from CEA.

The Kalt-Badal method was derived and shown for conical nozzles. Its use for bells and for LOx/IPA has no data
in this repository: separated-flow thrust is UNVALIDATED. Divergence, friction and boundary-layer losses are not
modelled: the result is the ideal-nozzle thrust coefficient with the separation correction. eta_cstar is a
caller-supplied input (default 1), not a model constant.
"""

from __future__ import annotations

from dataclasses import dataclass

from bsep_sim.nozzle import separation as sep
from bsep_sim.thermochem import cea

G0 = 9.80665


def cea_pc_over_pe(pc_pa, of, eps, dfh_source, frozen=False, prop=None, fuel_T=298.15):
    """CEA (RocketCEA) p_c/p_e at area ratio eps for the propellant cards of bsep_sim.thermochem.cea.
    prop: optional dict(fuel, ox, ox_T, ox_p) for non-LOx/IPA propellants. fuel_T: fuel injection temperature, K."""
    p = {"fuel": "IPA", "ox": "LOX", "ox_T": None, "ox_p": None, **(prop or {})}
    c, _, _ = cea._obj(dfh_source, fuel_T, cea.fuel_pressure(p["fuel"], fuel_T, pc_pa), p["ox_T"], p["ox_p"], p["fuel"], p["ox"])
    return c.get_PcOvPe(Pc=pc_pa * cea.PSIA_PER_PA, MR=of, eps=eps, frozen=1 if frozen else 0)


def expansion_of(cfg) -> dict:
    """The options of an engine config that change its expansion: contraction ratio of a finite-area combustor and freeze point. None where they are off."""
    from bsep_sim.engine.analysis import chamber_contraction
    o = cfg.operating
    return dict(finite_area_cr=chamber_contraction(cfg) if o.finite_area else None, freeze_eps=o.freeze_eps)


def pc_over_pe(pc_pa, of, eps, dfh_source, frozen=False, prop=None, finite_area_cr=None, freeze_eps=None, fuel_T=298.15):
    """Injector-end pressure over the static pressure at area ratio eps, with the finite-area combustor and the freeze point of thermochem/expansion.py."""
    from bsep_sim.thermochem import expansion
    loss = expansion.finite_area(pc_pa, of, finite_area_cr, dfh_source, fuel_T, prop).pinj_over_pinf if finite_area_cr else 1.0
    pn = pc_pa / loss
    if freeze_eps is not None:
        return loss * expansion.frozen_from(pn, of, freeze_eps, eps, dfh_source, fuel_T, prop).pc_over_pe
    return loss * cea_pc_over_pe(pn, of, eps, dfh_source, frozen, prop, fuel_T)


def kalt_badal_thrust_coefficient(pc, p_amb, p_i, eps_i, eps_e, cf_vac_i):
    """Kalt-Badal Eq (6) divided by p_c A_t. Returns (CF, case, eps_0.95). Requires 1 < eps_i <= eps_e."""
    if not 1.0 < eps_i <= eps_e:
        raise ValueError("need 1 < eps_i <= eps_e")
    if eps_i <= eps_e / 1.6 + 0.38:
        case, d = "A", (eps_i - 1.0) / 2.4          # Eq 1, 5
    else:
        case, d = "B", (eps_e - eps_i) / 1.45       # Eq 4, 5
    eps95 = eps_i + d
    cf = (cf_vac_i + (0.55 * (p_i + 0.95 * p_amb) * (eps95 - eps_i)
                      - p_amb * (0.975 * eps95 + 0.025 * eps_e)) / pc)
    return cf, case, eps95


@dataclass(frozen=True)
class SeaLevelPerformance:
    criterion: str
    separated: bool
    eps_exit: float
    eps_sep: float
    x_sep: float | None
    psep_over_pa: float
    gamma_used: float
    cstar: float            # m/s, CEA ideal times eta_cstar
    cf: float               # sea-level thrust coefficient (ideal nozzle, Kalt-Badal for the separated case)
    thrust_over_pcat: float
    isp: float              # s
    isp_full_flow: float    # s, same nozzle if it flowed full (CEA vacuum CF minus p_a eps/p_c)
    isp_cea_ambient: float  # s, CEA's own ambient estimate (its separation mode is a different criterion)
    cea_mode: str | None
    case: str | None        # Kalt-Badal case A/B when separated
    status: str


def sea_level_performance(contour, pc, of, p_amb, criterion="schmucker", dfh_source="chao_rossini_1965",
                          frozen=False, gamma=None, eta_cstar=1.0, wall_pressure=None, prop=None, fuel_T=298.15):
    """Sea-level thrust coefficient and Isp of a contour at chamber pressure pc [Pa], mixture ratio of, ambient p_amb.

    gamma: constant isentropic exponent for the wall-pressure profile and M_sep. None (default) uses the exponent
    that reproduces CEA's p_c/p_e at the exit area ratio (separation.gamma_equivalent), so the 1-D profile
    ends at CEA's exit pressure. Pass a float to override. Separation by `criterion` (separation.CRITERIA);
    ValueError if the criterion's validity range excludes the operating point.
    wall_pressure: optional callable x -> p_w/p_c replacing the 1-D profile (see separation.separation_location;
    the 1-D profile is biased low against measured bell wall pressure, tools/validate_nozzle_wallpressure.py).
    """
    if not 0 < eta_cstar <= 1.2:
        raise ValueError("eta_cstar must be in (0, 1.2]")
    eps_e = float((contour.radius(contour.x_exit) / contour.r_t) ** 2)
    perf = cea.performance(pc, of, eps_e, dfh_source, frozen=frozen, p_amb_pa=p_amb, fuel_T=fuel_T, **(prop or {}))
    if gamma is None:
        gamma = sep.gamma_equivalent(cea_pc_over_pe(pc, of, eps_e, dfh_source, frozen, prop, fuel_T), eps_e)
    s = sep.separation_location(contour, pc, p_amb, gamma, criterion, wall_pressure=wall_pressure)
    cstar = perf.cstar * eta_cstar
    cf_full = perf.cf_vac - p_amb * eps_e / pc
    if not s.separated:
        cf, case = cf_full, None
    else:
        cf_i = cea.performance(pc, of, s.eps_sep, dfh_source, frozen=frozen, fuel_T=fuel_T, **(prop or {})).cf_vac
        cf, case, _ = kalt_badal_thrust_coefficient(pc, p_amb, s.psep_over_pa * p_amb, s.eps_sep, eps_e, cf_i)
    return SeaLevelPerformance(
        criterion, s.separated, eps_e, s.eps_sep, s.x_sep, s.psep_over_pa, gamma, cstar, cf, cf, cf * cstar / G0,
        cf_full * cstar / G0, perf.isp_amb * eta_cstar, perf.amb_mode, case,
        "ideal 1-D. Separated-flow thrust UNVALIDATED (Kalt-Badal, conical-nozzle data only)"
        if s.separated else "ideal 1-D full flow. Separation margin from the criterion (UNVALIDATED for LOx/IPA)")


# --- divergence (thrust) efficiency of Rao parabolic bells: SP-125 Fig 4-12 nodes only -----------------------------
# Huzel & Huang SP-125 (NTRS 19710019929) Fig 4-12, printed p91: lambda vs fractional length Lf (% of the 15 deg cone),
# figure-digitised +-0.15 points (data/extracted/nozzle/19710019929_Fig4-12_thrust_efficiency_vs_length.csv).
# Only the digitised nodes are returned: Lf 60 % (eps 10-40, linear in eps between nodes), Lf 85 % and 100 % (curves
# merge for all eps). Anything else raises: interpolating along Lf would impose a curve shape the data do not give.
_FIG412_LF60 = ((10.0, 0.962), (20.0, 0.967), (30.0, 0.971), (40.0, 0.9725))
_FIG412_MERGED = {85: 0.990, 100: 0.9915}


SP125_NOTE = ("against the 2-D Euler solver the chart reads 0.004 high at 85 % length and area ratio 6, 0.002 low at area ratio 20, 0.003 to 0.004 low at "
              "100 % length, and at 60 % length equal at area ratio 10 and 0.002 low at 20. UNVALIDATED")       # data/validation/wall_flow_euler.csv


def divergence_efficiency_sp125(l_frac, eps):
    lf = round(100.0 * l_frac, 6)
    if lf in _FIG412_MERGED:
        return _FIG412_MERGED[int(lf)]
    if lf == 60:
        e = [p[0] for p in _FIG412_LF60]
        if not e[0] <= eps <= e[-1]:
            raise ValueError(f"Fig 4-12 Lf 60 % curves span eps 10-40. Here eps = {eps:.2f}")
        import numpy as _np
        return float(_np.interp(eps, e, [p[1] for p in _FIG412_LF60]))
    raise ValueError(f"Fig 4-12 has digitised nodes only at Lf 60, 85, 100 %. Got {lf:.1f} %")


def delivered_cf(cf_vac, pc, pe, p_amb, eps, lam):
    """SP-125 form F = lambda mdot v_e + (p_e - p_a) A_e, in thrust-coefficient terms (1-D CEA cf_vac and p_e)."""
    return lam * (cf_vac - pe * eps / pc) + (pe - p_amb) * eps / pc
