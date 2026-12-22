# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The part of the uncertainty of a result that is known (docs/models/uncertainty.md).

Two sources and no others: measurement errors stated in the design file with their source, and the held-out residuals of a model
(optimise/stated.py). Each is carried through the analysis by running it at both ends. With neither, the result is that no uncertainty is
known. Published ranges and the user's what-if steps are not errors of this engine and are left out.

Standard uncertainties are combined as the root of the sum of squares (JCGM 100:2008 Eq 10, uncorrelated inputs, each term from the runs at
x + u and x - u, clause 5.1.3 note 2). Limits of error and residual ranges have no stated distribution, so their changes are added as they are
and give an interval. The two are never merged into one number."""
from __future__ import annotations

import math

KINDS = ("measurement", "residual")
# the heat-flux residual is carried to heat and to what follows from the wall temperature. On Isp, thrust or a pressure it would give a small number that hides the errors that matter there
HEAT = ("T_wg_max_K", "T_wc_max_K", "T_coolant_out_K", "q_max_MW_m2", "Q_jacket_kW", "min_sf_yield", "max_melan_hot", "max_shakedown_ratio")
NONE = "No uncertainty is known."
PART = "Only the terms listed are in it. Every other input and the models have no stated error."


def known_terms(cfg):
    """-> ({input: Range}, {input: why it has none})"""
    from bsep_sim.optimise.stated import stated_ranges
    have, none = stated_ranges(cfg)
    out = {k: r for k, r in have.items() if r.kind in KINDS}
    return out, {**{k: "only a published range is held, which is not an error of this engine" for k in have if k not in out}, **none}


def combine(r) -> dict:
    """The known part for each output of a SensitivityResult that was run with `ranges=True`."""
    if r.ranges is None:
        raise ValueError("the sensitivity was run without its stated ranges")
    terms = {x["input"]: x for x in r.ranges if x["kind"] in KINDS}
    outs = {}
    for o, m in r.outputs.items():
        y0, rows, failed = r.base[o], [], []
        for x in r.rows:
            if x["output"] != o or x["input"] not in terms or not (y0 == y0):
                continue
            if terms[x["input"]]["kind"] == "residual" and o not in HEAT:
                continue
            t, a, z = terms[x["input"]], x["ry_lo"], x["ry_hi"]
            if a != a or z != z:
                failed.append(x["input_label"])
            elif max(abs(a - y0), abs(z - y0)) > 1e-9 * max(abs(y0), 1e-9):
                rows.append(dict(input=x["input"], label=x["input_label"], kind=t["kind"], source=t["source"], note=t["note"], lo=t["lo"], hi=t["hi"], unit=t["unit"], y_lo=min(a, z), y_hi=max(a, z),
                                 standard=None if t["standard"] is None else abs(z - a) / 2.0))
        std = [q["standard"] for q in rows if q["standard"] is not None]
        lim = [q for q in rows if q["standard"] is None]
        d = dict(label=m["label"], unit=m["unit"], value=y0, terms=rows, failed=failed, standard=math.sqrt(sum(s * s for s in std)) if std and not failed else None,
                 interval=[y0 + sum(q["y_lo"] - y0 for q in lim), y0 + sum(q["y_hi"] - y0 for q in lim)] if lim and not failed else None)
        d["text"] = say(d)
        outs[o] = d
    return dict(known=any(v["standard"] is not None or v["interval"] is not None for v in outs.values()), outputs=outs, missing=missing(r, terms))


def missing(r, terms):
    label = {i["name"]: i["label"] for i in r.inputs}
    pub = [(x["input"], "only a published range is held, which is not an error of this engine") for x in r.ranges if x["input"] not in terms]
    return [dict(input=n, label=label.get(n, n), why=w) for n, w in pub + list(r.held)]


def say(d) -> str:
    if d["failed"]:
        return "NOT CHECKED: the analysis failed at an end of " + " and ".join(x.split(" (")[0] for x in d["failed"]) + "."
    if not d["terms"]:
        return NONE
    u = "" if d["unit"] == "-" else " " + d["unit"]
    out = []
    if d["interval"]:
        kinds = {q["kind"] for q in d["terms"] if q["standard"] is None}
        out.append(f"{d['interval'][0]:.5g} to {d['interval'][1]:.5g}{u} from the " + " and the ".join(n for k, n in (("measurement", "stated limits of error"), ("residual", "held residuals")) if k in kinds))
    if d["standard"] is not None:
        out.append(f"standard uncertainty {d['standard']:.3g}{u} from the stated standard uncertainties")
    return "Known part: " + ", and ".join(out) + ". " + PART


def uncertainty(cfg, outputs=None, ipa_table=False, workers=4, progress=None, stations=None):
    """-> (combine(...), SensitivityResult or None). Without a term nothing is run and the answer is that no uncertainty is known."""
    from bsep_sim.optimise.sensitivity import INPUTS, sensitivity
    terms, none = known_terms(cfg)
    label = {k: INPUTS[k].label for k in none}
    if not terms:
        return dict(known=False, outputs={}, missing=[dict(input=k, label=label[k], why=w) for k, w in none.items()]), None
    r = sensitivity(cfg, inputs=list(terms), outputs=outputs, ipa_table=ipa_table, workers=workers, progress=progress, ranges=True, stations=stations)
    c = combine(r)
    c["missing"] = [dict(input=k, label=label[k], why=w) for k, w in none.items()]
    return c, r
