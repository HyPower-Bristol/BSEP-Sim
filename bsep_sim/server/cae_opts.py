# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE: the engine options of the cooling stage (additive: two tasks, nothing existing changes).

  opts_results  hot-wall roughness, coating and survival-screen results of the design as it stands (summary keys, flags, profiles along x).
                tier 2 does not carry these keys, so the options card reads them here. Reuses compute.analyse_cooled (cached by the worker).
  cae_fault     the channel-fault what-if (engine.screens.channel_fault, about 4 to 7 s for three flow-loss cases, with the IPA property table): one faulty channel among n, with the
                wall temperature of the faulty channel and of the others along x for every case. Progress and cancel as for any task.

Docs: docs/models/heat-roughness.md, docs/models/heat-survival-screens.md.
"""
from __future__ import annotations

import math

import numpy as np

from bsep_sim.engine import analysis as an
from bsep_sim.heat.layouts import layout_numbers, match_scale, outside_points
from bsep_sim.optimise.macros import apply_macros
from bsep_sim.server import compute, inputs
from bsep_sim.server.jsonio import clean

KEYS = ("gas_rough_", "tbc_", "axial_", "ipa_decomp_", "sc_", "face_", "head_", "boil_")
FLAG_WORDS = ("gas wall roughness", "tbc", "axial conduction", "ipa decomposition", "channel fault", "coolant curvature", "supercritical regime", "injector face", "wall near injector:", "boiling circuit")
MAX_CASES = 6


def _f(v):
    return None if v is None or (isinstance(v, float) and not math.isfinite(v)) else float(v)


def _arr(a, scale=1.0):
    return [_f(v * scale) for v in np.asarray(a, float)]


def opts_results(cfg, p, ctx):
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message="the options results need a cooling circuit")])
    ctx.progress(0.05, "cooling march")
    cfg = cfg.model_copy(update=dict(channel_fault=None))
    res, _, _ = compute.analyse_cooled(cfg)
    s = {k: _f(v) for k, v in res.summary.items() if k.startswith(KEYS) or "_curv_" in k}
    out = dict(task="opts_results", on=dict(roughness=res.rough_gas is not None, coating=cfg.coating is not None,
                                             axial=bool(cfg.screens and cfg.screens.axial_conduction),
                                             ipa=bool(cfg.screens and cfg.screens.ipa_decomposition)),
               summary=s, flags=[f for f in res.flags if any(w in f.lower() for w in FLAG_WORDS)])
    a = res.regen.arrays()
    o = np.argsort(a["x"])
    x = a["x"][o]
    if res.rough_gas is not None:
        pr = res.rough_gas.profile(x)
        rg = cfg.gas_side.roughness
        out["rough"] = dict(x_mm=_arr(x, 1e3), F=_arr(pr["F"]), ks_plus=_arr(pr["ks_plus"]), f_ratio=_arr(pr["f_ratio"]), ks_um=_f(res.rough_gas.ks * 1e6),
                            smooth_below=rg.smooth_below,
                            finished_mm=None if res.rough_gas.finished is None else [_f(v * 1e3) for v in res.rough_gas.finished])
    if cfg.coating is not None and getattr(res, "coating_gas", None) is not None:
        cg, cp = cfg.coating, res.coating_profile          # with the heat that spreads sideways in the metal
        n = len(a["x"])                                    # the first leg of the first circuit, as x
        Ts, Tb, Tw = (cp[k][:n][o] for k in ("T_surface", "T_bond", "T_metal"))
        out["coating"] = dict(x_mm=_arr(x, 1e3), T_surface=_arr(Ts), T_bond=_arr(Tb), T_metal=_arr(Tw), surface_T_limit=cg.surface_T_limit, bond_T_limit=cg.bond_T_limit)
    he = getattr(res, "head_end", None)
    if he is not None:
        out["head"] = dict(x_mm=_arr(he["x"], 1e3), x_over_d=_arr(he["x_over_d"]), q_march=_arr(he["q_march"]), **{k: [_arr(v) for v in b] for k, b in he["bands"].items()})
    ax = getattr(res, "axial", None)
    if ax is not None:
        out["axial"] = dict(x_mm=_arr(ax["x"], 1e3), T1=_arr(ax["T1"]), T2=_arr(ax["T2"]))
    if getattr(res, "decomposition", None):
        out["decomposition"] = {loc: {n: _f(v) for n, v in d.items()} for loc, d in res.decomposition.items()}
    return out


def cae_fault(cfg, p, ctx):
    from bsep_sim.engine import analysis as an, screens as sc
    from bsep_sim.heat import regen
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message="the channel-fault what-if needs a cooling circuit")])
    fl, ra = p.get("flow_loss") or [], p.get("ra") or []
    for name, v in (("flow_loss", fl), ("ra", ra)):
        if not isinstance(v, list) or len(v) > MAX_CASES or not all(isinstance(t, (int, float)) and not isinstance(t, bool) for t in v):
            raise inputs.InputError([dict(path=name, message=f"a list of up to {MAX_CASES} numbers")])
    if any(not 0 < t < 1 for t in fl):
        raise inputs.InputError([dict(path="flow_loss", message="fractions between 0 and 1 (a fully blocked channel is not modelled)")])
    if any(not 0 < t <= 100e-6 for t in ra):
        raise inputs.InputError([dict(path="ra", message="Ra values in metres, above 0 and up to 100 um")])
    if not (fl or ra):
        raise inputs.InputError([dict(path="flow_loss", message="give at least one flow loss or one Ra")])
    circuit = int(p.get("circuit", 0))
    if not 0 <= circuit < len(cfg.cooling) or cfg.cooling[circuit].layout != "single":
        raise inputs.InputError([dict(path="circuit", message="a single-pass circuit")])
    cfg = cfg.model_copy(update=dict(channel_fault=None))
    ctx.own_progress()
    n_st = cfg.cooling[circuit].n_stations
    n_cases = len(fl) + len(ra)
    est = 9.5 * (n_st * 4 + 60 * 7 * (1 + len(ra)) + n_st * (1 + 2 * n_cases))     # station solves: base march, curves, reference and case marches
    seen = dict(calls=0, last=0.0)
    import time
    orig = regen.solve_station

    def counted(*a, **k):
        seen["calls"] += 1
        now = time.monotonic()
        if now - seen["last"] > 0.3:
            seen["last"] = now
            ctx.progress(min(0.97, seen["calls"] / est), "channel what-if")
        return orig(*a, **k)

    full = []                                                  # marches at the circuit's own station count: reference, then faulty and others per case
    orig_march = an._march_circuit

    def rec(res, k, gas, p_in):
        try:
            ck = orig_march(res, k, gas, p_in)
        except (ValueError, RuntimeError):
            if k.n_stations == n_st:
                full.append(None)                              # keeps the order: this march has no steady solution
            raise
        if k.n_stations == n_st:
            full.append(ck)
        return ck

    regen.solve_station, an._march_circuit = counted, rec
    try:
        ctx.progress(0.01, "cooling march")
        res, _, _ = compute.analyse_cooled(cfg)
        full.clear()
        rows = sc.channel_fault(res, fl, ra, circuit)
    finally:
        regen.solve_station, an._march_circuit = orig, orig_march
    marches = list(full) if len(full) == 1 + 2 * n_cases else []          # a march that failed breaks the order: no lines then
    cases = []
    for i, r in enumerate(rows):
        ck_f = None if not marches else marches[0] if i == 0 else marches[1 + 2 * (i - 1)]
        ck_o = None if not marches else marches[0] if i == 0 else marches[2 + 2 * (i - 1)]

        def line(ck):
            if ck is None:
                return None
            a = ck["legs"][0].arrays()
            o = np.argsort(a["x"])
            return dict(x_mm=_arr(a["x"][o], 1e3), T_wg=_arr(a["T_wg"][o]), T_b=_arr(a["T_b"][o]), T_wc=_arr(a["T_wc"][o]))
        cases.append(dict(case=r["case"], m_faulty_over_nom=_f(r["m_faulty_over_nom"]), m_others_over_nom=_f(r["m_others_over_nom"]),
                          faulty={k: _f(v) for k, v in r["faulty"].items() if isinstance(v, (int, float))}, failure=r["faulty"].get("failure"),
                          others={k: _f(v) for k, v in r["others"].items() if isinstance(v, (int, float))},
                          line_faulty=line(ck_f), line_others=line(ck_o), flags=list(r.get("flags") or [])))
    ok = [c for c in cases[1:] if c["faulty"].get("T_wg_max") is not None]
    worst = max(ok, key=lambda c: c["faulty"]["T_wg_max"]) if ok else None
    return dict(task="cae_fault", cases=cases, n_channels=cfg.cooling[circuit].n_channels, worst=None if worst is None else worst["case"],
                limit_K=((compute.merged_limits(None, cfg).get("T_wg_max") or {}).get("max")),
                basis="Ideal headers, no inter-channel conduction (upper bound on the starved channel), no deterioration model for near-pseudo-critical coolant. UNVALIDATED.")


def cae_layouts(cfg, p, ctx):
    """The design's channels against the same channels with the split switched the other way, at the same throat section and the same jacket
    pressure drop: the other layout's channel depth outside the split span is scaled until its drop matches."""
    if cfg.cooling is None or cfg.cooling[0].layout != "single":
        raise inputs.InputError([dict(path="cooling.0.layout", message="a split needs a single pass cooling circuit")])
    ctx.own_progress()
    ctx.progress(0.05, "Running the design as it is")
    k0 = cfg.cooling[0]
    lim = compute.merged_limits(None, cfg)
    res0 = compute.analyse_cooled(cfg)[0]
    con = res0.contour
    span, span_from = k0.split_outside, "the design"
    if span is None:
        rib = (lim.get("rib_min") or {}).get("min") or compute.LPBF_IN718_LIMITS["rib_min"]["min"]
        try:
            d = cfg.model_dump()
            apply_macros(d, {"split": {"min_rib": rib}}, {})
        except ValueError as e:
            raise inputs.InputError([dict(path="cooling.0.n_channels", message=f"no split fits: {e}")]) from e
        span, span_from = tuple(d["cooling"][0]["split_outside"]), f"a rib of at least {rib * 1e3:.2f} mm after the split"
        if span[0] * con.r_t <= con.x_injector and span[1] * con.r_t >= con.x_exit:
            raise inputs.InputError([dict(path="cooling.0.n_channels", message=f"nowhere on this engine is wide enough to split with {span_from}")])
    other_split = None if k0.split_outside else span
    depth = an.build_channels(k0, con).height
    runs = {}

    def other(k):
        kw = dict(split_outside=other_split)
        if k != 1.0:
            pts = outside_points(depth, con.x_injector, con.x_exit, con.r_t, span, k)
            kw["height"] = k0.height.model_validate(dict(k0.height.model_dump(), points=pts))
        return cfg.model_copy(update=dict(cooling=[k0.model_copy(update=kw), *cfg.cooling[1:]]))

    def run(c):
        out = compute.tier2(c, dict(hand_checks=False))
        return c, out

    def row(c, out):
        k = c.cooling[0]
        res = compute.analyse_cooled(c)[0]
        xs, cols, problems = compute.section_arrays(res, k, 200)
        nums = layout_numbers(xs, cols["area"], cols["n_channels"], cols["rib"], cols["width"])
        pr = compute._printability(k, xs, cols, lim, problems)
        return dict(split=k.split_outside is not None, T_wg_max_K=float(out["summary"]["T_wg_max"]), u_max_m_s=float(out["summary"]["u_max"]),
                    dp_Pa=float(out["circuits"][0]["dp"]), dp_split_Pa=float(sum(dp for leg in res.circuits[0]["legs"] for _, dp in leg.splits)), T_out_K=float(out["circuits"][0]["T_out"]), **nums,
                    checks=pr["checks"], problems=len(problems),
                    patch={"cooling.0.split_outside": None if k.split_outside is None else list(k.split_outside),
                           "cooling.0.height": k.height.model_dump(mode="json")})

    mine = row(*run(cfg))
    n = [0]

    def dp(k):
        ctx.check()
        n[0] += 1
        ctx.progress(min(0.9, 0.15 + 0.07 * n[0]), "Matching the pressure drop, run %d" % n[0])
        runs[k] = run(other(k))
        return float(runs[k][1]["circuits"][0]["dp"])

    m = match_scale(dp, mine["dp_Pa"])
    theirs = None
    if m["k"] is not None:
        theirs = dict(row(*runs[m["k"]]), depth_factor=m["k"])
    return clean(dict(task="cae_layouts", span=list(span), span_from=span_from, matched=m["matched"], reason=m["reason"], runs=n[0] + 1,
                      limit_K=(lim.get("T_wg_max") or {}).get("max"), limits_set=sorted(k for k in PRINT_LIMITS if k in lim), design=dict(mine, depth_factor=1.0), other=theirs))


