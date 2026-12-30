# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Wall strength, buckling, flange and seal checks of a bolt-on nozzle extension (docs/models/nozzle-extension.md).

Called by bsep_sim.nozzle.extension.evaluate_extension once the geometry, wall temperature and wall pressure are known. SI units.

Loads (1-D wall pressure, thin shell, x aft):
  F(x)  = integral from x to the exit of (p_w - p_a) 2 pi r dr. Positive: the gas pushes the extension forward onto the engine, so
          the wall and the joint are in compression. Negative (over-expanded): the extension is pulled aft and the bolts carry it.
  M(x)  = side load x distance from x to the separation point
  sigma_hoop = (p_w - p_a) r / (t cos a),  sigma_meridional = (-F +- M (2 / r)) / (2 pi r t cos a)
Cases: vacuum (steady), ambient (steady, attached part only) and start-up (peak side load, lowest attached wall pressure).

Wall: von Mises against yield (metals), largest tension and compression against the ultimate strengths (graphite, carbon-carbon),
at the wall temperature of each station.

Buckling: truncated cone, NASA SP-8019 (1968): uniform external pressure, axial compression and bending with the monograph's
correlation factors (eqs 1 to 8), and the sum of the load ratios (eqs 17 and 19, extended to all three loads here). Below 10 degrees
of cone angle the axial and bending factors are those of the equivalent cylinder (SP-8007) with the mean radius of curvature. SP-8019 needs both ends held round. Without a stiffening ring at the exit the pressure limit
falls to the oval collapse of a long tube (SP-8007 eq 19, structures.survival.sp8007_lateral_pcr), a lower bound for any length.

Flange: bolt load F/n + 4 M / (n D_bc) for n equally spaced bolts on a rigid flange. Preload is changed by the difference in thermal
strain of flange and bolt, E_b (e_flange - e_bolt), with the joint taken as rigid. Flange ring stress: the free annular plate under
the bolt-circle couple, S = Y M / (h^2 B), Y(K) the closed form of ASME VIII-1 Appendix 2 for a loose ring flange, derived again
from plate theory in tests/test_extension_structure.py.

Seal: temperature against the seal's limit, and the clamp force left on the seal against the seating force.

