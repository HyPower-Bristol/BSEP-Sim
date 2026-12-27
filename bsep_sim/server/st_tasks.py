# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 tasks for the Structure stage of the CAE front end (docs/models/structures-survival.md). Nothing here changes a solver
number: `survival` runs the existing structures screen and structures.survival.assess on the cooled result and reshapes the result
(res.survival) for the page; `survival_printed` repeats assess for each printed-IN718 condition; `three_fires_cycles` reads the
per-fire CSV the three-fire tool already writes. Output fields are additive."""
from __future__ import annotations

import copy
import hashlib
import math

import numpy as np

from bsep_sim.engine import analysis as an
from bsep_sim.server import compute, inputs, prep

PRINTED_LABELS = {
    "wrought": "Wrought table (default)",
    "lpbf_HIP_HT_Sufiiarov2022": "LPBF, HIP and heat treated (Sufiiarov 2022)",
    "lpbf_STDA_Li2024": "LPBF, solution and aged (Li 2024)",
    "lpbf_ST_Li2024": "LPBF, solution treated (Li 2024)",
    "lpbf_AB_Li2024": "LPBF, as built (Li 2024)",
}


def _need(cfg):
    if cfg.cooling is None:
        raise ValueError("this task needs a cooling circuit in the config")
    if cfg.structures is None or cfg.structures.closeout_thickness is None:
        raise ValueError("survival checks need a structures block with a closeout thickness")


def _screen(cfg, ctx):
    ctx.progress(0.02, "cooling march")
    res, _, _ = compute.analyse_cooled(cfg)
    r = copy.copy(res)
    r.summary, r.flags, r.config = dict(res.summary), [], cfg
    ctx.progress(0.25, "structures screen")
    an._structures(r)
    return r


def _ms(t, beyond=()):
    """(MS, x[, detail]) tuple of the buckling checks -> dict, with status PASS, FAIL or NOT CHECKED."""
    from bsep_sim.structures.checks import status
    d = dict(MS=float(t[0]), x_mm=float(t[1]) * 1e3, status=status(t[0] >= 0, beyond, value=float(t[0]))[0])
    if len(t) > 2 and isinstance(t[2], dict):
        d["detail"] = {k: (float(v) if isinstance(v, (int, float, np.floating)) else v) for k, v in t[2].items()}
    return d


def _members(pb, beyond):
    from bsep_sim.structures.checks import status
    out = []
    for k, v in pb.items():
        hot = beyond["header"] if k.endswith("_header") else beyond["burst"]
        out.append(dict(member=k, proof=dict(MS=v["proof"]["MS"], status=status(v["proof"]["MS"] >= 0, beyond["proof"], value=v["proof"]["MS"])[0], x_mm=v["proof"]["x"] * 1e3, stress_MPa=v["proof"]["stress"] * 1e-6,
                                              allow_MPa=v["proof"]["allow"] * 1e-6, p_yield_bar=v["proof"].get("p_yield", float("nan")) * 1e-5),
                        burst=dict(MS=v["burst"]["MS"], status=status(v["burst"]["MS"] >= 0, hot, value=v["burst"]["MS"])[0], x_mm=v["burst"]["x"] * 1e3, stress_MPa=v["burst"]["stress"] * 1e-6,
                                   allow_MPa=v["burst"]["allow"] * 1e-6)))
    return out


def _supply(o):
    """The MEOP against the supply pressure and against the pressure in firing, for the page. open: why the pressure margins show nothing yet, or None."""
    s, steady = o["supply"], o["inside"]
    why = s["why"] if s and s["status"] == "NOT CHECKED" else None
    if why is None and o["meop"] < steady:
        why = f"the MEOP of {o['meop'] / 1e5:.1f} bar(g) is below the {steady / 1e5:.1f} bar(g) that the jacket holds in firing"
    return dict(supply_bar=s and s["supply"] * 1e-5, side=s and s["side"], relief_bar=s and s["relief"] and s["relief"] * 1e-5, relies=s["why"] if s and s["status"] == "ASSUMED" else None, open=why)


def shape(o, summary):
    from bsep_sim.structures.checks import shut
    beyond = {k: [*v, "supply"] if shut(o) else v for k, v in o["beyond"].items()}          # no margin passes on a pressure below the supply
    b = o["buckling"]
    g = o["throat_growth"]
    cr = o["creep"]
    tr = o["trapped"]
    rows = cr["rows"]
    srt = sorted(rows, key=lambda r: r["x"])
    st = o["throat_station"]
    out = dict(
        standard=o["standard"], printed=o["printed"], meop_bar=o["meop"] * 1e-5, meop_basis=o["meop_basis"], supply=_supply(o), proof_factor=o["proof_factor"],
        burst_factor=o["burst_factor"], proof_bar=o["proof_pressure"] * 1e-5, burst_bar=o["burst_pressure"] * 1e-5,
        first_yield_bar=o["max_proof_pressure"] * 1e-5, min_MS_proof=o["min_MS_proof"], min_MS_burst=o["min_MS_burst"],
        members=_members(o["proof_burst"], beyond), beyond=o["beyond"],
        buckling={sc: {n: _ms(d[k], beyond["buckling"]) for n, k in dict(ligament="ligament_primary", ligament_RF="ligament_secondary_RF", ring_on_ties="ring_on_ties",
                                                                              unsupported_liner="unsupported_liner").items()} for sc, d in b.items()},
        throat_growth=dict(x_mm=g["x"] * 1e3, r_cold_mm=g["r_cold"] * 1e3, T_wg=g["T_wg"], eps_free=g["eps_free"], eps_ring=g["eps_ring"],
                           eps_exit_ring=g["eps_exit_ring"], ring=g["ring"], free=g["free"]),
        trapped={k: tr[k] for k in ("heating_to_reach", "beyond_eos", "T_cold", "p_cold", "capped", "worst") if k in tr},
        creep=dict(n_fires=cr["n_fires"], burn_time=cr["burn_time"], blank=cr["blank"], worst=cr["worst"], T_max=cr["T_max"], above_data_K=cr["above_data_K"],
                   x_mm=[r["x"] * 1e3 for r in srt], T=[r["T"] for r in srt], fraction_hotface=[r["fraction_hotface"] for r in srt],
                   fraction_primary=[r["fraction_primary"] for r in srt], liner_screen=cr["liner_screen"],
                   fraction_liner=[r["liner"]["fraction"] for r in srt]),
        checklist=o["checklist"], load_split=o["load_split"], sizing=o["sizing"],
        throat_station=dict(x_mm=st.x * 1e3, Twg=st.Twg, Twc=st.Twc, Tb=st.Tb, pc_bar=st.pc * 1e-5, pg_bar=st.pg * 1e-5, liner_mm=st.t * 1e3,
                            ligament_mm=st.l * 1e3, closeout_mm=st.t_co * 1e3),
        optional=o.get("optional") or {}, held_above_table=bool(o.get("props_held_above_table")),
        extrapolated=o.get("extrapolated_props") or {},
        summary={k: v for k, v in summary.items() if k.startswith("surv_")})
    return out


def survival(cfg, p, ctx):
    """Proof and burst per member, buckling at start-up, steady and shutdown (unsupported liner and ring on ties included), creep
    fraction, throat growth and trapped-liquid pressure (structures/survival.py), with the SURVIVAL flags."""
    _need(cfg)
    r = _screen(cfg, ctx)
    ctx.progress(0.5, "survival checks")
    an._survival(r)
    sv = getattr(r, "survival", None)
    flags = [f for f in r.flags if f.startswith("SURVIVAL")]
    if sv is None:
        from bsep_sim.structures.checks import not_run, why_none
        why = why_none(r)
        return dict(task="survival", assessed=False, why=why, flags=flags, printed=cfg.structures.printed, checklist=not_run(why, r))
    return dict(task="survival", assessed=True, flags=flags, **shape(sv, r.summary))


def survival_printed(cfg, p, ctx):
    """The survival checks repeated for each printed-IN718 condition (structures.printed), everything else unchanged."""
    from bsep_sim.structures import printed as pr
    from bsep_sim.structures import survival as sv
    _need(cfg)
    r = _screen(cfg, ctx)
    if not r.summary.get("structures_ok"):
        raise ValueError("the structures screen has no result for this liner, so the printed conditions cannot be compared")
    rows = []
    for i, c in enumerate(pr.CONDITIONS):
        ctx.progress(0.3 + 0.7 * i / len(pr.CONDITIONS), f"printed condition {i + 1} of {len(pr.CONDITIONS)}")
        ctx.check()
        c2 = cfg.model_copy(update=dict(structures=cfg.structures.model_copy(update=dict(printed=c))))
        r2 = copy.copy(r)
        r2.config = c2
        row = dict(condition=c, label=PRINTED_LABELS.get(c, c), current=(c == cfg.structures.printed))
        try:
            o = sv.assess(r2)
        except (ValueError, KeyError) as e:
            row["error"] = str(e)[:140]
            rows.append(row)
            continue
        k = sv.summary_keys(o)
        row.update(min_MS_proof=o["min_MS_proof"], min_MS_burst=o["min_MS_burst"], first_yield_bar=o["max_proof_pressure"] * 1e-5,
                   MS_buckle=min(k["surv_MS_buckle_startup"], k["surv_MS_buckle_shutdown"], k["surv_MS_buckle_steady"]),
                   MS_ring=k["surv_MS_ring_on_ties_min"], creep_hotface=o["creep"]["liner_screen"]["fraction"], creep_primary=k["surv_creep_fraction_primary"],
                   checklist=[{k_: r_[k_] for k_ in ("name", "status", "why")} for r_ in o["checklist"]["rows"]],
                   not_checked=o["checklist"]["not_checked"], outside=sorted({q for v in o["beyond"].values() for q in v}),
                   eps_ring=k["surv_throat_growth_ring"], pc_change=k["surv_pc_change_ring"], extrapolated=sorted((o.get("extrapolated_props") or {}).keys()))
        rows.append(row)
    return dict(task="survival_printed", rows=rows, coverage=pr.coverage(), current=cfg.structures.printed)


def three_fires_cycles(cfg, p, ctx):
    """What the last three_fires run of this design and case left on disk: the verdict rows and the per-fire rows (plastic range, fatigue
    damage, ratchet drift, cumulative ductility exhaustion per station, bracket, probe and fire). The file name carries a hash of the
    whole config, so a file found here belongs to exactly this design. Empty when no run exists."""
    import pandas as pd
    import yaml
    case = p.get("case", "asis")
    body = yaml.safe_dump(cfg.model_dump(mode="json"), sort_keys=False)
    tag = hashlib.sha1(body.encode()).hexdigest()[:10]
    f = inputs.RUNS / f"threefire_{tag}_{case}.csv"
    g = inputs.RUNS / f"threefire_{tag}_{case}_perfire.csv"
    if not f.is_file():
        return dict(task="three_fires_cycles", case=case, found=False, rows=[], perfire=[])
    vcols = ["case", "station", "x_mm", "bracket", "T_hot_face_steady_K", "T_peak_K", "a_verdict", "b_verdict", "c_verdict", "d_verdict", "e_verdict_asbuilt",
             "e_verdict_homog", "overall_asbuilt", "overall_homog", "c_damage_max", "d_exhaustion"]
    df = pd.read_csv(f)
    out = dict(task="three_fires_cycles", case=case, found=True, file=str(f.relative_to(prep.ROOT)), rows=df[[c for c in vcols if c in df.columns]].to_dict("records"), perfire=[])
    if g.is_file():
        pf = pd.read_csv(g)
        keep = [c for c in ("station", "bracket", "hardening", "probe", "fire", "converged", "T_peak_K", "dEps_p_eq_pct", "total_range_pct", "D_LCF_fire",
                            "D_ratchet_drift_pct", "exhaustion_cum") if c in pf.columns]
        out["perfire"] = pf[keep].to_dict("records")
    return out


def joints(cfg, p, ctx):
    """Bolted joints of the design: checks and the sizes that would pass (structures/joints.py)."""
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.structures import joints as J
    if cfg.structures is None or not cfg.structures.joints:
        return dict(task="joints", joints=[], flags=[])
    ctx.progress(0.2, "joints")
    r = analyze(cfg.model_copy(update=dict(transient=None, losses=None)), run_regen=False)
    return dict(task="joints", joints=r.joints, flags=J.flags(r.joints))


def flaw(cfg, p, ctx):
    """Growth of the design's flaw in the hot wall, and the largest that survives the fires (structures/crack.py)."""
    from bsep_sim.structures import crack
    if cfg.structures is None or cfg.cooling is None:
        raise ValueError("the flaw check needs a cooling and a structures block")
    o = crack.assess(_screen(cfg, ctx))
    num = lambda v: None if isinstance(v, float) and not math.isfinite(v) else v          # noqa: E731
    clean = lambda r: {k: num(v) for k, v in r.items()}          # noqa: E731
    return dict(task="flaw", **{**clean(o), "rows": [clean(r) for r in o["rows"]], "worst": None if o["worst"] is None else clean(o["worst"])})