PRINT_LIMITS = ("rib_min", "liner_min", "channel_min", "roof_min")
TASKS = dict(opts_results=opts_results, cae_fault=cae_fault, cae_layouts=cae_layouts)
DESCRIPTIONS = dict(opts_results="hot-wall roughness, coating and survival-screen results with profiles along x",
                    cae_fault="channel-fault what-if: one blocked, partly blocked or rougher channel (a few seconds)",
                    cae_layouts="cooling channels split against not split at the same jacket pressure drop (under a minute)")


def uncooled_chamber(cfg, p, ctx):
    """The chamber without a jacket (heat.uncooled). params: concept, thickness_mm, material, burn, emissivity, T_limit; anything missing comes from the
    config's uncooled block. An emissivity or T_limit of null leaves it empty. `used` says what the run took."""
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.heat import uncooled as unc
    kw = {}
    for k, name in (("thickness_mm", "thickness"), ("burn", "burn"), ("emissivity", "emissivity"), ("T_limit", "T_limit")):
        v = p.get(k)
        if v is not None:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not v > 0:
                raise inputs.InputError([dict(path=k, message="a number above 0")])
            kw[name] = v * 1e-3 if k == "thickness_mm" else float(v)
    kw.update({k: str(p[k]) for k in ("concept", "material") if p.get(k)})
    ctx.progress(0.1, "chamber without a jacket")
    try:
        c = unc.without_jacket(cfg, clear=[k for k in ("emissivity", "T_limit") if k in p and p[k] is None], **kw)
    except ValueError as e:
        raise inputs.InputError([dict(path="uncooled", message=str(e))]) from e
    res = analyze(c)
    out = dict(task="uncooled_chamber", summary={k: v for k, v in res.summary.items() if k.startswith("unc_")}, flags=[f for f in res.flags if f.startswith(("UNCOOLED", "FILM"))],
               profile=unc.profile(res), verdict=res.uncooled.get("verdict"))
    u = c.uncooled
    out["used"] = dict(concept=u.concept, thickness_mm=[1e3 * v for v in (u.thickness.chamber, u.thickness.throat, u.thickness.exit)], along_the_axis=u.thickness.points is not None,
                       material=None if u.concept == "ablative" else "user material" if u.conductivity is not None else u.material or c.liner, burn=u.burn, T_start=u.T_start, emissivity=u.emissivity, T_limit=u.T_limit)
    if "sol" in res.uncooled:
        s = res.uncooled["sol"]
        n = max(1, len(s["t"]) // 200)
        out["history"] = dict(t=s["t"][::n], T_bore_max=s["T_hot"].max(axis=1)[::n], T_outer_max=s["T_out"].max(axis=1)[::n])
    return out


def injector_face(cfg, p, ctx):
    """Injector face heat flux and plate temperature of the design's injector_face block (heat.injector_face)."""
    from bsep_sim.engine.analysis import analyze
    if cfg.injector_face is None:
        raise inputs.InputError([dict(path="injector_face", message="switch the injector face check on in the inputs")])
    ctx.progress(0.1, "injector face")
    res = compute.analyse_cooled(cfg)[0] if cfg.cooling is not None else analyze(cfg.model_copy(update=dict(losses=None, structures=None, transient=None)))
    fc = res.injector_face
    return dict(task="injector_face", summary={k: _f(v) for k, v in res.summary.items() if k.startswith("face_")}, flags=[f for f in res.flags if f.startswith("INJECTOR FACE")],
                cases=list(fc["cells"]), material=fc["material"], T_limit=cfg.injector_face.T_limit, n_passages=fc["n"], verdicts=fc["verdicts"], limit_note=fc.get("limit_note"))


def soak_back(cfg, p, ctx):
    """Heat soak-back and coolant boil-off after cut-off (heat.soakback), after the design's own start-up, burn and shutdown. params: time (s)."""
    from bsep_sim.engine.config import Transient
    from bsep_sim.server import tier3
    t = p.get("time", 60.0)
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 < t <= 3600:
        raise inputs.InputError([dict(path="time", message="seconds, above 0 and up to 3600")])
    if cfg.cooling is None:
        raise inputs.InputError([dict(path="cooling", message="soak-back needs a cooling circuit")])
    run = tier3.transient(cfg.model_copy(update=dict(transient=(cfg.transient or Transient()).model_copy(update=dict(soak_time=float(t))))), {}, ctx)
    return dict(task="soak_back", time=float(t), bounds=run["soak"], flags=[f for f in run["flags"] if f.startswith("SOAK-BACK")])


TASKS.update(uncooled_chamber=uncooled_chamber, injector_face=injector_face, soak_back=soak_back)
DESCRIPTIONS.update(injector_face="injector face heat flux and plate temperature",
                    soak_back="heat soak-back and coolant boil-off after cut-off (about 20 s)")
DESCRIPTIONS["uncooled_chamber"] = "chamber without a jacket for a short fire: heat sink, radiation-cooled or ablative wall"