Required factors are inputs (default 1): no standard's value is assumed. UNVALIDATED: no extension buckling or joint test is held.
Not modelled: thermal stress at the joint, creep, oxidation, vibration, vehicle acceleration, flange leakage rate, ovalisation.
"""
from __future__ import annotations

import math

import numpy as np
from pydantic import Field

from bsep_sim.engine.config import Flange, _M

GAMMA_AXIAL, GAMMA_BENDING, GAMMA_PRESSURE = 0.33, 0.41, 0.75      # SP-8019: truncated cones, cone half-angle 10 deg and above
ALPHA_CONE_MIN = math.radians(10.0)


class ExtensionJoint(Flange):
    """Bolted flange between the old nozzle exit and the extension."""
    gasket_load: float | None = Field(None, ge=0, description="seal compression load, N. None = separation is not checked, 0 = a seal that needs no load")
    bolt_angles: list[float] | None = Field(None, description="bolt angles, degrees. None = evenly spaced")
    bolt_offset: tuple[float, float] | None = Field(None, description="bolt circle centre offset (dx, dy), m. None = (0, 0)")
    bolt_circle: float = Field(gt=0, description="bolt circle diameter, m")
    outer_diameter: float = Field(gt=0, description="flange outer diameter, m")
    thickness: float = Field(gt=0, description="flange ring thickness, m")
    bolt_material: str = Field("IN718", description="bolt material, for modulus and expansion")
    T_flange: float | None = Field(None, gt=0, description="flange temperature, K (None = extension wall at the joint, an upper bound)")
    T_bolt: float | None = Field(None, gt=0, description="bolt temperature, K (None = flange temperature)")
    T_seal_max: float | None = Field(None, gt=0, description="seal temperature limit, K")


class ExtensionStructure(_M):
    """Inputs of the structural checks. Required factors are user inputs."""
    fs_strength: float = Field(1.0, ge=1, description="required factor on wall and flange strength")
    fs_buckling: float = Field(1.0, ge=1, description="required factor on buckling")
    fs_joint: float = Field(1.0, ge=1, description="required factor on joint separation and seal load")
    exit_ring: bool = Field(False, description="the exit is held round by a stiffening ring")
    joint: ExtensionJoint | None = None


# --- buckling -----------------------------------------------------------------------------------------------------------

def cylinder_factors(r_over_t):
    """SP-8007 correlation factors (axial, bending) of a cylinder: 1 - 0.901 (1 - e^-f), 1 - 0.731 (1 - e^-f), f = sqrt(r/t)/16."""
    e = 1.0 - math.exp(-math.sqrt(r_over_t) / 16.0)
    return 1.0 - 0.901 * e, 1.0 - 0.731 * e


def cone_buckling(E, nu, t, r1, r2, L, exit_ring=True):
    """Critical loads of a truncated cone (small radius r1, large radius r2, axial length L) by SP-8019: dict(P axial N, M bending N m
    at the small end, p external pressure Pa, alpha, gamma factors)."""
    from bsep_sim.structures.survival import sp8007_lateral_pcr
    a = math.atan2(r2 - r1, L)
    ca = math.cos(a)
    if a >= ALPHA_CONE_MIN:
        ga, gb = GAMMA_AXIAL, GAMMA_BENDING
    else:
        ga, gb = cylinder_factors((r1 + r2) / (2.0 * ca * t))
    k = E * t * t * ca * ca / math.sqrt(3.0 * (1.0 - nu * nu))
    rho = (r1 + r2) / (2.0 * ca)                         # mean radius of curvature
    slant = L / ca
    p_ring = 0.92 * E * GAMMA_PRESSURE / ((slant / rho) * (rho / t) ** 2.5)
    p_free = sp8007_lateral_pcr(E, nu, rho, t, slant)["p_oval"]
    p = max(p_ring, p_free) if exit_ring else p_free
    return dict(P=ga * 2.0 * math.pi * k, M=gb * math.pi * r1 * k, p=p, p_with_ring=max(p_ring, p_free), p_without_ring=p_free,
                alpha=a, gamma_axial=ga, gamma_bending=gb, gamma_pressure=GAMMA_PRESSURE, exit_ring=exit_ring)


def buckling_ratio(crit, P=0.0, M=0.0, p=0.0):
    """Sum of the load ratios P/Pcr + M/Mcr + p/pcr (SP-8019 linear interaction). Tension and internal pressure count as zero."""
    return max(P, 0.0) / crit["P"] + abs(M) / crit["M"] + max(p, 0.0) / crit["p"]


# --- flange -------------------------------------------------------------------------------------------------------------

def bolt_tension(F, M, n, d_bc):
    """Highest bolt load, N: F/n + 4 M/(n D_bc), n equal bolts, rigid flange pivoting about its diameter."""
    return F / n + 4.0 * abs(M) / (n * d_bc)


def bolt_group_loads(F, M, angles_deg, d_bc, offset=(0.0, 0.0)):
    """Per-bolt loads, N, for arbitrary bolt angles and centre offset (textbook elastic bolt-group method)."""
    angles = np.radians(np.asarray(angles_deg, float))
    n = len(angles)
    if n < 3:
        raise ValueError("at least 3 bolts are required for a bolt group")
    R = d_bc / 2.0
    off = np.asarray(offset, float)
    p = off + R * np.column_stack([np.cos(angles), np.sin(angles)])
    c = np.mean(p, axis=0)
    r = p - c
    I = np.zeros((2, 2))
    for ri in r:
        I += np.outer(ri, ri)
    det = np.linalg.det(I)
    if abs(det) < 1e-14 or not np.isfinite(det):
        raise ValueError("singular bolt group matrix (fewer than 3 distinct bolt positions)")
    I_inv = np.linalg.inv(I)
    loads = np.zeros(n)
    for i in range(n):
        ri = r[i]
        # F contribution
        term_F = F / n + F * np.dot(ri, np.dot(I_inv, -c))
        # M contribution (M has unknown direction, each bolt takes its own worst direction)
        term_M = abs(M) * np.linalg.norm(np.dot(I_inv, ri))
        loads[i] = term_F + term_M
    return loads


def flange_y(K):
    """Loose ring flange factor Y(K), K = outer / inner diameter, nu = 0.3 (ASME VIII-1 Appendix 2)."""
    return (0.66845 + 5.71690 * K * K * math.log10(K) / (K * K - 1.0)) / (K - 1.0)


def flange_ring_stress(W, d_bc, d_reaction, d_in, d_out, h):
    """Hoop bending stress at the bore of a loose ring flange under total bolt load W with the reaction at diameter d_reaction."""
    m = W * abs(d_bc - d_reaction) / 2.0
    return flange_y(d_out / d_in) * m / (h * h * d_in)


# --- the checks ---------------------------------------------------------------------------------------------------------

def _row(id, label, case, value, limit, margin, unit="", note="", source=""):
    """One check. margin None: the data or an input is missing. margin inf: no load, so it passes without a number."""
    st = "unknown" if margin is None or math.isnan(margin) else ("pass" if margin >= 0 else "fail")
    return dict(id=id, label=label, case=case, value=value, limit=limit, margin=None if st == "unknown" or math.isinf(margin) else margin,
                status=st, unit=unit, note=note, source=source)


def _held(fn, *a):
    """fn(*a), or (None, reason) where the held data end."""
    from bsep_sim.materials.registry import NoData
    try:
        return fn(*a), ""
    except (NoData, ValueError) as e:
        return None, str(e)


def expansion(mat, T):
    """Free thermal strain from the table's reference temperature to T; linear from zero below the first held point."""
    pr = mat.prop("thermal_strain")
    T0 = pr.T_ref if pr.T_ref is not None else float(pr.T[0])
    if T < pr.T[0]:
        return float(pr.v[0]) * (T - T0) / (float(pr.T[0]) - T0) if pr.T[0] > T0 else 0.0
    return mat.strain(T)


