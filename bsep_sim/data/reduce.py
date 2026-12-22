# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Steady-state reduction of AEL hot-fire files.

Every parameter below is declared in the protocol; nothing is chosen per test.
"""

from __future__ import annotations

import ast
import hashlib
import math
import operator
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml
from scipy.stats import t as student_t

from .ael import AELFile, to_si
from .stand_maps import STANDS

G0 = 9.80665
MOVING_MEAN_S = 0.25
BAND = 0.03
MIN_WINDOW_S = 0.5
CANDIDATE_FRACTION = 0.5
FLOW_START_FRACTION = 0.05
TARE_S = 0.5
POST_DELAY_S = 3.0
EVAL_DT = 0.01
DROPOUT_FLAG_FRACTION = 0.01
HOT_FIRE_PC_FLOOR_PA = 1.0e5
N_EFF_FLAG = 10
SENSITIVITY = [(0.015, 0.25), (0.06, 0.25), (0.03, 0.125), (0.03, 0.5)]

FLOW_KEYS = {"IPA": "mdot_ipa", "LOX": "mdot_lox", "N2O": "mdot_n2o"}
RHO_KEYS = {"IPA": "rho_ipa", "LOX": "rho_lox", "N2O": "rho_n2o"}

# Relative sensitivity (influence) coefficients of each derived quantity (protocol s5).
INFLUENCE = {
    "cstar_tap": {"pc": 1, "At": 1, "mdot": -1},
    "cf_tap": {"F": 1, "pc": -1, "At": -1},
    "isp_s": {"F": 1, "mdot": -1},
    "of": {"mdot_ox": 1, "mdot_fu": -1},
}


@dataclass
class Quantity:
    mean: float
    sd: float
    slope_per_s: float
    sd_detrended: float
    n: int
    n_eff: float
    tau_int_s: float
    nu: float
    u_stat: float
    k95: float
    U95_stat: float
    u_other: dict = field(default_factory=dict)
    unknown: list = field(default_factory=list)
    sensitivity_spread: float | None = None
    sensitivity_runs: int = 0


def moving_mean(t: np.ndarray, x: np.ndarray, width_s: float) -> np.ndarray:
    """Centred moving mean over finite samples only (dropouts excluded, not zero-filled)."""
    dt = float(np.median(np.diff(t)))
    k = max(1, int(round(width_s / dt)))
    fin = np.isfinite(x)
    c = np.cumsum(np.insert(np.where(fin, x, 0.0), 0, 0.0))
    n = np.cumsum(np.insert(fin.astype(float), 0, 0.0))
    out = np.full(len(x), np.nan)
    h = k // 2
    cnt = n[k:] - n[:-k]
    with np.errstate(invalid="ignore", divide="ignore"):
        out[h:h + len(x) - k + 1] = np.where(cnt > 0, (c[k:] - c[:-k]) / cnt, np.nan)
    return out


def n_effective(x: np.ndarray, detrend: bool = True) -> float:
    """n / (1 + 2 sum_{k<K} (1 - k/n) rho_k), K = first lag with rho_k <= 0 (cap n/4), on the
    linearly detrended series (protocol s5)."""
    x = np.asarray(x, float)
    n = len(x)
    if n < 3:
        return float(n)
    if detrend:
        i = np.arange(n)
        x = x - np.polyval(np.polyfit(i, x, 1), i)
    else:
        x = x - np.mean(x)
    if not np.any(x):
        return float(n)
    f = np.fft.rfft(x, 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n]
    ac /= ac[0]
    cap = max(2, n // 4)
    neg = np.nonzero(ac[1:cap] <= 0)[0]
    m = neg[0] + 1 if len(neg) else cap
    s = np.sum(ac[1:m] * (1 - np.arange(1, m) / n))
    return float(n / max(1.0, 1 + 2 * s))


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def _eval_expr(expr, names: dict) -> float:
    """Evaluate an AEL template time ('{ign_start + ign_duration}' or a number); arithmetic only."""
    if isinstance(expr, (int, float)):
        return float(expr)
    s = str(expr).strip().strip("{}")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            return float(names[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError(f"unsupported template expression {expr!r}")

    return ev(ast.parse(s, mode="eval"))


def igniter_off_time(meta: dict) -> float | None:
    """Latest commanded close of any valve whose schedule references an igniter variable
    (template variable id starting 'ign'). None when the template schedules no such valve."""
    tp = meta.get("template") or {}
    names = {v["id"]: v.get("default") for v in tp.get("variables", []) if "id" in v}
    names.update(meta.get("template_variables") or {})
    ends = []
    for v in tp.get("valves", []):
        runs = v.get("run", [])
        if "ign" not in str(runs).lower():
            continue
        for r in runs:
            ends.append(_eval_expr(r[1], names))
    if ends:
        return max(ends)
    # Templates without igniter valves (E1, Jan 2025) define the igniter by a variable whose own
    # description gives the reference time, e.g. 'Time igniter stays on after T-1'.
    for v in tp.get("variables", []):
        m = re.search(r"after T-(\d+(?:\.\d+)?)", v.get("description", ""))
        if v.get("id") == "ign_duration" and m and names.get("ign_duration") is not None:
            return -float(m.group(1)) + float(names["ign_duration"])
    return None


def candidate_interval(t, pc_mm, flow_mms):
    """Pc moving mean above CANDIDATE_FRACTION of its maximum; inside that, each flow moving mean
    above CANDIDATE_FRACTION of its maximum within the Pc interval (protocol s3, s8.1)."""
    ok = np.isfinite(pc_mm)
    pmax = np.nanmax(pc_mm)
    cand = ok & (pc_mm > CANDIDATE_FRACTION * pmax)
    for q in flow_mms:
        qmax = np.nanmax(np.where(cand, q, np.nan))
        cand &= q > CANDIDATE_FRACTION * qmax
    return cand


def no_flow(cand, mo_mm, mf_mm):
    """Samples at which both flows are below FLOW_START_FRACTION of what they reach in the candidate interval (protocol s4a)."""
    return (mo_mm < FLOW_START_FRACTION * np.nanmax(np.where(cand, mo_mm, np.nan))) & (mf_mm < FLOW_START_FRACTION * np.nanmax(np.where(cand, mf_mm, np.nan)))


def preflow(t, cand, lo):
    """(start, end) of the TARE_S before the flows start, or None when the record starts later (protocol s4a)."""
    before = np.nonzero(lo[:int(np.argmax(cand))])[0]
    return (float(t[before[-1]] - TARE_S), float(t[before[-1]])) if len(before) else None


def longest_steady(t, signals_mm, cand, band, t_min_start=None):
    """On a 10 ms grid: for every start inside `cand` (and at or after t_min_start), extend while every
    signal's moving mean stays within +-band of that signal's running mean from the start; return the
    longest such run (ties: earliest start), or None if shorter than MIN_WINDOW_S."""
    if isinstance(signals_mm, np.ndarray):
        signals_mm = [signals_mm]
    grid = np.arange(t[0], t[-1], EVAL_DT)
    ys = []
    c = np.interp(grid, t, cand.astype(float)) > 0.999
    for s in signals_mm:
        fin = np.isfinite(s)
        y = np.interp(grid, t[fin], s[fin])
        c &= np.interp(grid, t, fin.astype(float)) > 0.999
        ys.append(y)
    if t_min_start is not None:
        c &= grid >= t_min_start
    best = (0, 0)
    i, n = 0, len(grid)
    while i < n:
        if not c[i]:
            i += 1
            continue
        j = i
        while j < n and c[j]:
            j += 1
        for a in range(i, j):
            if j - a <= best[1] - best[0]:
                break
            L = j - a
            for y in ys:
                s = y[a:j]
                mean = np.cumsum(s) / np.arange(1, len(s) + 1)
                good = (np.maximum.accumulate(s) <= (1 + band) * mean) & \
                       (np.minimum.accumulate(s) >= (1 - band) * mean)
                bad = np.nonzero(~good)[0]
                if len(bad):
                    L = min(L, bad[0])
            if L > best[1] - best[0]:
                best = (a, a + L)
        i = j
    if (best[1] - best[0]) * EVAL_DT < MIN_WINDOW_S:
        return None
    return float(grid[best[0]]), float(grid[best[1] - 1])


def ambient_in_file(f: AELFile) -> tuple[float, str] | None:
    """AEDN-1406 s4.4: ambient pressure as a file attribute or as a data channel. Returns
    (Pa, source) only if the value is a plausible absolute pressure (80-110 kPa) and not constant."""
    a = f.atmospheric_pressure_pa
    if a is not None and 8e4 < a < 1.1e5:
        return a, "file attribute atmospheric_pressure"
    for cid in f.channel_ids:
        name = f.info(cid)["name"].lower()
        if not any(k in name for k in ("baro", "ambient", "atmos")):
            continue
        c = f.channel(cid)
        v = to_si(c.data, c.units)
        v = v[np.isfinite(v)]
        if len(v) and np.ptp(v) > 0 and 8e4 < np.median(v) < 1.1e5:
            return float(np.median(v)), f"channel {cid}"
    return None


def exit_area(geom: dict, At: float | None) -> tuple[float | None, str]:
    def val(k):
        v = geom.get(k)
        v = v.get("value") if isinstance(v, dict) else v
        return float(v) if isinstance(v, (int, float)) else None
    if val("exit_diameter_mm"):
        return math.pi * (val("exit_diameter_mm") * 1e-3) ** 2 / 4, "exit_diameter_mm"
    if val("exit_radius_mm"):
        return math.pi * (val("exit_radius_mm") * 1e-3) ** 2, "exit_radius_mm"
    if val("expansion_ratio") and At:
        return val("expansion_ratio") * At, "expansion_ratio x At"
    return None, "none"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _stats(x: np.ndarray, dt: float) -> Quantity:
    n = len(x)
    i = np.arange(n)
    p = np.polyfit(i, x, 1)
    resid = x - np.polyval(p, i)
    ne = n_effective(x)
    sd_det = float(np.std(resid, ddof=1))
    nu = max(ne - 1, 1.0)
    k95 = float(student_t.ppf(0.975, nu))
    u = sd_det / math.sqrt(ne)
    return Quantity(mean=float(np.mean(x)), sd=float(np.std(x, ddof=1)), slope_per_s=float(p[0] / dt),
                    sd_detrended=sd_det, n=n, n_eff=ne, tau_int_s=0.5 * dt * n / ne, nu=nu,
                    u_stat=u, k95=k95, U95_stat=k95 * u)


def reduce_test(h5: Path, cmap_path: Path, p_amb_pa: float, u_amb_pa: float,
                throat_d_m: float | None, exclude: dict | None = None,
                throat_basis: str | None = None) -> dict:
    exclude = exclude or {}
    cmap = yaml.safe_load(open(cmap_path, encoding="utf-8"))
    stand = STANDS[cmap["stand"]]
    props = cmap["propellants"]
    roles = {"oxidiser": props["oxidiser"].upper(), "fuel": props["fuel"].upper()}
    flow_ids = {r: stand[FLOW_KEYS[p]][0] for r, p in roles.items()}
    pcm = cmap["channels"]["pc"]
    throat_basis = throat_basis or cmap.get("reduction_readiness", {}).get("throat_basis", "unknown")
    out = {"test": cmap["test"], "file": str(h5), "sha256": _sha256(h5), "channel_map": str(cmap_path),
           "stand": cmap["stand"], "p_amb_pa": p_amb_pa, "u_amb_pa": u_amb_pa,
           "throat_d_m": throat_d_m, "throat_basis": throat_basis, "excluded": exclude, "flags": [],
           "pc_tap": {"id": pcm["id"], "recorded_name": pcm.get("recorded_name"),
                      "tap_type": pcm.get("tap_type", "unknown"),
                      "axial_position_from_injector_mm": pcm.get("axial_position_from_injector_mm")}}
    with AELFile(h5) as f:
        meta = f.meta

        def get(cid):
            c = f.channel(cid)
            return c.time, to_si(c.data, c.units, p_atm_pa=p_amb_pa)
        t, pc = get(pcm["id"])
        t_o, mo = get(flow_ids["oxidiser"])
        t_f, mf = get(flow_ids["fuel"])
        times = [t_o, t_f]
        F = None
        if "thrust" not in exclude:
            t_F, F = get(stand["thrust_axial"][0])
            times.append(t_F)
        rho = {}
        for r, p in roles.items():
            k = RHO_KEYS.get(p)
            if k in stand and stand[k][0] in f.channel_ids:
                rho[r] = get(stand[k][0])[1]
        pc_gauge = f.channel(pcm["id"]).data.astype(float) if pcm.get("units", "").endswith("(g)") else None
        side_forces = {k: get(stand[k][0])[1] for k in ("force_x", "force_y", "force_z")
                       if k in stand and stand[k][0] in f.channel_ids}
        manifolds = {}
        for k, v in cmap["channels"].items():
            if k.startswith(("p_manifold", "p_inj")) and isinstance(v, dict) and v.get("id") in f.channel_ids:
                manifolds[f"{k} ({v['id']})"] = get(v["id"])[1]
    if any(len(x) != len(t) or np.max(np.abs(x - t)) > 1e-9 for x in times):
        out["flags"].append("timebase: channels not on one time vector; no reduction (protocol s8.6)")
        return out
    dt = float(np.median(np.diff(t)))
    if np.max(np.abs(np.diff(t) - dt)) > 1e-3 * dt:
        out["flags"].append("timebase: non-uniform sampling")

    pc_mm = moving_mean(t, pc, MOVING_MEAN_S)
    if np.nanmax(pc_mm) - p_amb_pa < HOT_FIRE_PC_FLOOR_PA:
        out["flags"].append("no combustion: Pc moving-mean peak below 1 bar(g); no reduction")
        return out

    t_ign_off = igniter_off_time(meta)
    out["igniter_off_s"] = t_ign_off
    if t_ign_off is None:
        out["flags"].append("igniter schedule not in template: window start not constrained by igniter")

    def window_for(band, width):
        sig = [moving_mean(t, x, width) for x in (pc, mo, mf)]
        cand = candidate_interval(t, sig[0], sig[1:])
        if F is not None:
            sig.append(moving_mean(t, F, width))
        return longest_steady(t, sig, cand, band, t_ign_off), cand

    win, cand = window_for(BAND, MOVING_MEAN_S)
    if win is None:
        out["flags"].append("transient_only: no steady window")
        return out
    out["window_s"] = win

    # Pre-flow and post-flow intervals (protocol s4a), independent of the thrust channel.
    mo_mm, mf_mm = moving_mean(t, mo, MOVING_MEAN_S), moving_mean(t, mf, MOVING_MEAN_S)
    c1 = len(cand) - int(np.argmax(cand[::-1])) - 1
    lo = no_flow(cand, mo_mm, mf_mm)
    quiet = preflow(t, cand, lo)
    after = np.nonzero(lo[c1:])[0]
    pre = post = None
    if quiet is not None:
        pre = (t > quiet[0]) & (t <= quiet[1])
        out["preflow_window_s"] = quiet
    if len(after):
        ts = t[c1 + after[0]] + POST_DELAY_S
        post = (t >= ts) & (t < ts + TARE_S)
        out["postflow_window_s"] = (float(ts), float(ts + TARE_S))
        if not post.any():
            post = None
    if pc_gauge is not None and pre is not None:
        out["pc_preflow_gauge_pa"] = {"mean": float(np.nanmean(pc_gauge[pre]) * 1e5),
                                      "sd": float(np.nanstd(pc_gauge[pre]) * 1e5),
                                      "note": "reported and left unsubtracted (protocol s4)"}

    sel = (t >= win[0]) & (t <= win[1])

    # Thrust-axis check (protocol s2): the thrust channel must change more, from pre-flow to window,
    # than every other recorded force component; otherwise which channel carries thrust is ambiguous.
    if F is not None and pre is not None and side_forces:
        dF = abs(np.nanmean(F[sel]) - np.nanmean(F[pre]))
        d_side = {k: abs(np.nanmean(x[sel]) - np.nanmean(x[pre])) for k, x in side_forces.items()}
        out["thrust_axis_check_N"] = {"thrust": float(dF), **{k: float(v) for k, v in d_side.items()}}
        worst = max(d_side, key=d_side.get)
        if d_side[worst] >= dF:
            out["flags"].append(f"thrust axis ambiguous: {worst} changes {d_side[worst]:.0f} N vs thrust channel {dF:.0f} N; thrust not reduced")
            F = None

    # Pc consistency (protocol s2): a tap reading at or above an injector manifold pressure is not forward flow.
    pc_ok = "pc" not in exclude
    for k, x in manifolds.items():
        if np.nanmean(pc[sel]) >= np.nanmean(x[sel]):
            out["flags"].append(f"pc inconsistent: tap {np.nanmean(pc[sel]) / 1e5:.2f} bar(a) >= {k} {np.nanmean(x[sel]) / 1e5:.2f} bar(a); pc-derived quantities not reported")
            pc_ok = False

    tare = None
    if F is not None:
        if pre is None:
            out["flags"].append("thrust: no pre-flow tare window, thrust not reduced")
            F = None
        else:
            tare = float(np.nanmean(F[pre]))
            out["thrust_tare_N"] = tare
            out["thrust_tare_sd_N"] = float(np.nanstd(F[pre]))
            if post is not None:
                out["thrust_zero_drift_N"] = float(np.nanmean(F[post]) - tare)

    At = math.pi * throat_d_m ** 2 / 4 if throat_d_m else None
    Ae, ae_src = exit_area(cmap.get("geometry", {}), At)
    out["exit_area_m2"], out["exit_area_source"] = Ae, ae_src

    used = [pc, mo, mf] + ([F] if F is not None else [])
    finite = np.all(np.isfinite(np.vstack(used)), axis=0)

    def series(sel, f0=None):
        sel = sel & finite
        s = {"pc_abs_pa": pc[sel], "mdot_ox": mo[sel], "mdot_fu": mf[sel]}
        s["mdot"] = s["mdot_ox"] + s["mdot_fu"]
        s["of"] = s["mdot_ox"] / s["mdot_fu"]
        if At:
            s["cstar_tap"] = s["pc_abs_pa"] * At / s["mdot"]
        if F is not None:
            Fn = F[sel] - (tare if f0 is None else f0[sel])
            s["thrust_N"] = Fn
            s["isp_s"] = Fn / (s["mdot"] * G0)
            if Ae:
                s["isp_vac_s"] = (Fn + p_amb_pa * Ae) / (s["mdot"] * G0)
            if At:
                s["cf_tap"] = Fn / (s["pc_abs_pa"] * At)
                if Ae:
                    s["cf_vac_tap"] = (Fn + p_amb_pa * Ae) / (s["pc_abs_pa"] * At)
        return s

    n_drop = int(np.sum(sel & ~finite))
    out["dropout_samples_in_window"] = n_drop
    if n_drop > DROPOUT_FLAG_FRACTION * int(sel.sum()):
        out["flags"].append(f"dropouts: {n_drop} of {int(sel.sum())} window samples nonfinite")
    base = series(sel)
    if "cstar_tap" in base and "cf_tap" in base:
        chk = base["cstar_tap"] * base["cf_tap"] / (base["isp_s"] * G0)
        assert np.allclose(chk, 1.0, rtol=1e-9), "Isp g0 = c*_tap CF_tap self-check failed"
    for r, x in rho.items():
        out[f"density_{r}_kg_m3"] = {"mean": float(np.nanmean(x[sel])), "sd": float(np.nanstd(x[sel]))}

    if F is not None and post is not None:
        tp0, tp1 = out["preflow_window_s"][1], out["postflow_window_s"][0]
        f_post = float(np.nanmean(F[post]))
        f0 = tare + (f_post - tare) * np.clip((t - tp0) / (tp1 - tp0), 0, 1)
        s2 = series(sel, f0)
        out["thrust_f0_interpolated"] = {k: float(np.mean(s2[k])) for k in ("thrust_N", "isp_s", "cf_tap", "isp_vac_s") if k in s2}

    sens_runs = []
    for band, width in SENSITIVITY:
        w2, _ = window_for(band, width)
        row = {"band": band, "moving_mean_s": width, "window_s": w2}
        if w2 is not None:
            s2 = series((t >= w2[0]) & (t <= w2[1]))
            row["means"] = {k: float(np.mean(s2[k])) for k in base}
        sens_runs.append(row)
    out["sensitivity_runs"] = sens_runs
    if not pc_ok:
        for k in ("pc_abs_pa", "cstar_tap", "cf_tap", "cf_vac_tap"):
            base.pop(k, None)
            for r in sens_runs:
                r.get("means", {}).pop(k, None)

    measured_At = throat_basis.startswith("as-built measured")
    if not measured_At and At:
        out["flags"].append("At basis not measured: cstar_tap and cf_tap may not be used in pass/fail validation")
    q = {}
    for k, x in base.items():
        qq = _stats(x, dt)
        if qq.n_eff < N_EFF_FLAG:
            out["flags"].append(f"{k}: n_eff {qq.n_eff:.1f} < {N_EFF_FLAG}")
        qq.unknown.append("instrument (J1/J2 configuration redacted by the stand operator)")
        if k in ("pc_abs_pa", "cstar_tap", "cf_tap", "cf_vac_tap"):
            rel = u_amb_pa / float(np.mean(base["pc_abs_pa"]))
            qq.u_other["ambient_rounding"] = abs(qq.mean) * rel
            qq.unknown.append("site elevation (ambient reduction)")
        if k in ("cstar_tap", "cf_tap", "cf_vac_tap"):
            qq.unknown.append(f"throat area ({throat_basis}; no stated measurement uncertainty)")
        if k in ("isp_vac_s", "cf_vac_tap"):
            qq.unknown.append(f"exit area (as-designed, from {ae_src})")
        if k in ("thrust_N", "isp_s", "isp_vac_s", "cf_tap", "cf_vac_tap"):
            qq.unknown.append("thrust zero (drift and F0-interpolated value reported separately)")
        vals = [r["means"][k] for r in sens_runs if "means" in r] + [qq.mean]
        qq.sensitivity_spread = float(max(vals) - min(vals)) if len(vals) > 1 else None
        qq.sensitivity_runs = len(vals) - 1
        q[k] = qq.__dict__
    out["quantities"] = q
    out["validation_use"] = {"isp_s": "allowed", "of": "allowed", "mdot": "allowed", "pc_abs_pa": "allowed (tap-referenced)",
                             "cstar_tap": "allowed" if measured_At else "tabulate only (At not measured)",
                             "cf_tap": "allowed" if measured_At else "tabulate only (At not measured)",
                             "partial_uncertainty": "lower bound only; no 'within measurement uncertainty' statements"}
    return out