def ratchet(cfg, p, ctx):
    """Thinning of the hot wall over several fires with three hardening laws (structures/ratchet.py). params: fires."""
    from bsep_sim.structures import ratchet as R
    n = p.get("fires", 3)
    if isinstance(n, bool) or not isinstance(n, int) or not 2 <= n <= 10:
        raise ValueError("fires: a whole number from 2 to 10")
    _need(cfg)
    return dict(task="ratchet", **R.assess(_screen(cfg, ctx), n))


def print_strain(cfg, p, ctx):
    """Distortion and residual stress of the printed wall (structures/print_strain.py) from the block structures.print_strain."""
    from bsep_sim.structures import print_strain as P
    _need(cfg)
    o = P.assess(_screen(cfg, ctx))
    return dict(task="print_strain", **{k: v for k, v in o.items() if k != "fields"})


def sector3d(cfg, p, ctx):
    """3-D sector of one channel pitch round params.x_mm (the hottest station without it), beside the 2-D cell. params.decks asks for the
    Abaqus or CalculiX input files as text."""
    from bsep_sim.structures import sector3d as sec
    _need(cfg)
    x = p.get("x_mm")
    if x is not None and not (isinstance(x, (int, float)) and abs(x) < 1e4):
        raise ValueError("x_mm: a distance from the throat in mm")
    ctx.progress(0.05, "cooling march")
    res, _, _ = compute.analyse_cooled(cfg)
    r = copy.copy(res)
    r.config = cfg
    ctx.progress(0.3, "3-D conduction and stress, about 10 s")
    d = sec.solve(r, None if x is None else x * 1e-3)
    ctx.check()
    ctx.progress(0.8, "2-D cell for comparison")
    out = dict(task="sector3d", **sec.shape(d, r))
    if p.get("decks"):
        kind = "C3D20R" if p["decks"] == "calculix" else "DC3D20"
        out["decks"] = {k: v.replace("@HEAT@", kind) for k, v in sec.decks(d, r).items()}
    return out


TASKS = dict(sector3d=sector3d, print_strain=print_strain, ratchet=ratchet, flaw=flaw, joints=joints, survival=survival, survival_printed=survival_printed, three_fires_cycles=three_fires_cycles)
DESCRIPTIONS = dict(sector3d="3-D sector of the cooled wall beside the 2-D cell, with Abaqus and CalculiX decks", print_strain="distortion and residual stress of the printed wall by the inherent-strain method (about 40 s)", ratchet="thinning of the hot wall over several fires with three hardening laws (about 30 s)", flaw="growth of a flaw in the hot wall and the largest that survives the fires", joints="bolts, flange ring, separation and O-ring of the chamber joints", survival="proof, burst, buckling, creep, throat growth and trapped-liquid checks", survival_printed="survival checks for each printed IN718 condition",
                    three_fires_cycles="per-fire rows of the last three-fire run")