def section_loads(contour, xs, p_wall, p_amb, side_load=0.0, x_side=None):
    """Forward force F(x) and side-load moment M(x) at the stations xs for the wall pressures p_wall (same stations)."""
    r = np.asarray(contour.radius(xs), float)
    f = (np.asarray(p_wall) - p_amb) * 2.0 * math.pi * r
    seg = 0.5 * (f[1:] + f[:-1]) * np.diff(r)
    F = np.append(np.cumsum(seg[::-1])[::-1], 0.0)
    M = np.zeros_like(F) if x_side is None else side_load * np.maximum(x_side - xs, 0.0)
    return r, F, M


def wall_stress(r, t, cos_a, dp, F, M):
    """Hoop stress and the two extreme meridional stresses (sides of the bending moment), Pa, tension positive."""
    hoop = dp * r / (t * cos_a)
    m = -F / (2.0 * math.pi * r * t * cos_a)
    b = M / (math.pi * r * r * t * cos_a)
    return hoop, m + b, m - b


def strength_margin(mat, T, hoop, m1, m2, fs):
    """(margin, equivalent stress Pa, allowable Pa, note): von Mises against yield for a metal, the largest tension and
    compression against the ultimate strengths for a brittle material."""
    if getattr(mat, "brittle", False):
        s = (hoop, m1, m2, 0.0)
        out = []
        for prop, v in (("uts", max(s)), ("ucs", -min(s))):
            a, why = _held(mat.value, prop, T)
            if a is None:
                return None, max(abs(x) for x in s), None, why
            out.append(((a * 1e6 / (fs * v) - 1.0) if v > 0 else math.inf, v, a * 1e6))
        ms, v, a = min(out, key=lambda q: q[0])
        return ms, v, a, ""
    vm = max(math.sqrt(hoop * hoop - hoop * m + m * m) for m in (m1, m2))
    a, why = _held(mat.value, "yield", T)
    if a is None:
        return None, vm, None, why
    return (a * 1e6 / (fs * vm) - 1.0) if vm > 0 else math.inf, vm, a * 1e6, ""


def assess(mat, s: ExtensionStructure, *, contour, xs, T_w, t, p_wall, p_amb, x_sep=None, psep_over_pa=None, side_steady=0.0, side_peak=0.0,
           x_side_peak=None, gaps=None, T_caution=None) -> dict:
    """All checks of one extension. mat: a materials Material; xs from the joint to the exit; T_w and p_wall (full flow) at xs;
    x_sep: separation point at p_amb (None = flows full); side loads in N acting at x_sep and x_side_peak. gaps: {case: reason} for a case whose
    loads could not be worked out. Its rows read unknown. T_caution: temperature at which the held creep and fatigue data end, K."""
    from bsep_sim.materials import registry
    xs, T_w, p_wall = (np.asarray(v, float) for v in (xs, T_w, p_wall))
    r1, r2, L = float(contour.radius(xs[0])), float(contour.radius(xs[-1])), float(xs[-1] - xs[0])
    alpha = math.atan2(r2 - r1, L)
    att = np.ones(len(xs), bool) if x_sep is None else xs <= x_sep
    p_sl = np.where(att, p_wall, p_amb)
    # start-up: the attached wall pressure can fall to the separation pressure before the jet detaches
    p_low = min(float(p_sl.min()), p_amb * (psep_over_pa if psep_over_pa else 1.0))
    cases = {"vacuum": (p_wall, 0.0, 0.0, None), "ambient": (p_sl, p_amb, side_steady, x_sep if side_steady else None)}
    if side_peak and x_side_peak is not None and x_side_peak > xs[0]:
        cases["start-up"] = (np.where(xs <= x_side_peak, p_low, p_amb), p_amb, side_peak, x_side_peak)
    checks, loads = [], {}
    Tmax = float(T_w.max())
    lim = mat.T_wg_limit
    checks.append(_row("temperature", "Wall temperature", "hottest", Tmax, lim, None if lim is None else lim / Tmax - 1.0, "K",
                       source=mat.T_wg_limit_basis))
    if T_caution is not None:
        over = Tmax - T_caution
        checks.append(_row("creep", "Creep and fatigue data", "hottest", Tmax, T_caution, None if over > 0 else T_caution / Tmax - 1.0, "K",
                           f"The held creep, rupture and fatigue data end at {T_caution:.0f} K and the wall is {over:.0f} K hotter, so its life is not known", "end of the held data"))
    E, whyE = _held(mat.E, Tmax)
    # Poisson's ratio at its nearest held temperature; 0 when none is held, which gives the lowest buckling loads
    nu = float(mat.prop("nu").at(Tmax)) if mat.has("nu") else 0.0
    crit = None if E is None else cone_buckling(E, nu, t, r1, r2, L, s.exit_ring)
    for nm, (p, pa, side, xside) in cases.items():
        r, F, M = section_loads(contour, xs, p, pa, side, xside)
        ms = [strength_margin(mat, T_w[i], *wall_stress(r[i], t, math.cos(alpha), p[i] - pa, F[i], M[i]), s.fs_strength) for i in range(len(xs))]
        bad = [q for q in ms if q[0] is None]
        i = int(np.argmin([math.inf if q[0] is None else q[0] for q in ms]))
        q = bad[0] if bad and not (ms[i][0] is not None and ms[i][0] < 0) else ms[i]
        checks.append(_row("strength", "Wall strength", nm, q[1], q[2], q[0], "Pa", q[3], "thin shell, material data at the wall temperature"))
        ext = float(np.max(pa - p))
        loads[nm] = dict(axial_forward=float(F[0]), moment=float(M[0]), external_pressure=max(ext, 0.0))
        if crit is None:
            checks.append(_row("buckling", "Buckling", nm, None, None, None, note=whyE))
        else:
            R = buckling_ratio(crit, float(F.max()), float(M[0]), ext)
            checks.append(_row("buckling", "Buckling", nm, s.fs_buckling * R, 1.0, (1.0 / (s.fs_buckling * R) - 1.0) if R > 0 else math.inf, "",
                               ("" if R > 0 else "no compressive load") if mat.has("nu") else "Poisson ratio not held, 0 used (lower bound)", "NASA SP-8019, sum of load ratios"))
    for nm, why in (gaps or {}).items():
        checks[:] = [c for c in checks if c["case"] != nm or c["status"] == "fail"]
        checks += [_row(i, lab, nm, None, None, None, note=why) for i, lab in (("strength", "Wall strength"), ("buckling", "Buckling"))
                   if not any(c["case"] == nm and c["id"] == i for c in checks)]
    out = dict(checks=checks, loads=loads, critical=crit, alpha_deg=math.degrees(alpha), E=E, nu=nu, T=Tmax, joint=None)
    if s.joint is not None:
        jt, rows = joint_checks(mat, registry.get(s.joint.bolt_material), s, loads, r1, float(T_w[0]), float(p_wall[0]), p_amb)
        if gaps:                                                  # the worst joint load may be in the case that is missing
            for c in rows:
                if c["status"] == "pass" and c["id"] in ("bolt", "separation", "flange"):
                    c.update(status="unknown", margin=None, note="loads of the " + " and ".join(gaps) + " case not worked out")
        out["joint"] = jt
        checks += rows
    else:
        checks.append(_row("joint", "Joint to the nozzle", "all", None, None, None, note="no flange given"))
    out["status"] = "fail" if any(c["status"] == "fail" for c in checks) else "unknown" if any(c["status"] == "unknown" for c in checks) else "pass"
    return out


def _flange_row(rows, mat, s, j, n, A, P, preload, Tf, d_in, worst):
    W = n * (preload * A + P)
    # the outside load comes through the wall at the bore, the longest arm it can have, and the preload presses at the seal
    sf = (flange_ring_stress(n * P, j.bolt_circle, d_in, d_in, j.outer_diameter, j.thickness)
          + flange_ring_stress(n * preload * A, j.bolt_circle, j.seal_diameter, d_in, j.outer_diameter, j.thickness))
    ms, v, a, w = strength_margin(mat, Tf, sf, 0.0, 0.0, s.fs_strength)
    rows.append(_row("flange", "Flange ring", worst, v, a, ms, "Pa", w, "loose ring flange, ASME VIII-1 Appendix 2 factor Y"))
    return W, sf


def joint_checks(mat, bolt, s: ExtensionStructure, loads, r_bore, T_wall, p_joint, p_amb):
    """Bolt, separation, flange ring and seal checks: (values, check rows)."""
    j = s.joint
    d_in = 2.0 * r_bore
    if j.bolt_angles is not None and len(j.bolt_angles) != j.n_bolts:
        raise ValueError(f"bolt_angles length ({len(j.bolt_angles)}) must match n_bolts ({j.n_bolts})")
    has_custom = j.bolt_angles is not None or j.bolt_offset is not None
    angles = j.bolt_angles if j.bolt_angles is not None else [i * 360.0 / j.n_bolts for i in range(j.n_bolts)]
    if not d_in < j.seal_diameter < j.bolt_circle < j.outer_diameter:
        raise ValueError(f"flange: give diameters in the order bore ({1e3 * d_in:.1f} mm) < seal < bolt circle < outer diameter")
    Tf = j.T_flange or T_wall
    Tb = j.T_bolt or Tf
    rows, jt = [], dict(T_flange=Tf, T_bolt=Tb, bore=d_in)
    A, n = j.bolt_stress_area, j.n_bolts
    pre = j.preload_stress
    dsig, why = None, ""
    if pre is not None:
        Eb, w1 = _held(bolt.E, Tb)
        eb, ef = _held(expansion, bolt, Tb), _held(expansion, mat, Tf)
        why = w1 or eb[1] or ef[1]
        if not why:
            dsig = Eb * (ef[0] - eb[0])
    ann = math.pi / 4.0 * (j.seal_diameter ** 2 - d_in ** 2)
    ext, per = {}, {}
    for nm, ld in loads.items():
        pa = 0.0 if nm == "vacuum" else p_amb
        # pull on the bolts: aft force of the shell, plus gas pressure on the flange face inside the seal; forward force closes the joint
        pull = -ld["axial_forward"] + (p_joint - pa) * ann
        group = bolt_group_loads(pull, ld["moment"], angles, j.bolt_circle, j.bolt_offset or (0.0, 0.0)) if has_custom else [bolt_tension(pull, ld["moment"], n, j.bolt_circle)]
        ext[nm] = max(float(np.max(group)), 0.0)
        if has_custom:
            per[nm] = [max(float(x), 0.0) for x in group]
    worst = max(ext, key=ext.get)
    P = ext[worst]
    jt.update(bolt_load=ext, preload_stress=pre, preload_change=dsig)
    if has_custom:
        jt["per_bolt"] = dict(angle_deg=[float(a) for a in angles], load=per[worst], case=worst)
    src = "rigid flange, elastic bolt group" if has_custom else "rigid flange, F/n + 4 M/(n D)"
    if pre is None:
        # the outside load alone is a few MPa: a margin on it would leave out nearly all of the bolt stress
        rows.append(_row("bolt", "Bolt stress", worst, None, j.bolt_proof_strength, None, "Pa", "no preload given", src))
        rows.append(_row("separation", "Joint separation", worst, None, None, None, "Pa", "no preload given", src))
    elif dsig is None:
        rows += [_row("bolt", "Bolt stress", worst, None, j.bolt_proof_strength, None, "Pa", why, src),
                 _row("separation", "Joint separation", worst, None, None, None, "Pa", why, src)]
    else:
        hot = pre + dsig
        jt["preload_hot"] = hot
        top = max(pre, hot) + P / A
        rows.append(_row("bolt", "Bolt stress", worst, top, j.bolt_proof_strength, j.bolt_proof_strength / top - 1.0, "Pa",
                         "preload, thermal change and full external load" + ("" if j.T_bolt else ". Bolt temperature taken as the flange temperature"), src))
        need = s.fs_joint * (P * n + (j.gasket_load or 0.0)) / (n * A)
        low = min(pre, hot)
        rows.append(_row("separation", "Joint separation", worst, None, max(low, 0.0), None, "Pa", "no seal load given", src) if j.gasket_load is None else
                    _row("separation", "Joint separation", worst, need, max(low, 0.0), low / need - 1.0 if need > 0 else (math.inf if low > 0 else -1.0),
                         "Pa", "bolts slack when hot" if low <= 0 else "clamp stress left against load and seal", src))
    if pre is None or dsig is None:
        rows.append(_row("flange", "Flange ring", worst, None, None, None, "Pa", why or "no preload given", "loose ring flange, ASME VIII-1 Appendix 2 factor Y"))
        jt.update(bolt_total=None, flange_stress=None)
    elif has_custom:
        rows.append(_row("flange", "Flange ring", worst, None, None, None, "Pa", "the ring formula assumes evenly spaced, centred bolts", "loose ring flange, ASME VIII-1 Appendix 2 factor Y"))
        jt.update(bolt_total=None, flange_stress=None)
    else:
        jt.update(zip(("bolt_total", "flange_stress"), _flange_row(rows, mat, s, j, n, A, P, max(pre, jt["preload_hot"]), Tf, d_in, worst)))
    rows.append(_row("seal", "Seal temperature", "hottest", Tf, j.T_seal_max, None if j.T_seal_max is None else j.T_seal_max / Tf - 1.0, "K",
                     "no seal limit given" if j.T_seal_max is None else "", "seal limit is an input"))
    jt["Y"] = flange_y(j.outer_diameter / d_in)
    return jt, rows
